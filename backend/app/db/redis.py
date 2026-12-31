"""Redis connection management."""

from __future__ import annotations

import logging

import redis
from redis.exceptions import RedisError

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_redis_client: redis.Redis | None = None


def get_redis_client() -> redis.Redis:
    """Return the lazily created Redis client."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            protocol=2,
            socket_connect_timeout=2,
            socket_timeout=2,
            health_check_interval=30,
        )
    return _redis_client


def check_redis_health() -> bool:
    """Return True when Redis answers PING."""
    try:
        return bool(get_redis_client().ping())
    except (RedisError, OSError):
        return False


def reset_redis_state() -> None:
    """Close the cached client. Intended for tests."""
    global _redis_client
    if _redis_client is not None:
        try:
            _redis_client.close()
        except (RedisError, OSError):
            logger.debug("Redis client close failed during reset.")
    _redis_client = None
