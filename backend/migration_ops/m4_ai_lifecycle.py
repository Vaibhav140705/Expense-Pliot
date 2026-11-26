"""Add durable retry/correction metrics to M4 analyses."""
from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.add_column("ai_analyses", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("ai_analyses", sa.Column("was_corrected", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    raise RuntimeError("M4 lifecycle schema is forward-only; restore a verified backup to reverse it.")
