# M1 — Core Backend and Authentication Reliability

## Objective

Make account and expense operations reliable, testable, auditable, and safe across user boundaries. Preserve existing IDs and records. Keep M0's synchronous SQLAlchemy path until this milestone; perform the async transition as a bounded change.

## Features

- Registration, login, current user/profile, refresh, logout and revocation.
- Short-lived access tokens; rotating refresh tokens stored hashed/revocable and delivered with Secure, HttpOnly, SameSite cookies. Implement CSRF protection for cookie-authenticated refresh/logout.
- Password policy and safe password hashing; rehash-on-login strategy if hash policy changes.
- User role and active state checks; admin authorization is deny-by-default.
- Expense create/list/detail/update with per-user ownership filtering, validation and pagination contract.
- Soft deletion and audit records for every financial mutation.
- Typed API errors, request IDs, structured logging, transaction/rollback policy.
- Repository boundaries for database operations where they improve tests and query reuse.
- Controlled async SQLAlchemy session/driver transition after baseline tests exist; do not mix sync ORM calls inside async endpoints.

## Dependencies

M0 complete: safe migrations, reproducible settings, disposable PostgreSQL test setup, preserved worktree.

## Relevant modules

backend/app/api/v1/endpoints/auth.py, expenses.py, health.py; backend/app/api/dependencies.py; backend/app/core/security.py and settings.py; backend/app/models/, schemas/, services/; new repository and error modules; backend/alembic/versions/; frontend API types for contract tests.

## Database changes

Users: role/active/timestamps and refresh session records. Expenses: deleted_at and audit linkage as designed. Add audit_logs and any supporting session tables. Do not convert integer IDs or monetary values until currency mapping is explicitly established. Review whether existing password hashes need compatibility handling; do not invalidate accounts.

## Testing requirements

- Register/login success, invalid credentials, duplicate/concurrent registration behavior.
- Hash verification, token expiry, rotation, revocation and token-reuse detection.
- Cookie flags, CSRF checks, CORS origin behavior.
- Unauthenticated/unauthorized responses and role checks.
- Two-user integration tests proving expense isolation for every CRUD method.
- Soft delete and audit event correctness, including failure rollback behavior.
- Async DB session lifecycle and migration tests on isolated PostgreSQL.

## Acceptance criteria

- Full auth lifecycle works without storing refresh tokens in localStorage.
- Every private query scopes by current user/workspace.
- Every financial mutation is audited and delete is soft.
- API errors are typed and do not reveal internal details.
- Async conversion is tested and does not change data contracts unexpectedly.

## Completion checklist

- [ ] Auth lifecycle complete and integration-tested.
- [ ] Password policy and hash behavior documented.
- [ ] Ownership tests pass for all expense endpoints.
- [ ] Audit and soft-delete behavior pass.
- [ ] Error contract and logs are consistent/redacted.
- [ ] Async SQLAlchemy transition complete, or explicitly deferred with evidence and approval.
- [ ] Migration path tested on disposable databases.
