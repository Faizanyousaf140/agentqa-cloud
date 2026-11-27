from django.urls import path

from .views import DashboardView, ProjectSummaryView

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("projects/<int:project_pk>/summary/", ProjectSummaryView.as_view(), name="project-summary"),
]
