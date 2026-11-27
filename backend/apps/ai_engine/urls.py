from django.urls import path

from .views import ProjectSearchView

urlpatterns = [
    path("projects/<int:project_pk>/search/", ProjectSearchView.as_view(), name="project-search"),
]
