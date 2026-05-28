"""Database Manager - Centralized database interaction layer."""
from __future__ import annotations

from typing import Optional
from contextlib import contextmanager
from sqlalchemy.orm import Session
from loguru import logger

from src.models import get_db
from .working_zone_repo import WorkingZoneRepository
from .camera_repo import CameraRepository
from .work_station_repo import WorkStationRepository
from .alert_rule_repo import AlertRuleRepository


class DatabaseManager:
    """
    Centralized database manager providing access to all repositories.

    Usage:
        # Option 1: With context manager (auto-close session)
        with DatabaseManager() as db_mgr:
            zones = db_mgr.zones.get_all()

        # Option 2: Manual session management
        db_mgr = DatabaseManager()
        zones = db_mgr.zones.get_all()
        db_mgr.close()
    """

    def __init__(self, db: Optional[Session] = None):
        """
        Initialize database manager.

        Args:
            db: Optional existing database session. If not provided, creates new one.
        """
        self._owns_session = db is None
        self.db = db if db is not None else next(get_db())

        # Initialize repositories
        self.zones = WorkingZoneRepository(self.db)
        self.cameras = CameraRepository(self.db)
        self.work_stations = WorkStationRepository(self.db)
        self.alert_rules = AlertRuleRepository(self.db)

    def commit(self):
        """Commit current transaction."""
        try:
            self.db.commit()
        except Exception as e:
            logger.error(f"Error committing transaction: {e}")
            self.db.rollback()
            raise

    def rollback(self):
        """Rollback current transaction."""
        self.db.rollback()

    def close(self):
        """Close database session if owned by this manager."""
        if self._owns_session and self.db:
            self.db.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        if exc_type is not None:
            self.rollback()
        self.close()


@contextmanager
def get_db_manager(db: Optional[Session] = None):
    """
    Context manager for database operations.

    Args:
        db: Optional existing database session

    Yields:
        DatabaseManager instance

    Example:
        with get_db_manager() as db_mgr:
            zones = db_mgr.zones.get_all()
            # Session auto-closed after block
    """
    manager = DatabaseManager(db)
    try:
        yield manager
    finally:
        manager.close()
