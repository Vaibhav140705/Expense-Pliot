# System Architecture

## Product workflow

User → authenticated workspace → receipt upload → validation and private storage → idempotent queued job → OCR → duplicate/merchant lookup → categorization → confidence/review → linked expense → analytics/reports/export. Every mutation is auditable; financial records are soft-deleted.

## Target components

```text
Browser: React + TypeScript + Vite
  Router / auth state / TanStack Query / Axios / forms / accessible UI
                    │ HTTPS, /api/v1
FastAPI application
  endpoints → auth/dependencies → services → repositories
       ├─ PostgreSQL: users, expenses, receipts, categories, audit, jobs
       ├─ private object storage adapter
       └─ queue interface → Redis/Celery → worker processes
                              ├─ OCR provider interface
                              └─ LLM provider interface
Redis additionally supports bounded cache and rate-limit use cases.
```

## Current state versus target

M0 recovery is complete for the verified local database lineage and fresh installs. M1 uses asynchronous SQLAlchemy request persistence; Alembic remains synchronous and is run through the migration router. Auth, expense ownership, soft deletion, audit writes, refresh rotation, and API errors have SQLite and disposable PostgreSQL integration evidence. M3 implements private PNG upload, durable processing-job intent, Celery task/beat adapters, review and duplicate paths. Disposable PostgreSQL APIs and fresh/synthetic-legacy migrations have passed; real Redis/Celery and OCR provider execution remain unverified. Google credentials are optional at application startup.

See DEVELOPMENT_STATUS.md for verified evidence and SYSTEM architecture decisions in DECISIONS.md for accepted choices.

## M4 AI categorization path

Receipt OCR commits before AI analysis. The existing OCR worker invokes the categorization service after that commit; explicit re-analysis creates an owner-scoped `ai_analyses` row in `pending` state and dispatches a Celery task. PostgreSQL remains authoritative, and beat redispatches pending rows plus recovers stale processing rows. Provider errors or missing credentials preserve OCR and leave analysis unavailable/failed for manual review. Real Redis/Celery execution remains unverified.

The decision order is: user-specific merchant preference (normalized against the original and corrected alias) → deterministic merchant/category rules → configured provider. OpenAI and Groq use one protocol and structured result schema; they are selected with `AI_PROVIDER` and optional `OPENAI_API_KEY`/`GROQ_API_KEY`, with model/base URL/timeout settings. There are no provider SDK dependencies; the existing pinned `requests` dependency runs in a worker thread. The default is `AI_PROVIDER=none`; application startup never calls a provider or requires credentials.

External input is restricted to merchant, short description/line items when present, total, date, payment method, and currency evidence. Images, full OCR text, auth details, internal IDs, and user IDs are excluded. Suggestions stay separate from receipt OCR and corrected fields. Even a high confidence prediction never approves or posts a financial record; explicit user review is required before association. Personal preferences are scoped by `user_id`; no user data trains a global model.

## M5 reporting and analytics

`/api/v1/reports` endpoints are thin FastAPI handlers over `ReportingService` (`backend/app/services/reporting_service.py`). The service performs SQL aggregates and owner/deleted predicates; report detail is bounded and paginated. Receipt enrichment is joined one-to-one by expense and matching owner, and AI enrichment is also owner-matched. Receipt/OCR rows never contribute a separate monetary value. CSV emits filtered rows in bounded pages; PDF shares report filters and aggregates and limits printable detail to 200 rows.

Date filters are inclusive calendar dates. `Expense.expense_date` is a SQL `DATE` with no timezone field, so no timezone conversion is applied. Calendar presets compare month-to-month or year-to-year; custom ranges compare with the immediately preceding equally sized range. Trends select daily, weekly, or monthly buckets based on the requested range. All report sections share the filter contract and use decimal values at the API and export boundary.

M9 adds nullable `currency_code` to expenses and recurring expenses with paired additive revisions. Existing expense currency stays NULL until the owner confirms it. New expenses require a supported code. Report/dashboard APIs group by currency; mixed/unknown periods have no scalar amount, and no conversion is applied. CSV/PDF and expense detail show explicit codes or “Unknown currency”. Codes requiring more than two fractional digits remain unsupported at the existing `Numeric(10,2)` scale. Payment-method data, tax treatment and deductibility classification remain absent. Dashboard and reports remain live database reads.

Fresh Docker databases provision `expensepilot_bootstrap`, `expensepilot_migrator` and `expensepilot_runtime` separately. The migration service uses `MIGRATION_DATABASE_URL`; API and Celery use `DATABASE_URL`. Runtime grants are restricted to schema usage and table/sequence DML. The bootstrap script runs only when Postgres initializes an empty data directory; existing databases require a reviewed administrator-run ownership/grant procedure. Disposable PostgreSQL role tests pass; Compose startup from file-backed secrets did not become healthy in this environment, so live container role verification is outstanding.

## M2 frontend integration snapshot

