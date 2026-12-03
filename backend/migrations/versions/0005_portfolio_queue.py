"""Add the durable portfolio queue and quota counters."""

import sqlalchemy as sa
from alembic import op

revision = "0005_portfolio_queue"
down_revision = "0004_production_storage"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "portfolio_jobs",
        sa.Column("kind", sa.String(16), primary_key=True),
        sa.Column("resource_id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("lease", sa.String(32)),
        sa.Column("available_at", sa.DateTime(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
    )
    op.create_index("ix_portfolio_jobs_available_at", "portfolio_jobs", ["available_at"])
    op.create_table(
        "portfolio_limits",
        sa.Column("key", sa.String(96), primary_key=True),
        sa.Column("expires", sa.DateTime(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
    )
    op.create_index("ix_portfolio_limits_expires", "portfolio_limits", ["expires"])


def downgrade():
    op.drop_table("portfolio_limits")
    op.drop_table("portfolio_jobs")
