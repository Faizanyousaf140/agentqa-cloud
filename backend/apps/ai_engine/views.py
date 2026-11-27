from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.mixins import ProjectScopedMixin
from common.throttling import ScopedRateThrottle

from . import retrieval
from .embeddings import EmbeddingError, current_model_name
from .serializers import SearchRequestSerializer


class EmbeddingUnavailable(APIException):
    status_code = 503
    default_code = "embedding_unavailable"
    default_detail = "Search is temporarily unavailable. Please try again later."


class ProjectSearchView(ProjectScopedMixin, APIView):
    """Search the requirement documents of one project. Returns passages with source citations."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "search"

    def post(self, request, project_pk: int):
        body = SearchRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            hits = retrieval.search(self.project, body.validated_data["query"], k=body.validated_data.get("k"))
            model_name = current_model_name()
        except EmbeddingError as exc:
            raise EmbeddingUnavailable() from exc
        return Response(
            {
                "query": body.validated_data["query"],
                "embedding_model": model_name,
                "results": [hit.citation() for hit in hits],
            }
        )
