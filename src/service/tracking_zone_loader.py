"""Tracking Zone Loader - Load tracking zones and prepare masks."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set

import numpy as np
from loguru import logger

from src.config import settings
from src.models import Working_zone
from src.repository.db_manager import get_db_manager
from src.utils.uc_mask_generator import generate_mask_from_zone


TRACKING_ZONE_TYPES = {"tracking", "person_tracking"}


@dataclass(frozen=True)
class TrackingZoneMask:
    zone_id: str
    camera_id: int
    mask: np.ndarray
    area: float


class TrackingZoneLoaderService:
    """Service for loading tracking zones and providing masks."""

    def __init__(self) -> None:
        self._zones: Dict[str, TrackingZoneMask] = {}
        self._by_camera: Dict[int, Set[str]] = {}
        self._loaded = False

    def load_zones_from_db(self) -> int:
        """Load tracking zones from DB and build masks."""
        with get_db_manager() as db_mgr:
            zones: List[Working_zone] = db_mgr.zones.get_active_tracking_zones()

        if not zones:
            logger.warning("no_tracking_zones_found")
            return 0

        self._zones.clear()
        self._by_camera.clear()

        loaded = 0
        for zone in zones:
            try:
                mask = self._build_zone(zone)
            except ValueError as exc:
                logger.warning(
                    "tracking_zone_invalid",
                    zone_id=getattr(zone, "zone_id", None),
                    error=str(exc),
                )
                continue

            self._zones[mask.zone_id] = mask
            self._by_camera.setdefault(mask.camera_id, set()).add(mask.zone_id)
            loaded += 1

        self._loaded = True
        logger.debug(
            "tracking_zones_loaded",
            count=loaded,
            cameras=len(self._by_camera),
        )
        return loaded

    def reload_zones(self) -> int:
        """Reload tracking zones from DB."""
        logger.debug("tracking_zone_reload_requested")
        return self.load_zones_from_db()

    def add_or_update_zone(self, zone_id: str) -> bool:
        """Add or update a single zone by zone_id."""
        with get_db_manager() as db_mgr:
            zone = db_mgr.zones.get_by_zone_id(zone_id)
            if not zone:
                logger.warning("tracking_zone_not_found", zone_id=zone_id)
                return False
            if zone.zone_type not in TRACKING_ZONE_TYPES:
                logger.warning("tracking_zone_wrong_type", zone_id=zone_id, zone_type=zone.zone_type)
                return False

        try:
            mask = self._build_zone(zone)
        except ValueError as exc:
            logger.warning("tracking_zone_invalid", zone_id=zone_id, error=str(exc))
            return False

        old = self._zones.get(mask.zone_id)
        if old is not None and old.camera_id != mask.camera_id:
            cam_set = self._by_camera.get(old.camera_id)
            if cam_set:
                cam_set.discard(old.zone_id)
                if not cam_set:
                    self._by_camera.pop(old.camera_id, None)

        self._zones[mask.zone_id] = mask
        self._by_camera.setdefault(mask.camera_id, set()).add(mask.zone_id)
        logger.debug("tracking_zone_updated", zone_id=mask.zone_id, camera_id=mask.camera_id)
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
        logger.debug("tracking_zone_removed", zone_id=zone_id)

    def has_camera_zones(self, camera_id: int) -> bool:
        """Check if a camera has any tracking zones loaded."""
        if not self._loaded:
            self.load_zones_from_db()
        return bool(self._by_camera.get(camera_id))

    def get_masks_for_camera(self, camera_id: int) -> List[TrackingZoneMask]:
        """Get all masks for a camera."""
        if not self._loaded:
            self.load_zones_from_db()
        zone_ids = self._by_camera.get(camera_id)
        if not zone_ids:
            return []
        return [self._zones[zid] for zid in zone_ids]

    def get_zone_mask(self, zone_id: str) -> Optional[TrackingZoneMask]:
        """Get a mask by zone_id."""
        if not self._loaded:
            self.load_zones_from_db()
        return self._zones.get(zone_id)

    @staticmethod
    def _build_zone(zone: Working_zone) -> TrackingZoneMask:
        if zone.camera_id is None:
            raise ValueError("missing_camera_id")
        if None in (zone.x1, zone.y1, zone.x2, zone.y2, zone.x3, zone.y3, zone.x4, zone.y4):
            raise ValueError("missing_coordinates")

        mask, area = generate_mask_from_zone(zone, settings.canvas_size)
        return TrackingZoneMask(
            zone_id=zone.zone_id,
            camera_id=zone.camera_id,
            mask=mask,
            area=area,
        )


_tracking_zone_loader: Optional[TrackingZoneLoaderService] = None


def get_tracking_zone_loader() -> TrackingZoneLoaderService:
    """Get or create singleton TrackingZoneLoaderService instance."""
    global _tracking_zone_loader
    if _tracking_zone_loader is None:
        _tracking_zone_loader = TrackingZoneLoaderService()
    return _tracking_zone_loader


__all__ = ["TrackingZoneMask", "TrackingZoneLoaderService", "get_tracking_zone_loader"]
