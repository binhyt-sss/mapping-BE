from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class JobConfig:
    """Zone + alert configuration for a camera job."""

    zone_id: str
    zone_name: str
    camera_id: int
    zone_polygon: List[List[float]]

    threshold_people: int
    threshold_seconds: int
    noise_filter_sec: int
    enabled: bool

    zone_area: float = 0.0

    @classmethod
    def from_dict(cls, data: dict, camera_id: int) -> "JobConfig":
        alert_config = data.get("alert_config", {}) or {}
        zone_mask = data.get("zone_mask", {}) or {}
        return cls(
            zone_id=data["zone_id"],
            zone_name=data.get("zone_name", ""),
            camera_id=camera_id,
            zone_polygon=data["zone_polygon"],
            threshold_people=int(alert_config.get("threshold_people", 0)),
            threshold_seconds=int(alert_config.get("threshold_seconds", 0)),
            noise_filter_sec=int(alert_config.get("noise_filter_sec", 0)),
            enabled=bool(alert_config.get("enabled", True)),
            zone_area=float(zone_mask.get("area", 0.0)),
        )


@dataclass
class FrameData:
    """Frame-based message coming from Kafka."""

    camera_id: int
    timestamp: str
    tracks: List[Dict]
    frame_id: Optional[str | int] = None


__all__ = ["JobConfig", "FrameData"]
