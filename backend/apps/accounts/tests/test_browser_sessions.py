from rest_framework.test import APIClient

from apps.accounts.authentication import ACCESS_COOKIE, ACCESS_PATH, REFRESH_COOKIE, REFRESH_PATH
from conftest import PASSWORD

ORIGIN = "http://localhost:3000"
SESSION = "/api/v1/auth/session"


def test_browser_session_uses_http_only_cookies_and_checks_origins(api_client, user, settings):
    settings.AUTH_COOKIE_SECURE = True
    credentials = {"email": user.email, "password": PASSWORD}
    denied = api_client.post(f"{SESSION}/login/", credentials, format="json", HTTP_ORIGIN="https://untrusted.example")
    assert denied.status_code == 403
    login = api_client.post(f"{SESSION}/login/", credentials, format="json", HTTP_ORIGIN=ORIGIN)
    assert login.status_code == 200
    assert set(login.data) == {"user"}
    assert login["Cache-Control"] == "no-store"
    for name, path in ((ACCESS_COOKIE, ACCESS_PATH), (REFRESH_COOKIE, REFRESH_PATH)):
        cookie = login.cookies[name]
        assert cookie["httponly"] and cookie["secure"] and cookie["samesite"] == "Lax"
        assert cookie["path"] == path
    me = api_client.get("/api/v1/auth/me/", HTTP_ORIGIN=ORIGIN)
    assert me.data["email"] == user.email
    assert api_client.post("/api/v1/projects/", {"name": "Cross site"}).status_code == 403
    assert api_client.post("/api/v1/projects/", {"name": "Same origin"}, HTTP_ORIGIN=ORIGIN).status_code == 201

    first_refresh = login.cookies[REFRESH_COOKIE].value
    refreshed = api_client.post(f"{SESSION}/refresh/", HTTP_ORIGIN=ORIGIN)
    assert refreshed.status_code == 204
    assert refreshed.cookies[REFRESH_COOKIE].value != first_refresh
    logout = api_client.post(f"{SESSION}/logout/", HTTP_ORIGIN=ORIGIN)
    assert logout.status_code == 204
    assert all(logout.cookies[name]["max-age"] == 0 for name in (ACCESS_COOKIE, REFRESH_COOKIE))
    legacy = APIClient()
    assert legacy.post("/api/v1/auth/refresh/", {"refresh": first_refresh}).status_code == 401
    current = refreshed.cookies[REFRESH_COOKIE].value
    assert legacy.post("/api/v1/auth/refresh/", {"refresh": current}).status_code == 401
