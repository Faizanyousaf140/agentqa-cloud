"""All versioned API routes live under /api/v1/."""

from django.urls import include, path

from common.views import HealthView, live

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("live/", live, name="live"),
    path("auth/", include("apps.accounts.urls")),
    path("", include("apps.projects.urls")),
    path("", include("apps.documents.urls")),
    path("", include("apps.testcases.urls")),
    path("", include("apps.reports.urls")),
    path("", include("apps.ai_engine.urls")),
    path("", include("apps.requirements.urls")),
    path("", include("apps.executions.urls")),
]
