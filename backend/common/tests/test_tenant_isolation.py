"""Tenant isolation: Bob must not be able to see or change anything that belongs to Alice."""

import pytest
from django.urls import reverse

from apps.documents.models import Document
from apps.documents.tests.helpers import upload_file
from apps.projects.models import Project
from apps.testcases.models import TestCase

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice_data(auth_client, project, make_test_case):
    doc_id = auth_client.post(
        reverse("document-list", args=[project.id]), {"file": upload_file("a.txt", b"secret plans")}, format="multipart"
    ).data["id"]
    return {"project": project, "doc": Document.objects.get(pk=doc_id), "tc": make_test_case(project)}


def endpoints(d):
    p, doc, tc = d["project"], d["doc"], d["tc"]
    valid_tc = {"title": "x", "steps": ["a"], "expected_result": "b"}
    return [
        ("get", reverse("project-detail", args=[p.id]), None),
        ("patch", reverse("project-detail", args=[p.id]), {"name": "hacked"}),
        ("put", reverse("project-detail", args=[p.id]), {"name": "hacked"}),
        ("delete", reverse("project-detail", args=[p.id]), None),
        ("get", reverse("project-summary", args=[p.id]), None),
        ("get", reverse("document-list", args=[p.id]), None),
        ("post", reverse("document-list", args=[p.id]), "UPLOAD"),
        ("get", reverse("document-detail", args=[p.id, doc.id]), None),
        ("delete", reverse("document-detail", args=[p.id, doc.id]), None),
        ("get", reverse("testcase-list", args=[p.id]), None),
        ("post", reverse("testcase-list", args=[p.id]), valid_tc),
        ("get", reverse("testcase-detail", args=[p.id, tc.id]), None),
        ("patch", reverse("testcase-detail", args=[p.id, tc.id]), {"title": "hacked"}),
        ("delete", reverse("testcase-detail", args=[p.id, tc.id]), None),
        ("post", reverse("testcase-approve", args=[p.id, tc.id]), {}),
        ("post", reverse("testcase-reject", args=[p.id, tc.id]), {}),
    ]


def call(client, method, url, body):
    if body == "UPLOAD":
        return client.post(url, {"file": upload_file("evil.txt", b"intruder")}, format="multipart")
    if method == "get" or method == "delete":
        return getattr(client, method)(url)
    return getattr(client, method)(url, body, format="json")


def test_other_user_gets_404_on_every_endpoint_and_nothing_changes(other_client, alice_data):
    for method, url, body in endpoints(alice_data):
        response = call(other_client, method, url, body)
        assert response.status_code == 404, f"{method.upper()} {url} returned {response.status_code}"

    assert Project.objects.get(pk=alice_data["project"].pk).name == "Shop"
    assert Document.objects.filter(project=alice_data["project"]).count() == 1
    tc = TestCase.objects.get(pk=alice_data["tc"].pk)
    assert (tc.title, tc.status) == ("Login works", "draft")
    assert TestCase.objects.filter(project=alice_data["project"]).count() == 1


def test_anonymous_gets_401_on_every_endpoint(api_client, alice_data):
    for method, url, body in endpoints(alice_data):
        response = call(api_client, method, url, body)
        assert response.status_code == 401, f"{method.upper()} {url} returned {response.status_code}"


def test_a_child_id_from_another_project_is_not_reachable(other_client, other_project, alice_data):
    """Bob uses HIS OWN project in the URL but Alice's document/test-case id."""
    doc_url = reverse("document-detail", args=[other_project.id, alice_data["doc"].id])
    tc_url = reverse("testcase-detail", args=[other_project.id, alice_data["tc"].id])
    assert other_client.get(doc_url).status_code == 404
    assert other_client.delete(doc_url).status_code == 404
    assert other_client.get(tc_url).status_code == 404
    assert other_client.patch(tc_url, {"title": "x"}, format="json").status_code == 404


def test_owner_still_has_access(auth_client, alice_data):
    for method, url, body in endpoints(alice_data)[:2] + endpoints(alice_data)[4:6]:
        assert call(auth_client, method, url, body).status_code in (200, 201)
