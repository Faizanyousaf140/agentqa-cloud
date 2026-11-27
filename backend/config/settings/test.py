"""Settings used by pytest. Never use these in a real deployment."""

import os
import tempfile

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key-0123456789-abcdefghijklmnopqrstuvwxyz")
os.environ.setdefault("DB_NAME", "agentqa")
os.environ.setdefault("DB_USER", "agentqa")
os.environ.setdefault("DB_PASSWORD", "agentqa")
os.environ.setdefault("DB_HOST", "localhost")

from .base import *  # noqa: E402,F401,F403
from .base import REST_FRAMEWORK  # noqa: E402

DEBUG = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast, tests only
# Run background tasks inline so tests need no Redis.
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = False  # retries must run normally; real failures are re-raised in enqueue_processing
GENERATION_PROVIDER = "rules"
EMBEDDINGS_PROVIDER = "hashing"
EXECUTION_RUNNER_URL = ""
MEDIA_ROOT = tempfile.mkdtemp(prefix="agentqa-test-media-")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Rates are high so ordinary tests never get throttled. Throttle tests patch them explicitly.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100000/min",
        "user": "100000/min",
        "auth": "100000/min",
        "uploads": "100000/min",
        "search": "100000/min",
        "workflows": "100000/min",
        "executions": "100000/min",
    },
}
LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
    "handlers": {"null": {"class": "logging.NullHandler"}},
    "root": {"handlers": ["null"]},
}
