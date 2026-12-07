"""Persist the public demo's per-database Live admission budget."""
import sqlalchemy as sa
from alembic import op

revision = "0004_reviewer_live_budget"
down_revision = "0003_demo_inventory"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "reviewer_live_budget",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("used", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("reviewer_live_budget")
