from django.db.models import Case, Count, Value, When
from django.shortcuts import get_object_or_404
from django_filters import FilterSet, NumberFilter
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.documents.models import Document
from apps.projects.mixins import ProjectScopedMixin
from common.throttling import ScopedRateThrottle

from .models import Requirement, WorkflowRun
from .serializers import AnalyzeDocumentSerializer, RequirementSerializer, WorkflowRunSerializer
from .services import ACTIVE_STATUSES, start_workflow


class RequirementFilter(FilterSet):
    document = NumberFilter(field_name="document_id")

    class Meta:
        model = Requirement
        fields = ["document", "kind"]


class WorkflowRunFilter(FilterSet):
    document = NumberFilter(field_name="document_id")
    requirement = NumberFilter(field_name="requirement_id")

    class Meta:
        model = WorkflowRun
        fields = ["document", "requirement", "kind", "status"]


class RequirementViewSet(ProjectScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = RequirementSerializer
    filterset_class = RequirementFilter
    search_fields = ["title", "source_quote"]
    throttle_scope = "workflows"

    def get_queryset(self):
        return (
            Requirement.objects.filter(document__project=self.project)
            .select_related("document")
            .defer("document__extracted_text")
            .annotate(test_case_count=Count("test_cases"))
            .order_by("document_id", "char_start", "id")
        )

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.action in ("analyze", "generate"):
            throttles.append(ScopedRateThrottle())
        return throttles

    @action(detail=False, methods=["post"])
    def analyze(self, request, *args, **kwargs):
        body = AnalyzeDocumentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        document = get_object_or_404(
            Document.objects.filter(project=self.project).defer("extracted_text"), pk=body.validated_data["document_id"]
        )
        run = start_workflow(document=document)
        return Response(WorkflowRunSerializer(run).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def generate(self, request, *args, **kwargs):
        requirement = self.get_object()
        run = start_workflow(document=requirement.document, requirement=requirement)
        return Response(WorkflowRunSerializer(run).data, status=status.HTTP_202_ACCEPTED)


class WorkflowRunViewSet(ProjectScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = WorkflowRunSerializer
    filterset_class = WorkflowRunFilter

    def get_queryset(self):
        return (
            WorkflowRun.objects.filter(document__project=self.project)
            .select_related("document", "requirement")
            .defer("document__extracted_text")
            .annotate(activity_order=Case(When(status__in=ACTIVE_STATUSES, then=Value(0)), default=Value(1)))
            .order_by("activity_order", "-created_at", "id")
        )
