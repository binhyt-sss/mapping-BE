"""Base repository with common CRUD operations."""
from __future__ import annotations

from typing import Generic, TypeVar, Type, List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, update, delete
from loguru import logger

from src.models import Base

T = TypeVar('T', bound=Base)


class BaseRepository(Generic[T]):
    """Base repository providing common database operations."""

    def __init__(self, model: Type[T], db: Session):
        """
        Initialize repository.

        Args:
            model: SQLAlchemy model class
            db: Database session
        """
        self.model = model
        self.db = db

    def get_by_id(self, id_value: Any) -> Optional[T]:
        """
        Get single record by primary key.

        Args:
            id_value: Primary key value

        Returns:
            Model instance or None
        """
        try:
            return self.db.query(self.model).get(id_value)
        except Exception as e:
            logger.error(f"Error getting {self.model.__name__} by id={id_value}: {e}")
            raise

    def get_all(self, limit: int = 1000, offset: int = 0) -> List[T]:
        """
        Get all records with pagination.

        Args:
            limit: Maximum number of records
            offset: Number of records to skip

        Returns:
            List of model instances
        """
        try:
            return self.db.query(self.model).limit(limit).offset(offset).all()
        except Exception as e:
            logger.error(f"Error getting all {self.model.__name__}: {e}")
            raise

    def filter_by(self, **kwargs) -> List[T]:
        """
        Filter records by attributes.

        Args:
            **kwargs: Field=value pairs to filter

        Returns:
            List of matching records
        """
        try:
            return self.db.query(self.model).filter_by(**kwargs).all()
        except Exception as e:
            logger.error(f"Error filtering {self.model.__name__} by {kwargs}: {e}")
            raise

    def create(self, **kwargs) -> Optional[T]:
        """
        Create new record.

        Args:
            **kwargs: Field values for new record

        Returns:
            Created model instance or None
        """
        try:
            instance = self.model(**kwargs)
            self.db.add(instance)
            self.db.commit()
            self.db.refresh(instance)
            logger.info(f"Created {self.model.__name__}: {kwargs}")
            return instance
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error creating {self.model.__name__}: {e}")
            raise

    def update_by_id(self, id_value: Any, **kwargs) -> bool:
        """
        Update record by primary key.

        Args:
            id_value: Primary key value
            **kwargs: Fields to update

        Returns:
            True if successful, False otherwise
        """
        try:
            instance = self.get_by_id(id_value)
            if not instance:
                logger.warning(f"{self.model.__name__} not found: id={id_value}")
                return False

            for key, value in kwargs.items():
                setattr(instance, key, value)

            self.db.commit()
            self.db.refresh(instance)
            logger.info(f"Updated {self.model.__name__} id={id_value}: {kwargs}")
            return True
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error updating {self.model.__name__} id={id_value}: {e}")
            raise

    def delete_by_id(self, id_value: Any) -> bool:
        """
        Delete record by primary key.

        Args:
            id_value: Primary key value

        Returns:
            True if successful, False otherwise
        """
        try:
            instance = self.get_by_id(id_value)
            if not instance:
                logger.warning(f"{self.model.__name__} not found: id={id_value}")
                return False

            self.db.delete(instance)
            self.db.commit()
            logger.info(f"Deleted {self.model.__name__} id={id_value}")
            return True
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error deleting {self.model.__name__} id={id_value}: {e}")
            raise

    def count(self, **filters) -> int:
        """
        Count records matching filters.

        Args:
            **filters: Optional filter conditions

        Returns:
            Number of matching records
        """
        try:
            query = self.db.query(self.model)
            if filters:
                query = query.filter_by(**filters)
            return query.count()
        except Exception as e:
            logger.error(f"Error counting {self.model.__name__}: {e}")
            raise

    def exists(self, **filters) -> bool:
        """
        Check if record exists matching filters.

        Args:
            **filters: Filter conditions

        Returns:
            True if exists, False otherwise
        """
        return self.count(**filters) > 0
