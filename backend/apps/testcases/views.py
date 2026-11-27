from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.projects.mixins import ProjectScopedMixin
from apps.projects.permissions import IsProjectOwner

from . import services
from .filters import TestCaseFilter
from .models import TestCase
from .serializers import ReviewSerializer, TestCaseSerializer


class TestCaseViewSet(ProjectScopedMixin, viewsets.ModelViewSet):
    __test__ = False

    serializer_class = TestCaseSerializer
    permission_classes = [IsAuthenticated, IsProjectOwner]
    filterset_class = TestCaseFilter
    search_fields = ["title", "description", "requirement_ref"]
    ordering_fields = ["number", "created_at", "updated_at", "title"]
    ordering = ["number"]

    def get_queryset(self):
        return TestCase.objects.filter(project=self.project).select_related("requirement")

    def perform_create(self, serializer):
        serializer.instance = services.create_test_case(project=self.project, **serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = services.update_test_case(serializer.instance, **serializer.validated_data)

    def _review(self, request, service):
        test_case = self.get_object()
        body = ReviewSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        test_case = service(test_case, user=request.user, note=body.validated_data["note"])
        return Response(self.get_serializer(test_case).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def approve(self, request, *args, **kwargs):
        return self._review(request, services.approve_test_case)

    @action(detail=True, methods=["post"])
    def reject(self, request, *args, **kwargs):
        return self._review(request, services.reject_test_case)
