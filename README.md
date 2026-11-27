# AgentQA Cloud

A software-testing platform for extracting source-backed requirements, reviewing test case drafts, and running approved QA checks against a bundled demo checkout.

![Test case review sheet](docs/screenshots/sheet.png)

**Phases 2A, 2B, and 2C are implemented.** Phase 3 adds production settings, protected browser sessions, structured monitoring, and repeatable QA evaluation. [Deployment guide](docs/deployment.md)

## Status

### Implemented and verified

| Area | What works |
|---|---|
| Accounts | Register, login (JWT), token refresh with rotation, logout (token blacklist), `/auth/me`, login/register rate limiting |
| Projects | Create, list (search, ordering, pagination), edit, delete. Strict per-user isolation |
| Documents | Upload PDF / TXT / Markdown, validation, text extraction, status tracking (`pending → processing → processed / failed`), view extracted text, delete |
| Test cases | Manual create / edit / delete, per-project IDs (`TC-0001`), filters and search, approve / reject workflow with review notes |
| Background processing (Phase 2) | Celery + Redis. Uploads return at once; a worker extracts text and builds the search index. Retries with backoff, time limits, safe on redelivery, clear failure states, "retry indexing" |
| Search / RAG (Phase 2) | Documents are split into passages with exact source offsets, embedded (pluggable provider) and stored in PostgreSQL with pgvector. Search returns passages with citations (document, passage, character range) and returns nothing when nothing is relevant |
| Requirements analysis (Phase 2B) | Analyze a processed document to extract functional and non-functional requirements, acceptance criteria, and open questions. Each requirement shows the exact source quote and character offsets |
| Test case generation (Phase 2B) | Generate draft cases for a requirement and review them in the existing test case sheet. Drafts carry a requirement link and source evidence. LangGraph stages run in Celery and resume from PostgreSQL checkpoints on retry |
| Execution and failure analysis (Phase 2C) | Select a bundled pytest or Playwright check, approve the case, run it in the isolated demo runner, and inspect its status, logs, screenshot, and failure hypothesis |
| Dashboard | Totals, review status, document processing, recent projects, execution outcomes, recent failures, and linked requirement counts |
| Frontend | Login, register, dashboard, projects, project overview and settings, documents, requirements, test cases and the review sheet. Responsive |

### Verification
- Docker Compose builds and starts the full stack locally. Worker-side checks verified PostgreSQL with pgvector, migration status, Redis, and runner health.
- The OpenAI and Anthropic adapters were exercised against mock HTTP endpoints. Run the bundled [live evaluation](docs/evaluation.md#live-provider-evaluation) with a configured provider to measure live model quality and usage.
- Real AWS validation and a hosted GitHub Actions run remain pending. The workflow now runs browser tests against the Compose stack.

### Deployment status and scope
- AWS validation requires a configured target. The [deployment guide](docs/deployment.md) covers service configuration and read-only checks.
- The execution catalog covers the bundled checkout. Each execution selects a fixed check and runs it against a fresh loopback fixture.
- Email verification and password reset remain outside the current account flow.

### Screens

| Dashboard | Test cases |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Test cases](docs/screenshots/testcases.png) |

![Documents and search](docs/screenshots/documents-search.png)

## Quick start with Docker

```bash
cp .env.example .env
# edit .env: set DJANGO_SECRET_KEY and DB_PASSWORD
docker compose up --build
```
App: http://localhost:3000. API: http://localhost:8000/api/v1/health/
Compose starts PostgreSQL, Redis, Django, Celery, Next.js, and the isolated runner. The API and worker share upload storage through a local volume. The runner is reachable by the worker on its private Docker network.

If host port 5432 is unavailable, set `DB_PUBLISH_PORT` to a free port in `.env`. `docker compose exec worker python manage.py check_services` checks the running stack from the worker's network.

## Analyze requirements and draft test cases

1. Upload a PDF, TXT, or Markdown requirements document and wait for it to show **Processed**.
2. Open **Requirements**, select **Analyze document**, then choose the file. The activity list shows the run's status and output count. Analysis accepts up to 24,000 extracted characters per document and saves up to 32 requirements per run.
3. Open a requirement to inspect its quote, acceptance criteria, and open questions. Select **Generate test cases** to create up to five drafts. **View linked test cases** opens the existing review flow with the requirement filter applied.

The default `GENERATION_PROVIDER=rules` is a deterministic baseline for explicit wording such as “must” or “shall” and does not use an API key. For model-backed analysis and generation, set `GENERATION_PROVIDER=openai` and `OPENAI_API_KEY`, or set `GENERATION_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`. The model settings in `.env.example` can be overridden with a model that supports structured output. A remote provider receives the source text selected for analysis and the project passages retrieved for generation.

## Run an approved check

1. Open a test case and set **Execution check** to one of the bundled pytest or Playwright checks.
2. Approve the updated case, then select **Run approved check**. Editing the check sends the case back to draft for review.
3. Open the run in **Executions** for its measured duration, logs, and browser screenshot when available. Failure analysis quotes a runner log and labels the suggested cause as a hypothesis. The empty-cart demo check intentionally exercises a checkout regression.

