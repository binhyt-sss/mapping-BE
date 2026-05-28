"""Counting Zone Loader - Load counting zones and prepare masks/bottom edges."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple

from loguru import logger

import numpy as np

from src.models import Working_zone
from src.repository.db_manager import get_db_manager
from src.utils.uc_mask_generator import generate_mask_from_zone


Point = Tuple[int, int]
Edge = Tuple[Point, Point]


@dataclass(frozen=True)
class CountingZone:
    zone_id: str
    camera_id: int
    points: Tuple[Point, Point, Point, Point]
    mask: np.ndarray
    bottom_edge: Edge


class CountingZoneLoaderService:
    """Service for loading counting zones and providing fast point-in-zone checks."""

    def __init__(self) -> None:
        self._zones: Dict[str, CountingZone] = {}
        self._by_camera: Dict[int, Set[str]] = {}
        self._loaded = False

    def load_zones_from_db(self) -> int:
        """Load counting zones from DB and build masks."""
        with get_db_manager() as db_mgr:
            zones: List[Working_zone] = db_mgr.zones.get_active_counting_zones()

        if not zones:
            logger.warning("no_counting_zones_found")
            return 0

        self._zones.clear()
        self._by_camera.clear()

        loaded = 0
        for zone in zones:
            try:
                cz = self._build_zone(zone)
            except ValueError as exc:
                logger.warning(
                    "counting_zone_invalid",
                    zone_id=getattr(zone, "zone_id", None),
                    error=str(exc),
                )
                continue

            self._zones[cz.zone_id] = cz
            self._by_camera.setdefault(cz.camera_id, set()).add(cz.zone_id)
            loaded += 1

        self._loaded = True
        logger.debug(
            "counting_zones_loaded",
            count=loaded,
            cameras=len(self._by_camera),
        )
        return loaded

    def reload_zones(self) -> int:
        """Reload counting zones from DB."""
        logger.debug("counting_zone_reload_requested")
        return self.load_zones_from_db()

    def add_or_update_zone(self, zone_id: str) -> bool:
        """Add or update a single zone by zone_id."""
        with get_db_manager() as db_mgr:
            zone = db_mgr.zones.get_by_zone_id(zone_id)
            if not zone:
                logger.warning("counting_zone_not_found", zone_id=zone_id)
                return False
            if zone.zone_type != "counting_item":
                logger.warning("counting_zone_wrong_type", zone_id=zone_id, zone_type=zone.zone_type)
                return False

        try:
            cz = self._build_zone(zone)
        except ValueError as exc:
            logger.warning("counting_zone_invalid", zone_id=zone_id, error=str(exc))
            return False

        old = self._zones.get(cz.zone_id)
        if old is not None and old.camera_id != cz.camera_id:
            cam_set = self._by_camera.get(old.camera_id)
            if cam_set:
                cam_set.discard(old.zone_id)
                if not cam_set:
                    self._by_camera.pop(old.camera_id, None)

        self._zones[cz.zone_id] = cz
        self._by_camera.setdefault(cz.camera_id, set()).add(cz.zone_id)
        logger.debug("counting_zone_updated", zone_id=cz.zone_id, camera_id=cz.camera_id)
        return True

    def remove_zone(self, zone_id: str) -> None:
        """Remove a zone from memory."""
        old = self._zones.pop(zone_id, None)
        if old is None:
            return
        cam_set = self._by_camera.get(old.camera_id)
        if cam_set:
            cam_set.discard(zone_id)
            if not cam_set:
                self._by_camera.pop(old.camera_id, None)
        logger.debug("counting_zone_removed", zone_id=zone_id)

    def get_zone_by_id(self, zone_id: str) -> Optional[CountingZone]:
        """Get a zone by zone_id."""
        return self._zones.get(zone_id)

    def has_camera_zones(self, camera_id: int) -> bool:
        """Check if a camera has any counting zones loaded."""
        if not self._loaded:
            self.load_zones_from_db()
        return bool(self._by_camera.get(camera_id))

    def find_zone_for_point(self, camera_id: int, x: float, y: float) -> Optional[CountingZone]:
        """Find the zone that contains the point for a given camera."""
        if not self._loaded:
            self.load_zones_from_db()

        zone_ids = self._by_camera.get(camera_id)
        if not zone_ids:
            return None

        xi = int(round(x))
        yi = int(round(y))

        for zone_id in zone_ids:
            zone = self._zones[zone_id]
            if self._point_in_mask(zone.mask, xi, yi):
                return zone
        return None

    @staticmethod
    def _build_zone(zone: Working_zone) -> CountingZone:
        if zone.camera_id is None:
            raise ValueError("missing_camera_id")
        if None in (zone.x1, zone.y1, zone.x2, zone.y2, zone.x3, zone.y3, zone.x4, zone.y4):
            raise ValueError("missing_coordinates")

        points = (
            (int(zone.x1), int(zone.y1)),
            (int(zone.x2), int(zone.y2)),
            (int(zone.x3), int(zone.y3)),
            (int(zone.x4), int(zone.y4)),
        )

        max_x = max(p[0] for p in points)
        max_y = max(p[1] for p in points)
        canvas_wh = (max_x + 1, max_y + 1)
        mask, _area = generate_mask_from_zone(zone, canvas_wh)

        bottom_edge = CountingZoneLoaderService._find_bottom_edge(points)

        return CountingZone(
            zone_id=zone.zone_id,
            camera_id=zone.camera_id,
            points=points,
            mask=mask,
            bottom_edge=bottom_edge,
        )

    @staticmethod
    def _find_bottom_edge(points: Sequence[Point]) -> Edge:
        edges = (
            (points[0], points[1]),
            (points[1], points[2]),
            (points[2], points[3]),
            (points[3], points[0]),
        )
        return max(edges, key=lambda e: (e[0][1] + e[1][1]) / 2.0)

    @staticmethod
    def _point_in_mask(mask: np.ndarray, x: int, y: int) -> bool:
        if x < 0 or y < 0:
            return False
        height, width = mask.shape
        if x >= width or y >= height:
            return False
        return bool(mask[y, x])


# Singleton instance
_counting_zone_loader: Optional[CountingZoneLoaderService] = None


def get_counting_zone_loader() -> CountingZoneLoaderService:
    """Get or create singleton CountingZoneLoaderService instance."""
    global _counting_zone_loader
    if _counting_zone_loader is None:
        _counting_zone_loader = CountingZoneLoaderService()
    return _counting_zone_loader


__all__ = ["CountingZone", "CountingZoneLoaderService", "get_counting_zone_loader"]
