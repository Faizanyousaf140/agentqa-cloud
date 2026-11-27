import logging

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.db import connection
from django.utils import timezone

from apps.testcases.models import TestCase

from . import analysis, runner
from .models import Execution
from .services import ACTIVE

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def execute(self, execution_id: str) -> None:
    lock = f"agentqa-execution:{execution_id}"
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", [lock])
        if not cursor.fetchone()[0]:
            return
    try:
        _execute(self, execution_id)
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", [lock])


def _execute(task, execution_id: str) -> None:
    execution = Execution.objects.filter(pk=execution_id, status__in=ACTIVE).defer("screenshot").first()
    if execution is None:
        return

    case = TestCase.objects.filter(pk=execution.test_case_id, project_id=execution.project_id).first()
    if (
        case is None
        or case.status != TestCase.Status.APPROVED
        or case.reviewed_at != execution.approved_at
        or case.execution_check != execution.check_id
    ):
        finish(execution_id, runner.Result("skipped", None, "The approval changed before the check started."))
        return

    Execution.objects.filter(pk=execution_id, status=Execution.Status.QUEUED).update(
        status=Execution.Status.RUNNING, started_at=timezone.now()
    )
    try:
        result = runner.run_check(execution.check_id)
    except runner.RunnerError as exc:
        if exc.transient and task.request.retries < task.max_retries:
            raise task.retry(countdown=5 * 2**task.request.retries, exc=exc) from exc
        result = runner.Result("error", None, str(exc))
    except SoftTimeLimitExceeded:
        result = runner.Result("error", None, "The execution exceeded its time limit.")
    except Exception:
        logger.exception("Execution %s failed unexpectedly", execution_id)
        result = runner.Result("error", None, "The worker could not complete this check.")

    finish(execution_id, result)


def finish(execution_id: str, result: runner.Result) -> None:
    try:
        summary = analysis.summarize(result.status, result.logs)
    except Exception:
        logger.exception("Analysis failed for execution %s", execution_id)
        summary = {}
    # A provider failure cannot change the observed result.
    saved = Execution.objects.filter(pk=execution_id, status__in=ACTIVE).update(
        status=result.status,
        duration_ms=result.duration_ms,
        finished_at=timezone.now(),
        logs=result.logs,
        screenshot=result.screenshot,
        failure_analysis=summary,
    )
    if saved:
        logger.info(
            "Execution completed",
            extra={"execution_id": execution_id, "outcome": result.status, "duration_ms": result.duration_ms},
        )
