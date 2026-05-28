"""Zone Loader Service - Load working zones from database and initialize mask manager."""
from __future__ import annotations

from typing import List
from sqlalchemy.orm import Session
from loguru import logger

from src.models import Working_zone, get_db
from src.service.mark_manager import ZoneMaskManager
from src.repository.db_manager import DatabaseManager, get_db_manager


class ZoneLoaderService:
    """Service for loading working zones from database and managing zone masks."""

    def __init__(self):
        self.mask_manager = ZoneMaskManager()
        self._loaded = False

    def load_zones_from_db(self, db: Session | None = None) -> int:
        """
        Load all working zones from database and build masks.

        Args:
            db: Database session (optional, will create new if not provided)

        Returns:
            Number of zones loaded
        """
        with get_db_manager(db) as db_mgr:
            # Query all active OCR zones from database using repository
            zones: List[Working_zone] = db_mgr.zones.get_active_ocr_zones()

            if not zones:
                logger.warning("No working zones found in database")
                return 0

            # Load zones into mask manager
            self.mask_manager.load_all(zones)
            self._loaded = True

            logger.info(
                f"zone_masks_loaded count={len(zones)} "
                f"cameras={len(self.mask_manager._by_camera)}"
            )

            # Log summary by camera
            for camera_id, zone_ids in self.mask_manager._by_camera.items():
                logger.debug(
                    f"camera_zones camera_id={camera_id} "
                    f"zones={sorted(zone_ids)} count={len(zone_ids)}"
                )

            return len(zones)

    def reload_zones(self, db: Session | None = None) -> int:
        """
        Reload zones from database (for hot reload).

        Args:
            db: Database session (optional)

        Returns:
            Number of zones loaded
        """
        logger.info("Reloading zones from database...")
        return self.load_zones_from_db(db)

    def add_or_update_zone(self, zone_id: str, db: Session | None = None) -> bool:
        """
        Add or update a single zone (for real-time updates).

        Args:
            zone_id: Zone ID to update
            db: Database session (optional)

        Returns:
            True if successful, False otherwise
        """
        with get_db_manager(db) as db_mgr:
            zone = db_mgr.zones.get_by_zone_id(zone_id)

            if not zone:
                logger.warning(f"Zone not found: {zone_id}")
                return False

            self.mask_manager.upsert_zone(zone)
            logger.info(f"zone_updated zone_id={zone_id} camera_id={zone.camera_id}")
            return True

    def remove_zone(self, zone_id: str) -> bool:
        """
        Remove a zone from mask manager.

        Args:
            zone_id: Zone ID to remove

        Returns:
            True if successful, False otherwise
        """
        try:
            self.mask_manager.remove_zone(zone_id)
            logger.info(f"zone_removed zone_id={zone_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to remove zone {zone_id}: {e}")
            return False

    def get_mask_manager(self) -> ZoneMaskManager:
        """
        Get the initialized mask manager.

        Returns:
            ZoneMaskManager instance

        Raises:
            RuntimeError: If zones haven't been loaded yet
        """
        if not self._loaded:
            logger.warning("Zones not loaded yet, attempting to load...")
            self.load_zones_from_db()

        return self.mask_manager

    def is_loaded(self) -> bool:
        """Check if zones have been loaded."""
        return self._loaded

    def get_stats(self) -> dict:
        """
        Get statistics about loaded zones.

        Returns:
            Dict with zone statistics
        """
        return {
            "loaded": self._loaded,
            "total_zones": len(self.mask_manager._masks),
            "cameras": len(self.mask_manager._by_camera),
            "zones_by_camera": {
                camera_id: len(zone_ids)
                for camera_id, zone_ids in self.mask_manager._by_camera.items()
            }
        }


# Global singleton instance
_zone_loader: ZoneLoaderService | None = None


def get_zone_loader() -> ZoneLoaderService:
    """Get or create singleton ZoneLoaderService instance."""
    global _zone_loader
    if _zone_loader is None:
        _zone_loader = ZoneLoaderService()
    return _zone_loader
