"""Supplier team 18+ confirmation time.

Revision ID: 0024_team_age_confirmed_at
Revises: 0023_security_privacy
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0024_team_age_confirmed_at"
down_revision: Union[str, Sequence[str], None] = "0023_security_privacy"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("shops") as batch:
        batch.add_column(sa.Column("authority_confirmed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("shops") as batch:
        batch.drop_column("authority_confirmed_at")
