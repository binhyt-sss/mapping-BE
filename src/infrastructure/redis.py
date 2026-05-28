from __future__ import annotations

import redis
from loguru import logger

from src.config.settings import settings

_redis_client: redis.Redis | None = None


def get_redis_client() -> redis.Redis:
    """Return a singleton Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            password=settings.redis_password,
            max_connections=settings.redis_max_connections,
            decode_responses=True,
        )
        logger.info(
            f"redis_client_initialized host={settings.redis_host} port={settings.redis_port} db={settings.redis_db}"
        )
    return _redis_client


# Alias for backward compatibility
redis_client = get_redis_client

__all__ = ["get_redis_client", "redis_client"]
