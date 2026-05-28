"""Publisher for counting results to ThingsBoard."""

from __future__ import annotations

from typing import Optional

from loguru import logger

from src.infrastructure.redis import get_redis_client
from src.infrastructure.thingsboard import get_thingsboard_http_client
from src.repository.db_manager import get_db_manager
from src.models.working_zone_access_token import ZoneAccessToken
from src.service.kafka_consumer.processors.count_state import CountResult


class CountPublisher:
    """Publish counting results to ThingsBoard when token is available."""

    def __init__(self):
        self.redis_client = get_redis_client()
        self.tb_client = get_thingsboard_http_client()

    def publish(self, result: CountResult) -> bool:
        token = self._get_zone_token(result.zone_id)
        if not token:
            logger.warning("count_token_missing_skip_publish", zone_id=result.zone_id)
            return False

        telemetry = {
            "zone_id": result.zone_id,
            "delta": result.delta,
            "total_count": result.total_count,
            "camera_id": result.camera_id,
            "tracking_id": result.tracking_id,
            "timestamp": result.timestamp,
        }
        if result.object_class:
            telemetry["object_class"] = result.object_class
            telemetry["class_count"] = result.class_count

        try:
            success = self.tb_client.publish_telemetry(
                device_token=token,
                telemetry=telemetry,
                device_id=result.zone_id,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("count_publish_error", zone_id=result.zone_id, error=str(exc))
            return False

        if success:
            logger.debug("count_published", zone_id=result.zone_id, total=result.total_count, delta=result.delta)
        else:
            logger.error("count_publish_failed", zone_id=result.zone_id)
        return bool(success)

    def _get_zone_token(self, zone_id: str) -> Optional[str]:
        redis_key = f"zone:{zone_id}:tb_token"
        token = self.redis_client.get(redis_key)
        if token:
            return token

        with get_db_manager() as db_mgr:
            token_row = db_mgr.db.query(ZoneAccessToken).filter(ZoneAccessToken.zone_id == zone_id).one_or_none()
            if token_row:
                token = token_row.tb_access_token
                try:
                    self.redis_client.set(redis_key, token)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("count_token_cache_failed", zone_id=zone_id, error=str(exc))
                return token

        return None


# Singleton instance
_count_publisher: Optional[CountPublisher] = None


def get_count_publisher() -> CountPublisher:
    """Get or create CountPublisher singleton."""
    global _count_publisher
    if _count_publisher is None:
        _count_publisher = CountPublisher()
    return _count_publisher


__all__ = ["CountPublisher", "get_count_publisher"]
