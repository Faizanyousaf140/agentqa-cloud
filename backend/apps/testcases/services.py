"""Test case business rules.

Rules enforced here (not in views):
  * numbers are allocated per project, never reused, and safe under concurrent requests;
  * status only changes through approve()/reject(), never through a normal edit;
  * editing the content of a reviewed test case sends it back to "draft".
"""

from django.db import transaction
from django.utils import timezone

from apps.projects.models import Project
from common.exceptions import Conflict

from .models import TestCase

# Changing any of these invalidates an earlier review.
CONTENT_FIELDS = (
    "title",
    "description",
    "requirement_ref",
    "preconditions",
    "steps",
    "expected_result",
    "execution_check",
    "test_type",
    "priority",
    "severity",
)


def create_test_case(*, project: Project, **fields) -> TestCase:
    with transaction.atomic():
        # Lock the project row: a second simultaneous create waits here, then sees the new counter.
        locked = Project.objects.select_for_update().get(pk=project.pk)
        locked.test_case_counter += 1
        locked.save(update_fields=["test_case_counter"])
        return TestCase.objects.create(project=project, number=locked.test_case_counter, **fields)


@transaction.atomic
def update_test_case(test_case: TestCase, **fields) -> TestCase:
    test_case = TestCase.objects.select_for_update().get(pk=test_case.pk)
    changed = any(name in fields and fields[name] != getattr(test_case, name) for name in CONTENT_FIELDS)
    for name, value in fields.items():
        setattr(test_case, name, value)
    if changed and test_case.status != TestCase.Status.DRAFT:
        test_case.status = TestCase.Status.DRAFT
        test_case.reviewed_by = None
        test_case.reviewed_at = None
        test_case.review_note = ""
    test_case.save()
    return test_case


@transaction.atomic
def _review(test_case: TestCase, *, new_status: str, user, note: str) -> TestCase:
    test_case = TestCase.objects.select_for_update().get(pk=test_case.pk)
    if test_case.status == new_status:
        raise Conflict(f"This test case is already {new_status}.")
    test_case.status = new_status
    test_case.reviewed_by = user
    test_case.reviewed_at = timezone.now()
    test_case.review_note = note
    test_case.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
    return test_case


def approve_test_case(test_case: TestCase, *, user, note: str = "") -> TestCase:
    return _review(test_case, new_status=TestCase.Status.APPROVED, user=user, note=note)


def reject_test_case(test_case: TestCase, *, user, note: str = "") -> TestCase:
    return _review(test_case, new_status=TestCase.Status.REJECTED, user=user, note=note)
