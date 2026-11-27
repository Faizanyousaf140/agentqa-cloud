from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS
from rest_framework_simplejwt.authentication import JWTAuthentication

ACCESS_COOKIE = "agentqa_access"
REFRESH_COOKIE = "agentqa_refresh"
ACCESS_PATH = "/api/v1/"
REFRESH_PATH = "/api/v1/auth/session/"


def check_origin(request):
    if request.headers.get("Origin") not in settings.CORS_ALLOWED_ORIGINS:
        raise PermissionDenied("This browser origin is not allowed.")


class BrowserJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        if self.get_header(request) is not None:
            return super().authenticate(request)
        token = request.COOKIES.get(ACCESS_COOKIE)
        if not token:
            return None
        if request.method not in SAFE_METHODS:
            check_origin(request)
        validated = self.get_validated_token(token)
        return self.get_user(validated), validated
