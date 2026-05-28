from __future__ import annotations

from typing import Generator

from src.models.database import SessionLocal
from src.infrastructure.redis import get_redis_client


def get_db():
    """Yield a database session and ensure it is closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_redis():
    """FastAPI dependency yielding Redis client."""
    redis = get_redis_client()
    try:
        yield redis
    finally:
        # No explicit close for singleton Redis client
        pass


__all__ = ["get_db", "get_redis"]
