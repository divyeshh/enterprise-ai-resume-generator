"""add access policy and AI usage limits

Revision ID: 20261223_007
Revises: 20261223_006
"""

import datetime

import sqlalchemy as sa

from alembic import op

revision = "20261223_007"
down_revision = "20261223_006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "system_settings" not in existing:
        op.create_table(
            "system_settings",
            sa.Column("key", sa.String(length=100), nullable=False),
            sa.Column("value_json", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("key"),
        )
    if "ai_usage_events" not in existing:
        op.create_table(
            "ai_usage_events",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("operation_type", sa.String(length=50), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("correlation_id", sa.String(length=100), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_ai_usage_events_user_id",
            "ai_usage_events",
            ["user_id"],
        )
        op.create_index(
            "ix_ai_usage_events_created_at",
            "ai_usage_events",
            ["created_at"],
        )
    if "ai_reservations" not in existing:
        op.create_table(
            "ai_reservations",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("operation_type", sa.String(length=50), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("correlation_id", sa.String(length=100), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_ai_reservations_user_id",
            "ai_reservations",
            ["user_id"],
        )
    settings = sa.table(
        "system_settings",
        sa.column("key", sa.String),
        sa.column("value_json", sa.JSON),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    if bind.execute(
        sa.select(settings.c.key).where(settings.c.key == "access_policy")
    ).first() is None:
        bind.execute(
            settings.insert().values(
                key="access_policy",
                value_json={
                    "registration_mode": "manual_approval",
                    "public_registration": True,
                },
                updated_at=datetime.datetime.now(datetime.timezone.utc),
            )
        )
    if bind.execute(
        sa.select(settings.c.key).where(settings.c.key == "ai_limits")
    ).first() is None:
        bind.execute(
            settings.insert().values(
                key="ai_limits",
                value_json={
                    "daily_operations": 5,
                    "per_user_concurrent": 1,
                    "application_concurrent": 3,
                },
                updated_at=datetime.datetime.now(datetime.timezone.utc),
            )
        )


def downgrade() -> None:
    op.drop_index("ix_ai_reservations_user_id", table_name="ai_reservations")
    op.drop_table("ai_reservations")
    op.drop_index("ix_ai_usage_events_created_at", table_name="ai_usage_events")
    op.drop_index("ix_ai_usage_events_user_id", table_name="ai_usage_events")
    op.drop_table("ai_usage_events")
    op.drop_table("system_settings")
