from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.projects.mixins import ProjectScopedMixin
from apps.projects.permissions import IsProjectOwner
from common.exceptions import Conflict
from common.throttling import ScopedRateThrottle

from . import services
from .exceptions import ProcessingUnavailable
from .models import Document
from .serializers import DocumentDetailSerializer, DocumentSerializer, DocumentUploadSerializer


class DocumentViewSet(
    ProjectScopedMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [IsAuthenticated, IsProjectOwner]
    parser_classes = [MultiPartParser]
    filterset_fields = ["status", "file_type"]
    search_fields = ["original_filename"]
    ordering_fields = ["created_at", "original_filename", "size_bytes"]
    throttle_scope = "uploads"  # only applied to uploads, see get_throttles

    def get_queryset(self):
        return Document.objects.filter(project=self.project)

    def get_serializer_class(self):
        if self.action == "retrieve":
            return DocumentDetailSerializer
        if self.action == "create":
            return DocumentUploadSerializer
        return DocumentSerializer

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.action == "create":
            throttles.append(ScopedRateThrottle())
        return throttles

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = services.create_document(
            project=self.project, user=request.user, uploaded_file=serializer.validated_data["file"]
        )
        return Response(DocumentSerializer(document).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def reindex(self, request, *args, **kwargs):
        """Try again to index a document whose indexing failed (for example after a provider outage)."""
        document = self.get_object()
        retryable = (Document.IndexStatus.FAILED, Document.IndexStatus.PENDING)
        if document.status != Document.Status.PROCESSED or document.index_status not in retryable:
            raise Conflict("Only a processed document whose indexing failed can be re-indexed.")
        document.index_status = Document.IndexStatus.PENDING
        document.index_error = ""
        document.save(update_fields=["index_status", "index_error"])
        try:
            services.enqueue_processing(document)
        except services.BrokerUnavailable:
            raise ProcessingUnavailable() from None
        document.refresh_from_db()
        return Response(DocumentSerializer(document).data, status=status.HTTP_202_ACCEPTED)
