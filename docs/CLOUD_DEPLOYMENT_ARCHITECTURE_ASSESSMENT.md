# ExpensePilot Cloud Deployment Architecture Assessment

**Assessment date:** 2026-11-26  
**Scope:** Architecture and provider assessment only. No cloud account, project, database, bucket, queue, billing resource, or deployment was created. No application source, migration, environment, Docker, or deployment file was changed for this assessment.

## 1. Executive recommendation

Use Cloudflare Pages for the static React/Vite SPA, Google Cloud Run for the FastAPI HTTP API and Python processing workers, Neon PostgreSQL for managed Postgres, and private Cloudflare R2 for receipt objects. Keep the existing PostgreSQL-backed receipt/AI job state and Celery task behavior as the first deployment architecture. Evaluate Cloud Tasks later as a bounded delivery-adapter replacement; do not adopt Cloudflare Queues for OCR execution because Python, Tesseract and the current Celery tasks must still run on a Python-capable compute service.

This is a plausible low-cost **demonstration** arrangement, not an assured zero-cost or production-ready system. Neon Free has explicit per-project compute, storage, egress and observability limits; Cloud Run's free tier is shared across projects under a billing account and does not make outbound network, image storage/build, OCR CPU, or third-party AI costs free. R2 and Cloud Tasks list meaningful free allowances, but usage is metered. Production deployment with real financial records should wait for tested migrations, stable private storage, backups, alerting, least-privilege database roles, service-level objectives and recovery drills.

Two blockers must be addressed before any Cloud Run deployment:

1. `backend/app/run.py` uses `settings.port` (default 8000), not Cloud Run's injected `PORT`. `backend/Dockerfile` exposes 8000 and starts this runner. Cloud Run requires the ingress container to listen on the injected port. This is a small but required deployment compatibility change.
2. `backend/app/services/storage_service.py` writes to local disk and persists absolute paths. Cloud Run's container filesystem is ephemeral and consumes instance memory. Receipt persistence must move behind the existing storage protocol to private object storage before horizontally scaling or handling durable receipt records.

For the demonstration, start with a same-origin application/API domain if possible: `app.example.me` for Pages and `api.example.me` for Cloud Run are cross-origin but same-site. A `pages.dev` frontend and `run.app` API are cross-site; refresh cookies may require `SameSite=None; Secure`, and browser third-party-cookie restrictions can still interfere. The current credentialed CORS and double-submit CSRF behavior must be tested against the actual final origins. Do not loosen CSRF or cookies to make the deployment work.

## 2. Evidence labels and scope

- **Source verified:** observed in current repository source/configuration or the repository's current execution documentation.
- **Provider verified:** checked against official provider material linked below on the assessment date. Prices and quotas can change and must be rechecked before account creation.
- **Recommendation:** architectural judgment based on the evidence and existing task semantics.
- **Test required:** cannot be proven without a disposable provider environment, actual deployment, or explicit compatibility test.
- **Manual/external action:** requires the project owner or an account operator; none was performed here.

The working tree was already heavily modified and included important deployment and M8/M9 work. The assessment preserved that state. Git branch was `main`, HEAD was `85146c36ee88d9f9c18ee30a0854f739a7d7d030`; `git status --porcelain` reported 152 changed paths in this environment. No changes were staged. Docker Engine was unavailable to this session, so the `expensepilot-qa` Compose container/volume state could not be queried during this assessment. The prior local-infrastructure execution record reports the QA environment and volumes retained; this document did not operate Docker or touch those volumes.

No database URL was queried, no environment secret file was opened, and the valuable local database `expense_pilot` was not accessed.

## 3. Actual current architecture

### 3.1 Backend

**Source verified:** Backend is a Python 3.12 FastAPI service using SQLAlchemy 2 asynchronous sessions (`asyncpg` for Postgres), Pydantic settings, Alembic, PostgreSQL, Redis and Celery. HTTP routes are under `/api/v1`; route modules delegate to services and repositories where present. `backend/app/main.py` validates the current schema at startup, configures credentialed CORS from `FRONTEND_ORIGINS`, adds common security/request-ID behavior, and exposes live/ready health routes.

Authentication is application-managed. Access tokens are JWT bearer tokens; refresh tokens are rotating/revocable records delivered through an HttpOnly cookie. A separate readable CSRF cookie and configured request header protect refresh/logout. `backend/app/api/v1/endpoints/auth.py`, `backend/app/core/security.py`, `backend/app/models/security.py`, and `frontend/src/api/client.ts` are the main boundaries. CORS is credential-enabled and requires explicit origins for production.

Receipt upload currently validates before persistence, creates an owner-scoped receipt and durable processing state, and queues background work. `backend/app/services/receipt_service.py`, `receipt_validation.py`, `receipt_processing.py`, `receipt_extraction.py`, `services/ocr/*`, `models/receipt.py`, `api/v1/endpoints/receipts.py` and `workers/receipt_tasks.py` are relevant. The current OCR choice is local Tesseract, installed in `backend/Dockerfile`; Google Vision remains an optional adapter. Files are currently stored on local disk by `StorageService`.

AI implementations are replaceable through adapters in `backend/app/ai/providers/`; analysis is driven by `backend/app/services/ai_service.py` and `workers/ai_tasks.py`. Provider keys belong on the backend only. The current code supports `none`, OpenAI-compatible providers, and Groq. External LLM calls remain usage/billing-bearing even when the infrastructure hosting fits a free tier.

Workers use Celery with Redis, late acknowledgements, retries, task time limits, separate receipt/AI/maintenance queues, and Celery Beat. PostgreSQL receipt/AI records provide durable lifecycle state and outbox-style dispatch; delivery can repeat and handlers are expected to be idempotent. `backend/app/workers/celery_app.py`, `receipt_tasks.py`, `ai_tasks.py`, and `async_runner.py` contain these semantics. Beat dispatches pending work on a periodic interval; recurring expense detection exists, but its exact scheduler/financial automation behavior must remain distinct from creating expenses automatically.

Rate limits use Redis and production readiness depends on the configured rate-limit path. `backend/app/core/rate_limit.py` and `main.py` return unavailable responses when protection cannot be checked. Health readiness checks Postgres and Redis dependencies. Receipt data is owner-isolated and downloads use authenticated API routes; current absolute file paths are not returned to clients.

Currency work is deliberately conservative. M9 introduced currency-aware records/reports without claiming unknown historical currency. Existing migration handlers and documentation require preservation of the legacy records and make currency reconciliation a release concern. Do not seed or assign a default currency to historical financial rows as part of cloud migration.

### 3.2 Frontend

**Source verified:** React 19, TypeScript, Vite 8, Tailwind, React Router 7, Axios, TanStack Query and Recharts. The frontend builds to Vite `dist`; current `frontend/Dockerfile` installs from `package-lock.json`. `frontend/src/api/client.ts` defaults to relative `/api/v1`, sends cookies, holds access tokens in memory, supplies CSRF headers to refresh/logout, and retries one unauthorized request after refresh. Authentication bootstrap is in `frontend/src/auth/AuthContext.tsx`.

