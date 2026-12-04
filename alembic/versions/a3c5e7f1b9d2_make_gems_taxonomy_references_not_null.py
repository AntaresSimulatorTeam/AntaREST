"""make_gems_taxonomy_references_not_null

Revision ID: a3c5e7f1b9d2
Revises: 7d3e2f9a1c04
Create Date: 2026-12-02 10:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "a3c5e7f1b9d2"
down_revision = "7d3e2f9a1c04"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("gems_library_metadata") as batch_op:
        batch_op.alter_column("taxonomy", existing_type=sa.String(length=255), nullable=False)
    with op.batch_alter_table("gems_models") as batch_op:
        batch_op.alter_column("taxonomy_category", existing_type=sa.String(), nullable=False)


def downgrade():
    with op.batch_alter_table("gems_models") as batch_op:
        batch_op.alter_column("taxonomy_category", existing_type=sa.String(), nullable=True)
    with op.batch_alter_table("gems_library_metadata") as batch_op:
        batch_op.alter_column("taxonomy", existing_type=sa.String(length=255), nullable=True)
