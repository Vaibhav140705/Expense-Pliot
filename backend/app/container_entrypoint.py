"""Assemble service URLs from mounted secret files before execing a container command."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import quote


def _secret(variable: str) -> str:
    path = os.environ.get(variable)
    if not path:
        raise RuntimeError(f"{variable} must name a mounted secret file.")
    return _read_secret_file(path, variable)


def _read_secret_file(path: str, variable: str) -> str:
    try:
        value = Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        raise RuntimeError(f"Required secret file for {variable} is unavailable.") from None
    if not value:
        raise RuntimeError(f"Required secret file for {variable} is empty.")
    return value


def main() -> None:
    jwt_secret_file = os.environ.get("JWT_SECRET_KEY_FILE")
    if jwt_secret_file:
        os.environ["JWT_SECRET_KEY"] = _read_secret_file(jwt_secret_file, "JWT_SECRET_KEY_FILE")

    if os.environ.get("POSTGRES_PASSWORD_FILE"):
        password = quote(_secret("POSTGRES_PASSWORD_FILE"), safe="")
        username = quote(os.environ.get("POSTGRES_USER", "expensepilot_runtime"), safe="")
        database = quote(os.environ.get("POSTGRES_DB", "expensepilot"), safe="")
        host = os.environ.get("POSTGRES_HOST", "postgres")
        port = os.environ.get("POSTGRES_PORT", "5432")
        database_url = f"postgresql://{username}:{password}@{host}:{port}/{database}"
        role = os.environ.get("DATABASE_ROLE", "runtime")
        if role == "migration":
            os.environ["MIGRATION_DATABASE_URL"] = database_url
            os.environ["DATABASE_URL"] = database_url
        elif role == "runtime":
            os.environ["DATABASE_URL"] = database_url
        else:
            raise RuntimeError("DATABASE_ROLE must be runtime or migration.")

    if os.environ.get("REDIS_PASSWORD_FILE"):
        password = quote(_secret("REDIS_PASSWORD_FILE"), safe="")
        username = quote(os.environ.get("REDIS_USER", "default"), safe="")
        host = os.environ.get("REDIS_HOST", "redis")
        port = os.environ.get("REDIS_PORT", "6379")
        index = os.environ.get("REDIS_DB", "0")
        redis_url = f"redis://{username}:{password}@{host}:{port}/{index}"
        os.environ["REDIS_URL"] = redis_url
        os.environ.setdefault("CELERY_BROKER_URL", redis_url)

    if len(sys.argv) < 2:
        raise RuntimeError("A container command is required.")
    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
