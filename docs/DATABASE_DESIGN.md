# Database Design

## Current post-sprint schema and migration status (2026-11-25)

The **valuable local** `expense_pilot` database remains untouched at the inspected `ffc6c692fab8` revision. The observed-schema table below is an M0 audit snapshot, not a claim about the current ORM. Current models include additional M1–M9 tables/columns. Expenses now have nullable `currency_code VARCHAR(3)`; recurring expenses also have nullable currency. M9 leaves existing values NULL and preserves `NUMERIC(10,2)`, IDs, amounts, ownership and relationships. No inference or conversion occurs.

Current disposable migration heads are `ep_m9_currency_fresh_202611` and `ep_m9_currency_legacy_202611`. The full suite passed fresh-install and synthetic legacy M9 tests with schema/model comparison and an assertion that historical currency remains NULL. Paired revisions are `backend/alembic_fresh/versions/ep_m9_currency_fresh_202611.py` and `backend/alembic/versions/ep_m9_currency_legacy_202611.py`; both call `backend/migration_ops/m9_currency.py`.

Expense creation requires a supported code. Currency correction is an owner-scoped audited mutation; receipt OCR currency remains unconfirmed evidence until explicit review. Reports aggregate only within known codes and suppress amounts for unknown currency. Currencies requiring more than two fractional digits are excluded until amount-scale evolution is reviewed.

Fresh Compose installs have separate bootstrap/runtime/migration roles. Runtime uses `DATABASE_URL`; migrations prefer `MIGRATION_DATABASE_URL`. Role permissions were verified on disposable PostgreSQL: runtime DML allowed, DDL denied, and connection to an unrelated database denied. Live Compose startup did not become healthy, so container role bootstrap is unverified. Existing databases require explicit DBA-approved role/ownership/grant work before migration. Never run role provisioning or schema changes against `expense_pilot` during these tests.

See [Production Readiness Sprint](PRODUCTION_READINESS_SPRINT.md) for the detailed evidence and operational procedure.

## Safety and status

The inspected local PostgreSQL database is expense_pilot, at Alembic revision ffc6c692fab8. It contains users, expenses, receipts, and alembic_version. Column names/types broadly match current ORM models. No data was modified by the audit. Preserve every existing ID and record. Never assume currency for existing financial rows.

The M0 recovery plan supports the known local ffc revision through a paired forward-only legacy guard and supports empty installs through a separate fresh baseline. The valuable database remains at its known revision unless separately approved; M3 work has not run migrations against it.

## Current observed schema

| Table | Columns | Observed constraints/indexes |
|---|---|---|
| users | id integer, name varchar(100), email varchar(255), password_hash varchar(255), created_at timestamp | PK id; unique email index |
| expenses | id integer, merchant varchar(255), category varchar(100), amount numeric(10,2), expense_date date, notes text nullable, created_at timestamp, user_id integer | PK id; FK user_id → users.id |
| receipts | id integer, user_id integer, filename varchar(255), storage_path varchar(500), processing_status varchar(50), created_at timestamp, ocr_text varchar, ocr_provider varchar(50) nullable | PK id; FK user_id → users.id; non-unique index ix_receipts_id |
| alembic_version | version_num varchar(32) | PK version_num; observed value ffc6c692fab8 |

Default behavior is not fully uniform. expenses.created_at has a server-side CURRENT_TIMESTAMP default not represented as an ORM server default. User and receipt timestamps/status rely on Python-side defaults; corresponding database defaults were not observed. A later migration review should explicitly decide which defaults belong in PostgreSQL.

## Target logical model

- **User:** stable existing ID, name/email/password hash, role, active state, locale/timezone preferences, created/updated timestamps.
- **RefreshToken/Session:** user ID, hashed token identifier, expiry, rotation/revocation/reuse metadata, device/session metadata as privacy policy permits.
- **Category:** global or user-owned category, name, icon/color, active state.
- **Expense:** owner, merchant, category, amount in minor units, ISO currency, date/timezone semantics, tax amount/deductibility, notes, optional receipt link, created/updated/deleted timestamps.
- **Receipt:** owner, private storage key, original display name, content hash, idempotency key, MIME/size, processing status, OCR/provider version, extracted fields/confidence, duplicate relation/status, optional unique expense link, timestamps.
- **MerchantOverride:** owner-scoped normalized merchant pattern and category; optional global override only through an audited admin workflow.
- **Correction:** receipt/expense, predicted category, corrected category, actor, model/provider/version, timestamp.
- **AuditLog:** actor, action, entity, entity ID, before/after JSON with sensitive values redacted, request ID, timestamp.
- **ProcessingJob/Outbox:** durable task intent/state, attempt count, error classification, available/finished timestamps, idempotency key.
- **Report:** owner, period, report type, currency/tax scope, generated time, private export location if persisted.

