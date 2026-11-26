# M0 — Repository Recovery and Stabilization

## Objective

Preserve the repository's existing work and local data, make development setup reproducible, and establish a safe database/migration baseline before feature implementation.

## Features and work

- Inventory branches, modified tracked files, untracked work, local settings, uploads, and relevant commits before touching the tree.
- Preserve the uncommitted receipt/OCR code, migrations, requirements changes, and receipt images. Preserve the original master prompt and historical progress tracker unchanged.
- Keep synchronous SQLAlchemy during M0.
- Normalize backend/requirements.txt encoding without changing the declared dependency set.
- Align Settings, .env.example, and setup documentation. A boolean DEBUG must be valid. Optional OCR must not require Google credentials at API startup.
- Record database name/target, alembic_version, actual schema, constraints/indexes, and differences from models without changing data.
- Reconcile tracked and untracked migrations. Validate fresh install and upgrade paths only on disposable PostgreSQL instances.
- Establish backend test structure and repair the health endpoint response contract.
- Keep frontend lint/typecheck reproducible and document current frontend/backend startup commands after verified.

## Dependencies

None. M0 precedes all implementation milestones.

## Relevant modules and files

AGENTS.md, README.md, .env.example, backend/requirements.txt, backend/app/core/settings.py, backend/app/main.py, backend/app/api/dependencies.py, backend/app/schemas/health.py, backend/alembic.ini, backend/alembic/env.py, backend/alembic/versions/, backend/tests/, frontend/package.json, docs/DEVELOPMENT_STATUS.md.

## Database changes

No changes to the valuable local database. Inventory and inspect read-only. Any migration testing uses disposable databases. Preserve current IDs and rows. Do not choose a currency for current expenses without explicit evidence.

## Testing requirements

- Settings tests for required variables, boolean DEBUG, and stable env-file resolution.
- Import/startup test with OCR credentials absent.
- Health endpoint contract test.
- PostgreSQL migration test from empty DB and from supported prior schema on disposable instances.
- Model/schema comparison for types, nullability, defaults, FKs, indexes and uniqueness.
- Requirements parser validation without installing dependencies.
- Frontend lint and type-check.

## Acceptance criteria

- Existing user changes and local uploads remain intact.
- Original master prompt is preserved unchanged; historical tracker remains unchanged.
- A clean developer setup can follow documented steps without committed secrets.
- API starts without Google credentials when OCR is unused.
- Migration strategy is documented and proven on disposable DBs; the local database remains untouched.
- Verified and unverified functionality is accurately recorded.

## Completion checklist

- [ ] Preserve and inventory pre-existing work.
- [ ] Requirements encoding repaired and exact packages preserved.
- [ ] Environment names/types documented and tested.
- [ ] Google Cloud is not an application startup dependency.
- [ ] Live DB state documented read-only.
- [ ] Fresh and upgrade migrations validated on disposable DBs.
- [ ] Backend test dependencies/setup documented without using live DB.
- [ ] Health contract passes.
- [ ] Current status and setup instructions updated with evidence.
