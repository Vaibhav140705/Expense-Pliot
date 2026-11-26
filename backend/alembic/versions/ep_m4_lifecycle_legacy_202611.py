"""Add retry and correction tracking to the supported legacy lineage."""
from typing import Sequence, Union
from alembic import op
from migration_ops.m4_ai_lifecycle import upgrade as upgrade_shared, downgrade as downgrade_shared

revision: str = "ep_m4_lifecycle_legacy_202611"
down_revision: Union[str, Sequence[str], None] = "ep_m4_legacy_202611"
branch_labels = None
depends_on = None

def upgrade() -> None:
    upgrade_shared()

def downgrade() -> None:
    downgrade_shared()
