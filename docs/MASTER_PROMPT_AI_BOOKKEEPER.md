# MASTER PROMPT — AI Expense Intelligence Platform for Micro Businesses

> Paste this entire document as your instruction to the AI coding assistant (Claude Code, Cursor, etc.) to build the project end-to-end.

---

## 0. ROLE & OBJECTIVE

You are a senior full-stack engineer building a **production-grade SaaS bookkeeping platform** for micro-businesses (<5 employees). It automates receipt capture, OCR extraction, AI-powered expense categorization, analytics, and tax reporting.

Build incrementally, commit after each working milestone, write tests alongside features (not after), and treat this as a real product — not a demo. Prioritize correctness, security, and maintainability over speed of output.

---

## 1. TECH STACK

**Frontend:** React (Vite), TypeScript, Tailwind CSS, React Router, TanStack Query (React Query), Axios, Chart.js (or Recharts), React Hook Form + Zod for validation

**Backend:** FastAPI, SQLAlchemy 2.0 (async), Alembic, Pydantic v2, JWT auth (access + refresh tokens), Passlib/bcrypt, Uvicorn + Gunicorn (prod)

**Database:** PostgreSQL (Supabase for hosted, local Docker for dev)

**Background Jobs:** Celery + Redis (or Dramatiq/RQ as a lighter alternative) — OCR and LLM calls must NOT block the upload request

**AI:** OpenAI or Groq API, prompt-based categorization with structured JSON output, merchant-lookup fallback chain

**OCR:** Google Vision API (primary), Tesseract (fallback/offline)

**Caching:** Redis for analytics query caching and rate limiting

**Deployment:** Frontend on Vercel, Backend on Render/Fly.io, DB on Supabase, Object storage on AWS S3 (Cloudflare R2 as cheaper alt) — local disk only for local dev

**Observability:** Structured logging (structlog), Sentry for error tracking, basic request tracing

---

## 2. IMPROVEMENTS OVER THE BASELINE SPEC (build these in from day one)

1. **Async, queued OCR/AI pipeline** — Upload returns immediately with `status: processing`; a background worker does OCR → categorization → save, and the frontend polls or uses a WebSocket/SSE channel for live status. This is the single biggest architectural upgrade over a synchronous pipeline.
2. **Confidence-based routing** — If AI categorization confidence < threshold (e.g. 70%), flag the receipt for user review instead of silently guessing.
3. **Duplicate receipt detection** — Hash uploaded files (perceptual hash for images) + fuzzy-match merchant/amount/date to warn users before double-counting an expense.
4. **Soft deletes + audit log** — Never hard-delete financial records. Add an `audit_logs` table capturing who changed what and when (critical for anything tax-related).
5. **Multi-currency support** — Store amount in minor units (cents) + currency code; don't assume INR/USD only.
6. **Idempotent uploads** — Client sends an idempotency key so retried uploads (flaky mobile networks) don't create duplicates.
7. **Rate limiting** — Per-user rate limits on upload and AI endpoints (slowapi or Redis-backed) to control LLM API costs.
8. **Export functionality** — CSV and PDF export for reports (accountants live in spreadsheets and PDFs, not dashboards).
9. **Recurring expense detection** — Flag likely subscriptions (same merchant, similar amount, monthly cadence) for budgeting insights.
10. **Category learning loop, formalized** — Corrections table feeds a per-user merchant-override table, checked *before* the LLM call, so the system visibly gets smarter (cheaper + faster over time too).
11. **File validation & security hardening** — Strict MIME/type sniffing (not just extension), max file size, antivirus-style content scanning hook (stub acceptable for MVP), signed URLs for private storage.
12. **API versioning** — Prefix all routes `/api/v1/...` from day one.
13. **Structured error responses** — Consistent `{error_code, message, details}` shape across all endpoints; no raw stack traces to clients.
14. **Testing pyramid** — Unit tests (services), integration tests (API + DB via testcontainers), and a small set of E2E tests (Playwright) for the critical upload → categorize → dashboard flow.
15. **CI/CD** — GitHub Actions: lint, type-check, test, build on every PR; auto-deploy on merge to main.
16. **Accessibility & responsive design** — WCAG AA basics (labels, contrast, keyboard nav) since this doc explicitly wants a "professional, modern" UI.
17. **Dark mode** — Cheap to add with Tailwind, expected in modern SaaS.
18. **Onboarding flow** — Empty states with a guided first-upload prompt rather than a blank dashboard.

---

## 3. USER ROLES

**Normal User:** Register/Login, upload receipts, view/edit expenses, analytics, reports, export data, manage own categories/overrides

**Admin:** Manage users, view global stats, manage global categories, monitor AI accuracy (confidence distribution, correction rate), view audit logs, impersonate-for-support (with logging)

---

## 4. APPLICATION FLOW

