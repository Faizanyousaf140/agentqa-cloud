from django_filters import FilterSet, NumberFilter
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.mixins import ProjectScopedMixin
from common.throttling import ScopedRateThrottle

from .catalog import CHECKS
from .models import Execution
from .serializers import ExecutionDetailSerializer, ExecutionRequest, ExecutionSerializer
from .services import start_execution


class CheckCatalogView(APIView):
    def get(self, request):
        return Response(
            [{"id": key, "label": check["label"], "framework": check["framework"]} for key, check in CHECKS.items()]
        )


class ExecutionFilter(FilterSet):
    test_case = NumberFilter(field_name="test_case_id")

    class Meta:
        model = Execution
        fields = ["status", "test_case"]


class ExecutionViewSet(ProjectScopedMixin, mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    filterset_class = ExecutionFilter
    throttle_scope = "executions"

    def get_queryset(self):
        queryset = Execution.objects.filter(project=self.project)
        return queryset.defer("logs", "screenshot", "failure_analysis") if self.action == "list" else queryset

    def get_serializer_class(self):
        return ExecutionDetailSerializer if self.action == "retrieve" else ExecutionSerializer

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.action == "create":
            throttles.append(ScopedRateThrottle())
        return throttles

    def create(self, request, *args, **kwargs):
        body = ExecutionRequest(data=request.data)
        body.is_valid(raise_exception=True)
        run = start_execution(self.project, body.validated_data["test_case_id"])
        return Response(self.get_serializer(run).data, status=status.HTTP_202_ACCEPTED)
