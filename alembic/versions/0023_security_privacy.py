"""Age confirmation timestamp, sign-in limits, team invites, and sales payload trim.

Revision ID: 0023_security_privacy
Revises: 0022_sold_via_and_survey

Staging never had a date-of-birth column. This still drops one if a later
database has date_of_birth, dob, or born_on.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0023_security_privacy"
down_revision: Union[str, Sequence[str], None] = "0022_sold_via_and_survey"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DOB = ("date_of_birth", "dob", "born_on")
_SALES_KEEP = {"order_id", "date", "product", "sku", "quantity", "gross", "amount", "code", "link", "currency"}


def _drop_dob(table: str) -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return
    present = {column["name"] for column in inspector.get_columns(table)}
    dropping = [name for name in _DOB if name in present]
    if not dropping:
        return
    with op.batch_alter_table(table) as batch:
        for name in dropping:
            batch.drop_column(name)


def upgrade() -> None:
    for table in ("shops", "creators", "pilot_applications", "portal_accounts"):
        _drop_dob(table)
    with op.batch_alter_table("shops") as batch:
        batch.add_column(sa.Column("age_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("age_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("creators") as batch:
        batch.add_column(sa.Column("age_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("pilot_applications") as batch:
        batch.add_column(sa.Column("age_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("portal_accounts") as batch:
        batch.add_column(sa.Column("session_epoch", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("reset_token_hash", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("reset_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("last_user_agent", sa.String(length=255), nullable=True))
    op.create_table(
        "login_throttles",
        sa.Column("account_key", sa.String(length=255), primary_key=True),
        sa.Column("failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "second_factors",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("secret_enc", sa.Text(), nullable=False),
        sa.Column("recovery_hashes", sa.JSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_second_factors_email", "second_factors", ["email"])
    op.create_table(
        "team_invites",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("shop_id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("age_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_team_invites_shop_id", "team_invites", ["shop_id"])
    op.create_table(
        "address_views",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("sample_id", sa.String(length=36), nullable=False),
        sa.Column("viewer", sa.String(length=255), nullable=False),
        sa.Column("viewed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_address_views_sample_id", "address_views", ["sample_id"])
    op.create_table(
        "admin_audit",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("admin_email", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "attributed_orders" not in inspector.get_table_names():
        return
    import json

    rows = bind.execute(sa.text("SELECT id, raw_payload FROM attributed_orders")).fetchall()
    for row in rows:
        payload = row[1]
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError:
                continue
        if not isinstance(payload, dict):
            continue
        kept = {key: value for key, value in payload.items() if key in _SALES_KEEP}
        if kept == payload:
            continue
        statement = (
            "UPDATE attributed_orders SET raw_payload = CAST(:payload AS json) WHERE id = :id"
            if bind.dialect.name == "postgresql"
            else "UPDATE attributed_orders SET raw_payload = :payload WHERE id = :id"
        )
        bind.execute(sa.text(statement), {"id": row[0], "payload": json.dumps(kept)})


def downgrade() -> None:
    op.drop_table("admin_audit")
    op.drop_index("ix_address_views_sample_id", table_name="address_views")
    op.drop_table("address_views")
    op.drop_index("ix_team_invites_shop_id", table_name="team_invites")
    op.drop_table("team_invites")
    op.drop_index("ix_second_factors_email", table_name="second_factors")
    op.drop_table("second_factors")
    op.drop_table("login_throttles")
    with op.batch_alter_table("portal_accounts") as batch:
        batch.drop_column("last_user_agent")
        batch.drop_column("reset_expires_at")
        batch.drop_column("reset_token_hash")
        batch.drop_column("session_epoch")
    with op.batch_alter_table("pilot_applications") as batch:
        batch.drop_column("age_confirmed_at")
    with op.batch_alter_table("creators") as batch:
        batch.drop_column("age_confirmed_at")
    with op.batch_alter_table("shops") as batch:
        batch.drop_column("age_confirmed_at")
        batch.drop_column("age_confirmed")
