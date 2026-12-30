"""widen_xpansion_timelimit_to_bigint

Revision ID: 0aa9364d93a6
Revises: 747855772802
Create Date: 2026-12-30 20:02:20.354954

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "0aa9364d93a6"
down_revision = "747855772802"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("xpansion_settings", schema=None) as batch_op:
        batch_op.alter_column(
            "timelimit",
            existing_type=sa.Integer(),
            type_=sa.BigInteger(),
            existing_nullable=False,
        )


def downgrade():
    with op.batch_alter_table("xpansion_settings", schema=None) as batch_op:
        batch_op.alter_column(
            "timelimit",
            existing_type=sa.BigInteger(),
            type_=sa.Integer(),
            existing_nullable=False,
        )
