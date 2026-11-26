"""Additive M3 receipt intelligence and processing state."""
from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.add_column("receipts", sa.Column("content_sha256", sa.String(64), nullable=True))
    op.add_column("receipts", sa.Column("byte_size", sa.Integer(), nullable=True))
    op.add_column("receipts", sa.Column("media_type", sa.String(100), nullable=True))
    op.add_column("receipts", sa.Column("idempotency_key", sa.String(128), nullable=True))
    op.add_column("receipts", sa.Column("duplicate_of_id", sa.Integer(), nullable=True))
    op.add_column("receipts", sa.Column("expense_id", sa.Integer(), nullable=True))
    op.add_column("receipts", sa.Column("extracted_fields", sa.JSON(), nullable=True))
    op.add_column("receipts", sa.Column("corrected_fields", sa.JSON(), nullable=True))
    op.add_column("receipts", sa.Column("field_confidence", sa.JSON(), nullable=True))
    op.add_column("receipts", sa.Column("ocr_provider_version", sa.String(80), nullable=True))
    op.add_column("receipts", sa.Column("reviewed_at", sa.DateTime(), nullable=True))
    op.add_column("receipts", sa.Column("last_error_code", sa.String(80), nullable=True))
    op.create_foreign_key("fk_receipts_duplicate_of_id", "receipts", "receipts", ["duplicate_of_id"], ["id"])
    op.create_foreign_key("fk_receipts_expense_id", "receipts", "expenses", ["expense_id"], ["id"], ondelete="SET NULL")
    op.create_unique_constraint("uq_receipts_expense_id", "receipts", ["expense_id"])
    op.create_unique_constraint("uq_receipts_user_idempotency", "receipts", ["user_id", "idempotency_key"])
    op.create_index("ix_receipts_user_created", "receipts", ["user_id", "created_at"])
    op.create_index("ix_receipts_user_hash", "receipts", ["user_id", "content_sha256"])
    op.create_table(
        "receipt_processing_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("receipt_id", sa.Integer(), sa.ForeignKey("receipts.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_receipt_jobs_status_created", "receipt_processing_jobs", ["status", "created_at"])


def downgrade() -> None:
    raise RuntimeError("M3 schema is forward-only; restore a verified backup to reverse it.")
