from unittest.mock import Mock

import pytest

from apps.executions import runner, tasks

pytestmark = pytest.mark.django_db(transaction=True)
CHECK = "checkout-api-empty"


@pytest.fixture
def execution_case(project, make_test_case, settings):
    settings.EXECUTION_RUNNER_URL = "http://runner.invalid:8090"
    case = make_test_case(project, execution_check=CHECK)
    return f"/api/v1/projects/{project.pk}", case.pk


def approve(client, url, case):
    assert client.post(f"{url}/testcases/{case}/approve/", {}, format="json").status_code == 200


def submit(client, url, case):
    return client.post(f"{url}/executions/", {"test_case_id": case}, format="json")


def test_execution_records_real_runner_result_and_is_tenant_scoped(
    auth_client, other_client, other_project, execution_case, monkeypatch
):
    url, case = execution_case
    check = Mock(return_value=runner.Result("failed", 210, "AssertionError: expected 0, got 500"))
    monkeypatch.setattr(runner, "run_check", check)

    assert submit(auth_client, url, case).status_code == 409
    other_url = f"/api/v1/projects/{other_project.pk}"
    assert submit(other_client, url, case).status_code == 404
    assert submit(other_client, other_url, case).status_code == 404
    check.assert_not_called()

    approve(auth_client, url, case)
    response = submit(auth_client, url, case)
    assert response.status_code == 202
    assert (response.data["status"], response.data["duration_ms"]) == ("failed", 210)
    check.assert_called_once_with(CHECK)
    detail_url = f"{url}/executions/{response.data['id']}/"
    assert other_client.get(detail_url).status_code == 404
    detail = auth_client.get(detail_url).data
    assert detail["logs"] == "AssertionError: expected 0, got 500"
    assert detail["failure_analysis"]["category"] == "inconclusive"
    assert detail["failure_analysis"]["evidence"] in detail["logs"]
    assert auth_client.get(f"{url}/executions/?status=failed").data["count"] == 1
    assert auth_client.get("/api/v1/dashboard/").data["executions_by_status"]["failed"] == 1
    assert other_client.get("/api/v1/dashboard/").data["executions_by_status"]["failed"] == 0


def test_editing_an_approved_check_skips_queued_execution(auth_client, execution_case, monkeypatch):
    url, case = execution_case
    approve(auth_client, url, case)
    delay = Mock()
    check = Mock()
    monkeypatch.setattr(tasks.execute, "delay", delay)
    monkeypatch.setattr(runner, "run_check", check)
    submitted = submit(auth_client, url, case).data
    assert submit(auth_client, url, case).data["id"] == submitted["id"]
    delay.assert_called_once_with(submitted["id"])

    changed = auth_client.patch(
        f"{url}/testcases/{case}/", {"execution_check": "checkout-browser-total"}, format="json"
    )
    assert changed.data["status"] == "draft"
    tasks.execute.run(submitted["id"])
    check.assert_not_called()
    detail = auth_client.get(f"{url}/executions/{submitted['id']}/").data
    assert detail["status"] == "skipped"
    assert detail["check_id"] == CHECK


def test_catalog_rejects_arbitrary_checks(auth_client, execution_case):
    url, case = execution_case
    catalog = auth_client.get("/api/v1/execution-checks/").data
    assert {row["framework"] for row in catalog} == {"playwright", "pytest"}
    assert all(set(row) == {"id", "label", "framework"} for row in catalog)
    response = auth_client.patch(f"{url}/testcases/{case}/", {"execution_check": "unknown-check"}, format="json")
    assert response.status_code == 400