The browser application uses `AuthProvider` and protected/guest route wrappers. On startup it posts to `/auth/refresh` with credentials plus the readable CSRF cookie/header, then loads `/auth/me`; the access token remains module-memory state. Axios attaches bearer tokens, shares an in-flight refresh among concurrent failures, retries a protected request once, and signals the auth context to clear state on terminal session failure. Logout calls the CSRF-protected endpoint and clears query cache and local auth state.

TanStack Query owns dashboard and expense server state. Expense mutations invalidate expense and summary queries. The minimal M2 dashboard endpoint is a read-only owner-scoped aggregation; it is not the M5 analytics/reporting engine. Existing amounts have no currency metadata, so the UI explicitly labels totals as unconverted raw stored values.

Registration and authenticated dashboard rendering were observed in Chrome against Vite and a disposable PostgreSQL-backed API. Full browser auth/session and CRUD journeys, accessibility review and automated frontend E2E are not yet verified; refer to `docs/milestones/M2.md`.

## M1 runtime design

- `backend/app/db/session.py` owns one `AsyncEngine` and an `async_sessionmaker`; each request receives and closes one `AsyncSession`. PostgreSQL URLs are converted to `postgresql+asyncpg` for application access. Alembic and the migration router retain the configured synchronous driver URL.
- FastAPI endpoints are async for database-bound requests. Services perform typed use cases and use SQLAlchemy 2 `select`/`execute` APIs. Expense ownership is included in the query predicate. Mutations and corresponding audit rows share a database transaction and commit together.
- Access JWTs are short-lived and stateless. Refresh secrets are opaque, only SHA-256 digests are stored, and each rotation links to a token family. Reuse revokes still-live members of that family. Password change revokes all live refresh tokens for the user. Access tokens remain valid until expiry after logout/password change.
- Refresh cookie is HttpOnly; a separate HMAC-signed CSRF cookie is readable by the browser and must match the configured request header for refresh/logout. `DEBUG=false` requires Secure cookies. Vite proxies `/api` in local development so browser cookies remain same-site.
- Stable error handlers return a safe `error_code/message/details/request_id` object. Validation details omit submitted values. Logs include request ID, method, path, status, duration, and error type without SQL exception messages or credential values.
- Receipt upload commits receipt metadata and a durable processing job, returns `202`, then dispatches the receipt ID to Celery. Pending jobs are recoverable through periodic dispatch. Worker service idempotency, retries and correction-preserving redelivery are tested against disposable PostgreSQL with a mocked OCR provider; a live Redis/Celery worker and actual OCR binary have not been verified in this environment.

## Backend boundaries

- **API endpoints:** HTTP semantics, authentication/authorization dependencies, schema conversion, status codes.
- **Services:** use cases and business rules (ownership, review transitions, duplicate handling, report calculation orchestration).
- **Repositories:** explicit SQLAlchemy access; add boundaries where needed for unit tests and query reuse, not as boilerplate.
- **Adapters:** PostgreSQL, object storage, OCR, LLM, mail, and queue implementations behind typed interfaces.
- **Workers:** idempotent OCR/categorization/report tasks with bounded retries. HTTP handlers do not wait for OCR or LLM calls.

All routes remain under /api/v1. Errors use a stable shape: `error_code`, `message`, `details`, and `request_id`; internal exceptions are logged but not exposed.

## Data flow and reliability

1. API authenticates the user and validates file size, actual content type, and allowed format.
2. Storage adapter writes the private object and records receipt metadata with an idempotency key and content hash.
3. A durable enqueue mechanism associates the database record with a processing job. PostgreSQL is the source of truth; Redis is not.
4. Worker runs OCR, stores provider/version and extraction results, scores fields, and checks for duplicates.
5. Merchant overrides precede the global merchant dictionary and LLM fallback.
6. Low-confidence extraction/categorization is surfaced for review. The user correction is persisted and audited.
7. A reviewed receipt creates or updates one expense for MVP. Repeated tasks must not double-create it.
8. Analytics and exports query only the authenticated tenant's non-deleted records; cache invalidation follows successful mutations.

## Database, tenancy, and money

PostgreSQL is authoritative. All user-owned rows include an owner scope in access queries. The MVP is one business per user; future workspaces can add an explicit workspace boundary. Preserve existing integer IDs and data. Do not infer existing-record currency. Target new money fields use integer minor units plus ISO currency code after currency scale and existing data mapping are confirmed. Multi-currency aggregation must not silently sum unlike currencies.

Receipt and expense are separate entities with a nullable one-to-one relationship for MVP. If user research or import workflows require multiple receipts per expense, replace that relationship only after an explicit schema decision.

## Storage and processing

Local disk is development-only. Production uses private S3-compatible storage, short-lived signed access, encryption in transit/at rest, retention controls, and a content-scanning hook. Redis/Celery processes slow OCR/LLM work and supports rate limits/cache where measured. Workers must handle retries, duplicate delivery, provider timeout, process restart, and permanently failed jobs.

## Providers

OCR adapters expose a common typed result with text, provider/version, language, page/region data where available, and extraction confidence. PaddleOCR, Tesseract, and EasyOCR are benchmark candidates in M3; do not decide by source code presence or vendor claims alone. Google Vision is optional and must not be required at startup.

