"""prevent duplicate active resume generations

Revision ID: 20261219_004
Revises: 20261219_003
"""

from alembic import op

revision = "20261219_004"
down_revision = "20261219_003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE UNIQUE INDEX ux_resumes_active_generation
        ON resumes (user_id, candidate_profile_id, job_description_id)
        WHERE generation_status IN ('PENDING', 'RUNNING')
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ux_resumes_active_generation")
