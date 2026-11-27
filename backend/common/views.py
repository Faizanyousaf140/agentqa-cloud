from django.db import connection
from django.http import JsonResponse
from django.views.defaults import page_not_found
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


def live(request):
    return JsonResponse({"status": "ok"})


class HealthView(APIView):
    """Liveness + database check for Docker, ALB and ECS health checks."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception:
            return Response({"status": "unavailable", "database": "down"}, status=503)
        return Response({"status": "ok", "database": "up"})


def _api_error(status: int, code: str, message: str) -> JsonResponse:
    return JsonResponse({"error": {"code": code, "message": message, "details": None}}, status=status)


def not_found(request, exception=None):
    """Unknown URLs under /api/ get the same JSON error shape as every other API failure."""
    if request.path.startswith("/api/"):
        return _api_error(404, "not_found", "Not found.")
    return page_not_found(request, exception)


def server_error(request):
    """Unexpected errors: JSON for the API, with no details that could leak internals."""
    if request.path.startswith("/api/"):
        return _api_error(500, "server_error", "Something went wrong on our side. Please try again.")
    return JsonResponse({"detail": "Server error."}, status=500)
