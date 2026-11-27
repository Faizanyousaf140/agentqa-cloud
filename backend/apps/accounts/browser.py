from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import ACCESS_COOKIE, ACCESS_PATH, REFRESH_COOKIE, REFRESH_PATH, check_origin
from .views import LoginView, RefreshView, RegisterView


def _session(response, data):
    for key, name, path, lifetime in (
        ("access", ACCESS_COOKIE, ACCESS_PATH, "ACCESS_TOKEN_LIFETIME"),
        ("refresh", REFRESH_COOKIE, REFRESH_PATH, "REFRESH_TOKEN_LIFETIME"),
    ):
        if key in data:
            response.set_cookie(
                name,
                data[key],
                max_age=int(settings.SIMPLE_JWT[lifetime].total_seconds()),
                path=path,
                httponly=True,
                secure=settings.AUTH_COOKIE_SECURE,
                samesite="Lax",
            )
    response["Cache-Control"] = "no-store"
    return response


class BrowserOriginMixin:
    authentication_classes = []
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        check_origin(request)
        super().initial(request, *args, **kwargs)


class BrowserRegisterView(BrowserOriginMixin, RegisterView):
    def post(self, request):
        issued = super().post(request)
        return _session(Response({"user": issued.data["user"]}, status=issued.status_code), issued.data)


class BrowserLoginView(BrowserOriginMixin, LoginView):
    def post(self, request, *args, **kwargs):
        issued = super().post(request, *args, **kwargs)
        return _session(Response({"user": issued.data["user"]}), issued.data)


class BrowserRefreshView(BrowserOriginMixin, RefreshView):
    def post(self, request, *args, **kwargs):
        refresh = request.COOKIES.get(REFRESH_COOKIE)
        if not refresh:
            raise InvalidToken("The browser session has expired.")
        serializer = self.get_serializer(data={"refresh": refresh})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken("The browser session has expired.") from exc
        return _session(Response(status=status.HTTP_204_NO_CONTENT), serializer.validated_data)


class BrowserLogoutView(BrowserOriginMixin, APIView):
    def post(self, request):
        refresh = request.COOKIES.get(REFRESH_COOKIE)
        if refresh:
            try:
                RefreshToken(refresh).blacklist()
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(ACCESS_COOKIE, path=ACCESS_PATH, samesite="Lax")
        response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, samesite="Lax")
        response["Cache-Control"] = "no-store"
        return response
