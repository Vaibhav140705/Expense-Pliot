# API Documentation

API base path: `/api/v1`. Current endpoint contracts below reflect implemented backend behavior. Authenticated endpoints use `Authorization: Bearer <access_token>`.

## Authentication and session behavior

Registration and login accept JSON. Access tokens are returned in JSON and expire after the required `ACCESS_TOKEN_EXPIRE_MINUTES` setting (the checked-in example uses 30 minutes). The login response sets `expensepilot_refresh` as HttpOnly under `AUTH_COOKIE_PATH` and `expensepilot_csrf` as JavaScript-readable at `/` so the frontend can read it. Both cookies use the configured SameSite, optional domain, and Secure policy. The CSRF value is HMAC-signed and must be copied exactly into `X-CSRF-Token` for refresh and logout. The API does not accept refresh tokens in request JSON or persist browser access tokens.

Production must use HTTPS and Secure cookies. Secure cookies default on when `DEBUG=false`; local development can use `DEBUG=true` with the Vite same-origin `/api` proxy. For cross-origin browser clients, configure explicit `FRONTEND_ORIGINS`, TLS, and a compatible SameSite/domain policy. Never use `SameSite=None` without Secure.

### `POST /auth/register`

Request: `{ "name": "Example Shop", "email": "owner@example.com", "password": "at-least-12-characters" }`. Password length is 12–128 characters. Email is normalized to lowercase. Returns `201` with the user profile; duplicates return `409`.

### `POST /auth/login`

Request: `{ "email": "owner@example.com", "password": "..." }`.

Response: `{ "access_token": "...", "token_type": "bearer", "expires_in": 1800 }` with the checked-in example's 30-minute setting, plus refresh and CSRF `Set-Cookie` headers. Invalid credentials return `401`.

### `POST /auth/refresh`

No JSON credential is accepted. Browser sends the refresh cookie automatically and must send the CSRF cookie value in `X-CSRF-Token`. Success rotates the refresh token and returns a new access token. Reuse of a revoked token revokes the entire token family and returns `401`.

### `POST /auth/logout`

Requires the same refresh cookie and CSRF header. Revokes the current refresh session and clears both cookies. Returns `204`. Existing access JWTs remain usable until their short expiry; password change revokes all refresh sessions for that user.

### `GET /auth/me`, `PATCH /auth/me`, `POST /auth/password`

`GET /auth/me` returns `{ id, name, email, role, created_at }`. `PATCH` accepts `{ "name": "Updated name" }`. Password change accepts `{ "current_password": "...", "new_password": "at-least-12-characters" }` and returns `204`. Password changes are audited and revoke active refresh tokens.

### `GET /admin/health`

Requires a valid access token and role `admin`; normal users receive `403`. This is a minimal role-gate endpoint, not the full M6 admin console.

## Expenses

All expense routes are user-scoped. Private resources owned by another user are reported as `404`.

- `POST /expenses` creates a record from `{ merchant, category, amount, currency_code, expense_date, notes? }` and returns `201`. `currency_code` is required and must be a supported uppercase ISO code.
- `GET /expenses/{id}` retrieves one active record.
- `GET /expenses` returns an array and accepts `q`, `category`, `merchant`, `date_from`, `date_to`, `order_by`, `direction`, `limit`, and `offset`. `limit` is 1–100 (default 50); `offset` is nonnegative. `order_by` is whitelisted to `expense_date`, `created_at`, `amount`, `merchant`, or `category`; direction is `asc` or `desc`. Pagination totals are returned in `X-Total-Count`, with `X-Limit` and `X-Offset`.
- `PUT /expenses/{id}` replaces the editable expense fields.
- `PATCH /expenses/{id}/currency` accepts `{ "currency_code": "USD" }` to confirm or correct an owned expense's currency. The change is audited; currency is never inferred.
- `DELETE /expenses/{id}` soft-deletes and returns `204`.
- `POST /expenses/{id}/restore` restores an owned soft-deleted record and returns `204`.

Amount must be positive and fit the existing `NUMERIC(10,2)` column. Currency codes requiring more than two fractional digits are currently unsupported. Historical records can retain `currency_code: null` until an owner confirms it. Merchant/category must be nonblank. Date ranges where `date_from > date_to` are rejected. Normal list/detail endpoints omit deleted rows.

## Dashboard

### `GET /dashboard/summary`

