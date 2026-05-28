"""WorkStation SQLAlchemy model."""
from __future__ import annotations

from typing import TYPE_CHECKING, List

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base, work_station_zone

if TYPE_CHECKING:
    from .working_zone import Working_zone
    from .jobcard_mapping import JobcardMapping


class WorkStation(Base):
    """WorkStation master table - physical workstation mapped to zones."""

    __tablename__ = "work_station"
    __table_args__ = {"schema": "public"}

    erp_work_station_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Many-to-many relationship with Working_zone
    zones: Mapped[List["Working_zone"]] = relationship(
        secondary=work_station_zone,
        back_populates="work_stations"
    )
    jobcard_mappings: Mapped[List["JobcardMapping"]] = relationship(
        back_populates="work_station", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<WorkStation(erp_work_station_id={self.erp_work_station_id}, name={self.name})>"
