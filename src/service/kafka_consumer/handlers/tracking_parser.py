"""Tracking message parser for counting consumer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from loguru import logger


PointF = Tuple[float, float]


@dataclass(frozen=True)
class TrackingEvent:
    camera_id: int
    tracking_id: int | str
    frame_id: int | None
    timestamp: str
    centroid: PointF
    object_class: str | None


class TrackingMessageParser:
    """Parse tracking payloads into TrackingEvent objects."""

    def parse_message(self, data: dict) -> List[TrackingEvent]:
        events: List[TrackingEvent] = []

        if not data or "trackings" not in data:
            logger.debug("tracking_payload_invalid_format", payload_keys=list(data.keys()) if isinstance(data, dict) else None)
            return events

        camera_id = data.get("camera_id")
        if camera_id is None:
            logger.warning("tracking_payload_missing_camera_id")
            return events

        frame_id = data.get("frame_id")
        timestamp = data.get("timestamp", "")

        trackings = data.get("trackings")
        if not isinstance(trackings, list) or not trackings:
            logger.debug("tracking_payload_empty")
            return events

        for item in trackings:
            try:
                tracking_id = item.get("tracking_id")
                object_class = item.get("class")
                bbox = item.get("bbox")
            except AttributeError:
                logger.debug("tracking_item_invalid")
                continue

            if tracking_id is None:
                logger.debug("tracking_item_missing_id")
                continue

            points = self._parse_bbox_points(bbox)
            if not points:
                logger.debug("tracking_item_invalid_bbox", tracking_id=tracking_id)
                continue

            cx, cy = self._centroid(points)
            if object_class is not None:
                object_class = str(object_class).strip()
                if not object_class:
                    object_class = None

            events.append(
                TrackingEvent(
                    camera_id=int(camera_id),
                    tracking_id=tracking_id,
                    frame_id=frame_id,
                    timestamp=timestamp,
                    centroid=(cx, cy),
                    object_class=object_class,
                )
            )

        return events

    @staticmethod
    def _parse_bbox_points(bbox: object) -> Optional[List[PointF]]:
        if bbox is None:
            return None

        if isinstance(bbox, list):
            # Format: [x1,y1,x2,y2,x3,y3,x4,y4]
            if len(bbox) == 8 and all(isinstance(v, (int, float)) for v in bbox):
                return [
                    (float(bbox[0]), float(bbox[1])),
                    (float(bbox[2]), float(bbox[3])),
                    (float(bbox[4]), float(bbox[5])),
                    (float(bbox[6]), float(bbox[7])),
                ]

            # Format: [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
            if len(bbox) == 4 and all(isinstance(pt, (list, tuple)) and len(pt) == 2 for pt in bbox):
                return [(float(pt[0]), float(pt[1])) for pt in bbox]

        return None

    @staticmethod
    def _centroid(points: Sequence[PointF]) -> PointF:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        return (sum(xs) / len(xs), sum(ys) / len(ys))


# Singleton instance
_tracking_parser: Optional[TrackingMessageParser] = None


def get_tracking_parser() -> TrackingMessageParser:
    """Get or create TrackingMessageParser singleton."""
    global _tracking_parser
    if _tracking_parser is None:
        _tracking_parser = TrackingMessageParser()
    return _tracking_parser


__all__ = ["TrackingEvent", "TrackingMessageParser", "get_tracking_parser"]
