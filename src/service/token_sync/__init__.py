from __future__ import annotations

from loguru import logger

from src.infrastructure.redis import get_redis_client
from src.repository.db_manager import get_db_manager
from src.models.working_zone_access_token import ZoneAccessToken


def sync_zone_tokens_to_redis() -> int:
    """
    Sync all zone ThingsBoard tokens from DB into Redis for fast lookup.

    Returns:
        Number of tokens synced
    """
    conn = get_redis_client()
    with get_db_manager() as db_mgr:
        tokens = db_mgr.db.query(ZoneAccessToken).all()
        if not tokens:
            logger.warning("No zone tokens found in database")
            return 0

        synced = 0
        for token in tokens:
            redis_key = f"zone:{token.zone_id}:tb_token"
            try:
                conn.set(redis_key, token.tb_access_token)
                synced += 1
            except Exception as e:
                logger.error(f"failed_to_sync_token zone_id={token.zone_id} error={e}")

        logger.info(f"zone_tokens_synced count={synced}")
        return synced


def sync_zone_tokens_to_redis_on_demand(zone_ids: list[str] | None = None) -> int:
    """
    Sync specific zones' tokens (or all if not specified) to Redis.

    Args:
        zone_ids: List of zone IDs to sync. If None, sync all.

    Returns:
        Number of tokens synced
    """
    conn = get_redis_client()
    with get_db_manager() as db_mgr:
        query = db_mgr.db.query(ZoneAccessToken)
        if zone_ids:
            query = query.filter(ZoneAccessToken.zone_id.in_(zone_ids))
        tokens = query.all()
        if not tokens:
            logger.warning("No zone tokens found in database for sync")
            return 0

        synced = 0
        for token in tokens:
            redis_key = f"zone:{token.zone_id}:tb_token"
            try:
                conn.set(redis_key, token.tb_access_token)
                synced += 1
            except Exception as e:
                logger.error(f"failed_to_sync_token zone_id={token.zone_id} error={e}")

        logger.info(f"zone_tokens_synced_on_demand count={synced}")
        return synced


__all__ = ["sync_zone_tokens_to_redis", "sync_zone_tokens_to_redis_on_demand"]
