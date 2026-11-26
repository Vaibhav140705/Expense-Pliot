"""Additive schema for provider-neutral AI receipt suggestions and preferences."""
from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.create_table(
        "ai_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("receipt_id", sa.Integer(), sa.ForeignKey("receipts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("suggested_category", sa.String(100)),
        sa.Column("confidence", sa.Integer()),
        sa.Column("normalized_merchant", sa.String(255)),
        sa.Column("explanation", sa.String(500)),
        sa.Column("relevant_signals", sa.JSON()),
        sa.Column("provider", sa.String(40)),
        sa.Column("model", sa.String(120)),
        sa.Column("decision_source", sa.String(40)),
        sa.Column("review_recommended", sa.Boolean()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime()),
        sa.UniqueConstraint("receipt_id", name="uq_ai_analyses_receipt_id"),
    )
    op.create_index("ix_ai_analyses_user_status", "ai_analyses", ["user_id", "status"])
    op.create_table(
        "merchant_preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("merchant_key", sa.String(255), nullable=False),
        sa.Column("alias", sa.String(255), nullable=False),
        sa.Column("normalized_merchant", sa.String(255), nullable=False),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("user_id", "merchant_key", name="uq_merchant_preferences_user_key"),
    )
    op.create_index("ix_merchant_preferences_user", "merchant_preferences", ["user_id"])


def downgrade() -> None:
    raise RuntimeError("M4 schema is forward-only; restore a verified backup to reverse it.")
