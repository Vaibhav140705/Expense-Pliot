# M6 — Background Processing, Security, and Production Infrastructure

**Execution status: PARTIALLY COMPLETE.** See [M6 execution evidence](M6.md).

## Objective

Harden worker processing, storage, authentication, administrative controls, observability and operational recovery for production use.

## Features

- Celery/Redis reliability: idempotency, bounded retry/backoff, queue routing, timeout, failed-job visibility, safe redrive, worker health and graceful shutdown.
- Durable enqueue/outbox pattern where DB-to-broker dual writes could lose work.
- Rate limiting for auth, upload and AI; Redis cache only for measured analytics paths.
- HTTPS/HSTS, strict CORS, secure cookies/CSRF, request/file limits, secret management and secure headers.
- Private object storage, signed URLs, retention and scanning integration.
- Structured logs, request IDs/tracing, Sentry, metrics and alerting; redact PII and financial payloads.
- Admin user management, global categories, platform statistics, AI monitoring and audit viewer.
- Impersonation only with a defined support policy, least privilege, visible session indicator, limited duration and immutable audit trail.
- Dockerfiles/Compose for local dependencies; production containers/deployment config; backup and restore procedures.

## Dependencies

M1 audit/auth, M3 queue/storage, M4 provider controls, M5 report/analytics query patterns.

## Relevant modules

backend workers, middleware, storage/queue/config adapters, admin API; infra/ Docker files; frontend admin/settings; GitHub Actions; monitoring and deployment configuration.

## Database changes

Outbox/job recovery state, admin/audit metadata and token-session controls as required. Use reviewed forward migrations only. Preserve all prior rows and IDs.

## Testing requirements

- Worker retry, duplicate delivery, crash/restart, redrive and dead-job behavior.
- Rate-limit boundaries and Redis outage behavior.
- Secure cookie, CSRF, CORS, HTTPS redirect/HSTS and authorization tests.
- Object privacy, signed URL expiry, retention and scan-failure tests.
- Admin permission and impersonation audit tests.
- Secret scanning, dependency/security checks, backup restore drill and deployment smoke test.

## Acceptance criteria

- Upload/AI work is observable, retry-safe and recoverable.
- API availability does not depend on OCR credentials or a specific LLM vendor.
- Secrets are injected externally and never embedded in source/images.
- Admin and support actions are least-privilege and audited.
- Backups are restorable and operational runbooks are tested.

## Completion checklist

- [ ] Queue reliability and observability complete.
- [ ] Rate limits and production security controls verified.
- [ ] Private object storage and retention behavior verified.
- [ ] Admin capabilities and audit viewer tested.
- [x] Impersonation explicitly deferred pending support policy and audit safeguards.
- [x] Docker/deployment configuration reviewed and Compose syntax validated; actual image builds and container runtime remain pending Docker engine availability.
- [ ] Backup/restore and incident runbooks exercised (procedures documented; no disposable restore drill yet).
