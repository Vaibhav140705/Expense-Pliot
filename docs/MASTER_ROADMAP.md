# ExpensePilot Master Roadmap

**Status:** Approved development blueprint. This is a plan, not a claim that the listed work is implemented.

## Authority and scope

The authoritative product requirements are in [MASTER_PROMPT_AI_BOOKKEEPER.md](MASTER_PROMPT_AI_BOOKKEEPER.md). That original file is present in this workspace and is preserved unchanged. The related supplemental file MASTER_PROJECT_SPECIFICATION_AI_BOOKKEEPER.md is not present in the workspace; it must be copied manually if it is to be preserved here. The historical [progress tracker](ExpensePilot_Master_Roadmap_Progress.txt) is retained unchanged and is not a verification record. Current evidence is in [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).

The product is a secure bookkeeping and expense-intelligence SaaS for micro-businesses. Core requirements retained from the master prompt are: receipt/image/PDF management; local-capable OCR; structured extraction; duplicate detection; AI categorization; confidence-based review; merchant overrides and a correction learning loop; expense CRUD; multi-currency support; audit logging and soft deletion; analytics; recurring expense detection; monthly/tax reporting; CSV/PDF exports; secure user/admin roles; refresh-token security; rate limiting; accessibility; automated tests; CI/CD; deployment and observability.

## Current implementation baseline

- Frontend: React, TypeScript, Vite, Tailwind, React Router, TanStack Query, Axios, React Hook Form, Zod, Recharts.
- Backend: FastAPI, SQLAlchemy 2, Pydantic Settings, PostgreSQL, Alembic, JWT/password-hash code.
- The live local DB was observed at Alembic revision ffc6c692fab8. Existing records and IDs must be preserved.
- M0 recovery is complete for the verified local schema and fresh installs. M1 implementation is in place for async persistence, account/session endpoints, user-scoped expense operations, audit/soft-delete, and standardized errors; see `docs/milestones/M1.md` for executed evidence and remaining gaps.
- M3 receipt intelligence is implemented through PNG validation/private storage, durable job state, Celery adapters, OCR/review interfaces, duplicate handling, and frontend receipt workflow. Disposable PostgreSQL API and fresh/synthetic legacy migration checks pass; real OCR, Redis/Celery execution, engine benchmark, browser review, line items and production storage remain incomplete. See `docs/milestones/M3.md`.
- The historical migration root remains unsafe for empty databases and populated ownerless legacy schemas. M0 now provides a separate fresh-install baseline, a forward-only guard after the known local head, and a migration router that refuses unknown states. Disposable PostgreSQL tests passed for fresh install and preservation from the known local head. Broader test coverage and CI/CD remain future work.
- See DEVELOPMENT_STATUS.md for exact verified, unverified, broken, partial, and missing classifications.
- M2 core UI is implemented, with a browser-observed registration and dashboard journey. Full browser auth/expense journeys, responsive/accessibility review, and a repeatable browser automation suite remain unverified; M2 is therefore **PARTIALLY COMPLETE**. See `docs/milestones/M2.md`.
- M5 reporting implementation now includes owner-scoped SQL-backed report APIs, consistent filters, comparison periods, category/merchant/trend analytics, paginated expense detail, tax-preparation summaries, safe CSV/PDF exports, and a live Reports frontend. SQLite and disposable PostgreSQL suites pass; lint/type checks and production build pass. Currency is not stored, so reports warn and never label or convert raw values. Recurring detection/confirmation, browser review, and production-scale query measurement remain open; M5 is **PARTIALLY COMPLETE**. See `docs/milestones/M5.md`.

## Architecture decisions

1. Preserve the present technology stack. Do not replace it without measured need.
2. Keep synchronous SQLAlchemy during M0. M1 uses async SQLAlchemy 2 with `AsyncEngine`, `AsyncSession`, `asyncpg`/`aiosqlite`, async endpoints and isolated integration tests.
3. Keep OCR, LLM, and storage behind provider interfaces. OCR must run locally without Google Cloud credentials.
4. Redis/Celery handle long-running OCR and AI work outside HTTP requests. PostgreSQL is authoritative for processing state.
5. Local disk is development-only; production receipts use private object storage.
6. Refresh tokens rotate, can be revoked, and use secure HttpOnly cookies with CSRF protection. Access tokens are short-lived.
7. Preserve existing IDs and records. Never assume existing-record currency. The MVP starts with one receipt per expense unless implementation findings require multiple.
8. Use a structured API error contract and audit every financial mutation.
9. Benchmark PaddleOCR, Tesseract, and EasyOCR in M3; do not select a final engine before measurement.

## Milestones