Requires authentication. Returns a summary calculated from the requesting user's active expenses only; soft-deleted rows are excluded. Response includes scalar totals only when all counted records have one confirmed currency, plus `totals_by_currency` and `current_month_totals_by_currency`; monthly/category/merchant points include `currency_code`. Unknown-currency amounts are not totaled; unlike codes are never combined or converted.

## Receipts and health

All receipt endpoints require a bearer access token and scope reads/writes/files to the current user. Stored filesystem paths are never returned.

- `POST /receipts/upload` accepts multipart `file`, optional `Idempotency-Key` (1–128 characters), and responds `202` after validating and durably storing the receipt and job intent. Upload requires `.png`, compatible `image/png` or `application/octet-stream`, a valid PNG signature/chunk CRC/data stream, valid bounded dimensions, and `MAX_RECEIPT_UPLOAD_BYTES` (10 MiB default). Unsupported or mismatched content is `415`, malformed PNG is `422`, and oversized files are `413`. A repeated idempotency key returns the owner's original receipt. Exact content duplicates are retained with a duplicate link and `review_required` status; cross-user duplicate information is never queried or returned.
- `GET /receipts?limit=50&offset=0` lists the caller's receipts. Pending/queued/processing work is polled by the frontend.
- `GET /receipts/{id}` returns status and available extraction metadata. Another user's receipt returns `404`.
- `GET /receipts/{id}/status` returns only the owned receipt's processing status, attempt count and safe error code.
- `GET /receipts/{id}/file` returns the private image only after owner authorization, with `Cache-Control: private, no-store` and `X-Content-Type-Options: nosniff`.
- `POST /receipts/{id}/retry` dispatches an owned failed or pending job and responds `202`. The database job remains the recovery source when Redis is unavailable; Celery beat redispatches pending/retrying rows.
- `PATCH /receipts/{id}/review` accepts corrected `merchant`, ISO `date`, `subtotal`, `tax`, `total`, and/or a supported ISO currency code explicitly selected by the user. Corrections are stored separately; `ocr_text` and original extracted values remain intact. OCR currency is evidence only and is never confirmed automatically. For a duplicate warning, `keep_as_separate: true` records explicit user review and clears the warning.
- `POST /receipts/{id}/associate` accepts `{ "expense_id": 123 }` and links only an active expense owned by the same user. One receipt per expense is enforced by a unique constraint. A user-confirmed receipt currency may fill an unknown expense currency; a mismatch returns `409`. Confirmation and audit entries share the transaction.

OCR runs in Celery workers using `OCR_PROVIDER` (provisional local `tesseract`; optional existing `google_vision`). Tesseract confidence is collected from TSV output; providers without measured confidence produce no numeric confidence, routing the receipt to review. `REDIS_URL` is not needed for startup but is required to run the worker/beat processes. No real OCR provider or broker was available during this M3 verification. PaddleOCR and EasyOCR have no adapters/benchmarks yet.
- `GET /health` is unauthenticated and reports API health; it does not prove database readiness.

## AI categorization and merchant preferences (M4)

AI access requires the bearer token. `AI_PROVIDER=none` is the default and does not require an API key. With `openai` or `groq`, the matching key, model, base URL, and `AI_REQUEST_TIMEOUT_SECONDS` are read from backend environment configuration. Keys and provider configuration are never returned by API responses.

- `GET /ai/status` returns the selected provider name and whether credentials are configured; it does not disclose key material.
- `GET /ai/categories` returns the bounded AI category taxonomy. Existing expense category strings are not rewritten.
- `POST /receipts/{id}/analyze` queues re-analysis for an owned receipt whose OCR is ready and returns `202` with analysis state. A pending DB row remains recoverable if broker dispatch fails.
- `GET /receipts/{id}/analysis` returns the requesting owner's suggestion/status, confidence (0–100), normalized merchant, brief explanation, signals, provider/model, decision source, review flag, and timestamps. Missing analysis returns `404`.
- `PATCH /receipts/{id}/corrections` accepts `{ "merchant?": "...", "category?": "...", "save_preference": true }`. At least merchant or category is required. Category must be in `/ai/categories`. Corrections are audited and stored separately from original OCR; by default a correction creates/updates only that user's preference keyed by the original merchant alias.
- `GET /merchant-preferences`, `POST /merchant-preferences`, `PATCH /merchant-preferences/{id}`, and `DELETE /merchant-preferences/{id}` manage personal alias → normalized merchant/category mappings. Foreign IDs return `404`.
- `GET /admin/ai/metrics` is admin-only and returns aggregate analysis/review/failure/confidence metrics without receipt content or user-level rows.

