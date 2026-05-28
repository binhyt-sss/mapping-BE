"""Repository for Camera model."""
from __future__ import annotations

from typing import List, Optional
from sqlalchemy.orm import Session
from loguru import logger

from src.models import Camera, Working_zone
from .base import BaseRepository


class CameraRepository(BaseRepository[Camera]):
    """Repository for camera operations."""

    def __init__(self, db: Session):
        super().__init__(Camera, db)

    def get_by_camera_id(self, camera_id: int) -> Optional[Camera]:
        """
        Get camera by camera_id.

        Args:
            camera_id: Camera ID

        Returns:
            Camera instance or None
        """
        return self.get_by_id(camera_id)

    def get_by_url(self, camera_url: str) -> Optional[Camera]:
        """
        Get camera by unique URL.

        Args:
            camera_url: Camera stream URL

        Returns:
            Camera instance or None
        """
        try:
            return (
                self.db.query(Camera)
                .filter(Camera.camera_url == camera_url)
                .first()
            )
        except Exception as e:
            logger.error(f"Error getting camera by url={camera_url}: {e}")
            raise

    def get_all_cameras(self) -> List[Camera]:
        """
        Get all cameras.

        Returns:
            List of Camera instances
        """
        return self.get_all()

    def get_cameras_with_zones(self) -> List[Camera]:
        """
        Get all cameras that have working zones.

        Returns:
            List of Camera instances with zones
        """
        try:
            cameras = self.db.query(Camera).join(
                Working_zone, Camera.camera_id == Working_zone.camera_id
            ).distinct().all()

            logger.debug(f"Found {len(cameras)} cameras with zones")
            return cameras
        except Exception as e:
            logger.error(f"Error getting cameras with zones: {e}")
            raise
    

    def delete_by_camera_id(self, camera_id: int) -> bool:
        """
        Delete camera by camera_id.

        Args:
            camera_id: Camera ID

        Returns:
            True if deleted, False otherwise
        """
        return self.delete_by_id(camera_id)
    
__all__ = ["CameraRepository"]