MVP cardinality is one receipt per expense, enforced by a unique nullable receipt-to-expense association. Preserve flexibility to revise only if implementation evidence shows that one expense must support multiple receipts.

## Money and currency policy

The primary prompt requires integer minor units plus currency code. Before migrating the current Numeric(10,2) amount column, establish the currency of each existing record from authoritative data. No locale-based inference is allowed. Confirm currency exponent, rounding policy, tax rounding, and reporting conversion rules. Do not aggregate different currencies without an explicit conversion source and rate timestamp. A migration must preserve exact values and be tested against reconciled fixtures.

## Migration recovery rules

The on-disk chain is a9d0c6edbd24 → b165b53cab48 → 87dda0336f65 → 6e5dacdf1183 → 5393c1dc7ab6 → e3e32779df12 → ffc6c692fab8. The first migration alters expenses rather than creating it; b165 adds a non-null user_id without backfill; three revisions are no-ops. Receipt migrations are untracked in the repository baseline but the live database records their latest revision.

M0 must:
1. Preserve every migration and the current DB state.
2. Identify any other database that may have applied these IDs.
3. On disposable PostgreSQL only, verify fresh install and upgrade paths.
4. Choose a reviewed baseline/bridge strategy that preserves applied revision IDs and existing data.
5. Add migration tests for empty and supported prior schemas.

Never reset or stamp a database to make its revision number look correct. Never edit an applied revision casually. Keep schema changes additive and reversible where possible; document non-reversible data transformations and recovery steps.

### M0 disposable test evidence (2026-11-23)

- `alembic history` and `heads` show one head at `ffc6c692fab8`.
- Upgrade from an empty disposable PostgreSQL database fails at `a9d0c6edbd24` because it alters the absent expenses table. The transaction rolls back and leaves no tables.
- Upgrade from a representative pre-user expenses schema with no expense rows succeeded through the current head and produced users, expenses, receipts and alembic_version.
- The same representative schema with one existing expense row fails at `b165b53cab48`: it adds a non-null `user_id` without an owner backfill. The transaction rolls back and preserves the synthetic row.
- All disposable databases from the corrected run were cleaned. The valuable `expense_pilot` database received only read-only `SELECT 1`, catalog and revision queries.

Direct upgrade through the historical chain remains unsafe. M0 implements a router that avoids this chain for fresh databases and adds a forward-only validation revision after the known local head. The local database itself was not upgraded.

## M0 migration architecture (implemented)

### Environment and history evidence

The project owner confirms that the only application database ever connected to ExpensePilot is the local PostgreSQL database. Repository inspection found no populated deployment environment: `docker-compose.yml` is empty, `.github/workflows/`, `infra/`, and `scripts/` contain only `.gitkeep`, and there are no Dockerfiles, hosted-database manifests, or CI workflows. `.env.example` documents a local PostgreSQL URL shape; the actual backend `.env` was not printed. No Supabase, Render, Railway, Neon, or other hosted connection is configured in the repository. This is consistent with, but does not replace, the owner's confirmation.

The local DB is at `ffc6c692fab8`, so its recorded history includes the existing linear chain. The historical files/revision IDs remain unchanged. The new legacy guard is `ep_legacy_guard_202611`; the fresh baseline is `ep_fresh_base_202611`.

### Ownership evidence

Read-only aggregate inspection found 1 user, 3 expenses, 0 null `user_id` values, 1 distinct owner, 0 dangling user references, and an `expenses.user_id` foreign key to `users.id`. Thus every currently stored local expense has an explicit relational owner link to an existing user. No audit table was found. This supports the current database mapping; it does not authorize assigning an owner to ownerless rows in a different or historical schema. Currency remains unknown and must not be inferred.

### Forward-only layout

1. **Freeze historical revisions.** Do not edit, delete, rename, or reuse any existing revision ID. Keep the local database at its current revision and preserve all rows/IDs.
2. **Legacy database lane.** `ep_legacy_guard_202611` follows `ffc6c692fab8` and validates the known schema and owner links without changing business schema or records. M1's paired `ep_m1_legacy_202611` revision adds its additive schema. The valuable local DB remains at ffc unless separately approved for migration.
3. **Fresh-install lane.** `backend/alembic_fresh/versions/ep_fresh_base_202611.py` creates the M0 users, expenses, and receipts schema; `ep_m1_fresh_202611` applies M1's shared additive operation. `backend/migrate.py` selects this version location for an empty database; Alembic executes the migrations and records the resulting head. It never routes fresh installs through the defective historical root and never stamps a revision.
4. **One operator command.** From `backend`, use `python migrate.py history` to inspect both heads and `python migrate.py upgrade` to detect an empty DB or supported revision and route it. It refuses unversioned non-empty schemas, unknown revisions, multiple version rows, or a non-matching known legacy schema. Future schema changes must add equivalent revisions to both lineages, keep one head per lineage, and test both paths before release. Prefer shared migration operation functions for paired revisions to reduce drift.
5. **Earlier historical revisions.** The router intentionally refuses revisions before `ffc6c692fab8`. Those states are unsupported until an exact disposable fixture and safe forward path are implemented. In particular, never run `b165b53cab48` across populated expenses without authoritative owners. No such hosted database is known per project-owner confirmation.

