"""Add shared document bodies and bounded task attempts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0004_production_storage"
down_revision = "0003_review_decision_width"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "document_bodies",
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("body", mysql.LONGBLOB(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("document_id"),
    )
    for table in ("documents", "workflow_runs"):
        op.add_column(
            table, sa.Column("execution_attempts", sa.Integer(), nullable=False, server_default="0")
        )


def downgrade():
    for table in ("workflow_runs", "documents"):
        op.drop_column(table, "execution_attempts")
    op.drop_table("document_bodies")
