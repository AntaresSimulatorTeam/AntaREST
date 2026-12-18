"""rename_gems_models_variables_type

Revision ID: 747855772802
Revises: e8b2f4a6c1d9
Create Date: 2026-12-16 10:00:00.000000

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "747855772802"
down_revision = "e8b2f4a6c1d9"
branch_labels = None
depends_on = None


# A plain `RENAME COLUMN` (supported by SQLite and PostgreSQL) is used instead of a batch operation,
# so that SQLite does not rebuild the table, which is referenced by `gems_optim_config_md_variables`.
def upgrade():
    op.alter_column("gems_models_variables", "type", new_column_name="variable_type")


def downgrade():
    op.alter_column("gems_models_variables", "variable_type", new_column_name="type")
