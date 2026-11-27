from unittest.mock import Mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from kombu.exceptions import OperationalError

from apps.ai_engine import generation_provider, retrieval
from apps.ai_engine.generation_schemas import RequirementsOutput
from apps.ai_engine.generation_schemas import TestsOutput as GeneratedTests
from apps.requirements import tasks
from apps.requirements.checkpoints import open_checkpoints
from apps.requirements.models import WorkflowRun

pytestmark = pytest.mark.django_db(transaction=True)

SOURCE = """# Checkout
- The checkout must display the order total before payment.
  Acceptance criteria:
  - The displayed total includes shipping.
  - The displayed total includes taxes.

## Non-functional requirements
- Checkout must use encryption where appropriate.
"""


@pytest.fixture
def uploaded(auth_client, project):
    url = f"/api/v1/projects/{project.pk}"
    response = auth_client.post(
        f"{url}/documents/", {"file": SimpleUploadedFile("checkout.md", SOURCE.encode())}, format="multipart"
    )
    assert response.status_code == 201
    return url, response.data["id"]


def analyze(client, url, document):
    response = client.post(f"{url}/requirements/analyze/", {"document_id": document}, format="json")
    assert response.status_code == 202, response.data
    return response.data


def test_rules_workflow_preserves_traceability_and_existing_review(auth_client, uploaded):
    url, document = uploaded
    run = analyze(auth_client, url, document)
    assert (run["status"], run["provider"], run["output_count"]) == ("succeeded", "rules", 2)
    first, second = auth_client.get(f"{url}/requirements/").data["results"]
    assert first["kind"] == "functional"
    assert second["kind"] == "non_functional"
    assert second["ambiguities"] == ["Clarify the wording: where appropriate."]
    assert first["source_quote"] == SOURCE[first["char_start"] : first["char_end"]]
    assert first["acceptance_criteria"] == [
        "The displayed total includes shipping.",
        "The displayed total includes taxes.",
    ]
    assert auth_client.get(f"{url}/requirements/{first['id']}/").data == first
    assert analyze(auth_client, url, document)["output_count"] == 2
    assert auth_client.get(f"{url}/requirements/").data["count"] == 2

    generation_url = f"{url}/requirements/{first['id']}/generate/"
    generated = auth_client.post(generation_url)
    assert generated.status_code == 202, generated.data
    assert generated.data["status"] == "succeeded"
    assert generated.data["output_count"] == 2
    assert auth_client.get(f"{url}/workflow-runs/{generated.data['id']}/").data == generated.data
    assert auth_client.post(generation_url).data["output_count"] == 0
    assert auth_client.get(f"{url}/testcases/?requirement_id={second['id']}").data["count"] == 0
    cases = auth_client.get(f"{url}/testcases/?requirement_id={first['id']}").data["results"]
    assert len(cases) == 2
    for case in cases:
        assert (case["source"], case["status"], case["requirement_ref"]) == ("rules", "draft", first["code"])
        assert case["evidence_quote"] in first["acceptance_criteria"]
    case_url = f"{url}/testcases/{cases[0]['id']}/"
    assert auth_client.patch(case_url, {"requirement_ref": second["code"]}, format="json").status_code == 400
    assert (
        auth_client.post(f"{case_url}approve/", {"note": "Checked the requirement"}, format="json").data["status"]
        == "approved"
    )
    assert (
        auth_client.patch(case_url, {"title": "Check shipping in the total"}, format="json").data["status"] == "draft"
    )
    assert auth_client.post(generation_url).data["output_count"] == 0

    assert auth_client.delete(f"{url}/documents/{document}/").status_code == 204
    assert auth_client.get(f"{url}/requirements/").data["count"] == 0
    assert auth_client.get(f"{url}/workflow-runs/").data["count"] == 0
    surviving = auth_client.get(case_url).data
    assert surviving["requirement_id"] is None
    assert surviving["evidence_quote"] == ""


