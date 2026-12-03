"""Add source labels, execution telemetry, revision links, and audit targets."""

import sqlalchemy as sa
from alembic import op

revision = "0002_workflow_audit"
down_revision = "0001_workspace"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("document_chunks", sa.Column("section", sa.String(180), nullable=True))
    op.add_column("workflow_runs", sa.Column("timeline", sa.JSON(), nullable=True))
    op.add_column("workflow_runs", sa.Column("previous_run_id", sa.Integer(), nullable=True))
    op.create_unique_constraint("uq_workflow_previous_run", "workflow_runs", ["previous_run_id"])
    op.create_foreign_key(
        "fk_workflow_previous_run", "workflow_runs", "workflow_runs", ["previous_run_id"], ["id"]
    )
    op.add_column("audit_logs", sa.Column("target_type", sa.String(24), nullable=True))
    op.add_column("audit_logs", sa.Column("target_id", sa.Integer(), nullable=True))
    op.add_column("audit_logs", sa.Column("outcome", sa.String(16), nullable=True))


def downgrade():
    for column in ("outcome", "target_id", "target_type"):
        op.drop_column("audit_logs", column)
    op.drop_constraint("fk_workflow_previous_run", "workflow_runs", type_="foreignkey")
    op.drop_constraint("uq_workflow_previous_run", "workflow_runs", type_="unique")
    op.drop_column("workflow_runs", "previous_run_id")
    op.drop_column("workflow_runs", "timeline")
    op.drop_column("document_chunks", "section")
