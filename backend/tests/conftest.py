"""Shared pytest fixtures with isolated test configuration."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.config import Settings, reset_settings_cache
from app.db.base import Base
from app.db.redis import reset_redis_state
from app.db.session import reset_database_state
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_name="ApplyPilot AI",
        app_version="0.1.0",
        environment="test",
        api_host="127.0.0.1",
        api_port=8000,
        database_url="postgresql+psycopg://test:test@127.0.0.1:5432/applypilot_test",
        redis_url="redis://127.0.0.1:6379/15",
        cors_origins="http://localhost:3000,http://127.0.0.1:3000",
        log_level="WARNING",
        ai_provider="groq",
        groq_api_key=None,
        openai_api_key=None,
    )


@pytest.fixture
def phase2_settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        app_name="ApplyPilot AI",
        app_version="0.1.0",
        environment="test",
        api_host="127.0.0.1",
        api_port=8000,
        database_url="postgresql+psycopg://test:test@127.0.0.1:5432/applypilot_test",
        redis_url="redis://127.0.0.1:6379/15",
        cors_origins="http://localhost:3000,http://127.0.0.1:3000",
        log_level="WARNING",
        resume_storage_dir=tmp_path / "resumes",
    )


@pytest.fixture
def db_engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_app(phase2_settings: Settings, db_engine: Engine) -> FastAPI:
    application = create_app(phase2_settings)
    session_factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest.fixture
def db_client(db_app: FastAPI) -> Generator[TestClient, None, None]:
    with TestClient(db_app) as test_client:
        yield test_client


@pytest.fixture
def app(test_settings: Settings) -> FastAPI:
    return create_app(test_settings)


@pytest.fixture
def client(app: FastAPI) -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _reset_singletons() -> Generator[None, None, None]:
    """Keep cached settings, DB engine and Redis client isolated per test."""
    reset_settings_cache()
    reset_database_state()
    reset_redis_state()
    yield
    reset_settings_cache()
    reset_database_state()
    reset_redis_state()
