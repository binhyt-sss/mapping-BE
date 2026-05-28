"""
Jobcard mapping model - tracks jobcard assignments to work stations with time ranges.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

if TYPE_CHECKING:
    from .work_station import WorkStation


class JobcardMapping(Base):
    """
    Jobcard assignment to work station with time range.

    Tracks which jobcard is assigned to which work station during a specific time period.
    """
    __tablename__ = "jobcard_mapping"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jobcard_id: Mapped[str] = mapped_column(String(50), index=True)
    user_erp_id: Mapped[Optional[str]] = mapped_column(String(255))
    erp_work_station_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("public.work_station.erp_work_station_id", ondelete="CASCADE"),
        nullable=False
    )
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # Relationship
    work_station: Mapped["WorkStation"] = relationship(back_populates="jobcard_mappings")
