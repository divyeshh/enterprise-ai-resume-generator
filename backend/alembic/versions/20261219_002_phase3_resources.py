"""create candidate, job and resume tables

Revision ID: 20261219_002
Revises: 20261219_001
"""

from alembic import op
import sqlalchemy as sa

revision = "20261219_002"
down_revision = "20261219_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "candidate_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("profile_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_candidate_profiles_user_id",
        "candidate_profiles",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_candidate_profiles_user_created",
        "candidate_profiles",
        ["user_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "job_descriptions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("company", sa.String(length=300), nullable=True),
        sa.Column("location", sa.String(length=300), nullable=True),
        sa.Column("raw_description", sa.Text(), nullable=False),
        sa.Column("employment_type", sa.String(length=100), nullable=True),
        sa.Column("seniority_level", sa.String(length=100), nullable=True),
        sa.Column("source_url", sa.String(length=2048), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_job_descriptions_user_id",
        "job_descriptions",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_descriptions_user_created",
        "job_descriptions",
        ["user_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "resumes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("candidate_profile_id", sa.String(length=36), nullable=False),
        sa.Column("job_description_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column(
            "generation_status",
            sa.Enum(
                "PENDING",
                "RUNNING",
                "COMPLETED",
                "FAILED",
                "NEEDS_REVIEW",
                name="resumegenerationstatus",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("resume_json", sa.JSON(), nullable=True),
        sa.Column("ats_evaluation", sa.JSON(), nullable=True),
        sa.Column("review_results", sa.JSON(), nullable=True),
        sa.Column("failure_info", sa.JSON(), nullable=True),
        sa.Column("profile_snapshot", sa.JSON(), nullable=False),
        sa.Column("job_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["candidate_profile_id"], ["candidate_profiles.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["job_description_id"], ["job_descriptions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"], unique=False)
    op.create_index("ix_resumes_candidate_profile_id", "resumes", ["candidate_profile_id"], unique=False)
    op.create_index("ix_resumes_job_description_id", "resumes", ["job_description_id"], unique=False)
    op.create_index("ix_resumes_generation_status", "resumes", ["generation_status"], unique=False)
    op.create_index("ix_resumes_user_status", "resumes", ["user_id", "generation_status"], unique=False)
    op.create_index("ix_resumes_user_created", "resumes", ["user_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_resumes_user_created", table_name="resumes")
    op.drop_index("ix_resumes_user_status", table_name="resumes")
    op.drop_index("ix_resumes_generation_status", table_name="resumes")
    op.drop_index("ix_resumes_job_description_id", table_name="resumes")
    op.drop_index("ix_resumes_candidate_profile_id", table_name="resumes")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_table("resumes")

    op.drop_index("ix_job_descriptions_user_created", table_name="job_descriptions")
    op.drop_index("ix_job_descriptions_user_id", table_name="job_descriptions")
    op.drop_table("job_descriptions")

    op.drop_index("ix_candidate_profiles_user_created", table_name="candidate_profiles")
    op.drop_index("ix_candidate_profiles_user_id", table_name="candidate_profiles")
    op.drop_table("candidate_profiles")
