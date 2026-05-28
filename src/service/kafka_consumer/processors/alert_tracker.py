from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from loguru import logger
from redis import Redis
from redis.exceptions import RedisError


@dataclass
class AlertConfig:
    threshold_people: int
    threshold_seconds: int
    noise_filter_sec: int
    enabled: bool


@dataclass
class AlertEvent:
    event_type: str  # "SHORTAGE_START" | "ALERT" | "RECOVERING" | "RECOVERY"
    zone_id: str
    camera_id: str
    threshold_people: int
    actual_count: int
    timestamp: datetime
    shortage_duration: Optional[float] = None
    shortage_start_ts: Optional[datetime] = None
    recovery_confirmed_ts: Optional[datetime] = None
    total_shortage_duration: Optional[float] = None

    def to_dict(self) -> dict:
        data = {
            "event_type": self.event_type,
            "zone_id": self.zone_id,
            "camera_id": self.camera_id,
            "threshold_people": self.threshold_people,
            "actual_count": self.actual_count,
            "timestamp": self.timestamp.isoformat(),
        }
        if self.shortage_duration is not None:
            data["shortage_duration"] = self.shortage_duration
        if self.shortage_start_ts is not None:
            data["shortage_start_ts"] = self.shortage_start_ts.isoformat()
        if self.recovery_confirmed_ts is not None:
            data["recovery_confirmed_ts"] = self.recovery_confirmed_ts.isoformat()
        if self.total_shortage_duration is not None:
            data["total_shortage_duration"] = self.total_shortage_duration
        return data


class AlertTracker:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client

    def _shortage_key(self, zone_id: str) -> str:
        return f"shortage_start:{zone_id}"

    def _sufficient_key(self, zone_id: str) -> str:
        return f"sufficient_start:{zone_id}"

    def _get_shortage_start(self, zone_id: str) -> Optional[datetime]:
        try:
            value = self.redis.get(self._shortage_key(zone_id))
        except RedisError as exc:
            logger.error("alert_tracker_shortage_get_failed", error=str(exc), zone_id=zone_id)
            return None
        if value is None:
            return None
        try:
            return datetime.fromisoformat(value)
        except (ValueError, TypeError):
            logger.warning("alert_tracker_shortage_parse_failed", value=value, zone_id=zone_id)
            return None

    def _set_shortage_start(self, zone_id: str, timestamp: datetime) -> None:
        try:
            self.redis.set(self._shortage_key(zone_id), timestamp.isoformat())
        except RedisError as exc:
            logger.error("alert_tracker_shortage_set_failed", error=str(exc), zone_id=zone_id)

    def _get_sufficient_start(self, zone_id: str) -> Optional[datetime]:
        try:
            value = self.redis.get(self._sufficient_key(zone_id))
        except RedisError as exc:
            logger.error("alert_tracker_sufficient_get_failed", error=str(exc), zone_id=zone_id)
            return None
        if value is None:
            return None
        try:
            return datetime.fromisoformat(value)
        except (ValueError, TypeError):
            logger.warning("alert_tracker_sufficient_parse_failed", value=value, zone_id=zone_id)
            return None

    def _set_sufficient_start(self, zone_id: str, timestamp: datetime) -> None:
        try:
            self.redis.set(self._sufficient_key(zone_id), timestamp.isoformat())
        except RedisError as exc:
            logger.error("alert_tracker_sufficient_set_failed", error=str(exc), zone_id=zone_id)

    def _cleanup_state(self, zone_id: str) -> None:
        try:
            self.redis.delete(self._shortage_key(zone_id))
            self.redis.delete(self._sufficient_key(zone_id))
        except RedisError as exc:
            logger.error("alert_tracker_cleanup_failed", error=str(exc), zone_id=zone_id)

    def _clear_sufficient_start(self, zone_id: str) -> None:
        try:
            self.redis.delete(self._sufficient_key(zone_id))
        except RedisError as exc:
            logger.error("alert_tracker_sufficient_delete_failed", error=str(exc), zone_id=zone_id)

    def update_zone_count(
        self,
        zone_id: str,
        camera_id: str,
        message_timestamp: datetime,
        current_count: int,
        config: AlertConfig,
    ) -> Optional[AlertEvent]:
        if config is None or not config.enabled:
            logger.debug("alert_tracker_config_disabled", zone_id=zone_id)
            return None

        if current_count < config.threshold_people:
            shortage_start = self._get_shortage_start(zone_id)
            self._clear_sufficient_start(zone_id)

            if shortage_start is None:
                self._set_shortage_start(zone_id, message_timestamp)
                return AlertEvent(
                    event_type="SHORTAGE_START",
                    zone_id=zone_id,
                    camera_id=str(camera_id),
                    threshold_people=config.threshold_people,
                    actual_count=current_count,
                    timestamp=message_timestamp,
                )

            shortage_duration = (message_timestamp - shortage_start).total_seconds()
            if shortage_duration >= config.threshold_seconds:
                return AlertEvent(
                    event_type="ALERT",
                    zone_id=zone_id,
                    camera_id=str(camera_id),
                    threshold_people=config.threshold_people,
                    actual_count=current_count,
                    timestamp=message_timestamp,
                    shortage_duration=shortage_duration,
                    shortage_start_ts=shortage_start,
                )

            logger.debug("alert_tracker_shortage_pending", zone_id=zone_id, shortage_duration=shortage_duration)
            return None

        shortage_start = self._get_shortage_start(zone_id)
        if shortage_start is None:
            self._clear_sufficient_start(zone_id)
            return None

        sufficient_start = self._get_sufficient_start(zone_id)
        if sufficient_start is None:
            self._set_sufficient_start(zone_id, message_timestamp)
            return AlertEvent(
                event_type="RECOVERING",
                zone_id=zone_id,
                camera_id=str(camera_id),
                threshold_people=config.threshold_people,
                actual_count=current_count,
                timestamp=message_timestamp,
            )

        sufficient_duration = (message_timestamp - sufficient_start).total_seconds()
        logger.debug("alert_tracker_sufficient_ongoing", zone_id=zone_id, sufficient_duration=sufficient_duration)
        if sufficient_duration >= config.noise_filter_sec:
            total_shortage_duration = (message_timestamp - shortage_start).total_seconds()
            self._cleanup_state(zone_id)
            return AlertEvent(
                event_type="RECOVERY",
                zone_id=zone_id,
                camera_id=str(camera_id),
                threshold_people=config.threshold_people,
                actual_count=current_count,
                timestamp=message_timestamp,
                shortage_duration=total_shortage_duration,
                total_shortage_duration=total_shortage_duration,
                shortage_start_ts=shortage_start,
                recovery_confirmed_ts=message_timestamp,
            )

        return None


__all__ = ["AlertConfig", "AlertEvent", "AlertTracker"]
