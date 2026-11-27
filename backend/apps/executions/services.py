import logging

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from kombu.exceptions import OperationalError as BrokerUnavailable
from rest_framework.exceptions import APIException

from apps.testcases.models import TestCase
from common.exceptions import Conflict

from .catalog import CHECKS
from .models import Execution

logger = logging.getLogger(__name__)
ACTIVE = (Execution.Status.QUEUED, Execution.Status.RUNNING)


class ExecutionUnavailable(APIException):
    status_code = 503
    default_code = "execution_unavailable"
    default_detail = "Test execution is temporarily unavailable."


def start_execution(project, test_case_id: int) -> Execution:
    from .tasks import execute

    with transaction.atomic():
        case = get_object_or_404(TestCase.objects.select_for_update().filter(project=project), pk=test_case_id)
        if case.status != TestCase.Status.APPROVED or not case.reviewed_at:
            raise Conflict("Approve this test case before running it.")
        check = CHECKS.get(case.execution_check)
        if check is None:
            raise Conflict("Choose a bundled check and approve the updated test case before running it.")
        active = Execution.objects.filter(test_case=case, status__in=ACTIVE).first()
        if active:
            return active
        if not settings.EXECUTION_RUNNER_URL:
            raise ExecutionUnavailable("Configure the execution runner to run test cases.")
        execution = Execution.objects.create(
            project=project,
            test_case=case,
            case_code=case.code,
            case_title=case.title,
            check_id=case.execution_check,
            check_label=check["label"],
            framework=check["framework"],
            approved_at=case.reviewed_at,
        )
    try:
        execute.delay(str(execution.pk))
    except BrokerUnavailable:
        logger.warning("Could not enqueue execution %s", execution.pk)
        Execution.objects.filter(pk=execution.pk, status=Execution.Status.QUEUED).update(
            status=Execution.Status.ERROR, logs="The execution queue is unavailable.", finished_at=timezone.now()
        )
        raise ExecutionUnavailable() from None
    execution.refresh_from_db()
    return execution
