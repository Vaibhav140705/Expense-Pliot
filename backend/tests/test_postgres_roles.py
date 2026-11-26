"""Least-privilege tests against two generated disposable PostgreSQL databases."""

from __future__ import annotations

import secrets
import unittest
import uuid
from unittest.mock import patch

import migrate
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from postgres_test_support import create_disposable_database, drop_disposable_database, get_admin_url


class PostgresRoleSeparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.admin_url = get_admin_url()
        if cls.admin_url is None:
            raise unittest.SkipTest("Set EXPENSEPILOT_TEST_ADMIN_URL to local PostgreSQL postgres maintenance DB.")

    def setUp(self) -> None:
        self.app_name, self.app_url = create_disposable_database(self.admin_url)
        self.other_name, self.other_url = create_disposable_database(self.admin_url)
        suffix = uuid.uuid4().hex[:12]
        self.runtime_role = f"ep_runtime_{suffix}"
        self.migration_role = f"ep_migrator_{suffix}"
        self.runtime_password = secrets.token_urlsafe(24)
        self.migration_password = secrets.token_urlsafe(24)
        admin = create_engine(self.admin_url)
        try:
            with admin.begin() as connection:
                connection.execute(text(f'CREATE ROLE "{self.runtime_role}" LOGIN PASSWORD :password'), {"password": self.runtime_password})
                connection.execute(text(f'CREATE ROLE "{self.migration_role}" LOGIN PASSWORD :password'), {"password": self.migration_password})
                connection.execute(text(f'REVOKE CONNECT ON DATABASE "{self.other_name}" FROM PUBLIC'))
                connection.execute(text(f'GRANT CONNECT ON DATABASE "{self.app_name}" TO "{self.runtime_role}", "{self.migration_role}"'))
        finally:
            admin.dispose()
        app_admin = create_engine(self.app_url)
        try:
            with app_admin.begin() as connection:
                connection.execute(text("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
                connection.execute(text(f'GRANT CREATE ON SCHEMA public TO "{self.migration_role}"'))
                connection.execute(text(f'GRANT USAGE ON SCHEMA public TO "{self.runtime_role}"'))
                connection.execute(text(f'ALTER DEFAULT PRIVILEGES FOR ROLE "{self.migration_role}" IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO "{self.runtime_role}"'))
                connection.execute(text(f'ALTER DEFAULT PRIVILEGES FOR ROLE "{self.migration_role}" IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO "{self.runtime_role}"'))
        finally:
            app_admin.dispose()

    def tearDown(self) -> None:
        app_admin = create_engine(self.app_url)
        try:
            with app_admin.begin() as connection:
                connection.execute(text(f'REASSIGN OWNED BY "{self.migration_role}" TO CURRENT_USER'))
                connection.execute(text(f'DROP OWNED BY "{self.migration_role}"'))
                connection.execute(text(f'DROP OWNED BY "{self.runtime_role}"'))
        finally:
            app_admin.dispose()
        admin = create_engine(self.admin_url)
        try:
            with admin.begin() as connection:
                connection.execute(text(f'DROP ROLE IF EXISTS "{self.runtime_role}"'))
                connection.execute(text(f'DROP ROLE IF EXISTS "{self.migration_role}"'))
        finally:
            admin.dispose()
        drop_disposable_database(self.admin_url, self.other_name)
        drop_disposable_database(self.admin_url, self.app_name)

    def test_migrator_owns_schema_runtime_has_dml_only_and_other_db_is_denied(self) -> None:
        url = self.app_url.set(username=self.migration_role, password=self.migration_password).render_as_string(hide_password=False)
        with patch.dict("os.environ", {"MIGRATION_DATABASE_URL": url, "DATABASE_URL": url}):
            with patch.object(migrate.settings, "database_url", url):
                migrate.upgrade()

        runtime_url = self.app_url.set(username=self.runtime_role, password=self.runtime_password)
        runtime = create_engine(runtime_url)
        try:
            with runtime.begin() as connection:
                connection.execute(text("INSERT INTO users (id, name, email, password_hash, created_at) VALUES (501, 'Role fixture', 'role-fixture@example.test', 'hash', CURRENT_TIMESTAMP)"))
                self.assertEqual(connection.scalar(text("SELECT email FROM users WHERE id = 501")), "role-fixture@example.test")
                connection.execute(text("UPDATE users SET name = 'Updated fixture' WHERE id = 501"))
                self.assertEqual(connection.scalar(text("SELECT name FROM users WHERE id = 501")), "Updated fixture")
                connection.execute(text("DELETE FROM users WHERE id = 501"))
            with self.assertRaises(DBAPIError):
                with runtime.begin() as connection:
                    connection.execute(text("CREATE TABLE forbidden_runtime_ddl (id integer)"))
        finally:
            runtime.dispose()

        unrelated = create_engine(self.other_url.set(username=self.runtime_role, password=self.runtime_password), connect_args={"connect_timeout": 2})
        try:
            with self.assertRaises(DBAPIError):
                unrelated.connect()
        finally:
            unrelated.dispose()


if __name__ == "__main__":
    unittest.main()
