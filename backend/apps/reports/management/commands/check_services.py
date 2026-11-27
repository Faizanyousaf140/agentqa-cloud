import json

import httpx
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured, SuspiciousFileOperation
from django.core.files.storage import storages
from django.core.files.utils import validate_file_name
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor
from redis import Redis
from redis.exceptions import RedisError


class Command(BaseCommand):
    help = "Check configured deployment services without changing application or cloud resources."

    def add_arguments(self, parser):
        parser.add_argument("--s3-probe-key", help="Existing object key relative to the configured S3 media prefix.")

    def handle(self, *args, **options):
        results = {
            "database": check_database(),
            "broker": check_broker(),
            "cache": check_cache(),
            "runner": check_runner(),
            "s3": check_s3(options["s3_probe_key"]),
        }
        self.stdout.write(json.dumps(results, indent=2))
        if any(result["status"] == "error" for result in results.values()):
            raise CommandError("One or more deployment service checks failed.")


def check_database():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            vector = cursor.fetchone()
            cursor.execute("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
            tls = bool(cursor.fetchone()[0])
        executor = MigrationExecutor(connection)
        pending = len(executor.migration_plan(executor.loader.graph.leaf_nodes()))
    except DatabaseError:
        return {"status": "error", "detail": "The application could not inspect the database."}
    required_tls = settings.DATABASES["default"].get("OPTIONS", {}).get("sslmode") in {
        "require",
        "verify-ca",
        "verify-full",
    }
    ready = vector and pending == 0 and (tls or not required_tls)
    return {
        "status": "ok" if ready else "error",
        "pgvector": vector[0] if vector else None,
        "tls": tls,
        "pending_migrations": pending,
    }


def check_broker():
    try:
        with Redis.from_url(settings.CELERY_BROKER_URL, socket_connect_timeout=3, socket_timeout=3) as broker:
            broker.ping()
    except (RedisError, ValueError):
        return {"status": "error", "detail": "The worker Redis broker did not respond to PING."}
    return {"status": "ok"}


def check_cache():
    if settings.CACHES["default"]["BACKEND"] != "django.core.cache.backends.redis.RedisCache":
        return {"status": "skipped", "detail": "The shared Redis cache is not configured."}
    try:
        cache.get("agentqa-deployment-readiness-probe")
    except RedisError:
        return {"status": "error", "detail": "The shared Redis cache could not be read."}
    return {"status": "ok"}


def check_runner():
    if not settings.EXECUTION_RUNNER_URL:
        return {"status": "skipped", "detail": "The runner URL is not configured."}
    try:
        with httpx.Client(timeout=5, trust_env=False) as client:
            response = client.get(f"{settings.EXECUTION_RUNNER_URL.rstrip('/')}/health")
        response.raise_for_status()
        if response.json() != {"status": "ready"}:
            raise ValueError
    except (httpx.HTTPError, ValueError):
        return {"status": "error", "detail": "The runner health endpoint did not respond as expected."}
    return {"status": "ok"}


def check_s3(probe_key):
    if not probe_key:
        return {"status": "skipped", "detail": "Supply --s3-probe-key to check read access to an existing object."}
    if settings.STORAGES["default"]["BACKEND"] != "storages.backends.s3.S3Storage":
        return {"status": "error", "detail": "S3 is not configured as the default media storage."}
    try:
        validate_file_name(probe_key, allow_relative_path=True)
        exists = storages["default"].exists(probe_key)
    except (BotoCoreError, ClientError, ImproperlyConfigured, SuspiciousFileOperation):
        return {"status": "error", "detail": "The application could not inspect the configured S3 object."}
    if not exists:
        return {"status": "error", "detail": "The configured S3 probe object was not found."}
    return {"status": "ok"}
