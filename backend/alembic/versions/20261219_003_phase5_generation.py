"""add phase 5 generation tracking

Revision ID: 20261219_003
Revises: 20261219_002
"""

from alembic import op
import sqlalchemy as sa

revision = "20261219_003"
down_revision = "20261219_002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("resumes", sa.Column("current_stage", sa.String(length=100), nullable=True))
    op.add_column("resumes", sa.Column("execution_metadata", sa.JSON(), nullable=True))
    op.add_column("resumes", sa.Column("generation_started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("resumes", sa.Column("generation_completed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("resumes", "generation_completed_at")
    op.drop_column("resumes", "generation_started_at")
    op.drop_column("resumes", "execution_metadata")
    op.drop_column("resumes", "current_stage")
