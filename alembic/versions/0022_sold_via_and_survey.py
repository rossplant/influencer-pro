"""Product sold-via tags and pilot exit questions.

Revision ID: 0022_sold_via_and_survey
Revises: 0021_uat_set_names
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0022_sold_via_and_survey"
down_revision: Union[str, Sequence[str], None] = "0021_uat_set_names"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("products", sa.Column("sold_via", sa.JSON(), nullable=True))
    with op.batch_alter_table("pilot_surveys") as batch:
        batch.add_column(sa.Column("tiktok_shop_2027", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("pay_for_matches", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("stay_paid", sa.String(length=16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("pilot_surveys") as batch:
        batch.drop_column("stay_paid")
        batch.drop_column("pay_for_matches")
        batch.drop_column("tiktok_shop_2027")
    op.drop_column("products", "sold_via")