### Compatibility matrix and validation scenarios

| Starting state | Proposed handling | Required test / gate |
|---|---|---|
| Empty database | Supported through the fresh baseline and subsequent M1 revision. | Passed: disposable upgrade to `ep_m1_fresh_202611`; table/column types, nullability, PKs, FKs, indexes, and model consistency checked. |
| Users exist, no expenses | Not supported unless the database has a known supported Alembic revision. | Add a revision-matched fixture before claiming support. |
| Expenses exist and have trusted owners | Supported at verified local ffc lineage and descendants after the guard. | Passed: disposable clone; schema and all user/expense/receipt rows compared before/after; owner and PK values preserved. |
| Expenses exist without owners | Refused; no owner assignment is attempted. | Historical upgrade failure is covered by prior disposable investigation; never proceed without authoritative mapping. |
| Local DB already at `ffc6c692fab8` | Supported through the guard and M1 forward revision. | Passed on a disposable clone; resulting revision `ep_m1_legacy_202611`; original columns and all user/expense/receipt records compared, with IDs and owners preserved. |
| DB at an earlier known revision | Explicitly unsupported; router refuses. | Before support, build a matching disposable fixture and owner-safe forward path. |
| Same revision IDs applied in another DB | Historical IDs stay untouched; only the confirmed local DB is known. | Test a clone at ffc; do not rewrite or stamp. |

Rollback for additive schema-only changes should use a reviewed reverse migration only when it cannot drop or truncate customer data. Any data transformation requires a backup/restore plan and explicit approval; destructive downgrade is not a recovery strategy. A tested database backup/restore is a prerequisite before production use.

### Risks and unresolved decisions

- Two Alembic lineages create revision-pairing overhead and divergence risk. The router and paired-revision process reduce ambiguity but do not eliminate this cost.
- Historical revision files were untracked in the initial working tree and are preserved, but their provenance and any copies elsewhere are not independently verifiable. The owner confirms only the local DB was used; retain the files as present.
- Exact schema at each earlier revision is inferred from migration operations until recreated in fixtures; the router refuses those revisions, and they are not advertised as supported.
- Existing expense currency is unknown. No money migration may proceed until authoritative currency is established per record.
- Compare the local DB's schema in full (including defaults and indexes) against a protected snapshot before an actual migration is proposed.

## Index and integrity direction

Add indexes based on observed query patterns, likely owner/date, owner/category/date, status/created_at for review work, and normalized merchant keys. Avoid redundant indexes: receipts.id already has a primary key and a separate non-unique ID index was observed. Enforce unique user email, per-user idempotency keys, and receipt/expense MVP cardinality. Add database checks for valid amount/currency/state only after their semantics are defined.

## M1 schema additions

M1 keeps the existing integer IDs, table names, relationships, `NUMERIC(10,2)` expense amount, and current records. It does not add a currency assumption or convert monetary values.

| Table | M1 additions | Safety behavior |
|---|---|---|
| `users` | `role` (`user` default), `is_active` (true default), nullable `updated_at` | Existing users receive least-privilege `user` role; no existing account is promoted. |
| `expenses` | Nullable `updated_at`, nullable indexed `deleted_at` | Existing expenses remain active; delete records a timestamp and restore clears it. |
| `refresh_tokens` | User FK, unique SHA-256 token digest, family ID, created/expiry/revocation timestamps, replacement digest | Raw refresh values are never stored. Rotation and reuse revocation are family-scoped. |
| `audit_logs` | Nullable actor FK, action, resource type/id, request ID, JSON metadata, creation time | No password, token, OCR content, or credential values are placed in audit metadata. |

The paired revisions `backend/alembic/versions/ep_m1_legacy_202611.py` and `backend/alembic_fresh/versions/ep_m1_fresh_202611.py` call the shared additive implementation in `backend/migration_ops/m1_core.py`. Their downgrade handlers deliberately refuse destructive rollback. Use the migration router and add a new paired revision from each current head for the next change. The test suite verifies both current supported starting paths using disposable PostgreSQL databases; its legacy fixture is a read-only clone of the local `expense_pilot` database.

