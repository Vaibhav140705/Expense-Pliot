"""Add M3 receipt intelligence to the verified legacy lineage."""
from typing import Sequence, Union
from alembic import op
from migration_ops.m3_receipts import upgrade as upgrade_shared, downgrade as downgrade_shared

revision: str = "ep_m3_legacy_202611"
down_revision: Union[str, Sequence[str], None] = "ep_m1_legacy_202611"
branch_labels = None
depends_on = None

def upgrade() -> None:
    upgrade_shared()

def downgrade() -> None:
    downgrade_shared()
