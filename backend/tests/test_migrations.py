import os
import tempfile
from collections.abc import Iterator

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command
from app.core.config import get_settings


@pytest.fixture
def migration_database_url() -> Iterator[str]:
    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = os.path.join(temp_dir, "migration.db")
        database_url = f"sqlite:///{database_path}"
        os.environ["DATABASE_URL"] = database_url
        get_settings.cache_clear()
        yield database_url
        get_settings.cache_clear()
        os.environ.pop("DATABASE_URL", None)


def test_initial_migration_creates_users_schema(migration_database_url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", migration_database_url)
    command.upgrade(config, "head")

    engine = create_engine(migration_database_url)
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("users")}
    assert {
        "id",
        "full_name",
        "email_normalized",
        "password_hash",
        "role",
        "is_active",
        "is_approved",
        "created_at",
        "updated_at",
    }.issubset(columns)
    assert inspector.get_unique_constraints("users")
    engine.dispose()
