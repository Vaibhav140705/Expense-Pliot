"""Startup assertions for the explicitly configured application database."""

from __future__ import annotations

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.settings import BACKEND_DIR


def expected_migration_heads() -> set[str]:
    legacy = Config(str(BACKEND_DIR / "alembic.ini"))
    fresh = Config(str(BACKEND_DIR / "alembic.ini"))
    fresh.set_main_option("version_locations", str(BACKEND_DIR / "alembic_fresh" / "versions"))
    return set(ScriptDirectory.from_config(legacy).get_heads()) | set(ScriptDirectory.from_config(fresh).get_heads())


async def validate_database_schema(engine: AsyncEngine) -> str:
    try:
        async with engine.connect() as connection:
            rows = (await connection.execute(text("SELECT version_num FROM alembic_version"))).scalars().all()
    except Exception:
        raise RuntimeError("Database readiness check failed. Run the documented migration command against the intended database.") from None
    heads = expected_migration_heads()
    if len(rows) != 1 or rows[0] not in heads:
        raise RuntimeError("Database schema is not at one supported ExpensePilot migration head. Run the documented migration command before starting the API.")
    return rows[0]
