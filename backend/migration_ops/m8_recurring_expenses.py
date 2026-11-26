"""Add owner-scoped recurring suggestions and supporting expense links."""

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.create_table(
        "recurring_expenses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pattern_key", sa.String(512), nullable=False),
        sa.Column("merchant_key", sa.String(255), nullable=False),
        sa.Column("merchant", sa.String(255), nullable=False),
        sa.Column("interval", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), server_default="suggested", nullable=False),
        sa.Column("expected_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("amount_variation_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("evidence_level", sa.String(20), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("user_id", "pattern_key", name="uq_recurring_expenses_user_pattern"),
    )
    op.create_index("ix_recurring_expenses_user_status", "recurring_expenses", ["user_id", "status"])
    op.create_table(
        "recurring_expense_evidence",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recurring_expense_id", sa.Integer(), sa.ForeignKey("recurring_expenses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expense_id", sa.Integer(), sa.ForeignKey("expenses.id", ondelete="RESTRICT"), nullable=False),
        sa.UniqueConstraint("recurring_expense_id", "expense_id", name="uq_recurring_evidence_pair"),
    )
    op.create_index("ix_recurring_evidence_expense", "recurring_expense_evidence", ["expense_id"])


def downgrade() -> None:
    raise RuntimeError("M8 recurrence migrations are forward-only; restore a verified backup to reverse them.")
