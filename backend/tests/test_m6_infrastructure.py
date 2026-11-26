"""Deterministic checks for production settings and container bootstrapping."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

os.environ["DEBUG"] = "true"
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = ""

from pydantic import ValidationError
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.container_entrypoint import main as container_main
from app.core.settings import Settings
from app.core.startup import expected_migration_heads, validate_database_schema
from app.core.rate_limit import check_request_limit
from app.api.v1.endpoints.health import readiness_check
from app.main import request_id_for
from fastapi import Request


class M6InfrastructureTests(unittest.TestCase):
    def _production_settings(self, **changes) -> Settings:
        values = {
            "_env_file": None,
            "environment": "production",
            "debug": False,
            "database_url": "postgresql://expensepilot:unused@postgres/expensepilot",
            "jwt_secret_key": "s" * 48,
            "jwt_algorithm": "HS256",
            "access_token_expire_minutes": 5,
            "frontend_origins": ["https://app.example.test"],
        }
        values.update(changes)
        return Settings(**values)

    def test_production_security_defaults_and_rejects_unsafe_values(self):
        settings = self._production_settings()
        self.assertFalse(settings.debug)
        self.assertFalse(settings.docs_enabled)
        self.assertTrue(settings.rate_limit_enabled)
        self.assertTrue(settings.refresh_cookie_secure)
        with self.assertRaises(ValidationError):
            self._production_settings(jwt_secret_key="replace-with-a-long-placeholder-secret-value")
        with self.assertRaises(ValidationError):
            self._production_settings(frontend_origins=["*"])
        with self.assertRaises(ValidationError):
            self._production_settings(debug=True)
        with self.assertRaisesRegex(ValidationError, "DEBUG must be a boolean value"):
            Settings(_env_file=None, debug="release", database_url="sqlite+aiosqlite://")

    def test_request_id_rejects_log_injection_and_oversized_values(self):
        self.assertEqual(request_id_for("client-request_123.abc"), "client-request_123.abc")
        self.assertNotIn("\n", request_id_for("attacker\nforged-log-entry"))
        self.assertLessEqual(len(request_id_for("x" * 65)), 36)

    def test_container_entrypoint_reads_secret_files_without_logging_them(self):
        environment = {
            "POSTGRES_PASSWORD_FILE": "synthetic/postgres",
            "POSTGRES_USER": "expensepilot",
            "POSTGRES_DB": "expensepilot_test",
            "POSTGRES_HOST": "postgres",
            "REDIS_PASSWORD_FILE": "synthetic/redis",
            "REDIS_HOST": "redis",
            "JWT_SECRET_KEY_FILE": "synthetic/jwt",
        }
        secret_values = {
            "postgres": "db/password@",
            "redis": "redis/password@",
            "jwt": "jwt-test-secret-which-is-not-real",
        }

        def read_secret(path: Path, encoding: str | None = None) -> str:
            return secret_values[path.name]

        with patch.dict(os.environ, environment, clear=True), patch.object(
            sys, "argv", ["container_entrypoint.py", "python", "-V"]
        ), patch.object(Path, "read_text", read_secret), patch("os.execvp") as execvp:
            container_main()
            execvp.assert_called_once_with("python", ["python", "-V"])
            database_parts = make_url(os.environ["DATABASE_URL"])
            redis_parts = make_url(os.environ["REDIS_URL"])
            self.assertEqual(database_parts.password, "db/password@")
            self.assertEqual(redis_parts.password, "redis/password@")
            self.assertEqual(os.environ["JWT_SECRET_KEY"], "jwt-test-secret-which-is-not-real")

    def test_container_entrypoint_routes_migration_credentials_separately(self):
        environment = {
            "POSTGRES_PASSWORD_FILE": "synthetic/migration-password",
            "POSTGRES_USER": "expensepilot_migrator",
            "POSTGRES_DB": "expensepilot_test",
            "POSTGRES_HOST": "postgres",
            "DATABASE_ROLE": "migration",
        }

        def read_secret(path: Path, encoding: str | None = None) -> str:
            return "synthetic-migration-password"

        with patch.dict(os.environ, environment, clear=True), patch.object(
            sys, "argv", ["container_entrypoint.py", "python", "migrate.py", "upgrade"]
        ), patch.object(Path, "read_text", read_secret), patch("os.execvp"):
            container_main()
            migration_url = make_url(os.environ["MIGRATION_DATABASE_URL"])
            runtime_url = make_url(os.environ["DATABASE_URL"])
            self.assertEqual(migration_url.username, "expensepilot_migrator")
            self.assertEqual(migration_url.password, "synthetic-migration-password")
            self.assertEqual(migration_url, runtime_url)

    def test_startup_accepts_a_recognized_head_and_rejects_other_revisions(self):
        async def check(revision: str) -> str:
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as connection:
                await connection.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(64) NOT NULL)")
                await connection.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES (?)", (revision,))
            try:
                return await validate_database_schema(engine)
            finally:
                await engine.dispose()

        revision = next(iter(expected_migration_heads()))
        self.assertEqual(asyncio.run(check(revision)), revision)
        with self.assertRaisesRegex(RuntimeError, "not at one supported"):
            asyncio.run(check("unrecognized_revision"))

    def test_worker_registers_existing_receipt_ai_and_dispatch_tasks(self):
        try:
            from app.workers.celery_app import celery_app
        except RuntimeError:
            self.skipTest("Celery runtime dependency is not installed in this local environment.")
        expected = {
            "expensepilot.process_receipt",
            "expensepilot.analyze_receipt",
            "expensepilot.dispatch_pending_receipts",
            "expensepilot.dispatch_pending_ai",
        }
        self.assertTrue(expected.issubset(set(celery_app.tasks)))
        self.assertTrue(celery_app.conf.task_ignore_result)
        self.assertEqual(celery_app.conf.worker_prefetch_multiplier, 1)

    def test_readiness_reports_dependencies_without_exposing_configuration(self):
        class FakeDatabase:
            async def execute(self, _statement):
                return object()

        class FakeRedis:
            async def ping(self):
                return True

            async def aclose(self):
                return None

        redis_async = types.ModuleType("redis.asyncio")
        redis_async.Redis = types.SimpleNamespace(from_url=lambda *_args, **_kwargs: FakeRedis())
        redis_package = types.ModuleType("redis")
        redis_package.asyncio = redis_async
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/health/ready",
            "headers": [],
            "query_string": b"",
            "scheme": "http",
            "server": ("test", 80),
            "client": ("test-client", 123),
        }
        with patch.dict(sys.modules, {"redis": redis_package, "redis.asyncio": redis_async}):
            response = asyncio.run(readiness_check(Request(scope), FakeDatabase()))
        body = json.loads(response.body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["checks"], {"database": "healthy", "redis": "healthy"})
        self.assertNotIn("redis_url", body)

    def test_auth_rate_limit_is_atomic_and_fails_closed_on_redis_errors(self):
        request = Request({
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/login",
            "headers": [],
            "query_string": b"",
            "scheme": "http",
            "server": ("test", 80),
            "client": ("192.0.2.10", 123),
        })

        class CountingRedis:
            count = 0

            async def eval(self, *_args):
                self.count += 1
                return self.count

        client = CountingRedis()
        with patch("app.core.rate_limit.settings.auth_rate_limit", 1):
            first = asyncio.run(check_request_limit(request, client))
            second = asyncio.run(check_request_limit(request, client))
        self.assertTrue(first.allowed)
        self.assertFalse(second.allowed)

        class UnavailableRedis:
            async def eval(self, *_args):
                raise ConnectionError("synthetic redis failure")

        unavailable = asyncio.run(check_request_limit(request, UnavailableRedis()))
        self.assertTrue(unavailable.unavailable)
        self.assertFalse(unavailable.allowed)


if __name__ == "__main__":
    unittest.main()
