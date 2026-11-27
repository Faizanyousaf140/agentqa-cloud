from django.db.models import Count
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from . import services
from .models import Project
from .permissions import IsProjectOwner
from .serializers import ProjectSerializer


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated, IsProjectOwner]
    search_fields = ["name", "description"]
    ordering_fields = ["created_at", "updated_at", "name"]
    # Required: annotate(Count) drops Meta.ordering, which would make pagination unstable.
    ordering = ["-created_at", "-id"]

    def get_queryset(self):
        return Project.objects.filter(owner=self.request.user).annotate(
            document_count=Count("documents", distinct=True),
            test_case_count=Count("test_cases", distinct=True),
        )

    def perform_create(self, serializer):
        project = services.create_project(owner=self.request.user, **serializer.validated_data)
        # Reload through the annotated queryset so the response includes the counts.
        serializer.instance = self.get_queryset().get(pk=project.pk)

    def perform_update(self, serializer):
        serializer.save()
        serializer.instance = self.get_queryset().get(pk=serializer.instance.pk)