The checkout fixture starts on loopback for each run. The runner accepts catalog IDs and passes immutable pytest selectors or Playwright test names to the test framework. The stored project URL and generated steps are display data.

## Local development without Docker

Requires Python 3.12+, Node 22+, PostgreSQL 16 with the `pgvector` extension (the migration runs `CREATE EXTENSION vector`, which needs a superuser the first time), and Redis 7 for the worker.

```bash
cp .env.example .env     # set DJANGO_SECRET_KEY, DB_PASSWORD; create the database and user

# Backend
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements/dev.txt
python manage.py migrate
python manage.py runserver          # http://localhost:8000

# Worker (second terminal; needs Redis at CELERY_BROKER_URL)
celery -A config worker --loglevel=info
#   No Redis? Set CELERY_TASK_ALWAYS_EAGER=True in .env to run jobs inside the web process instead.

# Frontend (third terminal)
cd frontend
npm install
npm run dev                         # http://localhost:3000
```

For execution outside Compose, install backend development dependencies and `npx playwright install chromium` in `frontend/`. With the same Python virtual environment, start `python runner/server.py` from the repo root. Set `EXECUTION_RUNNER_URL=http://127.0.0.1:8090` for both the API and the worker. Use the same hostname for both browser-facing local services, such as `localhost`.

## Tests

```bash
# Backend: unit + API integration + permission tests, against real PostgreSQL with pgvector.
# The DB user needs CREATEDB and permission to create the vector extension. Background jobs run
# inline in tests, so no Redis is needed.
cd backend && pytest

# Repeatable offline workflow evaluation (uses Django settings, no database connection required).
python manage.py evaluate_qa

# Frontend: lint + types
cd frontend && npm run lint && npm run typecheck

# End-to-end: real browser against a RUNNING stack: backend :8000, a Celery worker + Redis
# (or CELERY_TASK_ALWAYS_EAGER=True on the backend), and `npm run build && npx next start`
cd frontend
npx playwright install chromium
# Start the backend with THROTTLE_AUTH=1000/min: the tests create many accounts quickly.
npm run test:e2e
```

Last recorded results (this repository, run during development):

| Suite | Result |
|---|---|
| Backend (`pytest`, PostgreSQL 16 + pgvector) | 181 passed |
| End-to-end (Playwright, Chromium, full Docker Compose stack) | 11 passed |
| `ruff check`, `ruff format --check`, `manage.py check`, `makemigrations --check` | clean |
| `eslint`, `tsc`, `next build` | clean |

