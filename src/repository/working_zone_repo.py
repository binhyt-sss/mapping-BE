"""Repository for Working_zone model."""
from __future__ import annotations

from typing import List, Optional
from sqlalchemy.orm import Session
from loguru import logger

from src.models import Working_zone
from .base import BaseRepository


class WorkingZoneRepository(BaseRepository[Working_zone]):
    """Repository for working zone operations."""

    def __init__(self, db: Session):
        super().__init__(Working_zone, db)

    def get_by_zone_id(self, zone_id: str) -> Optional[Working_zone]:
        """
        Get zone by zone_id.

        Args:
            zone_id: Zone ID

        Returns:
            Working_zone instance or None
        """
        return self.get_by_id(zone_id)

    def get_by_camera(self, camera_id: int) -> List[Working_zone]:
        """
        Get all zones for a specific camera.

        Args:
            camera_id: Camera ID

        Returns:
            List of Working_zone instances
        """
        return self.filter_by(camera_id=camera_id)

    def get_active_zones(self) -> List[Working_zone]:
        """
        Get all active zones (zones with valid coordinates).

        Returns:
            List of Working_zone instances with coordinates
        """
        zones = self.db.query(Working_zone).filter(
            Working_zone.x1.isnot(None),
            Working_zone.y1.isnot(None),
            Working_zone.x2.isnot(None),
            Working_zone.y2.isnot(None),
            Working_zone.x3.isnot(None),
            Working_zone.y3.isnot(None),
            Working_zone.x4.isnot(None),
            Working_zone.y4.isnot(None)
        ).all()

        logger.debug(f"Found {len(zones)} active zones")
        return zones

    def create_zone(
        self,
        zone_id: str,
        camera_id: int,
        zone_name: Optional[str] = None,
        x1: Optional[int] = None,
        y1: Optional[int] = None,
        x2: Optional[int] = None,
        y2: Optional[int] = None,
        x3: Optional[int] = None,
        y3: Optional[int] = None,
        x4: Optional[int] = None,
        y4: Optional[int] = None,
        alert_rule_id: Optional[int] = None
    ) -> Optional[Working_zone]:
        """
        Create new working zone.

        Args:
            zone_id: Unique zone identifier
            camera_id: Camera ID
            zone_name: Optional zone name
            x1-x4, y1-y4: Zone polygon coordinates
            alert_rule_id: Optional alert rule ID

        Returns:
            Created Working_zone or None
        """
        return self.create(
            zone_id=zone_id,
            camera_id=camera_id,
            zone_name=zone_name,
            x1=x1, y1=y1,
            x2=x2, y2=y2,
            x3=x3, y3=y3,
            x4=x4, y4=y4,
            alert_rule_id=alert_rule_id
        )

    def update_zone_coordinates(
        self,
        zone_id: str,
        x1: int, y1: int,
        x2: int, y2: int,
        x3: int, y3: int,
        x4: int, y4: int
    ) -> bool:
        """
        Update zone polygon coordinates.

        Args:
            zone_id: Zone ID
            x1-x4, y1-y4: New coordinates

        Returns:
            True if successful, False otherwise
        """
        return self.update_by_id(
            zone_id,
            x1=x1, y1=y1,
            x2=x2, y2=y2,
            x3=x3, y3=y3,
            x4=x4, y4=y4
        )

    def delete_zone(self, zone_id: str) -> bool:
        """
        Delete working zone.

        Args:
            zone_id: Zone ID

        Returns:
            True if successful, False otherwise
        """
        return self.delete_by_id(zone_id)

    def get_zones_with_alert_rules(self) -> List[Working_zone]:
        """
        Get all zones that have alert rules configured.

        Returns:
            List of Working_zone instances with alert rules
        """
        return self.db.query(Working_zone).filter(
            Working_zone.alert_rule_id.isnot(None)
        ).all()

    def count_by_camera(self, camera_id: int) -> int:
        """
        Count zones for a specific camera.

        Args:
            camera_id: Camera ID

        Returns:
            Number of zones
        """
        return self.count(camera_id=camera_id)

    def get_active_ocr_zones(self) -> List[Working_zone]:
        """
        Get all active OCR zones (zone_type='ocr' with valid coordinates).

        Returns:
            List of Working_zone instances matching OCR criteria
        """
        zones = self.db.query(Working_zone).filter(
            Working_zone.zone_type == 'ocr',
            Working_zone.x1.isnot(None),
            Working_zone.y1.isnot(None),
            Working_zone.x2.isnot(None),
            Working_zone.y2.isnot(None),
            Working_zone.x3.isnot(None),
            Working_zone.y3.isnot(None),
            Working_zone.x4.isnot(None),
            Working_zone.y4.isnot(None)
        ).all()

        logger.debug(f"Found {len(zones)} active OCR zones (zone_type='ocr')")
        return zones

    def get_active_counting_zones(self) -> List[Working_zone]:
        """
        Get all active counting zones (zone_type='counting_item' with valid coordinates).

        Returns:
            List of Working_zone instances matching counting criteria
        """
        zones = self.db.query(Working_zone).filter(
            Working_zone.zone_type == "counting_item",
            Working_zone.x1.isnot(None),
            Working_zone.y1.isnot(None),
            Working_zone.x2.isnot(None),
            Working_zone.y2.isnot(None),
            Working_zone.x3.isnot(None),
            Working_zone.y3.isnot(None),
            Working_zone.x4.isnot(None),
            Working_zone.y4.isnot(None),
        ).all()

        logger.debug(f"Found {len(zones)} active counting zones (zone_type='counting_item')")
        return zones

    def get_active_tracking_zones(self) -> List[Working_zone]:
        """
        Get all active tracking zones (zone_type='tracking' or 'person_tracking' with valid coordinates).

        Returns:
            List of Working_zone instances matching tracking criteria
        """
        zones = self.db.query(Working_zone).filter(
            Working_zone.zone_type.in_(["tracking", "person_tracking"]),
            Working_zone.x1.isnot(None),
            Working_zone.y1.isnot(None),
            Working_zone.x2.isnot(None),
            Working_zone.y2.isnot(None),
            Working_zone.x3.isnot(None),
            Working_zone.y3.isnot(None),
            Working_zone.x4.isnot(None),
            Working_zone.y4.isnot(None),
        ).all()

        logger.debug(f"Found {len(zones)} active tracking zones (zone_type in ['tracking','person_tracking'])")
        return zones

    def get_zone_types(self) -> List[str]:
        """
        Get distinct zone types.

        Returns:
            List of zone_type strings
        """
        rows = (
            self.db.query(Working_zone.zone_type)
            .filter(Working_zone.zone_type.isnot(None), Working_zone.zone_type != "")
            .distinct()
            .all()
        )
        types = sorted({row[0] for row in rows if row[0]})
        logger.debug(f"Found {len(types)} zone types")
        return types
