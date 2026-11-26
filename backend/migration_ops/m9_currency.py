"""Add explicit currency codes without assigning values to historical rows."""

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.add_column("expenses", sa.Column("currency_code", sa.String(3), nullable=True))
    op.add_column("recurring_expenses", sa.Column("currency_code", sa.String(3), nullable=True))


def downgrade() -> None:
    raise RuntimeError("Currency schema changes are forward-only; restore a verified backup to reverse them.")
