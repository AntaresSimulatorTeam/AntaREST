"""fix_gems_connections_unique_index

Scope `uq_no_inverted_pairs` by study, and order the endpoints as (component, port) pairs.

Revision ID: e8b2f4a6c1d9
Revises: c4d7a1e9b3f6
Create Date: 2026-12-16 10:00:00.000000

"""

from sqlalchemy import text

from alembic import op

# revision identifiers, used by Alembic.
revision = "e8b2f4a6c1d9"
down_revision = "c4d7a1e9b3f6"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("uq_no_inverted_pairs", table_name="gems_component_connections")
    op.create_index(
        "uq_no_inverted_pairs",
        "gems_component_connections",
        [
            "study_data_id",
            text("(CASE WHEN component1 <= component2 THEN component1 ELSE component2 END)"),
            text("(CASE WHEN component1 >= component2 THEN component1 ELSE component2 END)"),
            text(
                "(CASE WHEN component1 < component2 OR (component1 = component2 AND port1 <= port2) THEN port1 ELSE port2 END)"
            ),
            text(
                "(CASE WHEN component1 < component2 OR (component1 = component2 AND port1 <= port2) THEN port2 ELSE port1 END)"
            ),
        ],
        unique=True,
    )


def downgrade():
    op.drop_index("uq_no_inverted_pairs", table_name="gems_component_connections")
    op.create_index(
        "uq_no_inverted_pairs",
        "gems_component_connections",
        [
            text("(CASE WHEN component1 <= component2 THEN component1 ELSE component2 END)"),
            text("(CASE WHEN component1 >= component2 THEN component1 ELSE component2 END)"),
            text("(CASE WHEN port1 <= port2 THEN port1 ELSE port2 END)"),
            text("(CASE WHEN port1 >= port2 THEN port1 ELSE port2 END)"),
        ],
        unique=True,
    )
