"""Opt-in disposable PostgreSQL tests for both Alembic lineages.

Requires EXPENSEPILOT_TEST_ADMIN_URL targeting the local `postgres` database.
The legacy clone check additionally requires EXPENSEPILOT_MIGRATION_SOURCE_URL
pointing to the known local `expense_pilot` database. Only generated test DBs
with the expensepilot_m0test_ prefix are created or dropped.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import unittest
from unittest.mock import patch

from alembic import command
from alembic.script import ScriptDirectory
import sqlalchemy as sa
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import URL, make_url

os.environ["DEBUG"] = "true"
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = ""

import migrate
from app.db.base import Base
from app.models import Expense, Receipt, User
from postgres_test_support import (
    LOCAL_HOSTS,
    create_disposable_database,
    drop_disposable_database,
    get_admin_url,
)


class PostgresMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.admin_url = get_admin_url()
        if cls.admin_url is None:
            raise unittest.SkipTest(
                "Set EXPENSEPILOT_TEST_ADMIN_URL for disposable PostgreSQL migration tests."
            )

    def setUp(self) -> None:
        self.database_name, self.database_url = create_disposable_database(self.admin_url)

    def tearDown(self) -> None:
        if getattr(self, "database_name", None):
            drop_disposable_database(self.admin_url, self.database_name)

    def upgrade_database(self) -> None:
        database_url = self.database_url.render_as_string(hide_password=False)
        with patch.dict(os.environ, {"DATABASE_URL": database_url}):
            with patch.object(migrate.settings, "database_url", database_url):
                migrate.upgrade()

    def test_fresh_empty_database_upgrade_matches_models(self) -> None:
        self.upgrade_database()

        engine = create_engine(self.database_url, echo=False)
        try:
            inspector = inspect(engine)
            self.assertEqual(
                set(inspector.get_table_names()),
                {"users", "expenses", "receipts", "receipt_processing_jobs", "refresh_tokens", "audit_logs", "ai_analyses", "merchant_preferences", "recurring_expenses", "recurring_expense_evidence", "alembic_version"},
            )
            self.assert_model_schema(inspector)
            with engine.connect() as connection:
                revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
            self.assertEqual(revision, "ep_m9_currency_fresh_202611")
        finally:
            engine.dispose()

    def test_synthetic_legacy_database_upgrade_preserves_user_expense_receipt_rows(self) -> None:
        """Build a valid prior schema using historical revisions without reading local data."""
        engine = create_engine(self.database_url, echo=False)
        try:
            legacy = sa.MetaData()
            sa.Table(
                "expenses",
                legacy,
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("merchant", sa.String(255), nullable=False),
                sa.Column("category", sa.String(100), nullable=False),
                sa.Column("amount", sa.Numeric(10, 2), nullable=False),
                sa.Column("expense_date", sa.Date(), nullable=False),
                sa.Column("notes", sa.Text(), nullable=True),
                sa.Column("created_at", sa.DateTime(), nullable=True, server_default=sa.text("CURRENT_TIMESTAMP")),
            )
            legacy.create_all(engine)
        finally:
            engine.dispose()

        database_url = self.database_url.render_as_string(hide_password=False)
        with patch.dict(os.environ, {"DATABASE_URL": database_url}):
            with patch.object(migrate.settings, "database_url", database_url):
                historical_config = migrate.migration_config()
                command.upgrade(historical_config, "b165b53cab48")

                engine = create_engine(self.database_url, echo=False)
                try:
                    with engine.begin() as connection:
                        connection.execute(
                            text("INSERT INTO users (id, name, email, password_hash, created_at) VALUES (7, 'Synthetic owner', 'synthetic@example.test', 'fixture-hash', '2026-11-24 12:00:00')")
                        )
                        connection.execute(
                            text("INSERT INTO expenses (id, user_id, merchant, category, amount, expense_date, notes, created_at) VALUES (19, 7, 'Fixture merchant', 'Office', 17.25, '2026-11-24', 'synthetic migration fixture', '2026-11-24 12:00:00')")
                        )
                finally:
                    engine.dispose()

                historical_config = migrate.migration_config()
                command.upgrade(historical_config, "5393c1dc7ab6")
                engine = create_engine(self.database_url, echo=False)
                try:
                    with engine.begin() as connection:
                        connection.execute(
                            text("INSERT INTO receipts (id, user_id, filename, storage_path, processing_status, created_at) VALUES (23, 7, 'fixture.png', 'private/fixture.png', 'completed', '2026-11-24 12:00:00')")
                        )
                finally:
                    engine.dispose()

                command.upgrade(migrate.migration_config(), "ffc6c692fab8")

                before_schema = self.schema_snapshot(self.database_url)
                before_data = self.data_snapshot(self.database_url)
                self.assertEqual(self.read_revision(self.database_url), "ffc6c692fab8")
                migrate.upgrade()

        after_schema = self.schema_snapshot(self.database_url)
        after_data = self.data_snapshot(self.database_url)
        self.assertEqual(self.read_revision(self.database_url), "ep_m9_currency_legacy_202611")
        self.assertEqual(before_schema, after_schema)
        self.assertEqual(before_data, after_data)
        engine = create_engine(self.database_url, echo=False)
        try:
            with engine.connect() as connection:
                self.assertIsNone(connection.scalar(text("SELECT currency_code FROM expenses WHERE id = 19")))
        finally:
            engine.dispose()
        self.assertEqual(before_data["users"][0][0], 7)
        self.assertEqual(before_data["expenses"][0][1], 7)
        self.assertEqual(before_data["receipts"][0][1], 7)

    def test_current_local_database_clone_preserves_schema_and_records(self) -> None:
        source_raw = os.environ.get("EXPENSEPILOT_MIGRATION_SOURCE_URL")
        if not source_raw:
            self.skipTest("Set EXPENSEPILOT_MIGRATION_SOURCE_URL for the local-schema clone test.")
        source_url = make_url(source_raw)
        if source_url.host not in LOCAL_HOSTS or source_url.database != "expense_pilot":
            self.fail(
                "Migration source must be the known local expense_pilot database; "
                "external or differently named sources are refused."
            )
        if source_url.host != self.admin_url.host or source_url.port != self.admin_url.port:
            self.fail("Migration source and disposable admin URL must use the same local server.")

        pg_dump = shutil.which("pg_dump")
        pg_restore = shutil.which("pg_restore")
        if not pg_dump or not pg_restore:
            self.skipTest("Local pg_dump and pg_restore are required for a faithful disposable clone.")

        source_revision = self.read_revision(source_url)
        self.assertEqual(source_revision, "ffc6c692fab8")
        source_size = self.database_size(source_url)
        if source_size > 64 * 1024 * 1024:
            self.skipTest("The local database exceeds the 64 MiB in-memory clone limit.")

        pg_env = os.environ.copy()
        pg_env.update(
            {
                "PGHOST": source_url.host,
                "PGPORT": str(source_url.port or 5432),
                "PGUSER": source_url.username or "",
                "PGPASSWORD": source_url.password or "",
            }
        )
        dump_result = subprocess.run(
            [
                pg_dump,
                "--format=custom",
                "--no-owner",
                "--no-acl",
                "--dbname=expense_pilot",
            ],
            env=pg_env,
            capture_output=True,
            timeout=120,
            check=False,
        )
        dump_error = dump_result.stderr.decode("utf-8", errors="replace")
        self.assertEqual(
            dump_result.returncode,
            0,
            f"pg_dump failed with exit code {dump_result.returncode}: {dump_error}",
        )
        self.assertGreater(len(dump_result.stdout), 0, "pg_dump returned an empty archive")
        self.assertLess(len(dump_result.stdout), 64 * 1024 * 1024, "Local dump exceeds 64 MiB test limit")

        restore_env = os.environ.copy()
        restore_env.update(
            {
                "PGHOST": self.database_url.host or "localhost",
                "PGPORT": str(self.database_url.port or 5432),
                "PGUSER": self.database_url.username or "",
                "PGPASSWORD": self.database_url.password or "",
            }
        )
        restore_result = subprocess.run(
            [
                pg_restore,
                "--no-owner",
                "--no-acl",
                "--exit-on-error",
                f"--dbname={self.database_name}",
            ],
            env=restore_env,
            input=dump_result.stdout,
            capture_output=True,
            timeout=120,
            check=False,
        )
        restore_error = restore_result.stderr.decode("utf-8", errors="replace")
        restore_error = restore_error.replace(self.database_name, "<disposable database>")
        self.assertEqual(
            restore_result.returncode,
            0,
            f"pg_restore failed with exit code {restore_result.returncode}: {restore_error}",
        )

        before_schema = self.schema_snapshot(self.database_url)
        before_data = self.data_snapshot(self.database_url)
        self.assertEqual(self.read_revision(self.database_url), "ffc6c692fab8")

        self.upgrade_database()

        after_schema = self.schema_snapshot(self.database_url)
        after_data = self.data_snapshot(self.database_url)
        self.assertEqual(before_schema, after_schema)
        if before_data != after_data:
            self.fail("User, expense, or receipt records changed during the migration.")
        self.assertEqual(
            self.read_revision(self.database_url),
            "ep_m9_currency_legacy_202611",
        )

    @staticmethod
    def _connect(url: URL):
        return create_engine(url, echo=False, pool_pre_ping=True)

    @classmethod
    def read_revision(cls, url: URL) -> str | None:
        engine = cls._connect(url)
        try:
            with engine.connect() as connection:
                if "alembic_version" not in inspect(connection).get_table_names():
                    return None
                revisions = connection.execute(
                    text("SELECT version_num FROM alembic_version ORDER BY version_num")
                ).scalars().all()
                return revisions[0] if len(revisions) == 1 else None
        finally:
            engine.dispose()

    @classmethod
    def database_size(cls, url: URL) -> int:
        engine = cls._connect(url)
        try:
            with engine.connect() as connection:
                transaction = connection.begin()
                try:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    return connection.scalar(text("SELECT pg_database_size(current_database())"))
                finally:
                    transaction.rollback()
        finally:
            engine.dispose()

    @classmethod
    def schema_snapshot(cls, url: URL) -> dict:
        engine = cls._connect(url)
        try:
            inspector = inspect(engine)
            snapshot = {}
            legacy_columns = {
                "users": {"id", "name", "email", "password_hash", "created_at"},
                "expenses": {"id", "user_id", "merchant", "category", "amount", "expense_date", "notes", "created_at"},
                "receipts": {"id", "user_id", "filename", "storage_path", "processing_status", "created_at", "ocr_text", "ocr_provider"},
                "alembic_version": {"version_num"},
            }
            for table_name in sorted(set(inspector.get_table_names()) & set(legacy_columns)):
                snapshot[table_name] = {
                    "columns": [
                        (
                            column["name"],
                            str(column["type"]),
                            column["nullable"],
                            str(column["default"]),
                        )
                        for column in inspector.get_columns(table_name)
                        if column["name"] in legacy_columns[table_name]
                    ],
                    "primary_key": inspector.get_pk_constraint(table_name),
                    "foreign_keys": sorted(
                        repr(item) for item in inspector.get_foreign_keys(table_name)
                        if set(item.get("constrained_columns") or ()).issubset(legacy_columns[table_name])
                    ),
                    "unique_constraints": sorted(
                        repr(item) for item in inspector.get_unique_constraints(table_name)
                        if set(item.get("column_names") or ()).issubset(legacy_columns[table_name])
                    ),
                    "indexes": sorted(
                        repr(item) for item in inspector.get_indexes(table_name)
                        if item["name"] not in {"ix_expenses_deleted_at", "ix_receipts_user_created", "ix_receipts_user_hash"}
                        and set(item.get("column_names") or ()).issubset(legacy_columns[table_name])
                    ),
                }
            return snapshot
        finally:
            engine.dispose()

    @classmethod
    def data_snapshot(cls, url: URL) -> dict:
        engine = cls._connect(url)
        try:
            with engine.connect() as connection:
                transaction = connection.begin()
                try:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    rows = {}
                    legacy_columns = {
                        "users": ("id", "name", "email", "password_hash", "created_at"),
                        "expenses": ("id", "user_id", "merchant", "category", "amount", "expense_date", "notes", "created_at"),
                        "receipts": ("id", "user_id", "filename", "storage_path", "processing_status", "created_at", "ocr_text", "ocr_provider"),
                    }
                    for table_name, column_names in legacy_columns.items():
                        table = Base.metadata.tables[table_name]
                        query = select(*(table.c[name] for name in column_names)).order_by(table.c.id)
                        rows[table_name] = [
                            tuple(record[column] for column in column_names)
                            for record in connection.execute(query).mappings()
                        ]
                    return rows
                finally:
                    transaction.rollback()
        finally:
            engine.dispose()

    def assert_model_schema(self, inspector) -> None:
        self.assertEqual(set(Base.metadata.tables), {"users", "expenses", "receipts", "receipt_processing_jobs", "refresh_tokens", "audit_logs", "ai_analyses", "merchant_preferences", "recurring_expenses", "recurring_expense_evidence"})
        for table_name, model_table in Base.metadata.tables.items():
            actual_columns = {
                column["name"]: column for column in inspector.get_columns(table_name)
            }
            self.assertEqual(set(actual_columns), set(model_table.columns.keys()))
            for model_column in model_table.columns:
                actual_column = actual_columns[model_column.name]
                self.assertEqual(actual_column["nullable"], model_column.nullable)
                self.assertIs(
                    actual_column["type"]._type_affinity,
                    model_column.type._type_affinity,
                    f"Type affinity mismatch for {table_name}.{model_column.name}",
                )
                if hasattr(model_column.type, "length"):
                    self.assertEqual(
                        getattr(actual_column["type"], "length", None),
                        model_column.type.length,
                        f"Length mismatch for {table_name}.{model_column.name}",
                    )
                if hasattr(model_column.type, "precision") and model_column.type.precision:
                    self.assertEqual(actual_column["type"].precision, model_column.type.precision)
                    self.assertEqual(actual_column["type"].scale, model_column.type.scale)

            expected_fks = {
                (tuple(fk.parent.name for fk in constraint.elements), constraint.referred_table.name,
                 tuple(fk.column.name for fk in constraint.elements))
                for constraint in model_table.foreign_key_constraints
            }
            actual_fks = {
                (
                    tuple(item["constrained_columns"]),
                    item["referred_table"],
                    tuple(item["referred_columns"]),
                )
                for item in inspector.get_foreign_keys(table_name)
            }
            self.assertEqual(actual_fks, expected_fks)

            expected_pk = list(model_table.primary_key.columns.keys())
            actual_pk = inspector.get_pk_constraint(table_name)["constrained_columns"]
            self.assertEqual(actual_pk, expected_pk)

            expected_indexes = {
                (index.name, tuple(column.name for column in index.columns), index.unique)
                for index in model_table.indexes
            }
            actual_indexes = {
                (index["name"], tuple(index["column_names"]), index["unique"])
                for index in inspector.get_indexes(table_name)
                if index["name"] not in {
                    constraint.get("name")
                    for constraint in inspector.get_unique_constraints(table_name)
                }
            }
            self.assertEqual(actual_indexes, expected_indexes)


if __name__ == "__main__":
    unittest.main()
