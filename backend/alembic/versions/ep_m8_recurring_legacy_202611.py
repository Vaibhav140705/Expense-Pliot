"""Add explainable recurring expense suggestions to the supported legacy lineage."""
from typing import Sequence, Union

from migration_ops.m8_recurring_expenses import upgrade as upgrade_shared, downgrade as downgrade_shared

revision: str = "ep_m8_recurring_legacy_202611"
down_revision: Union[str, Sequence[str], None] = "ep_m4_lifecycle_legacy_202611"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_shared()


def downgrade() -> None:
    downgrade_shared()
