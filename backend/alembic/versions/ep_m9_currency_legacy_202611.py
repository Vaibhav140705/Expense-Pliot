"""Add nullable currency codes to the supported legacy lineage."""
from typing import Sequence, Union

from migration_ops.m9_currency import upgrade as upgrade_shared, downgrade as downgrade_shared

revision: str = "ep_m9_currency_legacy_202611"
down_revision: Union[str, Sequence[str], None] = "ep_m8_recurring_legacy_202611"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_shared()


def downgrade() -> None:
    downgrade_shared()
