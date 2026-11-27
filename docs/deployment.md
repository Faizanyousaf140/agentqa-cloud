# Production deployment

The local stack uses Docker Compose. An AWS deployment can use the same API, worker, frontend, and runner images. Provision AWS resources in the target account separately.

## Services and network

| Component | Runtime and access |
|---|---|
| Frontend | ECS service behind an HTTPS load balancer. Build `NEXT_PUBLIC_API_URL` with the public API origin plus `/api/v1`. |
| Django API | ECS service behind HTTPS. Use `config.settings.production`. Route only the API and health paths externally. |
| Celery | ECS service on private subnets. Allow access to Redis, PostgreSQL, private storage, and the runner. Grant egress to the configured model provider if it is enabled. |
| Runner | Private ECS service with read-only root filesystem, bounded CPU, memory, and processes, and a writable temporary volume. Only the worker needs HTTP access to port 8090. The checkout fixture binds to loopback. |
| PostgreSQL | RDS PostgreSQL with pgvector. Run migrations as a deployment task and install `vector` with the required database privileges. Give runtime services separate database credentials with permissions to use the migrated schema. |
| Redis | Managed Redis for Celery and rate limits. Configure broker and cache URLs separately and select persistence and recovery settings suitable for the queue. |
| Upload storage | Private S3 bucket shared by the API and worker. Use IAM task roles with access limited to the configured bucket prefix. |

Set exact `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`. Serve the frontend and API on the same site, for example `https://app.example.com` and `https://api.example.com`, so browsers can share the session cookies with the API. Only a trusted proxy should be able to reach Django and set `X-Forwarded-Proto`. Set `DJANGO_NUM_PROXIES` to the number of trusted proxies.

Inject `DJANGO_SECRET_KEY`, database credentials, shared `EXECUTION_RUNNER_TOKEN`, and any model keys through Secrets Manager. Use `DB_SSLROOTCERT` for the RDS CA bundle. Production settings verify the database certificate and hostname by default.

Set `MEDIA_S3_BUCKET`, `MEDIA_S3_PREFIX`, and `AWS_REGION` in both the API and worker. The storage backend uses the task role through Boto3 credential discovery. Keep public access blocked and use bucket encryption. Copy existing media objects to the corresponding prefix before switching a deployment from shared disk to S3. [S3 storage configuration](https://django-storages.readthedocs.io/en/latest/backends/amazon-S3.html)

## Deployment checks and monitoring

1. Build the images and run `python manage.py check --deploy --fail-level ERROR` with production settings. Use `DJANGO_HSTS_PRELOAD=True` only when the domain is ready for preloading.
2. Run migrations as a one-off deployment task. Check `/api/v1/live/` for container liveness and `/api/v1/health/` through HTTPS for database readiness.
3. From the worker task, run `python manage.py check_services`. It checks pgvector, database TLS when required, migration status, the broker, the shared cache, and runner readiness. For private S3, add `--s3-probe-key documents/<project>/<existing-file>` using an existing object relative to the configured media prefix. This performs a read-only check of the worker's access.
4. Confirm browser sign-in, document processing, one requirement workflow, and one approved execution. Check that the API and worker share access to the same upload.
5. Send container stdout to CloudWatch Logs. API requests include `request_id`, `route`, `status_code`, and `duration_ms`. Execution events include `execution_id`, `outcome`, and `duration_ms`. Use these fields to correlate an HTTP request with its response and investigate execution failures. Create alarms for error rates, queue age, database health, and low runner capacity.

For example, this Logs Insights query aggregates observed execution outcomes over time.

```
filter message = "Execution completed"
| stats count(*) as runs by bin(15m), outcome
```
