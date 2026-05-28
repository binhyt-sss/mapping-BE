"""Counting state manager for tracking-based counting."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Optional, Tuple

from loguru import logger

from src.infrastructure.redis import get_redis_client
from src.service.counting_zone_loader import CountingZone, get_counting_zone_loader
from src.service.kafka_consumer.handlers.tracking_parser import TrackingEvent
from src.config import settings


PointF = Tuple[float, float]


@dataclass(frozen=True)
class CountResult:
    zone_id: str
    delta: int
    total_count: int
    class_count: int | None
    camera_id: int
    tracking_id: int | str
    timestamp: str
    object_class: str | None


class CountStateManager:
    """Manage per-tracking state and apply counting rules."""

    def __init__(self, ttl_seconds: int):
        self.redis_client = get_redis_client()
        self.zone_loader = get_counting_zone_loader()
        self.ttl_seconds = ttl_seconds

    def process_event(self, event: TrackingEvent) -> Optional[CountResult]:
        """
        Process a tracking event and update count if needed.

        Returns:
            CountResult if a count event happens, otherwise None.
        """
        if not self.zone_loader.has_camera_zones(event.camera_id):
            return None

        current_zone = self.zone_loader.find_zone_for_point(event.camera_id, event.centroid[0], event.centroid[1])
        current_zone_id = current_zone.zone_id if current_zone else None

        state = self._get_state(event.camera_id, event.tracking_id)
        if state is None:
            self._save_state(event, current_zone_id)
            return None

        last_zone_id = state.get("zone_id")
        last_centroid = (state.get("last_cx"), state.get("last_cy"))

        if last_centroid[0] is None or last_centroid[1] is None:
            self._save_state(event, current_zone_id)
            return None

        result: Optional[CountResult] = None

        if last_zone_id != current_zone_id:
            # Exit old zone if needed
            if last_zone_id:
                old_zone = self.zone_loader.get_zone_by_id(last_zone_id)
                result = self._apply_crossing(
                    zone=old_zone,
                    last_centroid=last_centroid,
                    current_centroid=event.centroid,
                    inside_now=False,
                    event=event,
                )

            # Entry to new zone (optional second count)
            if result is None and current_zone_id:
                result = self._apply_crossing(
                    zone=current_zone,
                    last_centroid=last_centroid,
                    current_centroid=event.centroid,
                    inside_now=True,
                    event=event,
                )

        self._save_state(event, current_zone_id)
        return result

    def _apply_crossing(
        self,
        zone: Optional[CountingZone],
        last_centroid: PointF,
        current_centroid: PointF,
        inside_now: bool,
        event: TrackingEvent,
    ) -> Optional[CountResult]:
        if zone is None:
            return None

        if not self._segments_intersect(last_centroid, current_centroid, zone.bottom_edge[0], zone.bottom_edge[1]):
            return None

        logger.info(
            "count_edge_crossed",
            zone_id=zone.zone_id,
            camera_id=event.camera_id,
            tracking_id=event.tracking_id,
            inside_now=inside_now,
            object_class=event.object_class,
            last_centroid=last_centroid,
            current_centroid=current_centroid,
            bottom_edge=zone.bottom_edge,
        )

        delta = -1 if inside_now else 1
        total_count, class_count = self._increment_count(zone.zone_id, delta, event.object_class)

        return CountResult(
            zone_id=zone.zone_id,
            delta=delta,
            total_count=total_count,
            class_count=class_count,
            camera_id=event.camera_id,
            tracking_id=event.tracking_id,
            timestamp=event.timestamp,
            object_class=event.object_class,
        )

    def _increment_count(self, zone_id: str, delta: int, object_class: str | None) -> tuple[int, int | None]:
        count_key = f"count:zone:{zone_id}"
        total = int(self.redis_client.incrby(count_key, delta))

        class_count = None
        if object_class:
            class_key = self._class_count_key(zone_id, object_class)
            class_count = int(self.redis_client.incrby(class_key, delta))

        logger.debug(
            "count_updated",
            zone_id=zone_id,
            delta=delta,
            total=total,
            object_class=object_class,
            class_total=class_count,
        )
        return total, class_count

    @staticmethod
    def _class_count_key(zone_id: str, object_class: str) -> str:
        safe_class = object_class.strip().replace(" ", "_")
        return f"count:zone:{zone_id}:class:{safe_class}"

    def _get_state(self, camera_id: int, tracking_id: int | str) -> Optional[dict]:
        # Key is per camera+tracking; TTL evicts stale tracks automatically.
        key = f"track:count:{camera_id}:{tracking_id}"
        raw = self.redis_client.get(key)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("count_state_decode_failed", key=key)
            return None

    def _save_state(self, event: TrackingEvent, zone_id: Optional[str]) -> None:
        # Store last centroid + timestamp so you can audit movement against time.
        key = f"track:count:{event.camera_id}:{event.tracking_id}"
        payload = {
            "zone_id": zone_id,
            "last_cx": event.centroid[0],
            "last_cy": event.centroid[1],
            "timestamp": event.timestamp,
        }
        # TTL refreshed on each update; tracks expire after TRACK_TTL_SEC.
        self.redis_client.setex(key, self.ttl_seconds, json.dumps(payload))

    @staticmethod
    def _segments_intersect(
        p1: PointF,
        p2: PointF,
        p3: PointF,
        p4: PointF,
    ) -> bool:
        def orientation(a: PointF, b: PointF, c: PointF) -> int:
            val = (b[1] - a[1]) * (c[0] - b[0]) - (b[0] - a[0]) * (c[1] - b[1])
            if abs(val) < 1e-9:
                return 0
            return 1 if val > 0 else 2

        def on_segment(a: PointF, b: PointF, c: PointF) -> bool:
            return min(a[0], c[0]) <= b[0] <= max(a[0], c[0]) and min(a[1], c[1]) <= b[1] <= max(a[1], c[1])

        o1 = orientation(p1, p2, p3)
        o2 = orientation(p1, p2, p4)
        o3 = orientation(p3, p4, p1)
        o4 = orientation(p3, p4, p2)

        if o1 != o2 and o3 != o4:
            return True
        if o1 == 0 and on_segment(p1, p3, p2):
            return True
        if o2 == 0 and on_segment(p1, p4, p2):
            return True
        if o3 == 0 and on_segment(p3, p1, p4):
            return True
        if o4 == 0 and on_segment(p3, p2, p4):
            return True

        return False


# Singleton instance
_count_state_manager: Optional[CountStateManager] = None


def get_count_state_manager() -> CountStateManager:
    """Get or create CountStateManager singleton."""
    global _count_state_manager
    if _count_state_manager is None:
        _count_state_manager = CountStateManager(ttl_seconds=settings.track_ttl_sec)
    return _count_state_manager


__all__ = ["CountResult", "CountStateManager", "get_count_state_manager"]
