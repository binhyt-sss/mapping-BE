""""Database setup and session management using SQLAlchemy."""

from typing import Generator

from sqlalchemy import Column, ForeignKey, String, Table, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from src.utils import settings


class Base(DeclarativeBase):
    """Base class for SQLAlchemy models."""


# Junction table for many-to-many relationship between WorkStation and Working_zone
work_station_zone = Table(
    "work_station_zone",
    Base.metadata,
    Column(
        "erp_work_station_id",
        String(50),
        ForeignKey("public.work_station.erp_work_station_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "zone_id",
        String(50),
        ForeignKey("public.working_zone.zone_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    schema="public",
)

engine = create_engine(
    settings.database_url,
    echo=False,
    future=True,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator:
    """Yield a database session and ensure it is closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
