from django.urls import path

from .browser import BrowserLoginView, BrowserLogoutView, BrowserRefreshView, BrowserRegisterView
from .views import LoginView, LogoutView, MeView, RefreshView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("session/register/", BrowserRegisterView.as_view(), name="session-register"),
    path("session/login/", BrowserLoginView.as_view(), name="session-login"),
    path("session/refresh/", BrowserRefreshView.as_view(), name="session-refresh"),
    path("session/logout/", BrowserLogoutView.as_view(), name="session-logout"),
]
