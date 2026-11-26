# ExpensePilot — Codex Project Instructions

## Product vision and authority

ExpensePilot is a secure SaaS bookkeeping and expense-intelligence platform for micro-businesses. Its core workflow covers receipt intake, OCR, duplicate detection, merchant lookup, AI categorization, confidence-based review, user corrections and merchant learning, expense management, analytics, tax reports, exports, audit logging, and admin operations.

The primary product requirements are in docs/MASTER_PROMPT_AI_BOOKKEEPER.md. Preserve that file as the authoritative original prompt. The historical tracker is docs/ExpensePilot_Master_Roadmap_Progress.txt; do not overwrite it or treat its completion claims as verified. The original supplemental MASTER_PROJECT_SPECIFICATION_AI_BOOKKEEPER.md is not currently in the workspace; do not recreate it. Ask the user to copy it into docs if it should be preserved there.

Use docs/MASTER_ROADMAP.md as the implementation roadmap and docs/DEVELOPMENT_STATUS.md for current evidence. The roadmap does not supersede the original product requirements.

## Current repository context

The repository contains a React/Vite/TypeScript frontend and FastAPI/SQLAlchemy/PostgreSQL backend. Core auth and expense code exists but has not been verified end to end. Receipt/OCR code, database migrations, local uploads, and several tracked-file edits have existed as uncommitted work. Inspect git status and diffs before every task; preserve the user's changes and local data.

The inspected local database is expense_pilot at Alembic revision ffc6c692fab8. Its schema broadly matches current models, but disposable-database checks confirmed that the migration chain fails on an empty database and a populated prior schema. Preserve database IDs and records. Never infer existing record currency.

The backend-local `.env` currently has a valid boolean DEBUG value. An inherited process-level `DEBUG=release` overrides it and fails Pydantic parsing; clear that process variable or supply a valid boolean. `backend/requirements.txt` is now UTF-8 and its pinned requirements parse without installing packages. Verify current state before acting.

## Architecture conventions

- Preserve React, TypeScript, Vite, Tailwind, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Axios, TanStack Query, and Recharts unless evidence justifies a change.
- Keep HTTP concerns in FastAPI endpoints, business rules in services, and persistence in repositories when that boundary improves testability.
- Use typed Pydantic and TypeScript schemas at API boundaries. Keep all routes under /api/v1.
- Use replaceable interfaces for OCR, LLM, and storage. OCR must work locally without Google Cloud credentials.
- Keep slow OCR and AI work outside HTTP requests in Redis/Celery workers. PostgreSQL remains the source of truth for receipt/job state.
- Keep local disk storage for development. Production receipt storage must be private object storage with controlled, short-lived access.
- Keep synchronous SQLAlchemy during M0. M1 plans a controlled async SQLAlchemy transition; do not start it during M0 or mix blocking database calls into async endpoints.
- Preserve existing IDs and records. The MVP assumes one receipt per expense unless investigation demonstrates a need for multiple receipts.

## Coding standards

- Use complete Python type hints and strict TypeScript types for application and API code.
- Validate input at boundaries and enforce domain invariants in services.
- Avoid duplicated business logic, untyped dictionaries, hidden side effects, and generic abstractions with no concrete use.
- Add dependencies only when required; keep development/test dependencies out of runtime dependencies where practical.
- Provide explicit loading, empty, validation, error, and success states in the UI.
- Build responsive, keyboard-operable interfaces with labels, visible focus, and accessible contrast.
- Use structured logs and redact tokens, passwords, receipt content, and unnecessary financial data.
- Do not print secrets or raw OCR/LLM payloads.

## Security rules

- Never hardcode or commit secrets, credentials, service-account files, or production endpoints containing credentials.
- Keep .env files, credentials, uploaded receipts, and customer data out of Git.
- Enforce authentication and per-user ownership for every private resource and query.
- Implement short-lived access tokens and rotating, revocable refresh tokens. Use secure HttpOnly cookies and appropriate CSRF protections for refresh/logout.
- Apply rate limits to authentication, upload, and AI endpoints.
- Validate file contents, actual MIME type, size, and processing limits; never trust a filename or client MIME header by itself.
- Do not expose local filesystem paths or public receipt URLs.
- Restrict CORS to configured frontend origins; use HTTPS and HSTS in production.
- Return safe structured errors; never expose stack traces or secrets to clients.
- Audit every mutation to financial data and privileged admin action. Use soft deletion for financial records.
- Admin impersonation, if enabled, must be authorized, visible, time-limited, scoped, and audited.

## Database and migration safety

- Inspect Git status, database target, current Alembic version, and migration files before database-related work.
- Never modify a production or valuable local database without explicit user approval.
- Never execute upgrade, downgrade, stamp, revision, reset, drop, truncate, or other schema/data-changing commands without explicit approval.
- Do not edit an applied migration unless all affected database histories are understood and the user approves the strategy.
- Test migrations from an empty disposable PostgreSQL database and from every supported prior schema.
- Never assume a currency, timezone, tax jurisdiction, or record meaning during a migration. Preserve IDs and records.
- Use reviewed forward migrations for databases that have applied earlier revisions; document recovery and rollback procedures.
- Never point tests at the valuable local or production database.

## Testing expectations

- Add tests with each feature, not as a final cleanup phase.
- Unit-test services and pure business/calculation logic.
- Integration-test APIs against isolated PostgreSQL, including user isolation, auth, audit events, validation, and failure paths.
- Test OCR/LLM adapters with deterministic fixtures and mocked external providers; run real provider checks only when explicitly configured.
- Test worker retries/idempotency and migrations from empty and previous schemas.
- Maintain a small Playwright suite for register, upload, review/correction, dashboard, and export.
- Run the relevant lint, type-check, test, and build commands before reporting verification. State exactly what ran and its result. Never claim unexecuted tests passed.

## Git workflow

- Inspect git status, branch, recent history, and relevant diffs before work.
- Never reset or clean uncommitted work. Never checkout over, discard, stash, or overwrite user changes.
- Do not stage or commit without explicit authorization for that task. Keep changes focused and use conventional commit messages when a commit is authorized.
- Never include credentials, local data, uploads, generated files, or unrelated changes in a commit.
- Report created, modified, and untracked files when finishing documentation or implementation work.

## Documentation and existing behavior

- Keep the roadmap, development status, API contract, architecture decisions, environment setup, data model, and operational runbooks current.
- Record rationale and compatibility impact for material decisions.
- Document variable names and setup without secret values.
- Inspect callers and tests before changing existing behavior. Preserve working functionality and contracts unless an approved change requires otherwise.
- Do not rewrite working architecture wholesale. Make the smallest complete change and test old and new behavior.
- If requirements conflict, follow the original master prompt and surface costly or irreversible choices before implementation.

## Milestone completion

A milestone is complete only when its features and acceptance criteria are implemented, relevant tests have actually run, security/ownership/failure cases are covered, documentation is updated, and no unresolved critical blocker remains. A milestone is not complete merely because code exists or has been merged. Report evidence, test results, limitations, and remaining work.
