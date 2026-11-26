"""Synthetic PostgreSQL backup/restore drill with generated disposable database names."""

from __future__ import annotations

import os
import shutil
import subprocess
import unittest

from sqlalchemy import create_engine, text

from postgres_test_support import create_disposable_database, drop_disposable_database, get_admin_url


class PostgresBackupRestoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.admin_url = get_admin_url()
        if cls.admin_url is None:
            raise unittest.SkipTest("Set EXPENSEPILOT_TEST_ADMIN_URL to a local PostgreSQL `postgres` database.")
        cls.pg_dump = shutil.which("pg_dump")
        cls.pg_restore = shutil.which("pg_restore")
        if not cls.pg_dump or not cls.pg_restore:
            raise unittest.SkipTest("pg_dump and pg_restore are required for the disposable backup drill.")

    def test_synthetic_dump_restores_to_a_separate_disposable_database(self) -> None:
        source_name, source_url = create_disposable_database(self.admin_url)
        restore_name, restore_url = create_disposable_database(self.admin_url)
        try:
            engine = create_engine(source_url)
            try:
                with engine.begin() as connection:
                    connection.execute(text("CREATE TABLE backup_fixture (id integer PRIMARY KEY, payload text NOT NULL)"))
                    connection.execute(text("INSERT INTO backup_fixture VALUES (1, 'synthetic record')"))
            finally:
                engine.dispose()

            pg_environment = os.environ.copy()
            pg_environment.update({
                "PGHOST": self.admin_url.host or "localhost",
                "PGPORT": str(self.admin_url.port or 5432),
                "PGUSER": self.admin_url.username or "",
                "PGPASSWORD": self.admin_url.password or "",
            })
            dump = subprocess.run(
                [self.pg_dump, "--format=custom", "--no-owner", "--no-acl", f"--dbname={source_name}"],
                env=pg_environment, capture_output=True, timeout=60, check=False,
            )
            self.assertEqual(dump.returncode, 0, "Synthetic pg_dump failed.")
            self.assertTrue(dump.stdout, "Synthetic pg_dump returned an empty archive.")
            self.assertLess(len(dump.stdout), 8 * 1024 * 1024, "Synthetic dump exceeded the test size limit.")

            restore = subprocess.run(
                [self.pg_restore, "--no-owner", "--no-acl", "--exit-on-error", f"--dbname={restore_name}"],
                env=pg_environment, input=dump.stdout, capture_output=True, timeout=60, check=False,
            )
            self.assertEqual(restore.returncode, 0, "Synthetic pg_restore failed.")
            engine = create_engine(restore_url)
            try:
                with engine.connect() as connection:
                    row = connection.execute(text("SELECT id, payload FROM backup_fixture")).one()
                self.assertEqual(tuple(row), (1, "synthetic record"))
            finally:
                engine.dispose()
        finally:
            drop_disposable_database(self.admin_url, restore_name)
            drop_disposable_database(self.admin_url, source_name)