| Milestone | Goal | Main dependencies | Acceptance summary |
|---|---|---|---|
| [M0 — Recovery](milestones/M0_RECOVERY.md) | Preserve work, repair reproducibility, establish safe DB/migration baseline and tests. | None | **Complete for the known local database and fresh installs.** Earlier ownerless legacy schemas are explicitly unsupported. See [M0 execution record](milestones/M0.md). |
| [M1 — Core backend](milestones/M1_CORE_BACKEND.md) | Reliable auth, expense APIs, ownership, audit, soft deletion, and controlled async DB transition. | M0 | **Complete:** backend and disposable PostgreSQL tests pass, including receipt upload validation and failure cleanup. Browser authentication is deferred to M2 with the login UI. See [M1 execution record](milestones/M1.md). |
| [M2 — Frontend](milestones/M2_FRONTEND.md) | Complete authenticated, accessible core UI and expense workflows. | M1 API contracts | **Partially complete:** pages and backend wiring exist; registration/dashboard observed in browser; full browser auth and CRUD, automated E2E, and accessibility review remain open. |
| [M3 — Receipt intelligence](milestones/M3_RECEIPT_INTELLIGENCE.md) | Secure upload, queue processing, OCR provider benchmark, extraction and review. | M0, M1; minimal Redis/Celery | **Partially complete:** private PNG upload, durable job intent, Celery adapter, provisional Tesseract, review and duplicate paths. Disposable PostgreSQL API, worker-service and fresh/synthetic legacy migration checks pass. Real Redis/Celery and OCR execution, provider benchmark, line-item extraction, browser review and production storage remain open. |
| [M4 — AI engine](milestones/M4_AI_ENGINE.md) | Categorization, confidence routing, overrides and learning. | M3 extraction, M1 audit/categories | **Partially complete:** OpenAI/Groq adapters, local rules, confidence review, per-user learning, worker integration, owner-scoped APIs and UI are implemented. Fresh and synthetic legacy PostgreSQL migrations/API tests pass on disposable databases. Confidence calibration, live provider/broker checks and browser review remain open. See [M4 execution record](milestones/M4.md). |
| [M5 — Analytics](milestones/M5_ANALYTICS.md) | Data-backed dashboards, recurring expenses, tax reports and exports. | M1, M3, M4 | **Partially complete:** core reports, currency-safe messaging, owner-scoped exports, and tax-preparation summary are tested. Recurrence recommendations/confirmation, browser accessibility review, and scale measurement remain. |
| [M6 — Production](milestones/M6_PRODUCTION.md) | Harden jobs, security, admin, storage, observability and infrastructure. | M1–M5 foundations | **Partially complete:** Compose, container definitions, secrets, migration gating, health/readiness, JSON logs, rate limits, worker settings, CI and runbooks are implemented. Docker engine/Redis runtime, restore drill, object storage, external monitoring, admin audit viewer, and live task processing remain unverified or incomplete. See [M6 execution](milestones/M6.md). |
| [M7 — Final QA](milestones/M7.md) | End-to-end regression, security, accessibility, performance, operational validation and release readiness. | M0–M6 | **Partially complete:** local backend suite (66 passed, 2 skipped), disposable PostgreSQL API/migration suite (18 passed, 1 skipped), frontend lint/type checks and production build pass. Browser, live Redis/Celery/Docker, accessibility, scale and recovery checks remain unverified. |

## Post-MVP extensions

Design interfaces so future work can support multiple business workspaces, bank statement import/reconciliation, invoice scanning, email receipt ingestion, natural-language financial queries, forecasting, fraud/anomaly detection, a custom classifier, mobile clients, webhooks, and accounting integrations. These are not substitutes for the core M0–M7 acceptance criteria.

## Change control

Update this roadmap when scope or acceptance criteria change. Preserve the original prompt. Record decisions in [DECISIONS.md](DECISIONS.md), current evidence in [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md), and detailed work/tests in the relevant milestone file. Do not mark work complete based on source presence alone.

## M8 - Final product completion and release readiness

| Milestone | Goal | Main dependencies | Acceptance summary |
|---|---|---|---|
| [M8 - Product completion](milestones/M8.md) | Complete deferred recurring-expense lifecycle, integrate/browser verify, improve accessibility/performance, and establish release readiness. | M0-M7 foundations; disposable PostgreSQL; browser; Docker/Redis/Celery where available | **Partially complete:** recurrence implementation, full backend suite, disposable migration/API coverage, synthetic browser journeys, responsive checks, and smaller initial bundle verified. Currency semantics, least-privilege DB roles, live infrastructure, complete accessibility, and deployment gates block release. See [release readiness](RELEASE_READINESS.md). |

M8 extends the planned roadmap as the final completion/release-readiness gate; it does not replace original product requirements or relax M0-M7 acceptance criteria. Do not declare a production release until all release blockers in `docs/RELEASE_READINESS.md` are cleared with evidence.

## Production Readiness Sprint — 2026-11-25

The owner-approved post-M8 sprint adds per-expense currency metadata and paired forward-only migrations, separates fresh-deployment PostgreSQL roles, and prepares TLS reverse-proxy integration. It is **partially complete**: backend suite 83 passed/2 skipped, Compose config and four image builds passed, while live Compose startup failed at local secret materialization before application services were verified. Historical currency remains unknown until owner confirmation. Production release remains on hold; evidence and outstanding gates are in [PRODUCTION_READINESS_SPRINT.md](PRODUCTION_READINESS_SPRINT.md) and [RELEASE_READINESS.md](RELEASE_READINESS.md).
