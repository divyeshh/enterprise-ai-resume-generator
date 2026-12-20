import os
import tempfile
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.middleware import rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.llm.mock_provider import MockLLMProvider
from app.main import app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def isolated_environment() -> Iterator[None]:
    os.environ["LLM_PROVIDER"] = "mock"
    rate_limiter._hits.clear()
    get_settings.cache_clear()
    app.state.llm_provider = MockLLMProvider(model="mock-model")
    yield
    os.environ.pop("LLM_PROVIDER", None)
    rate_limiter._hits.clear()
    get_settings.cache_clear()


@pytest.fixture
def db_session() -> Iterator[tuple[Session, sessionmaker[Session]]]:
    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = os.path.join(temp_dir, "test.db")
        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(engine)
        test_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        with test_session() as session:
            yield session, test_session
        engine.dispose()


@pytest.fixture
def client(db_session: tuple[Session, sessionmaker[Session]]) -> Iterator[TestClient]:
    _, test_session = db_session

    def override_get_db() -> Iterator[Session]:
        with test_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