The current Nginx frontend config supplies `/api/` reverse proxy and SPA fallback, but Cloudflare Pages static hosting does not use that Nginx container. Pages has an SPA fallback for a project without top-level `404.html`; direct nested route behavior should nevertheless be verified on the deployed Pages project. Build settings are repository root `frontend`, command `npm ci` followed by `npm run build` (or Pages build command `npm run build` with root directory `frontend`), output `dist`. Public Vite settings include `VITE_API_BASE_URL`, `VITE_CSRF_COOKIE_NAME`, and `VITE_CSRF_HEADER_NAME`; never put secrets in `VITE_*` because values are embedded in browser assets.

The frontend has browser-based receipt, report/export, dashboard, AI and recurring-expense flows. The file upload/download and export paths require testing through the real API origin and final CORS/cookie policy. No server-side rendering or frontend application server is required by the current React/Vite code.

### 3.3 Infrastructure and repository configuration

**Source verified:** `docker-compose.yml` provides local PostgreSQL 16, authenticated persistent Redis, backend, Celery worker, Celery Beat, one-off migration service, and Nginx frontend. It uses separate Postgres runtime/migration roles, mounted secret files, private networks and named volumes for Postgres, Redis and receipt files. This is a local/single-host Compose topology, not a managed-cloud template. `backend/Dockerfile` installs Tesseract and runs as a non-root user. `frontend/Dockerfile` builds the SPA and serves it behind unprivileged Nginx. `ops/` includes local Compose setup, Redis configuration, Postgres role initialization, mock OpenAI endpoint and backup/recovery scripts/docs. `.github/workflows/ci.yml` runs backend/frontend checks and builds container images.

The current image's container filesystem and local `receipt_data` volume are not portable state for independent Cloud Run instances. Compose's networking, secrets, fixed frontend proxy trust, and service DNS are likewise local deployment assumptions. Do not copy Compose environment values or local credentials into Cloud Run.

### 3.4 Database and migration topology

**Source verified:** SQLAlchemy models use PostgreSQL-compatible types and async sessions; `async_database_url()` converts ordinary `postgresql://` URLs to `postgresql+asyncpg`. Alembic is explicitly split into legacy history (`backend/alembic`) and fresh history (`backend/alembic_fresh`), with paired forward revisions and migration operation helpers for the supported M1/M3/M4/M8/M9 schema path. The repository has a startup guard that accepts the recognized heads. Migration dispatch is implemented in `backend/migrate.py` and `backend/migration_ops/`.

The dual lineage is a compatibility arrangement for an established local revision and a corrected empty-database baseline, not a reason to stamp a hosted DB blindly. Before deployment, run exact empty and legacy-path migration tests on disposable Postgres, assert both lineage heads and inspect resulting schema/data. Verify Neon extension availability and permissions for every migration operation. Never import or clone the `expense_pilot` local database to Neon.

## 4. Recommended architecture

### 4.1 Proposal 1 — maximum reuse (recommended for first demonstration)

- **Cloudflare Pages:** static React app only. Cloudflare serves immutable assets; no Pages Function is needed for UI rendering.
- **Cloud Run API service:** existing FastAPI app, with `PORT` support, production settings, one or more instances, a capped maximum instance count, bounded SQLAlchemy pool, and Cloud Run service identity.
- **Neon Postgres:** application source of truth, using TLS, a serverless/pooler connection endpoint where appropriate, low per-instance pool sizing, and bounded maximum Cloud Run instances.
- **R2 Standard private bucket:** receipt bytes, with random opaque object keys and tenant/receipt metadata in Postgres. Download remains authorized by API after owner check; prefer authenticated streaming through API initially. A short-lived signed GET can be an optimization later, but a signed URL is a bearer capability and must have a very short expiry and never be logged.
- **Redis-compatible broker:** preserve current Celery deployment if provider behavior is validated. A Python worker runs the same image/task code in a Cloud Run worker pool, a Cloud Run job triggered by delivery, or another persistent Python-capable worker environment. Celery Beat runs as a single controlled scheduler. Do not assume a Cloud Run request service can host an idle daemon and reliably poll continuously while scaling to zero.
- **Secrets:** Google Secret Manager for Cloud Run DB, JWT, Redis and LLM secrets; R2 credentials injected only to API/worker identities. Pages receives public origin/config only.
- **Logging:** structured logs to Cloud Run stdout/Cloud Logging; request IDs carried across task/job boundaries without receipt or financial payloads.

Request flow: browser → Pages assets; browser API calls → Cloud Run API; API → Neon for auth/business/job state and R2 for receipt bytes; API commits durable job intent → Celery/Redis delivery → Python worker loads job/receipt metadata → R2 fetch → local Tesseract / AI provider adapter → Neon status/results → frontend polls owner-scoped status endpoint.

This maximizes reuse of verified local integration behavior and preserves task retry/idempotency semantics. The uncertain part is where to host long-lived Celery worker/Beat affordably and whether a managed Redis-compatible free service supports the broker's blocking operations, visibility behavior and pub/sub under the pinned Celery/Kombu client. Test that explicitly. A worker pool may have a minimum ongoing cost; Cloud Run Jobs are more naturally finite invocations but require a reliable dispatcher and per-task process lifecycle design.

### 4.2 Proposal 2 — managed/serverless task delivery, minimize always-on services

- Pages, Cloud Run API, Neon and R2 remain as above.
- Replace Celery broker delivery only after implementing a delivery adapter for Cloud Tasks (preferred over Cloudflare Queues if Python processing stays in Google Cloud). API/outbox dispatcher creates an authenticated Cloud Task to a private or IAM-protected Cloud Run worker endpoint using a dedicated service identity/OIDC token. Worker loads the PostgreSQL job by ID, locks/claims it, verifies owner/job state from the database, and invokes the same receipt/AI service logic. Cloud Tasks provides at-least-once HTTP delivery, configurable retries, queue rate limits and scheduled execution; task handlers must remain idempotent. PostgreSQL remains authoritative for lifecycle state, attempt count, lease/staleness recovery and final errors.
- Use Cloud Scheduler or a singleton scheduled Cloud Run job to perform the current Beat dispatch and recurring maintenance. Scheduler is not a drop-in replacement for Celery Beat: each schedule, overlap policy, retries and missed-run behavior must be made explicit.
- Cloud Tasks' documented HTTP target maximum handler timeout is 30 minutes, while the app's current Celery task hard time limit is 600 seconds; preserve that lower application timeout unless OCR benchmarks justify changing it.

This avoids a Redis broker and continuously running Celery worker for a small demonstration. It does not remove the need for Python execution, PostgreSQL job records, retries, lock/idempotency protections, monitoring, scheduled recovery and rate controls. It also adds a new GCP task adapter and means `Celery` tests no longer directly exercise deployed delivery behavior.

### 4.3 End-to-end data and security flows

```mermaid
flowchart LR
  B[Browser: React/Vite] -->|HTTPS static assets| P[Cloudflare Pages]
  B -->|HTTPS, bearer access token, refresh cookie + CSRF| API[Cloud Run FastAPI]
  API -->|TLS, bounded async pool| DB[(Neon PostgreSQL)]
  API -->|Private S3 API, server credentials| R2[(R2 private receipt bucket)]
  API -->|commit job/outbox row| DB
  API -->|enqueue receipt_id / analysis_id| Q{Delivery option}
  Q -->|Option 1: Celery protocol| REDIS[(Redis-compatible broker)]
  REDIS --> W[Cloud Run worker / Python worker service]
  Q -->|Option 2: authenticated task push| TASK[Cloud Tasks]
  TASK --> W
  W -->|claim/read/write state| DB
  W -->|fetch/retain private bytes| R2
  W --> OCR[Tesseract OCR]
  W --> LLM[Replaceable AI provider]
  W -->|persist result / failure / attempt| DB
  SCHED[Single scheduler: Beat or Cloud Scheduler] -->|dispatch due/outbox work| Q
  SM[Secret Manager] -. runtime secrets .-> API
  SM -. task/storage secrets .-> W
  OBS[Cloud Logging / alerts] -. sanitized telemetry .-> API
  OBS -. sanitized telemetry .-> W
```

