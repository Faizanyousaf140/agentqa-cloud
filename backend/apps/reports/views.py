from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.models import Project

from . import services


class DashboardView(APIView):
    def get(self, request):
        return Response(services.dashboard(request.user))


class ProjectSummaryView(APIView):
    def get(self, request, project_pk: int):
        project = get_object_or_404(Project.objects.filter(owner=request.user), pk=project_pk)
        return Response(services.project_summary(project))
