# ExpensePilot Release Readiness

## 2026-11-26 local infrastructure integration update

The earlier local Compose startup blocker is resolved for isolated local development. **.\ops\setup-local-compose.ps1** creates missing ignored env/secrets without overwriting existing paths; the generated local secret directory/files and env file were verified current-user-only on Windows. Redis authenticated successfully after its ACL gained the Pub/Sub channel pattern. The migration service no longer reads an unmounted Redis secret path; fresh migration completed at **ep_m9_currency_fresh_202611**.

Live QA evidence covers Compose Postgres/Redis/backend/frontend/Beat/worker, readiness and dependency outage recovery, Celery task dispatch and duplicate idempotency, synthetic Tesseract receipt processing/retry, AI-task processing through a local OpenAI-compatible mock, private file ownership, receipt-volume persistence through backend restart/recreation, and logical PostgreSQL backup/restore. See [Production Readiness Sprint follow-up](PRODUCTION_READINESS_SPRINT.md#final-local-infrastructure-follow-up--2026-11-26) for the commands and exact results.

The existing frontend host port returned HTTP 200 after a temporary dedicated bridge was attached. **docker-compose.yml** now specifies a host-connected ingress bridge; a fresh/recreated frontend uses that configuration. The live QA containers and volumes remain available for inspection.

Production is still **NOT READY**: no real HTTPS/TLS edge, production credentials, or populated production database was used. Off-host encrypted DB and receipt backup retention, operator deployment/rollback, production monitoring, browser checks through HTTPS, and formal security/accessibility review remain outstanding. The valuable local **expense_pilot** database was not connected to or changed.

## 2026-11-25 production sprint update

Readiness remains **NOT READY FOR PUBLIC PRODUCTION RELEASE**. Currency correctness and disposable role permissions have been added and tested; M9 does not assign currency to historical rows. Compose configuration and all four image builds pass. An isolated stack did not become healthy because local file-backed Compose secrets were reported missing, so live migrations, Redis, Celery, and receipt-volume restart behavior remain unverified. The local `expense_pilot` database was not accessed. Full evidence: [PRODUCTION_READINESS_SPRINT.md](PRODUCTION_READINESS_SPRINT.md).

**Readiness: NOT READY FOR PUBLIC PRODUCTION RELEASE.** This checklist records evidence gathered through M8. “Implemented” means code/config exists; it does not imply runtime or deployment validation.

## Status legend

- **Implemented** — code/configuration is present.
- **Tested locally** — a local automated or manual check ran.
- **Disposable infrastructure** — exercised on an isolated synthetic service/database.
- **Browser verified** — directly observed in a real browser session.
- **Live deployment verified** — exercised on a deployed target. No production deployment was performed.
- **Not verified** — evidence is missing or only source/config inspection exists.

## Product and backend

| Area | Status | Evidence / limitation |
|---|---|---|
| Auth, expense CRUD, ownership, audit, soft delete | Implemented; tested locally and disposable PostgreSQL | Full suite 76 passed; browser covered registration/login/session restore and expense creation, not every mutation/failure path. |
| Receipt upload, OCR abstraction, AI categorization/review | Implemented; backend tested with fixtures/mocks | Browser receipt journey not run. No live OCR or AI provider request in M8. |
| Recurring expenses | Implemented; tested locally and disposable PostgreSQL; browser verified | Deterministic four-cadence evidence, lifecycle, ownership, persistence, no future expense creation. |
| Reports and exports | Implemented; tested locally; browser verified | Report rendering and CSV/PDF download initiation observed. Browser did not verify downloaded file contents. |
| Admin operations | Partial | Role-gated health/metrics are not a complete operational admin console. |
| Currency/bookkeeping semantics | Implemented; historical confirmation required | Paired M9 migrations add nullable codes; historical values stay unknown; new expenses require explicit codes; mixed/unknown amounts are not combined. Never infer or convert. Owner confirmation of legacy rows remains before claiming configured books. |
| Tax | Partial | Tax-preparation summaries are informational, not jurisdiction-specific tax advice. Jurisdiction and rules are unresolved. |

## Runtime, database, and infrastructure

| Area | Status | Evidence / limitation |
|---|---|---|
| Async FastAPI/SQLAlchemy architecture | Implemented; tested locally | Startup/import and full suite passed. |
| PostgreSQL migrations | Tested on disposable infrastructure | Fresh and supported synthetic legacy lineages pass, one head each. Valuable local DB was not accessed. Earlier/unversioned schemas remain unsupported. |
| Dockerfiles and Compose | Built; startup blocked | Compose config and four image builds passed. An isolated synthetic stack stopped before app startup because Compose reported local file-backed secret sources missing and Redis remained unhealthy. |
| PostgreSQL roles | Disposable permission tests passed; Compose bootstrap unverified | Runtime DML succeeded, DDL failed, and unrelated database access was denied on disposable PostgreSQL. Existing installs require reviewed owner/grant provisioning. |
| Redis/Celery | Not live verified | Redis health did not pass in Compose due unavailable secret mount; host Celery runtime test skipped. No live task dispatch/retry/restart is claimed. |
| Receipt storage | Local implementation; backend tests | Private local path and cleanup covered; production multi-host object storage not implemented/verified. |
| Backup/restore | Synthetic PostgreSQL drill tested | 1 passed; production backup destination, schedule, encryption, and operator restore rehearsal remain unverified. |
| CI | Workflow implemented; not remotely verified | No GitHub Actions run evidence in this milestone. |
| Deployment | Not verified | No live deployment or paid resources. HTTPS/TLS, HSTS, secrets, monitoring, alerts, and incident procedures need operator validation. |

## Security and configuration

- Invalid `DEBUG` now fails with a clear validation error. Local runs require a valid boolean (e.g. `DEBUG=true`); production example sets `DEBUG=false`.
- Refresh token rotation/revocation and CSRF protections are covered by backend tests; browser session restoration and cookie attributes were observed in a synthetic local browser run. Production Secure-cookie/TLS behavior was not tested at a live HTTPS edge.
- Upload validation, private receipt access, ownership checks, SQLAlchemy-bound query use, CSV formula protection, safe API errors, request IDs, and rate-limiting code received focused source/test review. This is not a penetration test.
- Secrets are file-mounted in the Compose design and are not included in this report. Do not copy example placeholders as production credentials.
- **Release blocker:** resolve Compose file-backed secret materialization and rehearse role provisioning on the deployment host. Disposable least-privilege permissions passed; production runtime/migration credentials have not started in Compose.
- Trusted proxy and CORS values are configurable; validate actual TLS proxy address and frontend origins during deployment. Do not trust forwarded headers from unconfigured clients.
- Security headers and production cookie policy were source/config reviewed but not confirmed through a deployed HTTPS response.

## Frontend, accessibility, and performance

- Frontend lint and TypeScript checks passed. The final production build passed outside the sandbox after chart data tables were added (2,610 modules; entry 387.14 kB / 119.76 kB gzip). Browser sessions verified registration/login, reload, profile and password update, expense creation, reports, recurrence workflow, logout and protected-route redirect against a synthetic local backend/database.
- At mobile width 390 px, keyboard focus and mobile nav open/close semantics were observed; 390, 768 and 1440 px layouts were checked for horizontal overflow. Dashboard and Reports chart values have expandable equivalent data tables.
- No automated axe audit, measured color-contrast review, screen-reader test, modal focus audit, or full route-by-route keyboard review is evidenced. Do not claim WCAG 2.2 AA conformance.
- Lazy route loading reduced initial JS from 765.79 kB / 226.34 kB gzip (M7) to 387.14 kB / 119.76 kB gzip in the final M8 build. Recharts emits a separate 374.94 kB / 107.39 kB gzip chunk.
- Synthetic PostgreSQL recurrence query: 200,000 rows, 5,000 returned; 20.09 ms before vs 5.87 ms after a candidate partial index in a single run. Not a repeated/production benchmark; no index was added based on one sample.

## Final release gates

- [ ] Resolve currency policy and historical records without guessing; group/suppress totals when currency is unknown.
- [ ] Separate DB runtime and migration roles with reviewed grants, tested on disposable deployment infrastructure.
- [ ] Run Docker images/services and Redis/Celery worker/Beat flows in an isolated environment.
- [ ] Verify receipt processing and private-file persistence/retrieval through worker and restart using synthetic files.
- [ ] Verify backup encryption, off-host retention and restore procedure with an operator.
- [x] Confirm final production build after last frontend edit. [ ] Verify production assets and headers through a live TLS deployment.
- [ ] Repeat browser journeys against PostgreSQL-backed stack and capture export content/filters.
- [ ] Establish repeatable browser test coverage and complete WCAG-oriented audit (keyboard, focus, labels, status announcements, contrast, charts, mobile tables).
- [ ] Exercise rate limits, cookie/CORS/CSRF, headers, proxy trust, secret rotation and least privilege at a TLS staging edge.
- [ ] Add and validate external monitoring, alerts, incident/runbook ownership, retention, account deletion and privacy obligations.
- [ ] Complete an explicitly authorized staging deployment and rollback rehearsal. No public deployment is authorized by M8.

**Release decision:** Hold production launch until currency correctness and DB role separation are resolved, and until live infrastructure/security deployment gates are run. See [M8 execution record](milestones/M8.md).
