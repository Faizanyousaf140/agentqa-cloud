# Architecture decisions

Short records of the decisions that are easy to get wrong or hard to change later.

## 1. Email-based custom user model from day one
Django cannot swap the user model after the first migration without pain. Login is by email (stored lowercase, unique). There is no username.

## 2. Tenant isolation: scope the query, return 404
The owner filter is part of every queryset (`ProjectScopedMixin` for nested resources). A foreign id is simply "not found". Returning 403 would confirm the id exists. `IsProjectOwner` is a second layer in case someone writes a queryset without the filter. `common/tests/test_tenant_isolation.py` calls every endpoint as another user and as an anonymous user.

## 3. Business rules live in `services.py`
Views and serializers only translate HTTP. Rules such as "editing an approved test case returns it to draft" and "numbers are never reused" are in services and are tested directly.

## 4. Test case numbers come from a counter, not `max()+1`
`max(number)+1` reuses a number after the newest case is deleted, so `TC-0002` could mean two different tests over time. That breaks traceability. `Project.test_case_counter` only increases, and creation locks the project row (`SELECT ... FOR UPDATE`) so concurrent creates cannot collide. A threaded test on real PostgreSQL proves it.

## 5. Review is a state machine, not a field you can edit
`status`, `reviewed_by` and the note are read-only on normal edits. They change only through `approve` / `reject`. Editing content of an approved or rejected case returns it to `draft`, so **only reviewed content can ever be executed** in Phase 2.

## 6. Upload safety and honest failure states
Anything the client sends is untrusted: name, extension and content type are ignored in favour of content checks. Rejected files (wrong type, fake PDF, empty, too big, duplicate) return 400 and are never stored. Files that are valid but unreadable (corrupt, encrypted, scanned, not UTF-8) are stored with `status=failed` and a reason, so the user sees what happened.

## 6b. Database settings are separate variables, not one URL
`DB_HOST`, `DB_USER`, ... can be injected one by one from AWS Secrets Manager into ECS task definitions, and a Unix-socket host works for local tools.

## 7. One error shape
`{"error": {"code", "message", "details"}}` for every failure, including unknown URLs and 500s. Field errors are in `details`; reasons not tied to a field are in `message`. A browser test caught a bug where the reason was hidden behind a generic message.

## 8. Frontend: client-rendered app inside Next.js Cache Components
Pages are client components under `<Suspense>` boundaries for route hooks such as `useParams` and `useSearchParams`. Server state uses TanStack Query. The session marker is read with `useSyncExternalStore` to avoid hydration mismatches. Native dialogs close during effect cleanup when Next.js hides a route, releasing the underlying page for input. Escape closes the active dialog, including inside a nested form.

## 9. Fonts are self-hosted
`@fontsource` packages instead of Google Fonts: no third-party request, works offline and in locked-down networks, and the production build does not need internet.

## 10. Only report what exists
The dashboard aggregates persisted execution outcomes and displays recent failures. Requirement coverage counts how many extracted requirements have at least one linked test case.

## 11. Exact vector search, filtered by project, no approximate index (yet)
Each search scans one project's chunks (a btree index on `project, embedding_model` finds them). That is exact and fast at the size of a project's documents. An approximate HNSW index combined with a tenant filter can silently return fewer results than requested in a multi-tenant table, which is a correctness problem. If a single project ever holds millions of chunks, add HNSW with iterative scans and measure.

## 12. Every vector is tagged with the model that made it
Vectors from different embedding models are not comparable. `DocumentChunk.embedding_model` is stored per chunk and retrieval only compares vectors from the current model, so changing provider can never silently mix incompatible vectors (it just finds nothing until documents are re-indexed). The column is fixed at 1536 dimensions; every provider is configured to return that size.

## 13. The default embedder is lexical, and says so
No real embedding model is available offline, so the default is a deterministic feature-hashing embedder: free, reproducible, good for keyword-style questions, blind to paraphrase (measured 0 of 4, see the README). It exists so the full pipeline can be built and tested without an API key. Real semantic search uses the OpenAI provider behind the same interface. Results below `RETRIEVAL_MIN_SCORE` are dropped so the system can answer "nothing relevant", which grounded generation needs.

## 14. Background jobs: Postgres is the source of truth, the queue only carries ids
Task arguments are only a document id. Status lives on the `Document` row (`status`, `index_status`, errors), so the UI never depends on task results and a lost message cannot corrupt state. Tasks are idempotent: a retry or a redelivery after a worker crash skips text extraction if it already happened. Workers acknowledge after finishing (`acks_late`). Provider errors are split into transient (retry with backoff, then give up with a message and a manual "retry indexing") and permanent (fail at once). Unexpected errors mark the document failed instead of leaving it in "processing". Time limits stop one bad file from occupying a worker.

## 15. If the queue is down at upload time, refuse the upload
Saving a row that will never be processed leaves the user with a document stuck in "pending" and, because of duplicate detection, unable to re-upload. So a failed enqueue deletes the row and file and returns `503 processing_unavailable`. Only the broker's own connection error triggers this; a bug inside a task is never disguised as an outage.

## 16. Rate limiting fails open
Throttle counters live in Redis (`CACHE_URL`). Ordinary requests stay available through a cache outage. Production scoped operations such as login, upload, generation, and execution return 503 until the rate limiter is available. The local profile logs the outage and allows scoped requests.

## 17. Analysis and generation have separate runs
Analysis runs on one processed document. Generation runs on one selected requirement so reviewers can inspect and choose which requirement to cover. One active run per document keeps reruns and source updates serialized. LangGraph saves completed stages to PostgreSQL. Celery resumes unfinished stages after a retry. The saved requirements or drafts and the completed run status commit together in Django. Terminal runs retain their result counts and status, and the worker removes their checkpoints.

## 18. Source citations are verified against the document
Analysis candidates supply a contiguous quote. The server finds its offsets in the source document and keeps acceptance criteria only when they appear verbatim inside it. Generation retrieves context within the project and requires an exact quote from the linked requirement. That check verifies the citation. Reviewers still validate the generated steps and expected outcome. A draft starts in the existing review state machine and keeps a stable link to its requirement while the source document exists.

## 19. An approved case selects an immutable check

Case text and project URLs stay in the application. The runner receives a catalog ID and starts a fresh checkout fixture on loopback. Each catalog entry names a test bundled into the image. A queued execution records the check and approval timestamp. The worker skips execution when it sees that the approval changed before it started. Logs and a bounded screenshot are stored with the run and are scoped to its project.

## 20. Browser sessions and bearer clients have separate entry points

Browser session endpoints set HttpOnly, SameSite cookies with separate paths for the access and refresh tokens. Every cookie-authenticated write requires the configured browser Origin. Browser calls serialize refreshes through a shared browser lock where available. Programmatic clients keep the original bearer-token endpoints.
