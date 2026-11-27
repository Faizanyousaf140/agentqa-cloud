from unittest import mock

import pytest
from django.urls import reverse
from rest_framework.throttling import SimpleRateThrottle

from conftest import PASSWORD

pytestmark = pytest.mark.django_db

REGISTER, LOGIN, REFRESH, LOGOUT, ME = (
    reverse(n) for n in ("auth-register", "auth-login", "auth-refresh", "auth-logout", "auth-me")
)


def test_register_returns_user_and_tokens(api_client):
    r = api_client.post(REGISTER, {"email": "New@Example.com", "name": "New", "password": PASSWORD}, format="json")
    assert r.status_code == 201
    assert r.data["user"]["email"] == "new@example.com"  # stored lowercase
    assert r.data["access"] and r.data["refresh"]
    assert "password" not in r.data["user"]


def test_register_rejects_duplicate_email_ignoring_case(api_client, user):
    r = api_client.post(REGISTER, {"email": "ALICE@example.com", "password": PASSWORD}, format="json")
    assert r.status_code == 400
    assert "email" in r.data["error"]["details"]


@pytest.mark.parametrize("password", ["short1!", "password123", "12345678901234"])
def test_register_rejects_weak_passwords(api_client, password):
    r = api_client.post(REGISTER, {"email": "x@example.com", "password": password}, format="json")
    assert r.status_code == 400
    assert "password" in r.data["error"]["details"]


def test_register_rejects_invalid_email(api_client):
    r = api_client.post(REGISTER, {"email": "not-an-email", "password": PASSWORD}, format="json")
    assert r.status_code == 400


def test_login_returns_tokens_and_user(api_client, user):
    r = api_client.post(LOGIN, {"email": "alice@example.com", "password": PASSWORD}, format="json")
    assert r.status_code == 200
    assert r.data["access"] and r.data["refresh"]
    assert r.data["user"]["email"] == "alice@example.com"


def test_login_email_is_case_insensitive(api_client, user):
    r = api_client.post(LOGIN, {"email": " ALICE@Example.com ", "password": PASSWORD}, format="json")
    assert r.status_code == 200


def test_login_with_wrong_password_uses_standard_error_shape(api_client, user):
    r = api_client.post(LOGIN, {"email": "alice@example.com", "password": "wrong"}, format="json")
    assert r.status_code == 401
    assert set(r.data["error"]) == {"code", "message", "details"}


def test_inactive_user_cannot_log_in(api_client, user):
    user.is_active = False
    user.save()
    r = api_client.post(LOGIN, {"email": "alice@example.com", "password": PASSWORD}, format="json")
    assert r.status_code == 401


def test_me_requires_authentication(api_client):
    r = api_client.get(ME)
    assert r.status_code == 401
    assert r.data["error"]["code"] == "not_authenticated"


def test_me_works_with_a_real_jwt(api_client, user):
    token = api_client.post(LOGIN, {"email": "alice@example.com", "password": PASSWORD}, format="json").data["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    r = api_client.get(ME)
    assert r.status_code == 200 and r.data["email"] == "alice@example.com"


def test_garbage_token_is_rejected(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer not.a.token")
    assert api_client.get(ME).status_code == 401


def test_refresh_rotates_and_old_refresh_token_stops_working(api_client, user):
    first = api_client.post(LOGIN, {"email": "alice@example.com", "password": PASSWORD}, format="json").data["refresh"]
    r = api_client.post(REFRESH, {"refresh": first}, format="json")
    assert r.status_code == 200
    assert r.data["refresh"] != first
    reuse = api_client.post(REFRESH, {"refresh": first}, format="json")
    assert reuse.status_code == 401  # rotated-out tokens are blacklisted


def test_logout_blacklists_refresh_token(api_client, user):
    tokens = api_client.post(LOGIN, {"email": "alice@example.com", "password": PASSWORD}, format="json").data
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert api_client.post(LOGOUT, {"refresh": tokens["refresh"]}, format="json").status_code == 204
    assert api_client.post(REFRESH, {"refresh": tokens["refresh"]}, format="json").status_code == 401


def test_logout_refuses_someone_elses_refresh_token(api_client, user, other_user):
    bob = api_client.post(LOGIN, {"email": "bob@example.com", "password": PASSWORD}, format="json").data
    alice = api_client.post(LOGIN, {"email": "alice@example.com", "password": PASSWORD}, format="json").data
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {alice['access']}")
    assert api_client.post(LOGOUT, {"refresh": bob["refresh"]}, format="json").status_code == 400
    # Bob's token must still work: Alice could not revoke it.
    api_client.credentials()
    assert api_client.post(REFRESH, {"refresh": bob["refresh"]}, format="json").status_code == 200


def test_login_is_rate_limited(api_client, user):
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"auth": "3/min"}):
        codes = [
            api_client.post(LOGIN, {"email": "alice@example.com", "password": "wrong"}, format="json") for _ in range(5)
        ]
    assert [r.status_code for r in codes] == [401, 401, 401, 429, 429]
    assert codes[3].data["error"]["code"] == "throttled"