**Receipt lifecycle:** validate and size-limit content before storage; persist object under non-guessable key; persist receipt and job/outbox transactionally; dispatch only after durable job intent; worker claim is idempotent; worker updates attempt/state/result in Postgres; authenticated owner-scoped API streams the private object. Cleanup is compensating and must not delete an object already associated with a committed receipt. Keep the database as truth if broker is unavailable and redispatch pending/stale work.

**AI lifecycle:** persist pending analysis/outbox state and selected provider/model metadata; deliver receipt/analysis ID only (not receipt OCR text in queue payload); worker verifies state and owner link; make external calls with bounded timeout and provider-specific budget; persist confidence, explanation, categorization, review recommendation and failure state. Never log raw OCR or LLM content.

**Recurring work:** maintain one scheduler. Scheduled detection/maintenance should create durable records/tasks with unique run identity and transaction-level idempotency. Avoid automatically creating financial expenses unless an explicit product flow and user confirmation exists.

**Backups/recovery:** use Neon supported restore/snapshot features only within the plan's limits; independently schedule encrypted Postgres logical backups to a separately controlled private bucket/account if a demonstrated recovery requirement calls for it. Back up receipt objects and metadata together, test restore consistency, and document retention. Neon Free has limited instant-restore history and one manual snapshot; that is not a complete independent backup plan.

## 5. Provider compatibility analysis

### 5.1 Cloudflare Pages

