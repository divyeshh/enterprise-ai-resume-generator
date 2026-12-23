"""add master profile and resume versions

Revision ID: 20261223_005
Revises: 20261219_004
"""

from alembic import op
import sqlalchemy as sa

revision = "20261223_005"
down_revision = "20261219_004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "candidate_profiles",
        sa.Column("is_master", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "candidate_profiles",
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute(
        """
        UPDATE candidate_profiles
        SET is_master = true
        WHERE id IN (
            SELECT id FROM (
                SELECT id,
                       ROW_NUMBER() OVER (
                           PARTITION BY user_id
                           ORDER BY created_at DESC
                       ) AS position
                FROM candidate_profiles
            ) ranked
            WHERE position = 1
        )
        """
    )
    op.execute(
        """
        UPDATE candidate_profiles
        SET is_archived = true
        WHERE is_master = false
        """
    )
    op.create_index(
        "ix_candidate_profiles_is_master",
        "candidate_profiles",
        ["is_master"],
    )
    op.execute(
        """
        CREATE UNIQUE INDEX ux_candidate_profiles_one_master
        ON candidate_profiles (user_id)
        WHERE is_master = true
        """
    )

    op.add_column(
        "resumes",
        sa.Column(
            "template_id",
            sa.String(length=50),
            nullable=False,
            server_default="ats_professional",
        ),
    )
    op.create_table(
        "resume_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("change_type", sa.String(length=50), nullable=False),
        sa.Column("resume_json", sa.JSON(), nullable=False),
        sa.Column("ats_evaluation", sa.JSON(), nullable=True),
        sa.Column("review_results", sa.JSON(), nullable=True),
        sa.Column(
            "template_id",
            sa.String(length=50),
            nullable=False,
            server_default="ats_professional",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_resume_versions_resume_id",
        "resume_versions",
        ["resume_id"],
    )
    op.create_index(
        "ix_resume_versions_user_id",
        "resume_versions",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_resume_versions_user_id", table_name="resume_versions")
    op.drop_index("ix_resume_versions_resume_id", table_name="resume_versions")
    op.drop_table("resume_versions")
    op.drop_column("resumes", "template_id")
    op.execute("DROP INDEX IF EXISTS ux_candidate_profiles_one_master")
    op.drop_index(
        "ix_candidate_profiles_is_master",
        table_name="candidate_profiles",
    )
    op.drop_column("candidate_profiles", "is_archived")
    op.drop_column("candidate_profiles", "is_master")
