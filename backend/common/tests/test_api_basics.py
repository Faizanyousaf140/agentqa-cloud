import pytest
from django.db import connection
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_health_check_is_public_and_reports_database(api_client):
    r = api_client.get(reverse("health"))
    assert r.status_code == 200 and r.data == {"status": "ok", "database": "up"}


def test_health_check_reports_unavailable_database(api_client, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr(connection, "cursor", boom)
    r = api_client.get(reverse("health"))
    assert r.status_code == 503 and r.data["database"] == "down"


def test_errors_share_one_shape(auth_client):
    missing = auth_client.get(reverse("project-detail", args=[999999]))
    assert missing.status_code == 404
    assert set(missing.data["error"]) == {"code", "message", "details"}
    assert missing.data["error"]["code"] == "not_found"

    wrong_method = auth_client.put(reverse("dashboard"), {}, format="json")
    assert wrong_method.status_code == 405 and wrong_method.data["error"]["code"] == "method_not_allowed"


def test_no_browsable_api_html(auth_client):
    r = auth_client.get(reverse("project-list"), HTTP_ACCEPT="text/html")
    assert r["Content-Type"].startswith("application/json")


def test_validation_error_message_explains_general_errors_and_keeps_field_errors_in_details(auth_client):
    # Field-level error: generic message, specifics in details keyed by field.
    field = auth_client.post(reverse("project-list"), {"description": "no name"}, format="json")
    assert field.data["error"]["message"] == "Invalid input."
    assert "name" in field.data["error"]["details"]

    # General error: the actual reason is the message.
    from apps.documents.tests.helpers import upload_file

    project_id = auth_client.post(reverse("project-list"), {"name": "P"}, format="json").data["id"]
    general = auth_client.post(
        reverse("document-list", args=[project_id]), {"file": upload_file("x.exe", b"abc")}, format="multipart"
    )
    assert "Unsupported file type" in general.data["error"]["message"]


def test_unknown_api_url_returns_the_json_error_shape(api_client):
    r = api_client.get("/api/v1/does-not-exist/")
    assert r.status_code == 404
    assert r["Content-Type"].startswith("application/json")
    assert r.json() == {"error": {"code": "not_found", "message": "Not found.", "details": None}}


def test_unknown_non_api_url_keeps_the_normal_404_page(api_client):
    r = api_client.get("/nothing-here/")
    assert r.status_code == 404 and r["Content-Type"].startswith("text/html")


def test_unexpected_errors_return_json_without_leaking_details(user, monkeypatch):
    from rest_framework.test import APIClient

    def boom(_user):
        raise RuntimeError("secret internal detail: db password is hunter2")

    monkeypatch.setattr("apps.reports.services.dashboard", boom)
    client = APIClient(raise_request_exception=False)
    client.force_authenticate(user)
    r = client.get(reverse("dashboard"))
    assert r.status_code == 500
    body = r.content.decode()
    assert "server_error" in body
    assert "hunter2" not in body and "RuntimeError" not in body


def test_rate_limiter_failing_does_not_take_the_api_down(auth_client, caplog):
    """If the shared cache (Redis) is unreachable, requests are allowed and the problem is logged."""
    from unittest import mock

    from django.core.cache import cache

    with mock.patch.object(cache, "get", side_effect=ConnectionError("redis down")):
        r = auth_client.get(reverse("dashboard"))
    assert r.status_code == 200
