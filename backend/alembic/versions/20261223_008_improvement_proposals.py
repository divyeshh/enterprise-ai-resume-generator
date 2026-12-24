"""add AI improvement proposals

Revision ID: 20261223_008
Revises: 20261223_007
"""

import sqlalchemy as sa

from alembic import op

revision = "20261223_008"
down_revision = "20261223_007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "improvement_proposals",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("source_resume_json", sa.JSON(), nullable=False),
        sa.Column("proposals_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_improvement_proposals_resume_id",
        "improvement_proposals",
        ["resume_id"],
    )
    op.create_index(
        "ix_improvement_proposals_user_id",
        "improvement_proposals",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_improvement_proposals_user_id",
        table_name="improvement_proposals",
    )
    op.drop_index(
        "ix_improvement_proposals_resume_id",
        table_name="improvement_proposals",
    )
    op.drop_table("improvement_proposals")
