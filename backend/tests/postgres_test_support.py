"""Safety helpers for opt-in disposable PostgreSQL integration tests."""

from __future__ import annotations

import os
import uuid

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url


ADMIN_URL_ENV = "EXPENSEPILOT_TEST_ADMIN_URL"
TEST_DATABASE_PREFIX = "expensepilot_m0test_"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def get_admin_url() -> URL | None:
    raw_url = os.environ.get(ADMIN_URL_ENV)
    if not raw_url:
        return None
    url = make_url(raw_url)
    if url.host not in LOCAL_HOSTS or url.database != "postgres":
        raise RuntimeError(
            f"{ADMIN_URL_ENV} must target the local PostgreSQL `postgres` database."
        )
    return url


def create_disposable_database(admin_url: URL) -> tuple[str, URL]:
    database_name = f"{TEST_DATABASE_PREFIX}{uuid.uuid4().hex[:12]}"
    engine = create_engine(admin_url, echo=False)
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.exec_driver_sql(f'CREATE DATABASE "{database_name}"')
    finally:
        engine.dispose()
    return database_name, admin_url.set(database=database_name)


def drop_disposable_database(admin_url: URL, database_name: str) -> None:
    if not database_name.startswith(TEST_DATABASE_PREFIX):
        raise RuntimeError("Refusing to drop a database outside the test prefix.")
    engine = create_engine(admin_url, echo=False)
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :database_name AND pid <> pg_backend_pid()"
                ),
                {"database_name": database_name},
            )
            conn.exec_driver_sql(f'DROP DATABASE IF EXISTS "{database_name}"')
    finally:
        engine.dispose()
