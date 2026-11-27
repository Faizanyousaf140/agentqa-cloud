"""Base settings. Every deployment-specific value comes from environment variables."""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/

env = environ.Env()
# Optional .env file for local development. Real environment variables always win.
for _candidate in (BASE_DIR / ".env", BASE_DIR.parent / ".env"):
    if _candidate.exists():
        environ.Env.read_env(_candidate)

# --- Core ---------------------------------------------------------------------------
# No default on purpose: the app must refuse to start without a real secret.
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    # Project apps
    "apps.accounts",
    "apps.projects",
    "apps.documents",
    "apps.testcases",
    "apps.reports",
    "apps.ai_engine",
    "apps.requirements",
    "apps.executions",
]

MIDDLEWARE = [
    "common.middleware.RequestLoggingMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# --- Database -----------------------------------------------------------------------
# Separate variables (not one URL) so ECS/RDS secrets can be injected field by field.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME", default="agentqa"),
        "USER": env("DB_USER", default="agentqa"),
        "PASSWORD": env("DB_PASSWORD", default=""),
        "HOST": env("DB_HOST", default="localhost"),
        "PORT": env("DB_PORT", default="5432"),
        "CONN_MAX_AGE": env.int("DB_CONN_MAX_AGE", default=60),
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Auth ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=7)),
    "ROTATE_REFRESH_TOKENS": True,  # every refresh issues a new refresh token...
    "BLACKLIST_AFTER_ROTATION": True,  # ...and invalidates the old one
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# --- Django REST Framework ----------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.BrowserJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardPagination",
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "EXCEPTION_HANDLER": "common.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "common.throttling.AnonRateThrottle",
        "common.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", default="60/min"),
        "user": env("THROTTLE_USER", default="600/min"),
        "auth": env("THROTTLE_AUTH", default="10/min"),  # login / register / refresh
        "uploads": env("THROTTLE_UPLOADS", default="30/hour"),
        "search": env("THROTTLE_SEARCH", default="120/hour"),  # each search may cost an embedding call
        "workflows": env("THROTTLE_WORKFLOWS", default="30/hour"),
        "executions": env("THROTTLE_EXECUTIONS", default="60/hour"),
    },
    # Number of reverse proxies in front of Django (e.g. 1 for an AWS ALB).
    # 0 means "trust REMOTE_ADDR only", which cannot be spoofed with X-Forwarded-For.
    "NUM_PROXIES": env.int("DJANGO_NUM_PROXIES", default=0),
}

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:3000"])
CORS_ALLOW_CREDENTIALS = True
CORS_EXPOSE_HEADERS = ["X-Request-ID"]
AUTH_COOKIE_SECURE = env.bool("AUTH_COOKIE_SECURE", default=not DEBUG)

# --- Cache: shared rate-limit counters ----------------------------------------------
# With several web processes an in-memory cache gives each process its own counters, so limits are
# effectively multiplied. Set CACHE_URL to a Redis URL to share them (the default is per process).
_cache_url = env("CACHE_URL", default="")
if _cache_url:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": _cache_url,
            "OPTIONS": {"socket_connect_timeout": 1, "socket_timeout": 1},  # fail fast if Redis is down
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# --- Uploads ------------------------------------------------------------------------
# Files are never served by Django: there is no MEDIA_URL route on purpose.
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))
MAX_UPLOAD_SIZE_MB = env.int("MAX_UPLOAD_SIZE_MB", default=10)
MAX_PDF_PAGES = env.int("MAX_PDF_PAGES", default=200)
MAX_EXTRACTED_CHARS = env.int("MAX_EXTRACTED_CHARS", default=2_000_000)
# Starting with Phase 3 the default storage can be swapped for S3 (django-storages).
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
_media_bucket = env("MEDIA_S3_BUCKET", default="")
if _media_bucket:
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": _media_bucket,
            "region_name": env("AWS_REGION", default="") or None,
            "location": env("MEDIA_S3_PREFIX", default="agentqa-media"),
            "default_acl": None,
            "file_overwrite": False,
            "querystring_auth": True,
            "max_memory_size": 2_000_000,
        },
    }
STRICT_SCOPED_THROTTLING = False

# --- AI / RAG -----------------------------------------------------------------------
# "hashing" is a free, offline, deterministic LEXICAL embedder (matches shared words, not meaning).
# "openai" gives real semantic embeddings and needs OPENAI_API_KEY.
EMBEDDINGS_PROVIDER = env("EMBEDDINGS_PROVIDER", default="hashing")
# Fixed: it must match the pgvector column. Every provider is configured to return this size.
EMBEDDING_DIMENSIONS = 1536
OPENAI_API_KEY = env("OPENAI_API_KEY", default="")
OPENAI_EMBEDDING_MODEL = env("OPENAI_EMBEDDING_MODEL", default="text-embedding-3-small")
CHUNK_SIZE = env.int("CHUNK_SIZE", default=1000)
CHUNK_OVERLAP = env.int("CHUNK_OVERLAP", default=150)
RETRIEVAL_DEFAULT_K = env.int("RETRIEVAL_DEFAULT_K", default=5)
RETRIEVAL_MAX_K = 20
# Chunks scoring below this cosine similarity are treated as "not relevant". The right value
# depends on the provider and must be calibrated with the evaluation in Phase 3.
RETRIEVAL_MIN_SCORE = float(env("RETRIEVAL_MIN_SCORE", default="0.12"))
GENERATION_PROVIDER = env("GENERATION_PROVIDER", default="rules")
OPENAI_GENERATION_MODEL = env("OPENAI_GENERATION_MODEL", default="gpt-4.1-mini")
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY", default="")
ANTHROPIC_GENERATION_MODEL = env("ANTHROPIC_GENERATION_MODEL", default="claude-sonnet-4-6")
EXECUTION_RUNNER_URL = env("EXECUTION_RUNNER_URL", default="")
EXECUTION_RUNNER_TOKEN = env("EXECUTION_RUNNER_TOKEN", default="")

# --- Background jobs (Celery + Redis) ------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
# Run tasks inline instead of sending them to a worker. For tests and for development without Redis.
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_TASK_IGNORE_RESULT = True  # task outcomes are stored in the database (document statuses)
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
# Hard limits so one bad file cannot occupy a worker forever. soft -> exception we handle; hard -> process killed.
CELERY_TASK_SOFT_TIME_LIMIT = env.int("CELERY_TASK_SOFT_TIME_LIMIT", default=120)
CELERY_TASK_TIME_LIMIT = env.int("CELERY_TASK_TIME_LIMIT", default=150)
# Acknowledge AFTER the task finishes, so a worker that dies mid-task gets the task redelivered.
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 3600}  # must exceed the longest task
CELERY_WORKER_HIJACK_ROOT_LOGGER = False  # keep our JSON log format in workers

# --- Static / i18n ------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --- Production hardening (only when DEBUG is off) ----------------------------------
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env.int("DJANGO_HSTS_SECONDS", default=0)  # raise once HTTPS works
    SECURE_SSL_REDIRECT = env.bool("DJANGO_SSL_REDIRECT", default=False)
    if env.bool("DJANGO_BEHIND_PROXY", default=False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- Logging: one JSON object per line, readable by CloudWatch ----------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "common.logging.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
