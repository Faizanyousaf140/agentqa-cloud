import pytest
from django.urls import reverse

from apps.projects.models import Project

pytestmark = pytest.mark.django_db
LIST = reverse("project-list")


def detail(pk):
    return reverse("project-detail", args=[pk])


def test_requires_authentication(api_client):
    assert api_client.get(LIST).status_code == 401
    assert api_client.post(LIST, {"name": "x"}, format="json").status_code == 401


def test_create_project(auth_client, user):
    r = auth_client.post(
        LIST, {"name": "  Checkout  ", "description": "d", "base_url": "https://shop.test"}, format="json"
    )
    assert r.status_code == 201
    assert r.data["name"] == "Checkout"  # trimmed
    assert r.data["document_count"] == 0 and r.data["test_case_count"] == 0
    assert Project.objects.get(pk=r.data["id"]).owner == user


def test_owner_cannot_be_set_from_the_request(auth_client, user, other_user):
    r = auth_client.post(LIST, {"name": "Mine", "owner": other_user.id}, format="json")
    assert r.status_code == 201
    assert Project.objects.get(pk=r.data["id"]).owner == user


def test_list_only_returns_own_projects_with_pagination(auth_client, project, other_project):
    r = auth_client.get(LIST)
    assert r.status_code == 200
    assert r.data["count"] == 1
    assert [p["id"] for p in r.data["results"]] == [project.id]


def test_page_size_is_capped(auth_client, user):
    Project.objects.bulk_create(Project(owner=user, name=f"P{i}") for i in range(130))
    r = auth_client.get(LIST, {"page_size": 1000})
    assert len(r.data["results"]) == 100


def test_search_and_ordering(auth_client, user):
    Project.objects.create(owner=user, name="Alpha")
    Project.objects.create(owner=user, name="Beta", description="payments")
    assert [p["name"] for p in auth_client.get(LIST, {"search": "pay"}).data["results"]] == ["Beta"]
    assert [p["name"] for p in auth_client.get(LIST, {"ordering": "name"}).data["results"]] == ["Alpha", "Beta"]


def test_update_and_partial_update(auth_client, project):
    assert auth_client.patch(detail(project.id), {"description": "new"}, format="json").data["description"] == "new"
    r = auth_client.put(detail(project.id), {"name": "Renamed"}, format="json")
    assert r.status_code == 200 and r.data["name"] == "Renamed"


def test_rename_to_own_existing_name_is_rejected_case_insensitively(auth_client, user, project):
    Project.objects.create(owner=user, name="Other")
    r = auth_client.patch(detail(project.id), {"name": "other"}, format="json")
    assert r.status_code == 400


def test_keeping_the_same_name_on_update_is_fine(auth_client, project):
    assert auth_client.patch(detail(project.id), {"name": "Shop"}, format="json").status_code == 200


def test_two_users_may_use_the_same_project_name(auth_client, other_project):
    assert auth_client.post(LIST, {"name": other_project.name}, format="json").status_code == 201


@pytest.mark.parametrize("url", ["ftp://x.test", "javascript:alert(1)", "file:///etc/passwd", "not a url"])
def test_base_url_must_be_http_or_https(auth_client, url):
    r = auth_client.post(LIST, {"name": "P", "base_url": url}, format="json")
    assert r.status_code == 400
    assert "base_url" in r.data["error"]["details"]


def test_delete_project(auth_client, project):
    assert auth_client.delete(detail(project.id)).status_code == 204
    assert not Project.objects.filter(pk=project.id).exists()


def test_name_is_required(auth_client):
    r = auth_client.post(LIST, {"description": "no name"}, format="json")
    assert r.status_code == 400 and r.data["error"]["code"] == "invalid"
