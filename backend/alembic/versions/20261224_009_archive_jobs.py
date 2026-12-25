"""archive job descriptions referenced by resumes

Revision ID: 20261224_009
Revises: 20261223_008
"""

import sqlalchemy as sa

from alembic import op

revision = "20261224_009"
down_revision = "20261223_008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "job_descriptions",
        sa.Column(
            "is_archived", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("job_descriptions", "is_archived")
