"""Allow revision requests in the approval decision log."""

import sqlalchemy as sa
from alembic import op

revision = "0003_review_decision_width"
down_revision = "0002_workflow_audit"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "approval_decisions",
        "decision",
        existing_type=sa.String(16),
        type_=sa.String(24),
        existing_nullable=False,
    )


def downgrade():
    op.alter_column(
        "approval_decisions",
        "decision",
        existing_type=sa.String(24),
        type_=sa.String(16),
        existing_nullable=False,
    )
