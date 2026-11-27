"""End-to-end API flow with real JWTs (no force_authenticate)."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from conftest import PASSWORD

pytestmark = pytest.mark.django_db


def test_register_to_dashboard_flow():
    client = APIClient()

    reg = client.post(
        reverse("auth-register"), {"email": "flow@example.com", "name": "Flow", "password": PASSWORD}, format="json"
    )
    assert reg.status_code == 201
    login = client.post(reverse("auth-login"), {"email": "flow@example.com", "password": PASSWORD}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login['access']}")

    project = client.post(
        reverse("project-list"), {"name": "Demo shop", "base_url": "https://demo.test"}, format="json"
    ).data
    pid = project["id"]

    doc = client.post(
        reverse("document-list", args=[pid]),
        {
            "file": __import__("django.core.files.uploadedfile", fromlist=["x"]).SimpleUploadedFile(
                "reqs.md", b"# REQ-1\nUsers can reset passwords."
            )
        },
        format="multipart",
    )
    assert doc.status_code == 201 and doc.data["status"] == "processed"

    tc = client.post(
        reverse("testcase-list", args=[pid]),
        {
            "title": "Reset password",
            "steps": ["Click reset"],
            "expected_result": "Email sent",
            "requirement_ref": "REQ-1",
        },
        format="json",
    ).data
    assert (
        client.post(reverse("testcase-approve", args=[pid, tc["id"]]), {}, format="json").data["status"] == "approved"
    )

    dash = client.get(reverse("dashboard")).data
    assert dash["totals"] == {"projects": 1, "test_cases": 1, "documents": 1}
    assert dash["test_cases_by_status"]["approved"] == 1

    assert client.post(reverse("auth-logout"), {"refresh": login["refresh"]}, format="json").status_code == 204