## M3 receipt schema and paired migration

The working tree adds `ep_m3_legacy_202611` after `ep_m1_legacy_202611` and `ep_m3_fresh_202611` after `ep_m1_fresh_202611`. Both call `backend/migration_ops/m3_receipts.py`. The migration is additive: it adds nullable hash/size/media/idempotency, duplicate and expense references, extracted/corrected JSON, confidence/provider version, review timestamp and safe error code fields, plus `receipt_processing_jobs`. It does not rewrite old revisions, alter existing types, backfill historical currency, assign owners, or delete/recreate records. Nullable `expense_id` is unique to enforce the MVP one-receipt-per-expense relation. Existing receipts gain no inferred processing content.

Apply schema changes only through `python migrate.py history` review followed by `python migrate.py upgrade` against an explicitly intended disposable or approved development database. Test both fresh and known ffc-derived lineages. The M3 PostgreSQL migration tests have been updated to expect the paired M3 heads and verify the pre-M3 columns/constraints/data stay identical, but were skipped in the current environment because no local PostgreSQL test admin URL is configured. The valuable local database remains untouched.

New M3 schema objects are `receipts.content_sha256`, `byte_size`, `media_type`, `idempotency_key`, `duplicate_of_id`, `expense_id`, `extracted_fields`, `corrected_fields`, `field_confidence`, `ocr_provider_version`, `reviewed_at`, `last_error_code`, and `receipt_processing_jobs` (`receipt_id`, `status`, `attempts`, timestamps). `ReceiptProcessingJob` is the database source for pending work; Celery/Redis carries only receipt IDs. Existing rows are not silently inserted into the processing queue.

## M4 AI analysis and merchant preference schema

The paired M4 revisions `ep_m4_legacy_202611` and `ep_m4_fresh_202611` call the shared additive operation in `backend/migration_ops/m4_ai.py`. Follow-up paired revisions `ep_m4_lifecycle_legacy_202611` and `ep_m4_lifecycle_fresh_202611` call `backend/migration_ops/m4_ai_lifecycle.py` to add `attempts` and `was_corrected`; the original M4 revisions remain unchanged.

| Table | Purpose / constraints |
|---|---|
| `ai_analyses` | One record per receipt (`receipt_id` unique), owner FK, lifecycle status/attempts, suggested category/confidence, normalized merchant, explanation/signals, provider/model, decision source, review flag and timestamps. Foreign keys cascade only when the owning account/receipt is deleted by an explicit data lifecycle operation. |
| `merchant_preferences` | Owner FK, unique `(user_id, merchant_key)`, original alias, normalized merchant, optional category, timestamps. Category is nullable to retain merchant-only corrections without inventing a classification. |

The tables preserve the distinctions between OCR source (`receipts.extracted_fields`), AI suggestion (`ai_analyses`), and user correction (`receipts.corrected_fields` plus `reviewed_at`). Analysis rows and preferences are queried by owner. No existing expense category, amount, currency, user ID, or receipt ID is backfilled or changed. Confidence values are not calibrated until M4's labeled-corpus work is complete. Run both paired migration paths on disposable PostgreSQL before considering any non-disposable database.

## M8 recurring-expense schema

The paired M8 revisions `ep_m8_recurring_legacy_202611` and `ep_m8_recurring_fresh_202611` invoke shared additive operations in `backend/migration_ops/m8_recurring_expenses.py`.

| Table | Purpose / constraints |
|---|---|
| `recurring_expenses` | Owner-scoped detected pattern and user lifecycle (`suggested`, `confirmed`, `dismissed`, `inactive`), normalized merchant key, cadence, expected amount/range, evidence level, and timestamps. Unique owner/pattern key makes detection idempotent. |
| `recurring_expense_evidence` | Links a suggestion to supporting expense IDs; unique suggestion/expense pair and foreign keys prevent duplicate evidence links. API reads revalidate owner and active expense status. |

Detection reads only the authenticated owner's non-deleted expenses and is bounded to 5,000 records/eight years. It requires three matching transactions and checks cadence windows and a configured amount tolerance. User confirmation is stored; deactivation preserves history. It does not create expenses, infer currency, or combine monetary values across currencies. No existing expense rows, IDs, amounts, or ownership are changed by the migration. Current disposable migration heads are `ep_m8_recurring_fresh_202611` and `ep_m8_recurring_legacy_202611`. The valuable local `expense_pilot` database was not upgraded.

One synthetic query comparison seeded 200,000 generated rows and compared the recurrence-shaped query with/without a candidate partial index. A single 20.09 ms vs 5.87 ms sample is not a reliable production benchmark; no index migration was added. Repeat with representative cardinality and repeated warm/cold runs before making a schema decision.
