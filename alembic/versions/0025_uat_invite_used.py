"""UAT invite links are single use.

Revision ID: 0025_uat_invite_used
Revises: 0024_team_age_confirmed_at
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0025_uat_invite_used"
down_revision: Union[str, Sequence[str], None] = "0024_team_age_confirmed_at"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("uat_invites") as batch:
        batch.add_column(sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("uat_invites") as batch:
        batch.drop_column("activated_at")
