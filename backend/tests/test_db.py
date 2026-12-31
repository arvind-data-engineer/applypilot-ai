"""Database and Redis infrastructure tests."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.exc import OperationalError

from app.db.redis import check_redis_health
from app.db.session import check_database_health, get_db


class FakeConnection:
    def __init__(self) -> None:
        self.executed: list[object] = []

    def execute(self, statement: object) -> None:
        self.executed.append(statement)

    def __enter__(self) -> FakeConnection:
        return self

    def __exit__(self, *_: object) -> None:
        return None


class FakeEngine:
    def __init__(self, connection: FakeConnection | None = None, error: Exception | None = None) -> None:
        self.connection = connection
        self.error = error

    def connect(self) -> FakeConnection:
        if self.error is not None:
            raise self.error
        assert self.connection is not None
        return self.connection


class FakeSession:
    def __init__(self) -> None:
        self.rolled_back = False
        self.closed = False

    def rollback(self) -> None:
        self.rolled_back = True

    def close(self) -> None:
        self.closed = True


def test_check_database_health_returns_true_when_query_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = FakeConnection()
    monkeypatch.setattr("app.db.session.get_engine", lambda: FakeEngine(connection=connection))

    assert check_database_health() is True
    assert len(connection.executed) == 1


def test_check_database_health_returns_false_on_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = OperationalError("SELECT 1", {}, Exception("connection refused"))
    monkeypatch.setattr("app.db.session.get_engine", lambda: FakeEngine(error=error))

    assert check_database_health() is False


def test_check_redis_health_returns_true_when_ping_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeRedis:
        def ping(self) -> bool:
            return True

    monkeypatch.setattr("app.db.redis.get_redis_client", lambda: FakeRedis())
    assert check_redis_health() is True


def test_check_redis_health_returns_false_on_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingRedis:
        def ping(self) -> bool:
            raise RedisConnectionError("connection refused")

    monkeypatch.setattr("app.db.redis.get_redis_client", lambda: FailingRedis())
    assert check_redis_health() is False


def test_get_db_yields_and_closes_session(monkeypatch: pytest.MonkeyPatch) -> None:
    session = FakeSession()

    class FakeFactory:
        def __call__(self) -> FakeSession:
            return session

    monkeypatch.setattr("app.db.session.get_session_factory", lambda: FakeFactory())

    generator: Generator = get_db()
    yielded = next(generator)
    assert yielded is session
    assert session.closed is False

    with pytest.raises(StopIteration):
        next(generator)
    assert session.closed is True
    assert session.rolled_back is False


def test_get_db_rolls_back_and_closes_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    session = FakeSession()

    class FakeFactory:
        def __call__(self) -> FakeSession:
            return session

    monkeypatch.setattr("app.db.session.get_session_factory", lambda: FakeFactory())

    generator = get_db()
    next(generator)

    with pytest.raises(RuntimeError, match="boom"):
        generator.throw(RuntimeError("boom"))

    assert session.rolled_back is True
    assert session.closed is True