```
User Login
 → Dashboard (empty state if no data)
 → Upload Receipt (idempotency key attached)
   → File validated & stored (S3/local)
   → Job queued, response returned immediately (status: processing)
   → Worker: OCR extracts text
   → Worker: Duplicate check
   → Worker: Merchant lookup (user overrides → global dictionary → LLM fallback)
   → Worker: Confidence scored; low-confidence flagged for review
   → Saved to PostgreSQL, audit log entry created
   → Frontend notified (poll or SSE) → Dashboard updates
 → User may correct category
   → Correction stored, user-specific override table updated
 → Analytics & tax reports generated (cached, invalidated on new data)
 → Export as CSV/PDF
```

---

## 5. DATABASE SCHEMA

```
Users
 - id (uuid, pk)
 - name
 - email (unique, indexed)
 - password_hash
 - role (enum: user, admin)
 - is_active
 - created_at, updated_at

Receipts
 - id (uuid, pk)
 - user_id (fk)
 - filename
 - storage_path
 - file_hash (for duplicate detection)
 - merchant
 - amount_cents (int)
 - currency (char(3), default per user locale)
 - tax_cents (int)
 - date
 - raw_text
 - category_id (fk)
 - confidence (float)
 - needs_review (bool)
 - status (enum: processing, completed, failed)
 - idempotency_key (unique per user)
 - is_deleted (soft delete)
 - created_at, updated_at

Categories
 - id (pk)
 - name
 - icon
 - color
 - is_global (bool) -- system default vs user-custom

MerchantOverrides
 - id (pk)
 - user_id (fk, nullable = global)
 - merchant_pattern
 - category_id (fk)

Corrections
 - id (pk)
 - receipt_id (fk)
 - predicted_category_id (fk)
 - corrected_category_id (fk)
 - created_at

Reports
 - id (pk)
 - user_id (fk)
 - month
 - total_expense_cents
 - tax_deductible_cents
 - generated_at
 - file_path (cached PDF/CSV, optional)

AuditLogs
 - id (pk)
 - user_id (fk)
 - action
 - entity_type
 - entity_id
 - before_state (jsonb)
 - after_state (jsonb)
 - created_at
```

---

## 6. FOLDER STRUCTURE

```
frontend/
  src/
    components/
    pages/
    hooks/
    services/
    charts/
    assets/
    lib/          # api client, query client, utils
    types/

backend/
  app/
    api/v1/
    models/
    schemas/
    services/
    auth/
    database/
    ai/
    ocr/
    workers/       # Celery tasks
    utils/
    config.py
    main.py
  alembic/
  tests/
    unit/
    integration/
    e2e/

infra/
  docker-compose.yml
  Dockerfile.backend
  Dockerfile.frontend

uploads/            # local dev only
docs/
.github/workflows/
README.md
```

---

## 7. REST API (v1)

```
POST   /api/v1/auth/register
POST   /api/v1/auth/login
POST   /api/v1/auth/refresh
POST   /api/v1/auth/logout

POST   /api/v1/receipts/upload
GET    /api/v1/receipts/{id}/status
GET    /api/v1/expenses
GET    /api/v1/expenses/{id}
PUT    /api/v1/expenses/{id}
DELETE /api/v1/expenses/{id}         # soft delete

GET    /api/v1/analytics/summary
GET    /api/v1/analytics/categories
GET    /api/v1/analytics/trend

GET    /api/v1/reports/monthly
GET    /api/v1/reports/tax
GET    /api/v1/reports/export?format=csv|pdf

GET    /api/v1/profile
PUT    /api/v1/profile

# Admin
GET    /api/v1/admin/users
GET    /api/v1/admin/stats
GET    /api/v1/admin/audit-logs
```

---

## 8. OCR PIPELINE

```
Receipt Image/PDF
 → File type & size validation
 → Perceptual hash → duplicate check
 → Google Vision OCR (fallback: Tesseract on failure/timeout)
 → Structured field extraction: merchant, line items, amount, tax, date
 → Confidence scoring on extraction quality
```

---

## 9. AI CATEGORIZATION PIPELINE

```
Step 1: Check user's MerchantOverrides table (learned from past corrections)
Step 2: Check global merchant dictionary
         Amazon -> Office Supplies
         Indian Oil -> Fuel
         Domino's -> Meals
         Jio -> Internet
         Microsoft -> Software
Step 3: If unmatched, call LLM with structured-output prompt:

  System: "You are an expense categorization engine. Return ONLY valid JSON:
  {\"category\": \"<one of: Office Supplies, Fuel, Travel, Meals, Software,
  Internet, Rent, Utilities, Other>\", \"confidence\": <0.0-1.0>}"

  User: "<raw OCR text>"

Step 4: If confidence < 0.7 → mark needs_review = true, surface in UI
Step 5: On user correction → write to Corrections + upsert MerchantOverrides
```

---

## 10. DASHBOARD

**Cards:** Total Expenses · This Month · Tax Deductible · Receipts Uploaded · Pending Review

