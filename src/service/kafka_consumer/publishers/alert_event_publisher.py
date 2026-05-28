from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING

from loguru import logger
from redis import Redis
from redis.exceptions import RedisError

if TYPE_CHECKING:
    from src.service.kafka_consumer.processors.alert_tracker import AlertEvent


class AlertEventPublisher:
    """Publish alert events to Redis Pub/Sub and storage."""

    PUBSUB_CHANNEL = "alert_events"
    ACTIVE_ALERTS_HASH = "active_alerts"
    HISTORY_SORTED_SET = "alert_history"
    HISTORY_MAX_SIZE = 1000

    def __init__(self, redis_client: Redis):
        self.redis = redis_client

    def publish(self, alert_event: AlertEvent) -> None:
        try:
            event_dict = alert_event.to_dict()
            event_json = json.dumps(event_dict, default=str)

            self._publish_to_channel(event_json, alert_event)
            self._update_active_alerts(alert_event, event_json)
            self._add_to_history(alert_event, event_json)

            logger.info(
                f"published_alert_event type={alert_event.event_type} "
                f"zone_id={alert_event.zone_id} camera_id={alert_event.camera_id}"
            )
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "alert_publish_failed",
                error=str(exc),
                zone_id=alert_event.zone_id,
                camera_id=alert_event.camera_id,
                event_type=alert_event.event_type,
            )

    def _publish_to_channel(self, event_json: str, alert_event: AlertEvent) -> None:
        try:
            subscribers = self.redis.publish(self.PUBSUB_CHANNEL, event_json)
            logger.debug(
                "alert_pubsub_published",
                event_type=alert_event.event_type,
                subscribers=subscribers,
            )
        except RedisError as exc:
            logger.error("alert_pubsub_failed", error=str(exc))
            raise

    def _update_active_alerts(self, alert_event: AlertEvent, event_json: str) -> None:
        try:
            if alert_event.event_type == "ALERT":
                self.redis.hset(self.ACTIVE_ALERTS_HASH, alert_event.zone_id, event_json)
                logger.debug("alert_active_set", zone_id=alert_event.zone_id)
            elif alert_event.event_type == "RECOVERY":
                removed = self.redis.hdel(self.ACTIVE_ALERTS_HASH, alert_event.zone_id)
                if removed:
                    logger.debug("alert_active_cleared", zone_id=alert_event.zone_id)
        except RedisError as exc:
            logger.error("alert_active_update_failed", error=str(exc))

    def _add_to_history(self, alert_event: AlertEvent, event_json: str) -> None:
        try:
            timestamp = alert_event.timestamp.timestamp()
            self.redis.zadd(self.HISTORY_SORTED_SET, {event_json: timestamp})
            self.redis.zremrangebyrank(self.HISTORY_SORTED_SET, 0, -(self.HISTORY_MAX_SIZE + 1))
        except RedisError as exc:
            logger.error("alert_history_add_failed", error=str(exc))

    def get_active_count(self) -> int:
        try:
            return self.redis.hlen(self.ACTIVE_ALERTS_HASH)
        except RedisError as exc:
            logger.error("alert_active_count_failed", error=str(exc))
            return 0

    def clear_active_alerts(self) -> int:
        try:
            count = self.redis.hlen(self.ACTIVE_ALERTS_HASH)
            self.redis.delete(self.ACTIVE_ALERTS_HASH)
            logger.warning("alert_active_cleared_all", count=count)
            return count
        except RedisError as exc:
            logger.error("alert_active_clear_failed", error=str(exc))
            return 0

    def cleanup_history(self, days: int = 7) -> int:
        try:
            cutoff = datetime.utcnow().timestamp() - (days * 24 * 60 * 60)
            removed = self.redis.zremrangebyscore(self.HISTORY_SORTED_SET, "-inf", cutoff)
            logger.info("alert_history_cleanup", removed=removed, days=days)
            return removed
        except RedisError as exc:
            logger.error("alert_history_cleanup_failed", error=str(exc))
            return 0


__all__ = ["AlertEventPublisher"]
