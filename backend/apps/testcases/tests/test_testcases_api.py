from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection
from django.urls import reverse

from apps.testcases.models import TestCase

pytestmark = pytest.mark.django_db

VALID = {
    "title": "Locked account after 5 failures",
    "description": "Brute force protection",
    "requirement_ref": "REQ-AUTH-3",
    "preconditions": "User exists",
    "steps": ["Open login page", "Enter wrong password 5 times"],
    "expected_result": "Account is locked for 15 minutes",
    "test_type": "negative",
    "priority": "high",
    "severity": "major",
}


def list_url(project):
    return reverse("testcase-list", args=[project.id])


def detail_url(project, tc):
    return reverse("testcase-detail", args=[project.id, tc.id])


def action_url(project, tc, name):
    return reverse(f"testcase-{name}", args=[project.id, tc.id])


# --- create / numbering ------------------------------------------------------------


def test_create_manual_test_case(auth_client, project):
    r = auth_client.post(list_url(project), VALID, format="json")
    assert r.status_code == 201
    assert r.data["code"] == "TC-0001"
    assert r.data["status"] == "draft" and r.data["source"] == "manual"
    assert r.data["steps"] == VALID["steps"]


def test_numbers_increase_per_project(auth_client, project, other_project, other_client):
    codes = [auth_client.post(list_url(project), VALID, format="json").data["code"] for _ in range(2)]
    assert codes == ["TC-0001", "TC-0002"]
    assert other_client.post(list_url(other_project), VALID, format="json").data["code"] == "TC-0001"


def test_numbers_are_never_reused_after_deletion(auth_client, project, make_test_case):
    make_test_case(project)
    second = make_test_case(project)
    assert second.code == "TC-0002"
    auth_client.delete(detail_url(project, second))
    assert make_test_case(project).code == "TC-0003"  # TC-0002 stays retired


@pytest.mark.django_db(transaction=True)
def test_concurrent_creates_get_unique_numbers(project, make_test_case):
    def create(_):
        try:
            return make_test_case(project).number
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=8) as pool:
        numbers = list(pool.map(create, range(16)))
    assert sorted(numbers) == list(range(1, 17))


# --- validation --------------------------------------------------------------------


@pytest.mark.parametrize(
    "override",
    [
        {"steps": []},
        {"steps": ["ok", "   "]},
        {"steps": "not a list"},
        {"steps": ["x"] * 51},
        {"test_type": "random"},
        {"priority": "urgent"},
        {"expected_result": ""},
        {"title": ""},
    ],
)
def test_invalid_payloads_are_rejected(auth_client, project, override):
    r = auth_client.post(list_url(project), {**VALID, **override}, format="json")
    assert r.status_code == 400 and r.data["error"]["code"] == "invalid"
    assert TestCase.objects.count() == 0


def test_server_controlled_fields_cannot_be_set_by_the_client(auth_client, project):
    payload = {**VALID, "status": "approved", "source": "ai", "number": 99, "reviewed_note": "x"}
    r = auth_client.post(list_url(project), payload, format="json")
    assert r.status_code == 201
    assert (r.data["status"], r.data["source"], r.data["number"]) == ("draft", "manual", 1)


# --- review workflow ---------------------------------------------------------------


def test_approve_records_reviewer(auth_client, user, project, make_test_case):
    tc = make_test_case(project)
    r = auth_client.post(action_url(project, tc, "approve"), {"note": "Looks right"}, format="json")
    assert r.status_code == 200
    assert r.data["status"] == "approved" and r.data["reviewed_by"] == user.id
    assert r.data["review_note"] == "Looks right" and r.data["reviewed_at"]


def test_approving_twice_is_a_conflict(auth_client, project, make_test_case):
    tc = make_test_case(project)
    auth_client.post(action_url(project, tc, "approve"), {}, format="json")
    r = auth_client.post(action_url(project, tc, "approve"), {}, format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "invalid_state"


def test_reject_then_approve_is_allowed(auth_client, project, make_test_case):
    tc = make_test_case(project)
    assert (
        auth_client.post(action_url(project, tc, "reject"), {"note": "Vague"}, format="json").data["status"]
        == "rejected"
    )
    assert auth_client.post(action_url(project, tc, "approve"), {}, format="json").data["status"] == "approved"


def test_editing_an_approved_test_case_sends_it_back_to_draft(auth_client, project, make_test_case):
    tc = make_test_case(project)
    auth_client.post(action_url(project, tc, "approve"), {"note": "ok"}, format="json")
    r = auth_client.patch(detail_url(project, tc), {"expected_result": "Something different"}, format="json")
    assert r.status_code == 200
    assert r.data["status"] == "draft"
    assert r.data["reviewed_by"] is None and r.data["review_note"] == ""


def test_saving_identical_content_keeps_the_approval(auth_client, project, make_test_case):
    tc = make_test_case(project)
    auth_client.post(action_url(project, tc, "approve"), {}, format="json")
    r = auth_client.patch(detail_url(project, tc), {"title": tc.title}, format="json")
    assert r.data["status"] == "approved"


def test_status_cannot_be_changed_through_a_normal_edit(auth_client, project, make_test_case):
    tc = make_test_case(project)
    r = auth_client.patch(detail_url(project, tc), {"status": "approved"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "draft"


# --- listing -----------------------------------------------------------------------


def test_filters_search_and_ordering(auth_client, project, make_test_case):
    make_test_case(project, title="Alpha login", test_type="positive")
    b = make_test_case(project, title="Beta boundary", test_type="boundary", priority="critical")
    make_test_case(project, title="Gamma", description="about login", test_type="negative")
    auth_client.post(action_url(project, b, "approve"), {}, format="json")

    def titles(**params):
        return [t["title"] for t in auth_client.get(list_url(project), params).data["results"]]

    assert titles(test_type="boundary") == ["Beta boundary"]
    assert titles(status="approved") == ["Beta boundary"]
    assert titles(priority="critical") == ["Beta boundary"]
    assert titles(search="login") == ["Alpha login", "Gamma"]
    assert titles(ordering="-number") == ["Gamma", "Beta boundary", "Alpha login"]


def test_listing_is_paginated(auth_client, project, make_test_case):
    for i in range(25):
        make_test_case(project, title=f"T{i}")
    r = auth_client.get(list_url(project))
    assert r.data["count"] == 25 and len(r.data["results"]) == 20 and r.data["next"]