The provider receives only merchant, short description/line items when available, total, date, payment method, and currency evidence. Receipt images, raw OCR text, account IDs, and database IDs are not sent. A high score is not approval: if an AI analysis exists, association requires a user correction/confirmation that marks it reviewed. Missing provider keys or provider errors leave OCR data intact for manual review. Live providers and Celery/Redis were not invoked during automated tests.

## Error contract

Handled errors use `{ "error_code": "...", "message": "...", "details": {}, "request_id": "..." }` and include `X-Request-ID`. Validation details include location/type/message but omit raw submitted values to avoid echoing passwords. HTTP codes use `401` unauthenticated, `403` forbidden/CSRF failure, `404` inaccessible or missing resource, `409` duplicate, and `422` invalid input. Unexpected errors return a safe `500 INTERNAL_ERROR`; logs carry the request ID and error type without exception text.

## Verification status

Backend integration tests cover authentication, expenses, dashboard, receipts, M4 AI APIs, owner isolation, corrections, preferences, aggregate admin metrics, and worker processing with mocks on SQLite and opt-in disposable PostgreSQL. Current exact run results are in `docs/DEVELOPMENT_STATUS.md` and `docs/milestones/M4.md`. Live provider, live worker/broker, and browser verification are not implied by API tests.

## Financial reporting and analytics (M5)

All `/reports` routes require bearer authentication and infer the owner only from the authenticated principal. Shared filters are `period` (`this_month`, `last_month`, `last_3_months`, `last_6_months`, `this_year`, `last_year`, or `custom`), optional inclusive `start_date`/`end_date`, `category`, `merchant`, and `search`. Custom dates are both required, ordered, and limited to a maximum ten-year range. Detail pagination is `page` (1-based) and `page_size` (1–100); sorting is allowlisted to date, merchant, category, or amount.

- `GET /reports/overview` returns total/count/average/high/low, merchant/category counts and aligned prior-period changes.
- `GET /reports/categories` returns totals, transaction count, average, percent share, and highest/lowest labels.
- `GET /reports/merchants?limit=5|10|0` returns top 5, top 10, or full merchant analytics; corrected or normalized merchant names are preferred where present.
- `GET /reports/trends` returns daily, weekly, or monthly date buckets and period comparison.
- `GET /reports/expenses` returns sorted, filtered, paginated expense rows with receipt/review metadata and the total for the same filtered result.
- `GET /reports/tax-summary` is organizational bookkeeping information only; it does not calculate tax or legal deductibility.
- `GET /reports/export/csv?kind=expenses|categories|merchants` streams UTF-8 CSV in bounded expense pages; formula-leading text is escaped and database IDs are omitted.
- `GET /reports/export/pdf` returns a paginated PDF for the same filters. Printable detail is capped at 200 rows; CSV is the complete result.

Expenses now have nullable currency codes. Reports expose `currency_status` (`configured`, `unknown`, `mixed`, or `empty`), `currency_code` only for a single confirmed code, and `totals_by_currency`. Unknown-currency rows have no monetary subtotal; mixed/unknown ranges return null scalar totals/comparisons. CSV/PDF label each code or unknown currency. No exchange rate, currency, tax jurisdiction, or deductibility status is inferred.

## Recurring expenses (M8)

All routes are under `/api/v1/recurring-expenses`, require authentication, and derive the owner from the authenticated principal.

- `POST /detect` scans that owner's active expenses and creates/reuses explainable candidates. Returns counts and suggestions; candidates require at least three supporting transactions and never create future expenses.
- `GET /` lists the owner's persisted patterns and supporting transaction evidence. Optional status filtering is supported.
- `POST /{id}/confirm` confirms a suggestion and stores the lifecycle decision.
- `POST /{id}/dismiss` dismisses a suggestion; repeated detection does not recreate it.
- `PATCH /{id}` corrects supported cadence/expected amount details for an owned pattern.
- `POST /{id}/deactivate` moves a confirmed pattern to inactive while retaining history.

Responses explain merchant identity, cadence, transaction count/dates, amount range/consistency, and evidence level derived from actual matching records. Candidates and evidence are separated by confirmed currency; unknown-currency expenses are excluded from detection. No cross-currency total or conversion is produced. Foreign IDs return not-found. Mutations have audit events. See typed Pydantic schemas in `backend/app/schemas/recurring_expense.py` for exact request and response fields.