**Charts:** Category Pie Chart · Monthly Trend · Top Merchants · Spending Timeline · Recurring Subscriptions

**Tables:** Recent Receipts · Largest Expenses · Needs Review Queue

---

## 11. SECURITY

- JWT access + refresh tokens, short-lived access tokens
- Bcrypt password hashing, password strength validation on register
- Input validation via Pydantic everywhere
- File size limits + strict MIME sniffing (not extension-based)
- SQL injection prevention via ORM (no raw string interpolation)
- Rate limiting on auth and upload/AI endpoints
- HTTPS enforced in production, HSTS headers
- Secrets via environment variables only, never committed
- Audit logging on all mutating operations
- CORS locked to known frontend origins

---

## 12. CODING STANDARDS

- Modular architecture, service layer pattern, repository abstraction for DB access
- Full type hints (Python) and TypeScript strict mode (frontend)
- Async endpoints throughout the backend
- Consistent, structured API error responses
- Environment config via `.env` + Pydantic Settings
- Conventional commits; one logical change per commit

---

## 13. TESTING

- Unit tests for services (categorization logic, OCR parsing, report calculations)
- Integration tests for API endpoints against a real test DB (testcontainers)
- Background worker tests (mock external OCR/LLM calls)
- Auth flow tests (register, login, refresh, expired token handling)
- A minimal E2E suite (Playwright) covering: register → upload → verify categorization → correct category → view dashboard → export report
- Target meaningful coverage on services/, not just line-count vanity metrics

---

## 14. CI/CD

- GitHub Actions: on PR → lint (ruff/eslint) → type-check (mypy/tsc) → test → build
- On merge to main → deploy backend to Render/Fly.io, frontend to Vercel, run Alembic migrations
- Environment secrets managed via GitHub Actions secrets / platform env vars

---

## 15. DEVELOPMENT ROADMAP

```
Day 1  FastAPI skeleton, PostgreSQL, Alembic, JWT auth, Docker Compose for local dev
Day 2  Receipt upload endpoint, S3/local storage, Celery + Redis wiring, OCR integration
Day 3  Merchant override system, AI categorization with confidence scoring, duplicate detection
Day 4  Expense CRUD, soft deletes, audit logging, correction learning loop
Day 5  Dashboard, charts, needs-review queue, caching layer
Day 6  Reports, CSV/PDF export, search & filters, recurring-expense detection
Day 7  Testing (unit/integration/E2E), CI/CD pipeline, deployment, documentation, accessibility pass
```

---

## 16. FUTURE ENHANCEMENTS (not in MVP scope, design for extensibility)

- Multi-business / multi-tenant workspaces
- Bank statement import & reconciliation
- Invoice scanning (distinct from receipts)
- Email receipt ingestion (forward-to-inbox)
- AI financial insights & natural-language querying ("how much did I spend on fuel last quarter?")
- Budget forecasting & alerts
- Fraud/anomaly detection
- Custom ML classifier trained from accumulated user corrections
- Mobile app (React Native, reusing the API)
- Webhooks for accounting software integrations (QuickBooks, Zoho, Tally)

---

## 17. INSTRUCTIONS FOR THE AI CODING ASSISTANT

Build this as a production-quality SaaS application, not a prototype. Use clean architecture, reusable components, modular FastAPI services, React best practices, normalized PostgreSQL schema, JWT authentication, robust validation, and comprehensive documentation.

Specifically:
- Implement the async job queue (Celery/Redis) from the start — do not build a synchronous OCR/AI pipeline and retrofit it later.
- Every feature ships with tests in the same PR/commit that introduces it.
- Every mutating endpoint writes an audit log entry.
- Confidence scores and the needs-review flag are first-class, visible in the UI, not an afterthought.
- Prefer explicit, typed schemas (Pydantic/Zod) at every API boundary — no untyped dict passing.
- Ask for clarification only when a decision would be costly to reverse (e.g., core schema design); otherwise make a reasonable, documented assumption and proceed.
- Commit incrementally with clear messages; don't produce one giant unreviewable commit.
- The UI should feel modern, responsive, accessible, and professional — this is a portfolio/resume-grade product, not a tutorial app.

---

## 18. RESUME TITLE & BULLETS

**AI Expense Intelligence Platform for Micro Businesses**

- Built a full-stack, production-style AI bookkeeping platform using React, FastAPI, PostgreSQL, Celery/Redis, and OCR.
- Designed an async receipt-processing pipeline combining OCR extraction with a hybrid merchant-lookup + LLM categorization engine, including confidence scoring and a human-in-the-loop review queue.
- Implemented a self-improving categorization system that learns per-user merchant overrides from user corrections.
- Designed secure JWT-authenticated REST APIs, audit logging, and rate limiting to protect sensitive financial data.
- Built analytics dashboards, CSV/PDF tax reports, and CI/CD pipelines with automated testing and deployment.
