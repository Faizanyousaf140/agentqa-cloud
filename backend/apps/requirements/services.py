import logging

from django.db import transaction
from django.utils import timezone
from kombu.exceptions import OperationalError as BrokerUnavailable

from apps.ai_engine.generation_provider import ProviderError, configured_model
from apps.documents.models import Document
from apps.testcases import services as test_case_services
from apps.testcases.models import TestCase
from common.exceptions import Conflict

from .exceptions import WorkflowUnavailable
from .models import Requirement, WorkflowRun

logger = logging.getLogger(__name__)
ACTIVE_STATUSES = (WorkflowRun.Status.QUEUED, WorkflowRun.Status.RUNNING)
MAX_ANALYSIS_CHARS = 24_000


def start_workflow(*, document: Document, requirement: Requirement | None = None) -> WorkflowRun:
    from .tasks import process_workflow_task

    kind = WorkflowRun.Kind.GENERATION if requirement else WorkflowRun.Kind.ANALYSIS
    with transaction.atomic():
        locked = Document.objects.select_for_update().filter(pk=document.pk).first()
        if locked is None or locked.status != Document.Status.PROCESSED:
            raise Conflict("Choose a document whose text has been processed.")
        if requirement is None and len(locked.extracted_text) > MAX_ANALYSIS_CHARS:
            raise Conflict(
                f"Analysis supports up to {MAX_ANALYSIS_CHARS:,} characters. Upload shorter sections to analyze it."
            )

        active = WorkflowRun.objects.filter(document=locked, status__in=ACTIVE_STATUSES).first()
        if active:
            if active.requirement_id == (requirement.pk if requirement else None):
                return active
            raise Conflict("Another workflow is still running for this document.")
        try:
            provider, model = configured_model()
        except ProviderError as exc:
            raise WorkflowUnavailable(str(exc)) from None
        run = WorkflowRun.objects.create(
            document=locked, kind=kind, requirement=requirement, provider=provider, model=model
        )

    try:
        process_workflow_task.delay(str(run.pk))
    except BrokerUnavailable:
        logger.warning("Could not enqueue workflow %s", run.pk)
        mark_failed(
            run.pk, "The workflow queue is temporarily unavailable. Try again.", statuses=(WorkflowRun.Status.QUEUED,)
        )
        raise WorkflowUnavailable() from None
    run.refresh_from_db()
    return run


def mark_failed(run_id, message: str, *, statuses=ACTIVE_STATUSES) -> None:
    WorkflowRun.objects.filter(pk=run_id, status__in=statuses).update(
        status=WorkflowRun.Status.FAILED, error_message=message, finished_at=timezone.now()
    )


@transaction.atomic
def publish_output(run_id, output: dict) -> None:
    run = WorkflowRun.objects.select_for_update().filter(pk=run_id, status__in=ACTIVE_STATUSES).first()
    if run is None:
        return
    if run.kind == WorkflowRun.Kind.ANALYSIS:
        for row in output["accepted"]:
            span = {"char_start": row["char_start"], "char_end": row["char_end"]}
            Requirement.objects.update_or_create(
                document=run.document, **span, defaults={**row, "provider": run.provider}
            )
        count = len(output["accepted"])
    else:
        count = _publish_test_cases(run, output["accepted"])

    run.status = WorkflowRun.Status.SUCCEEDED
    run.output_count = count
    run.discarded_count = output["discarded"]
    run.finished_at = timezone.now()
    run.save(update_fields=["status", "output_count", "discarded_count", "finished_at"])


def _publish_test_cases(run: WorkflowRun, rows: list[dict]) -> int:
    requirement = run.requirement
    project = run.document.project
    existing = set(requirement.test_cases.filter(draft_key__isnull=False).values_list("draft_key", flat=True))
    source = TestCase.Source.RULES if run.provider == "rules" else TestCase.Source.AI
    created = 0
    for fields in rows:
        if fields["draft_key"] in existing:
            continue
        test_case_services.create_test_case(
            project=project, requirement=requirement, requirement_ref=requirement.code, source=source, **fields
        )
        created += 1
    return created
