# Production Readiness Sprint — 2026-11-25

**Status: PARTIALLY COMPLETE.** Currency correctness and migration/role behavior are implemented and tested on disposable PostgreSQL. Docker images build. The initial 2026-11-25 Compose attempt failed because file-backed secrets were absent; the 2026-11-26 follow-up below verifies the corrected local stack. No deployment or valuable local database access occurred.

## Final local infrastructure follow-up — 2026-11-26

This follow-up supersedes the earlier “live Compose / Redis / Celery not verified” statement below for the isolated expensepilot-qa stack only. It does not establish production readiness.

Run **.\ops\setup-local-compose.ps1** from the repository root in PowerShell. It copies **.env.production.example** to **.env.production** only when absent, creates missing random local bootstrap/runtime/migration/Redis/JWT secret files under **.secrets/**, preserves every existing file, rejects **POSTGRES_DB=expense_pilot**, validates non-empty secret paths, checks Git ignore rules, and never prints secret contents. In this run, the .secrets directory/files and local env file were verified ACL-restricted to the current Windows user.

For a new local stack, run these commands from the repository root:

    .\ops\setup-local-compose.ps1
    docker compose -p expensepilot-qa --env-file .env.production up -d postgres redis
    docker compose -p expensepilot-qa --env-file .env.production --profile ops up -d --build migrate
    docker compose -p expensepilot-qa --env-file .env.production up -d --build backend celery_worker celery_beat frontend

Never use down -v, attach the QA Compose project to expense_pilot, or copy local secret files into Git.

### Root causes and corrections

- The previous attempt lacked .env.production and all five Compose secret source files. APP_ENV_FILE resolves to .env.production, so using the example file only for Compose interpolation did not satisfy the service env_file requirement. The setup script now supplies the ignored local files.
- Redis authenticated health checks passed after its password file existed. Celery then failed with “No permissions to access a channel”: the ACL allowed keys but not Redis Pub/Sub channels. **ops/redis/entrypoint.sh** adds Redis 7 channel pattern **&*** while retaining password authentication.
- The first migration container inherited the host-side REDIS_PASSWORD_FILE path but did not mount that secret. **docker-compose.yml** now explicitly empties that optional setting for migrate. The successful one-shot migration reached **ep_m9_currency_fresh_202611**.
- The worker healthcheck now runs through **app.container_entrypoint** so it loads mounted JWT/Redis secrets.
- Receipt tasks exposed reuse of asyncpg connections across the fresh event loops created for Celery sync wrappers. **backend/app/workers/async_runner.py** disposes the async engine after each task; **backend/tests/test_worker_async_runner.py** covers consecutive runs.
- The frontend port was configured but unreachable because its only network used internal: true. Docker documents that internal networks have no connection to host interfaces, matching the observed empty gateway and failed host request. Compose ingress is now a normal bridge; only the frontend publishes a port, bound to loopback by default.

### Live evidence

- PostgreSQL 16, Redis 7, backend, frontend, Beat, and the rebuilt fixed worker reached healthy/running states. Frontend host readiness returned HTTP 200 and reported PostgreSQL and Redis healthy.
- Fresh migration completed at **ep_m9_currency_fresh_202611**. Prior disposable migration tests cover the supported legacy lineage. No migration file changed in this follow-up.
- A synthetic account and expense were created. A distinct valid PNG was processed by local Tesseract: status review_required, one processing attempt, provider and version recorded. Authenticated private retrieval returned the file with private/no-store headers; an unauthenticated caller and another user were denied.
- The same file remained accessible after backend restart and recreation. Backend and worker used the same **expensepilot-qa_receipt_data** volume.
- Duplicate delivery left a terminal receipt’s status and attempts unchanged. A synthetic missing-path failure produced failed:retrying:1; the retry endpoint requeued it, and after restoring the file path it completed as review_required:completed:1.
- A real AI task ran through Redis/Celery to a local OpenAI-compatible mock endpoint. The worker stored status completed, provider openai, confidence 88, and the fixture signal. A separate no-provider task returned unavailable. No external or paid provider was called; deterministic adapter behavior is also covered by backend AI tests.
- The deterministic HTTP fixture is **ops/qa_mock_openai_server.py**. It was copied only into the backend container for the test, then stopped; its temporary AI-only worker container is stopped and retained. The normal fixed QA worker is running again.
- Redis and PostgreSQL outage probes each returned HTTP 503 from readiness and recovered to HTTP 200 after restart. Redis restart preserved the volume and Celery reconnected.
- A 50,129-byte custom-format DB backup passed pg_restore --list and restored to a separate disposable DB. Source/restored users:expenses:receipts counts matched 3:2:4; representative synthetic value counts matched 1:2:1. Receipt backup and off-host retention remain untested.

The live frontend was temporarily attached to dedicated bridge **expensepilot-qa-hostport-probe** to verify the existing container host binding without recreating it. This did not delete containers or volumes. The backend was recreated as explicitly requested, retaining its receipt volume. The initial failed migration job and original stopped worker container remain for inspection; all QA volumes and the restored DB are retained.

### Regression and release status

- Backend suite scoped to **backend/tests**: **61 passed, 25 skipped** in 46.26 seconds. PostgreSQL-specific tests skipped because EXPENSEPILOT_TEST_ADMIN_URL was unset in this shell; this run did not use expense_pilot. A root pytest discovery attempt hit 32 pre-existing permission-protected pytest-cache-files-* directories. They were not cleaned; collection succeeded when scoped to tests.
- Earlier sprint evidence remains: PostgreSQL-enabled full suite **83 passed, 2 skipped**; frontend lint, TypeScript, pip check, and production build passed. No frontend source changed; its Docker image rebuilt successfully here.
- Production TLS, secure cookies through real HTTPS, deployment/rollback, off-host encrypted backups, monitoring, and formal security/accessibility audits remain unverified.

**Production release decision: HOLD.**

> The remaining sections retain the original sprint evidence. Where they say local Compose, Redis, or Celery was not verified, read them as the initial 2026-11-25 state; the follow-up above records the current isolated QA evidence.

## Currency and historical data

- Added nullable `currency_code VARCHAR(3)` to expenses and recurring expenses with paired additive M9 revisions (`ep_m9_currency_legacy_202611` and `ep_m9_currency_fresh_202611`). Earlier revision IDs and the `Numeric(10,2)` amount scale are unchanged.
- Existing expenses remain `NULL`; no currency, exchange rate, ownership, or amount was inferred or converted. The M9 synthetic legacy test confirms an existing expense stays unknown and retains its ID, amount, owner, and relationship.
- Expense creation requires a supported currency code. Owners can confirm/correct an expense currency through `PATCH /api/v1/expenses/{expense_id}/currency`; the mutation is audited.
- Receipt OCR currency remains evidence only. Review requires explicit selection of a supported code. Association can set an unknown expense currency and records the audit in the same transaction; it rejects a mismatch.
- Dashboard and report totals are grouped by confirmed code. Unknown-currency rows have no monetary subtotal, mixed-currency scalar totals/comparisons are null, and CSV/PDF include explicit currency labels. There is no conversion.
- The supported-code list excludes currencies requiring more than two fractional digits because the established amount column has scale 2. Expanding support for those currencies requires an approved precision migration.

## Migration reconciliation

The existing fresh-install and supported-legacy lineages remain separate. M9 applies one shared operation from a paired, unique forward revision in each lineage. The migration router remains the supported entry point (`python migrate.py upgrade`); do not invoke `alembic upgrade` directly for a fresh install. Disposable PostgreSQL tests cover fresh schema/model comparison and synthetic prior-schema preservation. No migration was run on `expense_pilot`.

For future changes: create one new revision after each current head, preserve all prior IDs, use one reviewed shared operation where practical, run fresh and synthetic supported-legacy tests, verify model/schema parity and preserved data, then update this record. Never stamp to skip work or repair historical values by guess.

## PostgreSQL roles and configuration

Compose now provisions separate fixed roles on an empty Postgres volume:

- `expensepilot_runtime`: connects only to the application database, has schema usage and table/sequence DML grants, and receives no schema CREATE privilege.
- `expensepilot_migrator`: connects only to the application database and can create in the application schema. Fresh migrations run using this identity.
- `expensepilot_bootstrap`: the Postgres image's initialization superuser; it is only mounted in the Postgres service.

The bootstrap script is `ops/postgres/10-create-application-roles.sh`. Passwords come from distinct local secret files; no values belong in source control. Backend/workers use `DATABASE_URL` assembled from the runtime role; the one-shot migration command also receives `MIGRATION_DATABASE_URL` from the migrator role. Alembic prefers that variable and retains `DATABASE_URL` compatibility for local work.

Disposable PostgreSQL role tests passed: a migrator applied the fresh lineage; runtime CRUD worked; runtime DDL failed; runtime could not connect to a separate database with public connect revoked. These tests create and remove temporary roles and generated `expensepilot_m0test_*` databases. Existing populated installations do not run bootstrap scripts retroactively: an authorized DBA must provision roles, transfer required schema-object ownership to the migration role, apply explicit grants/default privileges, and verify runtime permissions before an upgrade. No production or valuable database was changed.

## Infrastructure and storage evidence

- `docker compose config --quiet` passed with synthetic secrets. Docker Compose v5.3.1 and Dockerfiles are present.
- Compose built `expensepilot-backend`, `expensepilot-frontend`, `expensepilot-celery_worker`, and `expensepilot-celery_beat` successfully using the current manifests. This is image-build evidence only.
- An isolated Compose attempt used a unique project and synthetic secrets. It stopped before migrations/application start because Compose reported file-backed secrets as missing and Redis did not become healthy. The project cleanup targeted only generated resources. Thus live Postgres initialization, Redis, service health, Celery task execution, and shared receipt-volume behavior are **not verified**.
- API and worker mount the same `receipt_data` volume at `/app/backend/uploads/receipts`; local receipt storage confines access to that root. This is configuration/source evidence, not restart or backup evidence.
- Existing synthetic PostgreSQL logical backup/restore test passed in the backend suite. It verifies database archive/restore mechanics only. Receipt-file backup/restore and production backup retention/encryption have not been exercised.

## Security, proxy, monitoring and release

- Added `ops/nginx/expensepilot-tls.conf.example` for a host reverse proxy, HTTP-to-HTTPS redirect, TLS 1.2/1.3, HSTS on the TLS vhost only, security headers, request ID and forwarded-proto headers. Replace the example hostname and paths with a real domain and certificate. TLS is not active or verified.
- Compose exposes only the frontend host port, bound to loopback by default; Postgres, Redis, backend and workers have no host-published ports. Confirm host firewall and proxy configuration on deployment.
- `/api/v1/health/live` is liveness; `/api/v1/health/ready` checks PostgreSQL and Redis. Worker liveness is a bounded Celery ping. Structured request logging and request IDs exist. External monitoring, alert delivery, retention, and on-call procedures are not configured.
- Production example sets `DEBUG=false`, explicit HTTPS origins, secure cookies, and file-mounted secrets. Optional AI keys stay optional. A missing real secret set/domain/certificate is an expected deployment gate.
- CI is source-controlled but no remote GitHub Actions execution was observed. No formal penetration test, live HTTPS test, external deployment, or paid resource was used.

## Validation evidence

| Check | Result |
|---|---|
| Focused currency/report/recurrence SQLite tests | 25 passed |
| Focused disposable PG role and injected audit rollback tests | 2 passed |
| Full backend suite (SQLite + disposable PostgreSQL) | 83 passed, 2 skipped; Celery runtime and explicitly enabled local-schema clone skipped |
| Frontend lint | Passed |
| TypeScript (`tsc --project tsconfig.app.json --noEmit --incremental false --pretty false`) | Passed |
| Frontend production build | Passed with elevated execution; 2,611 modules, Vite `__dirname` warning remains |
| Docker Compose config | Passed with synthetic secret paths |
| Docker image build | Passed for backend, frontend, worker and Beat |
| Live Compose / Redis / Celery / container migration | Initial attempt failed on missing local secrets; resolved and verified in the 2026-11-26 follow-up above |
| Production TLS / deployment | Not performed |

## Remaining release blockers and operator actions

1. Replace local synthetic secrets with an approved production secret-management and rotation process; never copy .secrets/ or .env.production to deployment.
2. For an existing database, have a DBA review the current owner/schema state and run a reviewed role-provisioning procedure. Do not apply ownership changes automatically.
3. Repeat fresh/legacy migration, runtime privilege, worker, and receipt-persistence checks against isolated staging infrastructure before release.
4. Perform an operator restore drill for receipt files and verify encrypted off-host backup/retention policies.
5. Configure real DNS/TLS, validate Secure cookie/CSRF/CORS/proxy behavior and headers, then run an authorized staging deployment and rollback rehearsal.
6. Complete browser, accessibility, monitoring/alerting, privacy, account deletion, and security review gates listed in `RELEASE_READINESS.md`.

**Production release decision: HOLD.**