I also deliberately broke the code several ways (removed tenant scoping, the PDF content check, the database row lock, the "edit resets approval" rule, the cleanup after a queue failure, the task's catch-all, and the retry limit) and confirmed the tests fail each time. The concurrency test needs a real PostgreSQL to mean anything.

Verified against real infrastructure (not mocks), by hand during development:
- An upload returns in well under a second with `pending`, a separate Celery worker process finishes it, and it becomes searchable.
- Worker stopped: the job waits in Redis and is processed when a worker returns.
- Redis stopped: the upload is refused with `503 processing_unavailable`, no orphan document or file is left, and the same file uploads fine once Redis is back.
- A worker that cannot see the uploaded files marks the document `failed` with a clear message instead of leaving it stuck.
- Rate limits: with 3 gunicorn processes, 40 login attempts at a limit of 10/min let through 30 with per-process counters and exactly 10 with shared Redis counters. With Redis stopped the API stays up (the limiter fails open and logs an error).

## Project layout

```
backend/    Django 6.1 + DRF. config/ (settings, urls), common/ (errors, pagination),
            apps/{accounts,projects,documents,requirements,testcases,reports,ai_engine,executions}
frontend/   Next.js 16 (App Router, Cache Components), TypeScript, Tailwind v4, TanStack Query
            src/{app,components,features,lib}, e2e/ (Playwright)
runner/     Loopback demo checkout, pytest and Playwright checks, private runner service
docs/       Architecture decisions
.github/    CI
```
Each Django app follows the same shape: `models.py`, `services.py` (business rules), `serializers.py` (validation and shape), `views.py` (thin HTTP layer), `tests/`.

## Retrieval quality: what was measured

On a small synthetic corpus (6 requirement documents, 19 questions written by me, `apps/ai_engine/tests/fixtures/`), with the default offline `hashing-v1` embedder and the answer expected in the top 3 passages:

| Question type | Result |
|---|---|
| Shares words with the answer (12 questions) | answer found in 12 of 12 |
| Same meaning, different words (4 questions) | answer found in **0 of 4** |
| Not answerable from the documents (3 questions) | correctly returned nothing in 3 of 3 |

The small author-written corpus makes 12/12 an optimistic result. The offline embedder found 0 of 4 paraphrases. `EMBEDDINGS_PROVIDER=openai` enables semantic retrieval and needs separate live evaluation. The relevance threshold stayed at 0.12 for this run. Run `pytest apps/ai_engine/tests/test_retrieval_quality.py -s` to reproduce the numbers.

The workflow evaluation adds measurements for extraction, draft coverage, source grounding, and failure triage. [Offline QA evaluation](docs/evaluation.md)

## API (`/api/v1`)

| Method and path | Purpose |
|---|---|
| `POST /auth/register/` `/auth/login/` `/auth/refresh/` `/auth/logout/` · `GET /auth/me/` | Authentication |
| `POST /auth/session/register/` `/auth/session/login/` `/auth/session/refresh/` `/auth/session/logout/` | Origin-checked browser session endpoints using HttpOnly cookies |
| `GET POST /projects/` · `GET PATCH PUT DELETE /projects/{id}/` | Projects (`?search=`, `?ordering=`, `?page=`) |
| `GET /projects/{id}/summary/` | Per-project counts |
| `GET POST /projects/{id}/documents/` · `GET DELETE /projects/{id}/documents/{doc}/` | Documents (`multipart/form-data`, field `file`) |
| `POST /projects/{id}/search/` | Search a project's documents: `{"query": "...", "k": 5}` returns passages with citations |
| `POST /projects/{id}/documents/{doc}/reindex/` | Retry indexing of a processed document whose indexing failed |
| `GET /projects/{id}/requirements/` · `GET .../{requirement}/` | Extracted requirements, quoted evidence, and linked test case counts |
| `POST /projects/{id}/requirements/analyze/` | Queue analysis with `{"document_id": 123}` |
| `POST /projects/{id}/requirements/{requirement}/generate/` | Queue draft generation for a requirement |
| `GET /projects/{id}/workflow-runs/` · `GET .../{run}/` | Workflow status and result counts |
| `GET /execution-checks/` | Catalog for the optional `execution_check` field on a test case |
| `GET POST /projects/{id}/executions/` · `GET .../{run}/` | List runs, queue a run with `{"test_case_id": 123}`, or inspect its artifacts and analysis |
| `GET POST /projects/{id}/testcases/` · `GET PATCH PUT DELETE .../{tc}/` | Test cases (`?status=&test_type=&priority=&severity=&search=&requirement_id=`) |
| `POST /projects/{id}/testcases/{tc}/approve/` `.../reject/` | Review (optional `{"note": "..."}`) |
| `GET /dashboard/` | Totals and breakdowns for the signed-in user |
| `GET /health/` | Liveness and database check |
| `GET /live/` | Process liveness |

Every error has one shape: `{"error": {"code": "...", "message": "...", "details": ...}}`.

## Security: what exists and what does not

Implemented:
- Per-user data isolation: every query is scoped to the owner, and someone else's id returns **404**, not 403, so ids cannot be probed. An object-level permission backs this up. A parametrized test hits every endpoint as a second user.
- JWT with 15-minute access tokens, rotating refresh tokens, and a blacklist on logout and rotation.
- Rate limits on login / register / refresh (10/min), uploads (30/hour) and search (120/hour). Counters are shared across web processes when `CACHE_URL` points at Redis (Compose sets it). If Redis is unreachable the limiter **fails open** (requests are allowed and an ERROR is logged), so a cache outage cannot take the API down, but limits are not enforced meanwhile. Monitor for `Rate limiter unavailable`.
- Document processing runs in a worker with a soft limit of 120 s and a hard limit of 150 s. Provider errors are retried up to 3 times with backoff; unexpected errors mark the document `failed` with a generic message (no internals).
- Upload checks: extension allowlist, size cap, content checks (a `.pdf` must start with `%PDF-`, text must not contain NUL bytes), duplicate detection, random storage names (the user's filename never touches the disk), page and text limits. Files are never served back by Django.
- The app refuses to start without `DJANGO_SECRET_KEY`. Secrets come only from the environment. `.env` is git-ignored.
- CORS allows only the configured frontend origin. DEBUG is off by default. Unexpected errors return a generic JSON message with no internals.

Known gaps (be aware):
- Browser JWTs use HttpOnly cookies. Cookie-authenticated writes verify the configured browser Origin. Bearer-token API clients can continue using the original login, refresh, and logout endpoints. Browser users sign in again after upgrading from the localStorage session format.
- **Without `CACHE_URL`, rate-limit counters are per process** (the default for plain local development). With several workers the effective limit is multiplied. Set `CACHE_URL` in any real deployment.
- The API and worker must see the same uploads. Compose shares a volume. Production can use the S3 storage backend with the same bucket and prefix in both services.
- **Generation treats uploaded text as untrusted data.** Providers receive JSON source data, have no tools, and return structured output. The server checks the quoted evidence against the original text. Reviewers still need to verify the test steps and expected outcomes against that evidence.
- The runner uses the bundled loopback fixture and receives only allowlisted check IDs. Compose applies a private network, non-root execution, a read-only filesystem, process limits, and a hard timeout.
- No email verification or password reset.

## Configuration

All settings are environment variables. See `.env.example` for the full list. Notable ones: `DJANGO_SECRET_KEY` (required), `DB_*`, `CORS_ALLOWED_ORIGINS`, `NEXT_PUBLIC_API_URL` (compiled into the frontend at build time), `MAX_UPLOAD_SIZE_MB`.

See `docs/architecture-decisions.md` for why things are built the way they are.
