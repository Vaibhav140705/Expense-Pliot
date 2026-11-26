# ExpensePilot

ExpensePilot is a SaaS bookkeeping and expense intelligence platform for micro-businesses. The product requirements are preserved in [the original master prompt](docs/MASTER_PROMPT_AI_BOOKKEEPER.md); the approved implementation plan is [the roadmap](docs/MASTER_ROADMAP.md).

## Current implementation status

M0 recovery is complete for fresh PostgreSQL installs and the known local schema. M1 establishes an async FastAPI/SQLAlchemy backend, JSON registration/login, short-lived access tokens, rotating refresh sessions, profile/password endpoints, role checks, owner-scoped expense APIs, soft deletion, audit records, and structured errors. These paths have been exercised on SQLite and disposable local PostgreSQL databases. This is a development baseline, not production certification. See [verified status and limits](docs/DEVELOPMENT_STATUS.md).

M2 frontend pages for registration/login, protected workspace, dashboard summary, expense CRUD, profile and password settings are implemented. Registration and real dashboard empty-state data were observed in Chrome against a disposable PostgreSQL-backed API. Full browser authentication/CRUD verification and browser E2E automation remain incomplete; M2 is **PARTIALLY COMPLETE**. See [M2 execution record](docs/milestones/M2.md).

M3 adds private PNG receipt upload, durable processing-job rows, Celery/Redis dispatch, a replaceable OCR provider interface, provisional local Tesseract CLI support, extraction review, idempotency/duplicate handling, and receipt-to-expense association. This work is **PARTIALLY COMPLETE**: OCR engines and Redis/Celery are unavailable in the current environment, so provider benchmarking, real worker/broker validation, and the PostgreSQL migration tests remain unverified. See [M3 execution record](docs/milestones/M3.md).

## Local development

1. Copy `.env.example` to `backend/.env` and set a local PostgreSQL `DATABASE_URL` plus a unique development `JWT_SECRET_KEY`. Keep `DEBUG=true` for local HTTP. Do not commit `.env` or credentials. Google Vision credentials are optional at startup.
2. Install the pinned backend and development dependencies in a virtual environment:

   ```powershell
   cd backend
   .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

3. Provision an empty, disposable local development database and point `DATABASE_URL` in `backend/.env` to that database. The previously inspected `expense_pilot` database is valuable local data; do not target it with `upgrade` without separate explicit approval. Inspect both migration heads, confirm the database name/host from a redacted configuration check, and only then apply the route to the disposable database:

   ```powershell
   .venv\Scripts\python.exe migrate.py history
   .venv\Scripts\python.exe migrate.py upgrade
   ```

   The router supports empty databases through `ep_fresh_base_202611` and the known local database at `ffc6c692fab8` through `ep_legacy_guard_202611`; paired M1/M3/M4/M8/M9 revisions follow each route. `history` is read-only; `upgrade` writes schema state. Historical IDs are frozen. Never run Alembic directly to initialize a fresh database. See [database migration rules](docs/DATABASE_DESIGN.md).

4. Start the API and web client in separate terminals:

   ```powershell
   cd backend
   .venv\Scripts\python.exe -m uvicorn app.main:app --reload
   ```

   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```

5. **Enable receipt OCR processing (optional during API-only development).** Install and locally configure Redis, Tesseract OCR with the desired language data, then install the pinned backend requirements. Set `REDIS_URL` and `OCR_PROVIDER=tesseract` in the private `backend/.env`. Start a Celery worker and beat scheduler from `backend` in a supported Linux/WSL environment:

   ```powershell
   python -m celery -A app.workers.celery_app:celery_app worker --loglevel=INFO
   python -m celery -A app.workers.celery_app:celery_app beat --loglevel=INFO
   ```

   The worker requires Tesseract installed separately on `PATH`; no OCR service is called at API startup. Upload is restricted to fully validated PNG until JPEG/PDF decoders and regression coverage are added. The broker URL is local-only in the example; production must use authenticated TLS and operational monitoring.

   Vite proxies `/api` to `http://127.0.0.1:8000` by default; override with `VITE_API_PROXY_TARGET` in a frontend-local environment file. This keeps refresh cookies same-site in local development. The browser access token stays in memory. Set `VITE_CSRF_COOKIE_NAME` and `VITE_CSRF_HEADER_NAME` if the backend names are customized. For a cross-origin deployment, configure `FRONTEND_ORIGINS`, HTTPS, `REFRESH_COOKIE_SECURE=true`, and a deliberate SameSite/domain policy.

## Backend tests

From `backend`, run the complete suite:

```powershell
.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests -q
```

SQLite integration tests run by default. PostgreSQL API and migration tests are opt-in and create/drop only random disposable databases with the `expensepilot_m0test_` prefix. Set `EXPENSEPILOT_TEST_ADMIN_URL` to the local PostgreSQL `postgres` database; the legacy preservation test additionally needs `EXPENSEPILOT_MIGRATION_SOURCE_URL` for the known local `expense_pilot` database. The source is inspected/dumped read-only and the test refuses non-local or differently named sources. Never point these variables at production or a valuable database.

Run dependency and migration checks with:

```powershell
.venv\Scripts\python.exe -B -m pip check
.venv\Scripts\python.exe -B migrate.py history
```

## API and auth notes

The API is versioned under `/api/v1`. `POST /auth/login` accepts JSON and returns an access token; it also sets an HttpOnly refresh cookie and a readable CSRF cookie. `POST /auth/refresh` and `/auth/logout` require the CSRF cookie value in `X-CSRF-Token`. Access tokens should be kept in memory by browser clients, never localStorage. See [API contracts](docs/API_DOCUMENTATION.md) for payloads and error shapes.

## Container deployment

The production Compose stack, mounted-secret setup, one-off migration procedure, TLS/reverse-proxy expectations, and backup/restore runbook are documented under [`docs/deployment/`](docs/deployment/DOCKER_SETUP.md) and [Production Readiness Sprint](docs/PRODUCTION_READINESS_SPRINT.md). Fresh installs use separate `expensepilot_runtime` and `expensepilot_migrator` roles with `DATABASE_URL` and `MIGRATION_DATABASE_URL`; the bootstrap role is limited to database initialization. Existing databases require reviewed operator role/ownership provisioning before migration. Compose uses its own `expensepilot` database volume and does not target the local `expense_pilot` database by default. Review the migration target and take a verified backup before upgrading retained deployment data.

## Project safety

Preserve uncommitted and untracked work. Do not reset, clean, stage, or commit unless explicitly requested. Never run migrations against the valuable local database without explicit approval. Preserve database IDs and records, and never infer a currency for historical financial data. Read [AGENTS.md](AGENTS.md) before changing the repository.