**Provider verified:** Pages supports a static build directory, default SPA handling for a project without a root `404.html`, and a Free plan with 500 builds/month, one concurrent build, 20-minute build timeout, 20,000 files/site and 25 MiB max per asset. Pages static assets have unlimited free requests as described in its routing docs; Pages Functions use Workers quotas. A Pages project supports up to 100 custom domains on Free. Sources: [Pages build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/), [SPA serving behavior](https://developers.cloudflare.com/pages/configuration/serving-pages/), [Pages limits](https://developers.cloudflare.com/pages/platform/limits/), [Pages Functions routing/pricing model](https://developers.cloudflare.com/pages/functions/routing/).

**Compatibility:** Current Vite frontend needs no SSR or Worker. Pages build should use root `frontend`, `npm run build`, output `dist`, Node version compatible with the lockfile/toolchain, and `VITE_API_BASE_URL=https://api.<domain>/api/v1` (or relative path only if same-origin proxy is arranged). `VITE_*` values are public build-time configuration. A root `_redirects` or `404.html` can change the default SPA behavior, so inspect the build output and test direct loads for `/dashboard`, `/expenses`, `/receipts`, `/reports` and refresh after login.

**CORS/auth:** Cross-origin API requests use `withCredentials`. Configure backend `FRONTEND_ORIGINS` to the exact Pages/custom HTTPS origin, never `*`. Cookie behavior is more difficult for `pages.dev` → `run.app` (different sites) than for `app.<owned-domain>` → `api.<owned-domain>`. Validate Secure, HttpOnly, SameSite, cookie domain/path, CSRF header and browser tracking protections with current browsers before considering it usable. Static Pages headers should not accidentally cache API/private responses (there is no Pages API proxy in this proposal).

**Assessment:** Static deployment itself requires no Workers and has no direct monthly price under stated request/build limits. Build minutes, file count, previews, bandwidth behavior and provider terms should be rechecked at setup; Pages does not solve backend routing or auth.

### 5.2 Google Cloud Run

**Provider verified:** Cloud Run supports custom Linux container images and injects `PORT`; the ingress process must listen on it. Default service request timeout is five minutes and can be configured up to 60 minutes. The documented HTTP/1 request limit is 32 MiB. Services scale to zero by default; minimum instances can avoid some cold starts but incur idle billing depending on billing mode. Current request-based free tier lists 2 million requests/month, 180,000 vCPU-seconds and 360,000 GiB-seconds (free amounts are region/plan/account subject to pricing terms); regional pricing and outbound networking can add charges. Sources: [runtime contract](https://docs.cloud.google.com/run/docs/container-contract), [Cloud Run pricing](https://cloud.google.com/run/pricing), [timeouts](https://docs.cloud.google.com/run/docs/configuring/request-timeout), [autoscaling](https://docs.cloud.google.com/run/docs/about-instance-autoscaling), [quotas](https://docs.cloud.google.com/run/quotas).

**Compatibility:** The Python 3.12 image is Linux-based, installs system Tesseract, runs non-root and has a container entrypoint compatible with environment-to-secret assembly. It can be hosted as a Cloud Run image, but not unchanged: `app.run` binds fixed configured host/port and does not read `PORT`; `EXPOSE 8000` is descriptive only, not fatal, but deployment port must match; Cloud Run sends SIGTERM and lifespan disposal should be exercised under shutdown. Use one Uvicorn process per instance initially and tune Cloud Run concurrency separately; `WEB_CONCURRENCY` defaults 1. Set explicit maximum instances in conjunction with DB pool capacity. Use DB connection timeout and pre-ping; ensure Neon wake/suspend latency is tolerated and retry policy is bounded.

**Uploads and object storage:** Cloud Run's request limit exceeds the app's 10 MiB max upload and frontend Nginx's 10 MiB cap, but verify multipart overhead and request-body streaming. Do not rely on writing uploaded receipt bytes to the container filesystem; its writable layer is in-memory, ephemeral and bounded indirectly by instance RAM. Stage only bounded temporary data and clean it up.

**Long jobs:** Do not run OCR inside the user HTTP request. A Cloud Run worker pool can continuously run worker processes but doesn't inherently scale to zero like a request service. Cloud Run Jobs are finite executions and can be invoked for a job, but replacing Celery delivery with a job runner requires dispatch/locking/retry semantics. Running Celery Beat indefinitely as a request service is not reliable; use one worker pool or external scheduler/trigger. Minimum instances and continuous workers may make the non-free cost floor non-zero.

**Operations/security:** Use service identity and Secret Manager access at runtime, not committed credentials. Backend can be public only if application auth/rate limits apply; task endpoint should be IAM-authenticated or use validated OIDC identity. Use Cloud Logging with restricted retention/access, sanitized fields and alerts. A GCP billing account/payment instrument may be required to use/continue beyond trial even when usage is expected to remain under free allowances; account eligibility and region-specific availability are an external-action check. Cloud Run free usage is not a guaranteed no-charge cap.

**Assessment:** Container compatibility is close but requires port handling, storage and worker deployment design. Cloud Run can host both API and Python worker containers, but free-tier suitability for a continuously active worker/Beat is weak/unverified.

### 5.3 Neon PostgreSQL

**Provider verified:** As of current Neon pricing/docs, Free is $0 with no credit card required and includes 100 projects, 100 CU-hours per project/month, 1 GB storage/project (20 GB total account), max 2 CU, scale-to-zero after five minutes, 5 GB public network transfer/project, one day of UI monitoring, 6-hour/1-GB instant restore history, and one manual snapshot. Paid Launch lists $0.106/CU-hour and $0.35/GB-month storage; actual usage can vary and spending notifications are paid-plan features. Sources: [Neon pricing](https://neon.com/pricing), [Neon plans and billing detail](https://neon.com/docs/introduction/plans), [Neon regions](https://neon.com/docs/introduction/regions), [connection pooling](https://neon.com/docs/connect/connection-pooling).

**Compatibility:** Neon speaks PostgreSQL and the existing SQLAlchemy asyncpg driver is potentially compatible over TLS. Use a connection string intended for backend/runtime access and test the exact pooled/unpooled endpoint with `asyncpg` and Alembic. Do not assume every Neon pooler mode works with every driver/transaction feature (including migrations and session-level settings). Keep migrations on a direct or provider-recommended migration endpoint and runtime on a connection-efficient endpoint. Use `sslmode=require` or provider-required TLS configuration. Exact provider and Postgres major version, collation, installed extensions, permissions, identity sequences, timezone behavior and advisory-lock use all require disposable project verification.

**Connection pressure:** `backend/app/db/session.py` creates an async engine with `pool_pre_ping=True` but no explicit pool bounds. Each Cloud Run process/instance can create a pool; worker processes add more connections. Serverless autoscaling multiplied by SQLAlchemy pool defaults can exhaust database connections and keep Neon compute awake. Set measured `pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle`/connect timeouts as suitable; cap service instances and worker concurrency; compare direct vs pooled endpoints. Treat SQLAlchemy pool plus Neon pooler limits as a capacity budget.

**Scale-to-zero:** five-minute compute suspension lowers idle cost, but first request after suspend can have latency. Long-lived pool connections, workers, monitoring, and cron calls may prevent idle periods. Do not use health probes or keep-alive loops that defeat intended suspension without an explicit reason.

**Migrations:** dual lineages are the highest compatibility risk. `backend/alembic/versions` and `backend/alembic_fresh/versions` have distinct heads; startup expects recognized heads. M9 currency work must preserve existing IDs/amounts and never assign unknown legacy currency. For an empty hosted demo, use the fresh lineage from empty. A database at the supported legacy head must advance through the legacy forward-only bridge. Test both from a clean disposable Neon-like Postgres instance and local disposable Postgres before any deployment. Do not stamp, branch, or merge histories just to bypass schema checks. Confirm that the deployed migration command runs once with migration credentials, before API rollout.

**Data durability:** Free plan's six-hour/1-GB instant restore and one manual snapshot are short-window safeguards, not a durable customer backup strategy, cross-region DR, or contractual SLA. Free UI logs are one day. Export encrypted off-provider backups, include object store backup/retention, and perform restore drills before real business data. Verify data retention/suspension/deletion policies in contract/account terms before signup; no promise of perpetual inactive data retention is assumed in this assessment.

**Region:** Choose a Neon region close to Cloud Run. Cloud Run has India regions (`asia-south1` Mumbai, `asia-south2` Delhi) in current region lists; Neon region list must be checked at project creation. Cross-provider region mismatch adds latency and public transfer; no private network transfer is available on Neon Free in current plan comparison. Do not place records in a region without reviewing privacy/data residency obligations.

**Assessment:** SQLAlchemy/Postgres compatibility is likely, not verified against a Neon project. Migration history, connection pool capacity, actual extensions and restore commitments are blockers for real records.

### 5.4 Cloudflare R2

**Provider verified:** R2 Standard lists 10 GB-month, 1M Class A and 10M Class B requests free monthly, with no egress charge. Paid Standard currently lists $0.015/GB-month, $4.50/million Class A and $0.36/million Class B. Infrequent Access has different fees and retrieval charges; the free allowance applies only to Standard. Account setup requires an R2 subscription/checkout flow; exact payment-method/billing enrollment requirements must be verified in the user's Cloudflare account (not accessed here). Sources: [R2 pricing](https://developers.cloudflare.com/r2/pricing/), [R2 getting started](https://developers.cloudflare.com/r2/get-started/), [R2 S3 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/).

**Compatibility:** R2 has an S3-compatible API, so a Python S3 SDK is a candidate implementation. `StorageService` provides a small `ReceiptStorage` protocol with save/delete/resolve-path; the interface is not sufficient as-is for remote objects because it returns filesystem `Path`, performs synchronous local I/O and stores path strings. Add provider-specific object key semantics and async/streaming methods while retaining a local adapter. Migrate callers including receipt upload cleanup, worker extraction, authenticated file response, delete/soft-delete and backup operations. Persist opaque object keys, not absolute local paths. Keep database metadata and object operations compensating/observable; Postgres and object storage do not share one transaction.

**Privacy and authorization:** Keep the bucket private and disable public `r2.dev` access. The safest initial access pattern is `GET /api/v1/receipts/{id}/file`: authenticate and verify owner in Postgres, then stream object from R2 with `Cache-Control: private, no-store` and `nosniff`. Presigned URLs are bearer permissions usable by whoever possesses the URL until expiry (provider supports 1 second to 7 days); if later used, use short expiry (e.g. tens of seconds), scope to a single object, avoid referrer/log leakage, and never put it in the database or telemetry. Signed URLs work through the S3 API endpoint, not arbitrary custom domains. Public receipt buckets are unacceptable.

**Object identity/lifecycle:** Use random non-user-derived keys (e.g. UUID), not original filenames. Keep validated MIME, size, SHA256, receipt ID, owner ID and object key in DB; enforce owner authorization before any R2 operation. Avoid embedding user IDs or merchant/receipt metadata in object keys. On soft deletion, define retention and eventual object purge explicitly; audit and preserve recoverability. Test duplicate-upload/idempotency flows, OCR retries, failed DB commit cleanup, worker cross-service access and orphan reconciliation.

**Encryption/backup:** Validate R2 provider encryption settings and account controls; use TLS and narrowly scoped API tokens. Object versioning/retention and independent backup behavior need an explicit policy and test; do not assume an object store bucket is a backup. No R2 credentials in Pages or browser bundle.

**Assessment:** Technically compatible after replacing filesystem assumptions; this is a storage implementation migration, not a config-only swap.

### 5.5 Redis and task processing decision

The existing task behavior is more than a queue: PostgreSQL owns pending/processing/completed/failed state, attempts, timestamps, stale-job recovery and outbox dispatch; Celery provides delivery, late ack/retries; Beat periodically dispatches receipt and AI work. Existing Docker integration testing has verified task execution, retry, duplicate delivery, job persistence, worker restart and Redis outage locally using a mocked AI provider. That evidence applies to the local Compose stack only.

#### Option 1: Keep Celery + Redis

- **Reuse:** Highest. Existing `celery_app.py`, `receipt_tasks.py`, `ai_tasks.py`, outbox rows and task tests remain the behavior reference.
- **Hosting:** Cloud Run Worker Pools support continuously running worker workloads, but do not assume they're free or scale-to-zero. An ordinary Cloud Run Service is request-driven; Celery worker is not an HTTP server. Cloud Run Jobs could execute finite worker invocations, but dispatch from Redis/outbox needs a new trigger design. Beat must be a singleton; deploy it separately or replace only its scheduler role after preserving dispatch behavior.
- **Redis:** Upstash Redis Free currently lists one DB, 250 MB, 500K commands/month, 10 GB monthly bandwidth and 10,000 ops/sec; pay-as-you-go currently lists $0.20/100K commands. Sources: [Upstash Redis pricing](https://upstash.com/pricing/redis), [Upstash Redis FAQ](https://upstash.com/docs/redis/help/faq). These are low-scale prototype quotas and are not a durability/SLA production offer. The free plan does not advertise encryption at rest or HA in the comparison. Test Celery/Kombu broker behavior for blocking list operations, Redis Pub/Sub and visibility timeout against the exact service/client versions. Repo local tests had to add Redis Pub/Sub channel ACL support (`ops/redis/entrypoint.sh`), which makes this test material.
- **Cost:** Redis may be $0 inside free quotas, but a continuous worker pool and Beat may exceed a zero-cost budget. Upstash PAYG begins charging when its free-plan status/quotas no longer apply or account is upgraded; model actual rules before selecting.
- **Reliability:** Keep DB-backed job state and reconcile queued messages; monitor oldest pending age, retry count, dead letter/final failures and Redis connectivity. Redis must not become the only durable state.

#### Option 2: Google Cloud Tasks (preferred managed-delivery candidate)

- **Reuse:** Retain Postgres job and outbox models plus processing service logic; replace `send_task`/Celery delivery boundary with a Cloud Tasks adapter and authenticated HTTP handler. API or outbox dispatcher creates a task with IDs only. Worker verifies GCP OIDC/service identity, claims row atomically, checks current status/attempt, processes once effectively (at-least-once delivery plus idempotency), and returns success only after persisted outcome is safe.
- **Capabilities:** Cloud Tasks supports retries/configurable queue rates, delayed task schedule, task naming/deduplication, HTTP target, and authenticated service-account OIDC to Cloud Run. HTTP target handler timeout is default 10 min, max 30 min. Pricing is first 1M billable operations/month free per billing account; then $0.40/million operations, chunked per 32 KB. Sources: [Cloud Tasks pricing](https://cloud.google.com/tasks/pricing), [HTTP target tasks](https://docs.cloud.google.com/tasks/docs/creating-http-target-tasks), [task creation and OIDC](https://docs.cloud.google.com/tasks/docs/create-tasks).
- **Not automatic equivalence:** Cloud Tasks deletes a task after successful response and delivers at least once; implement job-state locking, duplicate-safe processing, retryable-vs-terminal errors, max attempt policy, stale processing recovery and operator visibility. Queue state is not a substitute for existing job tables. Recurring schedules/Beat require Cloud Scheduler or another singleton scheduler. Cloud Tasks maximum handler duration is shorter than Cloud Run's max and long AI/OCR actions must fit or be subdivided.
- **Cost/risk:** Strong fit for serverless bursts and low request volume. GCP billing/account prerequisites still apply; possible external network, Cloud Run worker CPU, scheduler, artifact storage and logging costs remain. Failure handling and push authentication must be tested under actual IAM before removing Celery.

#### Option 3: Cloudflare Queues

- **Reuse:** Low for execution, moderate for delivery. Queue producer/consumer code would be new and lives in Workers (JavaScript/TypeScript/WASM runtime). It cannot directly execute current Python Celery task or installed system Tesseract workload. A Worker can send an authenticated request to a Cloud Run Python worker, but that creates a second queue-to-HTTP handoff and requires secure service authentication, ack semantics and idempotency.
- **Pricing/limits:** Workers Free currently includes 10,000 Queue operations/day; Workers Paid includes 1M operations/month then $0.40/million, 4-day default message retention configurable to 14 days, and no bandwidth/egress charge. Operation counted per message read/write/delete per 64 KB chunk; retries/DLQ writes add operations. Queue max message size is 128 KB, default 3 retries (configurable up to 100), and retention on Free is non-configurable 24 hours. Sources: [Queues pricing](https://developers.cloudflare.com/queues/platform/pricing/), [retry behavior](https://developers.cloudflare.com/queues/configuration/batching-retries/), [limits](https://developers.cloudflare.com/queues/platform/limits/).
- **Recommendation:** Do not choose for the first deployment. It introduces Worker code, queue payload/schema and cross-cloud authentication while still requiring Cloud Run compute for OCR. Revisit if Cloudflare edge integration, volume, or latency justifies a dedicated adapter and the Python task API has been formalized.

**Decision:** Keep Celery + Redis for initial compatibility proof if a cheap and compatible Redis + worker hosting arrangement is found. If continuous worker hosting breaks the zero-cost objective, implement Cloud Tasks as a new delivery adapter while keeping database job semantics and processing functions. Do not switch to Cloudflare Queues for cost alone. Benchmark cost and operational risk in a disposable environment before selecting.

## 6. Free tier and cost comparison

### 6.1 Current official allowances (checked 2026-11-26)

| Provider/service | Current published free allowance / price evidence | Important constraints and billing risk |
|---|---|---|
| Cloudflare Pages | Static site, unlimited free static requests in routing docs; 500 builds/month, 1 concurrent, 20 min, 20k files, 25 MiB/file, up to 100 custom domains on Free. | Pages Functions consume Workers quotas; not needed for the proposed SPA. Build/deployment retention and limits apply. |
| Cloud Run, request billed | 2M requests/month, 180k vCPU-seconds and 360k GiB-seconds free listed in pricing. | Aggregated by billing account, regional prices differ; outbound networking, Artifact Registry/build, logs and worker pool/continuous capacity may charge. A billing account is needed; free allowance is not a hard spend cap. |
| Neon Free | $0/no card; 100 CU-hours/project/month, 1 GB/project (20 GB account), up to 2 CU, 5 GB public transfer, scale-to-zero 5 min, 1 day UI logs, 6-hour instant restore and one manual snapshot. | No SLA; Free usage cap and sleep impact. At overage/suspension policy, verify current dashboard terms; never assume seamless paid overage. Backups too limited for real financial records. |
| Neon Launch (reference) | $0.106/CU-hour and $0.35/GB-month; Neon website advertises typical $15/month for intermittent 1 GB load. | Usage-based; storage, compute, branches and public transfer add. Not a cap. |
| R2 Standard | 10 GB-month, 1M Class A, 10M Class B/month; no egress fees. | Standard beyond quota: $0.015/GB-month, $4.50/M Class A, $0.36/M Class B. Infrequent Access retrieval charged and no free allowance. Account checkout/billing setup; payment requirement must be checked. |
| Upstash Redis Free | One DB, 250 MB, 500K commands/month, 10 GB monthly bandwidth (current pricing page). | Free tier has strict limits and no listed production HA/SLA; exact Celery protocol compatibility unverified. |
| Upstash Redis PAYG | $0.20/100K commands; storage first 1 GB and bandwidth rules on current pricing page. | Billing based on commands, storage and bandwidth; semantics/tiers can change. |
| Cloud Tasks | First 1M billable operations/month free/account; then $0.40/M. | GCP billing and network/worker costs remain. Task payload operations count by 32 KB; retries/delivery operations count. |
| Cloudflare Queues | Free 10K operations/day; paid 1M/month then $0.40/M; free retention 24h, paid default 4d up to 14d. | Three operations per successfully processed small message (write/read/delete), plus retry/DLQ; requires Worker consumer, not Python task execution. |
| Google Secret Manager | 6 active versions and 10K accesses/month free/account. | Additional active versions/access operations billed; relevant when frequently fetching secrets. |

Sources and details: [Pages limits](https://developers.cloudflare.com/pages/platform/limits/), [Pages static/function routing](https://developers.cloudflare.com/pages/functions/routing/), [Cloud Run pricing](https://cloud.google.com/run/pricing), [Google Cloud Free Tier](https://docs.cloud.google.com/free/docs/free-cloud-features), [Neon plans](https://neon.com/docs/introduction/plans), [Neon pricing](https://neon.com/pricing), [R2 pricing](https://developers.cloudflare.com/r2/pricing/), [Upstash pricing](https://upstash.com/pricing/redis), [Cloud Tasks pricing](https://cloud.google.com/tasks/pricing), [Queues pricing](https://developers.cloudflare.com/queues/platform/pricing/), [Secret Manager pricing](https://cloud.google.com/secret-manager/pricing).

INR conversions below use a rounded planning rate of **US$1 ≈ ₹93** based on a November 25, 2026 reference-rate report; exchange fees/tax and provider billing conversion are excluded. Recheck at budgeting time. [USD/INR reference history](https://payerpay.io/currency-converter/usd-to-inr-rate/history/2026-11).

### 6.2 Planning estimates (not quotes)

These are envelopes for architecture planning, not provider price guarantees. They assume one region, no high availability, low traffic, no paid LLM/OCR API, no custom domain purchase, no tax, and no support contract. GCP egress/build/logging, overage behavior and continuous worker cost are not fully modeled without measured load and an account calculator. Cloud budgets/alerts are not spend caps.

| Scenario | Assumed use | Plausible monthly infrastructure envelope | What can move it above zero |
|---|---|---:|---|
| Very small personal demonstration | Static Pages; a few users; <1 GB DB; intermittent DB activity under 100 CU-hours; modest R2 bytes/requests under free quota; Cloud Tasks under 1M ops or Upstash under Free; Cloud Run API within free compute/request allowances; no always-on worker. | **$0–$5 (₹0–₹465)** | GCP billing/network/build/log charges; repeated OCR CPU; continuous worker/Beat; provider overages, storage, logs or AI API. Zero is achievable in a narrow usage pattern but not guaranteed. |
| Moderate public demonstration | 10–100 testers, intermittent uploads, 2–10 GB receipts or DB/network usage, hundreds/thousands of OCR/AI jobs, bounded serverless worker invocations; one scheduler. | **$5–$40 (₹465–₹3,720)** | Neon Launch compute/storage/egress; Cloud Run usage outside free allowance; task delivery; R2 overages; log volume; LLM tokens. If a continuous worker is required, estimate separately and expect a persistent floor. |
| Small real-business pilot | 5–20 businesses, recurring daily use, private receipts retained, routine OCR/AI and exports, production backups/monitoring, managed worker and support expectations. | **$30–$200+ (₹2,790–₹18,600+)** | Neon paid usage and retention, Cloud Run worker baseline/compute/network, Redis HA/production plan, monitoring, independent encrypted backups, LLM usage, support/SLA, compliance. This is not a production quote; requirements could make it substantially higher. |

To improve the estimates before approval, collect monthly request counts, average/peak CPU per OCR, receipt average size/retention, Postgres active compute hours, DB transfer, worker concurrency, retry rates, log volume and AI token usage. Run representative synthetic load only in disposable cloud resources after the owner approves account setup and a billing guardrail.

## 7. Security and data handling

- **No secret exposure:** Store DB URLs, JWT signing secret, Redis credentials, AI provider keys, and R2 access key/secret in Secret Manager or an equivalent provider secret store. Bind each secret to only the API or worker service identity that needs it. Rotate, audit access and avoid logging resolved values. Pages build variables must be public-only.
- **Database:** Restrict network access with TLS and provider connection controls. Use separate least-privilege runtime and migration roles. API runtime gets only necessary DML; migration identity receives DDL only for one-off migration execution. Bound pools and max instances. Do not run application startup migrations.
- **Task authentication:** Make task handlers private/IAM authenticated or require signed OIDC identity from Cloud Tasks; do not trust caller-supplied `X-CloudTasks-*` headers. Task payload carries IDs only. Validate signature/audience and rely on database state/idempotency, not queue headers, as truth.
- **Application authentication:** Keep short-lived access JWT, rotating/revocable refresh token, Secure HttpOnly cookie, CSRF double submit, refresh-family revocation and logout behavior. Test browser support and behavior on final public domains. Don't put refresh or access tokens in localStorage. Do not enable wildcard credentialed CORS.
- **Domain-origin cookie issue:** `pages.dev`/`run.app` are different registrable sites; refresh is cross-site and susceptible to third-party-cookie blocking even if SameSite=None/Secure is configured. Prefer controlled custom domains on the same registrable domain for browser app/API. A same-site subdomain arrangement still requires explicit CORS, cookie-host/domain and CSRF origin checks.
- **Receipts:** Private R2 bucket only, unique opaque object keys, file signature/type/size validation, authenticated user ownership check before object read, short private streaming response, `nosniff`, no public URLs. Avoid signed URL logging, analytics and referrer leakage. Keep object lifecycle and soft-delete policy explicit.
- **Rate limits:** Current Redis-backed rate limiting should stay enabled on auth, uploads and AI. If Redis becomes unavailable, the current API fails closed with 503 for protected paths; verify that is the chosen availability/security tradeoff and make alerting operational. Ensure Cloud Run trusted proxy settings use a correct, platform-supported trusted-proxy strategy; do not trust arbitrary `X-Forwarded-For` or fixed Compose IPs.
- **Logging/privacy:** Restrict Cloud Logging access and retention; redact email/financial identifiers where possible, never receipt OCR, file contents, bearer/refresh tokens, prompts, provider response bodies or secrets. Ensure request logs don't retain full URLs with signed query parameters.
- **Network and region:** API is expected to be publicly reachable for browser users while database/storage are not public. Select Cloud Run and Neon regions for latency and data residency. India residency is not guaranteed merely by selecting a nearby region across providers; review applicable law/contracts before real financial data.
- **Backups:** Encrypt independent database backup and object recovery copies, test restores, define retention, restrict key access, and track backup completion. Free-tier restore/monitoring is insufficient for an assumed business-grade RPO/RTO.
- **Demonstration data:** Label environment as demo, prohibit real bank/receipt data, use synthetic user/expense/receipt data, restrict access where possible, and set scheduled retention/deletion. Free accounts generally offer no production SLO; no financial record should be promised durable/available under these conditions.

## 8. Domain strategy

### Initial address

Cloudflare Pages assigns a `<project>.pages.dev` address and Cloud Run a service `run.app` address. This can validate API reachability, but the cross-site refresh cookie is a material browser compatibility risk. Use it only for non-sensitive synthetic demonstrations and complete real-browser cookie tests on current Chromium, Firefox and Safari-like privacy settings before relying on authentication.

### Preferred custom-domain layout

After owner purchases/controls a domain (e.g. `.me` or `.tech`), configure:

- `app.example.me` → Pages custom domain.
- `api.example.me` → Cloud Run custom domain or a controlled reverse proxy/custom hostname mapping.
- Optional `www.example.me` redirect to `app.example.me`.

These are different origins (thus exact credentialed CORS still applies), but ordinarily share a registrable site, allowing `SameSite=Lax` cookies to remain first-party/site-context. Keep refresh cookie host-only for `api.example.me` unless there is a documented need for a broader domain cookie. Cookie Domain should not be set to a public suffix or broad parent without reason. Verify DNS, Cloudflare proxying compatibility with Cloud Run endpoint, TLS issuance, forwarded scheme and secure cookie behavior. Pages custom domains/HTTPS are supported by provider; domain purchase/renewal is not included in infra cost.

Using one origin such as `app.example.me/api/*` as a proxy to Cloud Run can simplify cookies/CORS but introduces a Worker/Functions or other proxy, Workers quotas, upload limits, task authentication and request streaming considerations. Do not add this proxy by default. The app/API subdomain model is lower complexity once browser cookie checks pass.

## 9. Phased deployment migration roadmap

No phase below is authorized for implementation by this assessment. Owner approval is required before creating external resources or enabling billing. Each schema migration must be rehearsed only against disposable databases and follow the repository's forward-only dual-lineage policy.

| Phase | Changes/files expected | Dependencies and risk | Tests / exit criteria | Manual owner action | Free-tier outlook |
|---|---|---|---|---|---|
| **0. Architecture approval** | Approve this document; decide hosting option for Celery/worker, public demo domain, region, persistence and data class. No code. | Risk is choosing a route before cost/data constraints are clear. | Review provider terms, domain/cookie topology, task semantics, RPO/RTO and estimate assumptions; record decisions. | Choose public demo vs real-data pilot and authorize account creation/billing controls later. | No cost. |
| **1. Storage abstraction and R2 compatibility** | `backend/app/services/storage_service.py`, receipt service/processing/API/file endpoints, config/settings, dependency manifest, tests/docs. Add S3-compatible adapter; retain local adapter; persist object key rather than absolute path using a forward schema migration only if required. | Object DB/filesystem operations are not atomic; path-to-key conversion must not guess or touch local DB. Worker must access same object. | Contract tests for local + S3-compatible fake; integration test private upload/read/delete/retry/cleanup/owner isolation; object orphan reconciler; test R2-compatible endpoint against disposable bucket after authorization. | Create bucket/API token only after explicit authorization; configure private bucket and token scopes. | R2 likely $0 at <10 GB and request quotas; billing enrollment may still be required. |
| **2. Database and Neon compatibility** | DB settings/pool config, `backend/app/db/session.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/migrate.py`, `backend/migration_ops/*`, dual lineage revisions/tests/docs. | Highest data risk: dual migration head recognition, M9 currency semantics and PG extension/permissions. Do not copy local data or stamp. | Fresh empty and supported legacy schema tests against disposable Postgres and disposable Neon project; compare catalog/schema and synthetic IDs/ownership/unknown currency before/after; verify SSL, pooler and concurrent connections; exercise restore. | Select region/plan and create isolated throwaway project only after approval. | Free can fit demo if storage/transfer/compute caps fit; no suitable SLA/DR for real business data. |
| **3. Background processing architecture** | Either Celery infra/settings (`workers/*`, requirements, deployment config) or a delivery adapter/HTTP worker handler and task auth (`backend/app/workers/*`, API, job models/services, scheduler configuration). Preserve DB job state. | Changing delivery can lose retries, schedule intervals, idempotency, ownership, stale-job recovery. Must model recurring scheduler too. | Duplicate/out-of-order delivery; retry limits; OIDC rejection; worker crash/restart; Redis outage/Cloud Tasks outage; delayed work; load/cost; job status/failure visibility. Compare deployed behavior against current local tests. | Choose Celery hosting/Redis provider or approve GCP Tasks configuration after comparison. | Cloud Tasks free allowance good for low volume; always-on worker/Beat may exceed zero-cost. Cloudflare Queues adds runtime handoff and isn't a Python runtime. |
| **4. Cloud Run backend configuration** | `backend/app/run.py`, `backend/app/core/settings.py`, Dockerfile/entrypoint, health/startup, logging/proxy, deployment descriptors/docs. | Port mismatch, SIGTERM cleanup, DB pool explosion, health checks that prevent scale-to-zero, temporary disk, request and upload caps. | Image build; run with injected `PORT`; startup/shutdown; health/readiness; scale-to-zero/wake; DB concurrency limit; max-instance cap; upload size; auth/CORS/cookies; secrets unavailable behavior; worker separate runtime. | Create GCP project, enable APIs, select region, create service accounts/Secret Manager entries; only after approval. | API request free tier may cover tiny demo; build/network/secrets/worker charges possible. |
| **5. Cloudflare Pages frontend configuration** | Usually Pages project settings only; possibly `frontend/_redirects`, `_headers`, build scripts/docs if needed. | Wrong root/output, Vite secrets, SPA fallback, stale deployments; cross-origin auth and API URL errors. | Locked `npm ci`, lint, TS, production build; deploy preview direct route refresh; API base URL; upload/download/export; browser refresh/CSRF. | Connect repository to Pages and set public Vite variables after approval. | Static Pages likely $0 under published limits. |
| **6. Secrets, domain, TLS and CORS** | Env docs/example names, CORS/cookie settings, Secret Manager binding/IAM, optional custom domain/proxy config. No secret material committed. | Pages/run.app cross-site cookie failure; mismatched `FRONTEND_ORIGINS`; CSRF trust mistakes; leaked credentials. | Browser auth tests through actual domains for registration, login, reload refresh, CSRF fail/pass, token expiry, logout/revocation; verify TLS, HSTS, CORS preflight and origin rejection. Inspect bundles/logs for secret absence. | Register domain; configure DNS, GCP domain mapping or proxy, TLS, billing and secret values in consoles. | Domain registration is paid; Secret Manager has a small free allowance but Cloud Run/GCP billing still applies. |
| **7. Backup, monitoring and security validation** | Backup/restore scripts/docs, alert policies, lifecycle rules, operational runbooks, least-privilege role SQL/migration scripts, observability settings. | Free plan restore windows too short; logs/metrics may incur costs; backups can miss objects or leak data. | Restore Postgres + R2 to isolated targets; compare counts/checksums; simulate queue outage, DB outage, credential rotation, disk/quota alert; verify alert delivery; security review and dependency scan. | Configure encrypted off-provider backup target, retention, alert destination and acceptable RPO/RTO. | Free-tier may cover light volumes but not adequate redundancy/monitoring guarantees. |
| **8. Controlled deployment and rollback** | Release manifest/pipeline workflow, deployment docs/runbooks, versioned image release; any deployment wiring only after code approved. | Migration rollback is forward-only; old image/schema mismatch; mixed service revisions; bill shock. | Restore rehearsal, deploy synthetic canary, smoke/E2E tests, worker job flow, migrations on disposable then intended DB, rollback to prior app image against current schema, cost alerts and logs. | Explicitly approve production DB target, migration, cutover, public release and billing. | Pilot is likely paid and has no zero-cost guarantee. |

## 10. Risks and mitigations

| Risk | Severity | Mitigation / evidence required |
|---|---|---|
| User session fails cross-site on `pages.dev`/`run.app` | High | Prefer same-site owned custom domain; test real browsers; keep CSRF and cookie protections. |
| Receipts lost on Cloud Run instance restart or split between API/worker | Critical | R2/private object adapter before cloud upload; retain local adapter for development; cross-service object tests and restore drill. |
| Migration applies to wrong lineage or mutates historical semantics/currency | Critical | Disposable fresh + legacy tests, exact revision catalog comparison, approved target check, backup; no stamping or currency inference. |
| Neon connection exhaustion or expensive compute kept awake | High | Pooled endpoint evaluation, explicit SQLAlchemy pool limits, Cloud Run instance caps, worker concurrency budget; monitor connections/compute. |
| Worker/Beat cannot scale to zero or exceeds free tier | High | Measure continuous execution cost; compare Cloud Tasks; maintain DB outbox and idempotent dispatch. Do not use web request process as daemon. |
| Cloud Tasks/Queues duplicate or exhaust retries without visible result | High | DB state remains canonical; idempotency key/lock, max attempts, stale processing recovery, DLQ/failed state and alerting. |
| Free tier is mistaken for free durable production | High | Label deployment demo-only; do not use real financial data; set budgets/alerts and define hard stop; pick paid plan for real users. |
| Public receipt link or signed link leaks financial data | Critical | Private bucket, authenticated owner check, API streaming first, short TTL for any signed link, no URL logging. |
| Cloud Run public ingress bypasses application controls | High | Keep app auth, rate limits, restrictive CORS, input/file validation; task endpoint IAM-authenticated. CORS is not access control. |
| Secret copied into Pages variable or build artifact | Critical | Backend-only Secret Manager; audit built assets; separate public Vite configuration. |
| Unsupported data location or inadequate legal posture | High | Choose regional placement after legal/data-residency review; use synthetic data until done. |
| Costs from egress, observability, AI or active worker exceed estimate | Medium/High | Measure load, inspect current official calculator/terms, budgets/alerts, hard max instances and quota tests, no paid provider calls by default. |
| Provider free policy/limits change or resource suspension | Medium | Revalidate before signup/deploy, export backups, resource inventory, documented exit path. |

## 11. Final architecture recommendation

1. **Frontend:** Cloudflare Pages static hosting, no Workers initially. Treat `pages.dev` as a temporary synthetic-data demo URL only.
2. **HTTP API:** Cloud Run using the existing backend image after fixing dynamic port binding, configuring bounded concurrency/pooling, private secrets, health checks and Cloud Run-aware proxy trust.
3. **Database:** Neon PostgreSQL is technically plausible, pending exact asyncpg, TLS, connection pool, extension/permissions and both migration-lineage tests. Choose same/nearby region and a backup plan that exceeds Free plan guarantees before real records.
4. **Receipt storage:** R2 Standard private bucket after implementing a real object-storage adapter and preserving the existing local adapter. Authenticated API streaming is the first access path; do not serve public receipt objects.
5. **Processing:** Preserve Celery and DB-backed job lifecycle until an equivalent Cloud Tasks adapter is demonstrated. For a near-zero-cost demonstration, compare measured Cloud Tasks + finite Cloud Run worker invocations against the cost and protocol constraints of Redis + continuously running workers. Cloudflare Queues is not recommended for the initial Python OCR system.
6. **Identity/domain:** Use a custom same-site frontend/API domain before relying on cookie refresh; exact CORS origins, Secure HttpOnly cookie and CSRF checks remain required.
7. **Release posture:** Do not label the stack production-ready. Free tiers are suitable only for bounded synthetic demos without availability/durability commitments. A real-business pilot needs explicit paid budget, backups, monitoring, security review, data handling policy and tested restore/rollback.

## 12. Outstanding decisions and manual actions before deployment

No cloud resources were created and no account credentials were requested. Before any deployment, the project owner must decide and explicitly authorize:

1. Synthetic public demo vs real business pilot; permitted data type and retention.
2. Whether to retain Celery+Redis or fund implementation/testing of a Cloud Tasks delivery adapter; identify where the Python worker and single scheduler run.
3. Region for Cloud Run and Neon; confirm Neon offers an acceptable near-region and review data residency.
4. Domain ownership and whether to buy/attach `.me`/`.tech` custom domain before browser auth validation.
5. Monthly budget ceiling, GCP billing account/payment requirement, Cloudflare R2 billing activation requirement, cost alerts and hard operational stop policy.
6. Neon plan and independent backup/restore target; target RPO/RTO and retention.
7. R2 bucket policy, object retention/deletion behavior, and whether receipt delivery uses API streaming or later short-lived URLs.
8. Whether Google Cloud Secret Manager and workload identities are approved for secrets; any Cloudflare deployment integration permissions.
9. Whether OCR/AI providers may receive customer receipt text; provider region, privacy terms and per-user usage budget.
10. Formal approval of a disposable cloud compatibility environment before any vendor resource is provisioned.

Required pre-deployment gates are: (a) pass disposable migration paths from empty and supported legacy schema with currency preserved as unknown where unknown; (b) storage adapter contract and end-to-end R2 private receipt test; (c) real-browser auth/cookie/CSRF tests on final domain; (d) worker retry/idempotency/outage/restart tests on selected delivery system; (e) budget and alert setup; (f) encrypted DB+object backup and restore drill; (g) documented rollback and deployment approval. The assessment alone does not satisfy these gates.

## References checked

Provider documentation current at assessment date; recheck all plan terms before action.

- Cloudflare: [Pages build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/), [Pages SPA serving](https://developers.cloudflare.com/pages/configuration/serving-pages/), [Pages limits](https://developers.cloudflare.com/pages/platform/limits/), [Pages Functions/static routing](https://developers.cloudflare.com/pages/functions/routing/), [R2 pricing](https://developers.cloudflare.com/r2/pricing/), [R2 setup](https://developers.cloudflare.com/r2/get-started/), [R2 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/), [Queues pricing](https://developers.cloudflare.com/queues/platform/pricing/), [Queues retries and delays](https://developers.cloudflare.com/queues/configuration/batching-retries/), [Queues limits](https://developers.cloudflare.com/queues/platform/limits/).
- Google Cloud: [Cloud Run pricing](https://cloud.google.com/run/pricing), [Free Tier](https://docs.cloud.google.com/free/docs/free-cloud-features), [container runtime contract](https://docs.cloud.google.com/run/docs/container-contract), [request timeout](https://docs.cloud.google.com/run/docs/configuring/request-timeout), [autoscaling](https://docs.cloud.google.com/run/docs/about-instance-autoscaling), [quotas](https://docs.cloud.google.com/run/quotas), [Cloud Tasks pricing](https://cloud.google.com/tasks/pricing), [HTTP task targets](https://docs.cloud.google.com/tasks/docs/creating-http-target-tasks), [Cloud Tasks OIDC](https://docs.cloud.google.com/tasks/docs/create-tasks), [Secret Manager pricing](https://cloud.google.com/secret-manager/pricing).
- Neon: [pricing](https://neon.com/pricing), [plans and billing](https://neon.com/docs/introduction/plans), [connection pooling](https://neon.com/docs/connect/connection-pooling), [regions](https://neon.com/docs/introduction/regions).
- Upstash: [Redis pricing](https://upstash.com/pricing/redis), [Redis FAQ](https://upstash.com/docs/redis/help/faq).
- Currency planning reference only: [USD/INR November 2026 history](https://payerpay.io/currency-converter/usd-to-inr-rate/history/2026-11).
