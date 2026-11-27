import pytest
from django.urls import reverse

from apps.documents.tests.helpers import upload_file

pytestmark = pytest.mark.django_db
DASHBOARD = reverse("dashboard")


def test_dashboard_for_a_new_user_is_all_zero(auth_client):
    r = auth_client.get(DASHBOARD)
    assert r.status_code == 200
    assert r.data["totals"] == {"projects": 0, "test_cases": 0, "documents": 0}
    assert r.data["test_cases_by_status"] == {"draft": 0, "approved": 0, "rejected": 0}
    assert r.data["recent_projects"] == []


def test_dashboard_counts_are_correct(auth_client, project, make_test_case):
    a = make_test_case(project, test_type="positive")
    b = make_test_case(project, test_type="negative")
    make_test_case(project, test_type="negative")
    auth_client.post(reverse("testcase-approve", args=[project.id, a.id]), {}, format="json")
    auth_client.post(reverse("testcase-reject", args=[project.id, b.id]), {}, format="json")
    auth_client.post(
        reverse("document-list", args=[project.id]), {"file": upload_file("a.txt", b"hello")}, format="multipart"
    )

    r = auth_client.get(DASHBOARD).data
    assert r["totals"] == {"projects": 1, "test_cases": 3, "documents": 1}
    assert r["test_cases_by_status"] == {"draft": 1, "approved": 1, "rejected": 1}
    assert r["test_cases_by_type"]["negative"] == 2 and r["test_cases_by_type"]["boundary"] == 0
    assert r["documents_by_status"]["processed"] == 1
    assert r["recent_projects"][0]["approved_count"] == 1
    assert r["recent_projects"][0]["test_case_count"] == 3


def test_dashboard_never_includes_other_users_data(auth_client, other_client, project, other_project, make_test_case):
    make_test_case(other_project)
    make_test_case(other_project)
    r = auth_client.get(DASHBOARD).data
    assert r["totals"] == {"projects": 1, "test_cases": 0, "documents": 0}
    assert [p["id"] for p in r["recent_projects"]] == [project.id]


def test_project_summary(auth_client, project, make_test_case):
    make_test_case(project, priority="high")
    r = auth_client.get(reverse("project-summary", args=[project.id]))
    assert r.status_code == 200
    assert r.data["test_cases"]["total"] == 1
    assert r.data["test_cases"]["by_priority"]["high"] == 1
    assert r.data["test_cases"]["by_priority"]["low"] == 0
    assert r.data["executions"] == {"queued": 0, "running": 0, "passed": 0, "failed": 0, "skipped": 0, "error": 0}
    assert r.data["requirement_coverage"] == {"linked": 0, "total": 0}
