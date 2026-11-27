"""Production settings for the API and worker behind a trusted HTTPS reverse proxy."""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import (
    ALLOWED_HOSTS,
    CORS_ALLOWED_ORIGINS,
    DATABASES,
    EXECUTION_RUNNER_TOKEN,
    EXECUTION_RUNNER_URL,
    SECRET_KEY,
    env,
)

DEBUG = False
AUTH_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_REDIRECT_EXEMPT = [r"^api/v1/live/$"]  # task health probes may go directly to the container
SECURE_HSTS_SECONDS = env.int("DJANGO_HSTS_SECONDS", default=31_536_000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = env.bool("DJANGO_HSTS_PRELOAD", default=False)
STRICT_SCOPED_THROTTLING = True

if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5:
    raise ImproperlyConfigured("Production requires a strong DJANGO_SECRET_KEY of at least 50 characters.")
if not ALLOWED_HOSTS or any(host == "*" or host.startswith(".") for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Set exact production hosts in DJANGO_ALLOWED_HOSTS.")
if not CORS_ALLOWED_ORIGINS or any(not origin.startswith("https://") for origin in CORS_ALLOWED_ORIGINS):
    raise ImproperlyConfigured("Set HTTPS browser origins in CORS_ALLOWED_ORIGINS.")
if not env("CACHE_URL", default=""):
    raise ImproperlyConfigured("Set CACHE_URL to the shared production Redis cache.")
if EXECUTION_RUNNER_URL and not EXECUTION_RUNNER_TOKEN:
    raise ImproperlyConfigured("Set EXECUTION_RUNNER_TOKEN for a production runner connection.")

DATABASES["default"]["OPTIONS"] = {
    "sslmode": env("DB_SSLMODE", default="verify-full"),
    "sslrootcert": env("DB_SSLROOTCERT", default="system"),
    "connect_timeout": 5,
}
