# M7 — Final QA, Deployment, and Documentation

## Objective

Demonstrate the complete product journey in staging, automate quality checks, and prepare a reversible production launch with sufficient operator/user documentation.

## Features

- Unit/integration/worker/E2E suite with isolated test data and PostgreSQL.
- Critical Playwright flow: register → login → upload → OCR/categorize → review/correct → dashboard → tax report → CSV/PDF export.
- GitHub Actions on pull requests: lint, formatting, typecheck, tests, migration checks, frontend/backend build and security checks.
- Staging deployment, smoke checks, migration rehearsal, rollback and release process.
- Production monitoring, alerts, Sentry, structured logs, health/readiness checks, backup/restore runbook.
- User documentation, API documentation, architecture/decision log, configuration, support, privacy/retention, deployment and incident runbooks.
- Accessibility and responsive QA, dark-mode validation, browser compatibility and performance review.

## Dependencies

M0–M6 acceptance criteria. No core product feature should first appear during the final release milestone without a roadmap update.

## Relevant modules

backend/tests/, frontend tests and Playwright, .github/workflows/, deployment files, README.md, docs/, monitoring configuration.

## Database changes

Only already-reviewed release migrations. Rehearse against a production-like staging snapshot with protected data handling; never use production for test fixtures. Verify backup and restore before a production schema change.

## Testing requirements

- Full supported test suite on clean checkout.
- Migration-from-empty and upgrade tests.
- Critical E2E flow on staging with isolated accounts and non-production provider credentials.
- Security/accessibility checks and authorization review.
- Backup restore and deployment rollback drill.
- Final smoke tests and observability/alert verification.

## Acceptance criteria

- CI passes on a clean checkout using documented environment setup.
- Critical journey completes in staging without mock data or manual DB edits.
- Deployment, migration and rollback procedures are rehearsed.
- No unresolved critical security, data-integrity, or migration blocker remains.
- A new engineer can set up and operate the system from repository documentation.

## Completion checklist

- [ ] All milestone acceptance criteria reviewed.
- [ ] CI checks are green and reproducible.
- [ ] Staging critical journey passes.
- [ ] Security, accessibility, and performance reviews recorded.
- [ ] Backup restore and rollback drills pass.
- [ ] User, operator, API, setup, privacy and incident docs complete.
- [ ] Release limitations and any deferred requirements explicitly approved.
