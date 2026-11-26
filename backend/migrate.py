"""Run the correct forward-only Alembic lineage for a recognized database."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
import os

from app.core.settings import settings


BACKEND_DIR = Path(__file__).resolve().parent
LEGACY_CONFIG_PATH = BACKEND_DIR / "alembic.ini"
FRESH_VERSIONS_PATH = BACKEND_DIR / "alembic_fresh" / "versions"
FRESH_ROOT = "ep_fresh_base_202611"
LEGACY_ROOT = "ep_legacy_guard_202611"
LEGACY_CURRENT = "ffc6c692fab8"


def migration_config(*, fresh: bool = False) -> Config:
    config = Config(str(LEGACY_CONFIG_PATH))
    migration_url = os.environ.get("MIGRATION_DATABASE_URL")
    if migration_url:
        config.set_main_option("sqlalchemy.url", migration_url.replace("%", "%%"))
    if fresh:
        config.set_main_option("version_locations", str(FRESH_VERSIONS_PATH))
    return config


def _supported_since_root(config: Config, root_revision: str) -> set[str]:
    script = ScriptDirectory.from_config(config)
    heads = script.get_heads()
    if len(heads) != 1:
        raise RuntimeError("Migration lineage must have exactly one head.")

    supported: set[str] = set()
    current = script.get_revision(heads[0])
    while current is not None:
        supported.add(current.revision)
        if current.revision == root_revision:
            return supported
        if not isinstance(current.down_revision, str):
            break
        current = script.get_revision(current.down_revision)
    raise RuntimeError(f"Migration root {root_revision} is missing from its lineage.")


def detect_lineage() -> tuple[str, str | None]:
    """Classify only an empty DB, the fresh lineage, or the verified legacy DB."""
    database_url = os.environ.get("MIGRATION_DATABASE_URL") or settings.database_url
    engine = create_engine(database_url, echo=False, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                tables = set(inspect(connection).get_table_names())
                if "alembic_version" not in tables:
                    if tables:
                        raise RuntimeError(
                            "Refusing an unversioned non-empty database. Inspect its "
                            "schema and recovery history before migrating."
                        )
                    return "fresh", None

                revisions = connection.execute(
                    text("SELECT version_num FROM alembic_version ORDER BY version_num")
                ).scalars().all()
                business_tables = tables - {"alembic_version"}
                if not revisions and not business_tables:
                    return "fresh", None
                if len(revisions) != 1:
                    raise RuntimeError(
                        "Refusing an Alembic version table with zero or multiple "
                        "revisions in a non-empty database."
                    )

                revision = revisions[0]
                fresh_supported = _supported_since_root(
                    migration_config(fresh=True), FRESH_ROOT
                )
                legacy_supported = _supported_since_root(
                    migration_config(), LEGACY_ROOT
                )
                if revision in fresh_supported:
                    return "fresh", revision
                if revision == LEGACY_CURRENT or revision in legacy_supported:
                    return "legacy", revision
                raise RuntimeError(
                    f"Refusing unsupported Alembic revision {revision}. "
                    "Only the current local legacy lineage and the fresh-install "
                    "lineage are supported by this command."
                )
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def upgrade() -> None:
    lineage, current_revision = detect_lineage()
    config = migration_config(fresh=lineage == "fresh")
    print(f"Applying {lineage} migration lineage from {current_revision or 'empty'}.")
    command.upgrade(config, "head")


def show_history() -> None:
    for label, config in (
        ("LEGACY DATABASE LINEAGE", migration_config()),
        ("FRESH INSTALL LINEAGE", migration_config(fresh=True)),
    ):
        print(f"\n{label}")
        command.history(config)
        command.heads(config)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("upgrade", "history"))
    args = parser.parse_args()
    try:
        if args.command == "upgrade":
            upgrade()
        else:
            show_history()
    except Exception as error:
        # Database URLs and driver exceptions can contain connection details.
        print(
            f"Migration command stopped ({type(error).__name__}). "
            "Inspect the local error context without sharing credentials.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
