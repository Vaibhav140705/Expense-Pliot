"""Validate the known legacy schema before future forward-only changes.

Revision ID: ep_legacy_guard_202611
Revises: ffc6c692fab8
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "ep_legacy_guard_202611"
down_revision: Union[str, Sequence[str], None] = "ffc6c692fab8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_EXPECTED_COLUMNS = {
    "users": {"id", "name", "email", "password_hash", "created_at"},
    "expenses": {
        "id", "merchant", "category", "amount", "expense_date", "notes",
        "created_at", "user_id",
    },
    "receipts": {
        "id", "user_id", "filename", "storage_path", "processing_status",
        "created_at", "ocr_text", "ocr_provider",
    },
}
_NULLABLE_COLUMNS = {
    "users": set(),
    "expenses": {"notes"},
    "receipts": {"ocr_text", "ocr_provider"},
}


def upgrade() -> None:
    """Adopt only the schema shape verified for the local ffc database."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names()) - {"alembic_version"}
    if tables != set(_EXPECTED_COLUMNS):
        raise RuntimeError(
            "Legacy migration guard stopped: application tables do not match "
            "the verified ffc6c692fab8 schema. No schema changes were made."
        )

    for table_name, expected_columns in _EXPECTED_COLUMNS.items():
        column_details = inspector.get_columns(table_name)
        actual_columns = {column["name"] for column in column_details}
        if actual_columns != expected_columns:
            raise RuntimeError(
                f"Legacy migration guard stopped: {table_name} columns do not "
                "match the verified ffc6c692fab8 schema. No schema changes were made."
            )
        actual_nullable = {
            column["name"] for column in column_details if column["nullable"]
        }
        if actual_nullable != _NULLABLE_COLUMNS[table_name]:
            raise RuntimeError(
                f"Legacy migration guard stopped: {table_name} nullability does not "
                "match the verified ffc6c692fab8 schema. No schema changes were made."
            )

    expected_foreign_keys = {
        "expenses": {("user_id", "users", "id")},
        "receipts": {("user_id", "users", "id")},
    }
    for table_name, expected in expected_foreign_keys.items():
        actual = {
            (fk["constrained_columns"][0], fk["referred_table"], fk["referred_columns"][0])
            for fk in inspector.get_foreign_keys(table_name)
            if len(fk["constrained_columns"]) == 1 and len(fk["referred_columns"]) == 1
        }
        if not expected.issubset(actual):
            raise RuntimeError(
                f"Legacy migration guard stopped: {table_name} ownership FK is "
                "missing. No schema changes were made."
            )
        invalid_owners = bind.execute(
            sa.text(
                f"SELECT count(*) FROM {table_name} child "
                "LEFT JOIN users owner ON owner.id = child.user_id "
                "WHERE child.user_id IS NULL OR owner.id IS NULL"
            )
        ).scalar_one()
        if invalid_owners:
            raise RuntimeError(
                f"Legacy migration guard stopped: {table_name} contains rows without "
                "a valid owner. No owner was assigned and no schema changes were made."
            )

    user_indexes = {index["name"]: index for index in inspector.get_indexes("users")}
    email_index = user_indexes.get("ix_users_email")
    if not email_index or not email_index["unique"] or email_index["column_names"] != ["email"]:
        raise RuntimeError(
            "Legacy migration guard stopped: unique email index is missing. "
            "No schema changes were made."
        )
    receipt_indexes = {index["name"]: index for index in inspector.get_indexes("receipts")}
    if "ix_receipts_id" not in receipt_indexes:
        raise RuntimeError(
            "Legacy migration guard stopped: expected receipt ID index is missing. "
            "No schema changes were made."
        )


def downgrade() -> None:
    """Do not reopen the broken historical upgrade path."""
    raise RuntimeError(
        "The legacy guard is forward-only. Restore a verified backup rather "
        "than downgrading Alembic history."
    )