LLM adapters accept a validated input and return structured category/confidence output. Validate response schema, constrain categories, record provider/model/version, redact data from logs, set timeout/budget limits, and route failure to review rather than silently guessing.

## Authentication and authorization

Use short-lived access JWTs and rotating, revocable refresh tokens. Refresh tokens are stored hashed server-side, rotated on use, and checked for reuse. Deliver refresh tokens in Secure, HttpOnly, SameSite cookies; protect refresh/logout with CSRF controls and strict CORS. Keep access tokens in memory in the frontend. Enforce active-user, role, and ownership checks on every protected route.

## Architecture quality attributes

- **Maintainability:** typed contracts, focused services, documented decisions, tests alongside features.
- **Scalability:** stateless API, external workers, object storage, indexed owner/date queries, measured caching.
- **Reliability:** idempotency, durable processing state, retries, health/readiness checks, backups and restore drills.
- **Security:** least privilege, per-user filtering, secure token lifecycle, safe uploads, audit events, secret management.
- **UX/accessibility:** responsive layout, WCAG AA basics, review status clarity, keyboard support, onboarding and useful empty states.

## M6 single-host container baseline

The root Compose file defines private Postgres/Redis services, an API service, a shared-volume Celery worker, one Celery Beat process for the existing 60-second durable-outbox dispatchers, an opt-in one-shot migration service, and an unprivileged Nginx frontend. The frontend is published only on loopback for a host TLS reverse proxy; it proxies `/api/` to FastAPI, preserving same-origin refresh-cookie and CSRF behavior. Postgres and Redis have no published ports. The frontend proxy has a fixed private address so Uvicorn trusts forwarded headers only from that proxy. The API and worker share the existing receipt directory on a named volume, preserving existing path conventions and allowing the worker to read uploads.

The backend image uses Python 3.12 slim, system Tesseract and a non-root UID; the frontend uses a Node build stage and an unprivileged Nginx runtime. `.dockerignore` excludes environments, credentials, uploads, dependencies, and caches. Compose secrets are host files mounted into the containers; `container_entrypoint` reads them at process start and builds service URLs without printing secret values. Compose file-based secrets do not provide a remote secret vault: host file ACLs and encrypted disk/backups remain operator responsibilities.

The API startup checks that the configured DB has exactly one known migration head and fails closed otherwise. It never applies a migration at startup. Operators run the migration router once as an explicit Compose operation after backup. `/health/live` checks process liveness; `/health/ready` checks database and Redis dependencies. Auth, upload, and receipt analysis limits use an atomic Redis fixed-window counter. Client request IDs are accepted only when they match a bounded safe-character allowlist; otherwise the API generates a UUID. Redis is authenticated and persistent with AOF/RDB, a 384 MiB `noeviction` cap, and no result-backend requirement because Celery task results are ignored. Its 512 MiB container memory limit leaves room for process overhead.

This is a single-host deployment baseline. The receipt volume is private and survives container replacement, but production multi-host deployments still require the planned private S3-compatible object-storage adapter. Docker images, Redis connectivity, actual task delivery, volume restart behavior, backup restore, and GitHub Actions execution remain unverified until a Docker engine/remote CI run is available. See the M6 execution and deployment runbooks.

## M7 QA evidence and limits

The verification architecture uses pytest with isolated SQLite API/service tests and opt-in disposable PostgreSQL integration/migration databases. Fresh and synthetic legacy migration paths passed; the exact-local-schema clone is gated and was not run in M7. Browser E2E, accessibility interaction checks, Redis/Celery execution and container runtime require local infrastructure that was unavailable during this run. See [M7 execution record](milestones/M7.md) for exact counts and limitations. Do not interpret source inspection or mocked adapters as live-provider verification.

## M8 recurring-expense domain

`RecurringExpenseService` derives candidates deterministically from active expenses scoped to the authenticated owner. It normalizes merchant identity, compares transaction-date gaps against weekly/monthly/quarterly/yearly windows, requires at least three transactions, and enforces a configured amount spread tolerance. A bounded scan examines at most 5,000 rows over eight years. Persisted suggestions are idempotent by owner and recurrence pattern. Evidence is stored by expense ID and filtered again by owner/active status on reads. The API supports list/detect/confirm/dismiss/correct/deactivate; every mutation is audited. The feature never creates future expenses.

Paired M8 migrations add `recurring_expenses` and `recurring_expense_evidence` through `backend/migration_ops/m8_recurring_expenses.py`. Current supported heads are `ep_m8_recurring_fresh_202611` and `ep_m8_recurring_legacy_202611`. Disposable fresh and synthetic-legacy migration/API tests pass; the valuable local database was not accessed. A single synthetic recurrence-query index comparison is not enough to justify a migration, so no new query index was introduced.

M8 browser evidence used a synthetic SQLite fixture with headless Edge; it is not evidence of a PostgreSQL-backed browser stack, production Redis/Celery, real OCR/AI, WCAG conformance, or live deployment. M8 backend suite was 76 passed / 2 skipped. Docker engine, Redis and Celery were unavailable; see `docs/milestones/M8.md` and `docs/RELEASE_READINESS.md`.