def test_workflow_endpoints_and_related_ids_are_project_scoped(auth_client, other_client, other_project, uploaded):
    url, document = uploaded
    run = analyze(auth_client, url, document)
    requirement = auth_client.get(f"{url}/requirements/").data["results"][0]["id"]
    own_url = f"/api/v1/projects/{other_project.pk}"
    for path in ("requirements/", f"requirements/{requirement}/", "workflow-runs/", f"workflow-runs/{run['id']}/"):
        assert other_client.get(f"{url}/{path}").status_code == 404
    assert other_client.post(f"{url}/requirements/{requirement}/generate/").status_code == 404
    response = other_client.post(f"{own_url}/requirements/analyze/", {"document_id": document}, format="json")
    assert response.status_code == 404
    assert other_client.post(f"{own_url}/requirements/{requirement}/generate/").status_code == 404
    assert other_client.get(f"{own_url}/requirements/?document={document}").data["count"] == 0
    assert other_client.get(f"{own_url}/workflow-runs/?requirement={requirement}").data["count"] == 0


def test_repeated_submissions_share_one_active_run(auth_client, uploaded, monkeypatch):
    url, document = uploaded
    delay = Mock()
    monkeypatch.setattr(tasks.process_workflow_task, "delay", delay)
    first = analyze(auth_client, url, document)
    second = analyze(auth_client, url, document)
    assert first["id"] == second["id"]
    assert second["status"] == "queued"
    delay.assert_called_once_with(first["id"])


def test_queue_failure_leaves_a_failed_run_and_allows_retry(auth_client, uploaded, monkeypatch):
    url, document = uploaded
    with monkeypatch.context() as patch:
        patch.setattr(tasks.process_workflow_task, "delay", Mock(side_effect=OperationalError("queue down")))
        response = auth_client.post(f"{url}/requirements/analyze/", {"document_id": document}, format="json")
        assert response.status_code == 503
    assert WorkflowRun.objects.get(document_id=document).status == WorkflowRun.Status.FAILED
    assert analyze(auth_client, url, document)["status"] == "succeeded"


def test_remote_workflow_validates_evidence_and_resumes_without_repeating_completed_stages(
    auth_client, uploaded, settings, monkeypatch
):
    url, document = uploaded
    settings.GENERATION_PROVIDER = "openai"
    settings.OPENAI_API_KEY = "unused-local-test-key"
    valid_quote = "The checkout must display the order total before payment."
    requirement = {
        "title": "Display checkout total",
        "kind": "functional",
        "source_quote": valid_quote,
        "acceptance_criteria": ["Made-up criterion"],
        "ambiguities": [],
    }
    response = RequirementsOutput.model_validate(
        {"requirements": [requirement, {**requirement, "source_quote": "Invented requirement"}]}
    )
    valid_case = {
        "title": "Total visible before payment",
        "description": "Check the order total before payment",
        "preconditions": "An order is ready for checkout",
        "steps": ["Open checkout for the order", "Check whether the order total is displayed before payment"],
        "expected_result": "The order total is displayed before payment",
        "test_type": "positive",
        "severity": "major",
        "priority": "high",
        "evidence_quote": valid_quote,
    }
    drafts = GeneratedTests.model_validate(
        {"test_cases": [valid_case, {**valid_case, "title": "Unsupported test", "evidence_quote": "Made-up evidence"}]}
    )
    provider = Mock()
    provider.analyze.return_value = response
    provider.generate.side_effect = [
        generation_provider.ProviderError("Transient provider outage", transient=True),
        drafts,
    ]
    monkeypatch.setattr(generation_provider, "build_provider", Mock(return_value=provider))
    search = Mock(wraps=retrieval.search)
    monkeypatch.setattr(retrieval, "search", search)

    analysis = analyze(auth_client, url, document)
    assert (analysis["output_count"], analysis["discarded_count"]) == (1, 1)
    extracted = auth_client.get(f"{url}/requirements/").data["results"][0]
    assert extracted["acceptance_criteria"] == []
    result = auth_client.post(f"{url}/requirements/{extracted['id']}/generate/").data
    assert (result["status"], result["output_count"], result["discarded_count"]) == ("succeeded", 1, 1)
    search.assert_called_once()
    assert provider.generate.call_count == 2
    assert any(valid_quote in passage for passage in provider.generate.call_args.args[1])
    case = auth_client.get(f"{url}/testcases/").data["results"][0]
    assert (case["source"], case["status"], case["evidence_quote"]) == ("ai", "draft", valid_quote)
    with open_checkpoints() as (_, saver):
        assert saver.get({"configurable": {"thread_id": result["id"]}}) is None
