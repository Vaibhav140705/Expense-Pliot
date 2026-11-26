# Backup and recovery

Backups are operator-run; the application does not automatically create or verify production backups. Store encrypted backups off-host with access control and retention that meets the business's requirements. Back up the database and receipt files as one recovery set.

## PostgreSQL logical backup

This example reads the mounted secret inside the Postgres container and passes it only in the `pg_dump` process environment; do not enable shell tracing or print the secret.

```sh
docker compose --env-file .env.production exec -T postgres sh -c '
  export PGPASSWORD="$(cat /run/secrets/postgres_password)"
  exec pg_dump -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom
' > "backup-expensepilot-$(date -u +%Y%m%dT%H%M%SZ).dump"
```

Protect the resulting dump as sensitive financial and personal data. Verify a backup by listing its archive contents (`pg_restore --list`) and periodically restoring it to an isolated disposable PostgreSQL database, checking key tables and row counts. A successful `pg_dump` exit alone is not a restore test.

## Receipt-volume snapshot

Quiesce writes first, then archive the Compose named volume (the top-level Compose name makes its default Docker name `expensepilot_receipt_data`):

```sh
docker compose --env-file .env.production stop backend celery_worker celery_beat
docker run --rm \\
  -v expensepilot_receipt_data:/source:ro \\
  -v "$PWD:/backup" \\
  alpine:3.21 tar -czf "/backup/expensepilot-receipts-$(date -u +%Y%m%dT%H%M%SZ).tar.gz" -C /source .
```

Keep this archive paired with the corresponding database dump. Confirm it can be listed with `tar -tzf`; periodically extract it to a new disposable volume and verify the files referenced by test receipt rows.

## Receipt files and Redis

The `receipt_data` named volume stores uploads and is shared by API and worker containers. Quiesce uploads/workers or use a filesystem snapshot with a consistent database snapshot, then archive the volume through a temporary helper container using a read-only mount. Encrypt and store that archive with the matching database dump. Never publish receipt files as CI artifacts.

Redis has AOF enabled with `appendfsync everysec` plus periodic RDB snapshots. PostgreSQL remains authoritative for processing state and outbox intent; Redis is reconstructible broker state, not the financial record. Retain Redis persistence for short broker recovery, but restore database and files first and allow the dispatcher to resubmit pending work. Avoid applying eviction to task keys: Redis is configured `noeviction` with a 384 MiB cap, so monitor memory and provision capacity.

## Restore

1. Stop API, worker, and Beat to prevent writes and task dispatch.
2. Restore the database dump into a separately named recovery database first; do not overwrite an existing target until ownership, database name, archive timestamp, and restore result are reviewed.
3. Restore the matching receipt volume snapshot to a separate volume and verify referenced files exist.
4. Validate Alembic revision, representative account/expense/receipt counts, ownership relationships, and application readiness in the isolated recovery stack.
5. Switch service configuration only after verification and an explicit operator decision. Preserve the original database and backup until recovery is accepted.

For an isolated Postgres restore, create a new recovery database and restore the dump without `--clean` or other drop behavior:

```sh
docker compose --env-file .env.production exec -T postgres sh -c '
  export PGPASSWORD="$(cat /run/secrets/postgres_password)"
  createdb -h 127.0.0.1 -U "$POSTGRES_USER" expensepilot_recovery
  exec pg_restore --no-owner --no-acl -h 127.0.0.1 -U "$POSTGRES_USER" -d expensepilot_recovery
' < backup-expensepilot.dump
docker volume create expensepilot_receipt_data_recovery
docker run --rm \\
  -v expensepilot_receipt_data_recovery:/target \\
  -v "$PWD:/backup:ro" \\
  alpine:3.21 sh -c 'tar -xzf /backup/expensepilot-receipts.tar.gz -C /target && chown -R 10001:10001 /target'
```

These commands are procedures only; they were not run as part of M6.

Migrations have no automatic downgrade. Recovery uses forward repair or a reviewed backup restore. Record the chosen backup, target, verification, and any data-loss interval in the incident record. Do not run restore steps against the valuable local `expense_pilot` database.
