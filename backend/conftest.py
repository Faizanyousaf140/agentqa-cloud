import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

PASSWORD = "S3cure-pass-phrase-42"


@pytest.fixture(autouse=True)
def _clear_cache():
    """Throttle counters live in the cache; start every test from zero."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user(db, django_user_model):
    return django_user_model.objects.create_user(email="alice@example.com", password=PASSWORD, name="Alice")


@pytest.fixture
def other_user(db, django_user_model):
    return django_user_model.objects.create_user(email="bob@example.com", password=PASSWORD, name="Bob")


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def auth_client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def other_client(other_user):
    client = APIClient()
    client.force_authenticate(other_user)
    return client


@pytest.fixture
def project(user):
    from apps.projects.models import Project

    return Project.objects.create(owner=user, name="Shop")


@pytest.fixture
def other_project(other_user):
    from apps.projects.models import Project

    return Project.objects.create(owner=other_user, name="Bobs Project")


@pytest.fixture
def make_test_case():
    def _make(project, **overrides):
        from apps.testcases.services import create_test_case

        data = {"title": "Login works", "steps": ["Open page", "Submit form"], "expected_result": "User is logged in"}
        data.update(overrides)
        return create_test_case(project=project, **data)

    return _make
