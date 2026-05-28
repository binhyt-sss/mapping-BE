"""
Docstring for models.working_zone
"""

from __future__ import annotations

from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base, work_station_zone

if TYPE_CHECKING:
    from .alert_rule import AlertRule
    from .camera import Camera
    from .work_station import WorkStation
    from .working_zone_access_token import ZoneAccessToken


class Working_zone(Base):
    __tablename__ = "working_zone"
    __table_args__ = {"schema": "public"}

    zone_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    zone_name: Mapped[Optional[str]] = mapped_column(String(255))
    camera_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.camera.camera_id"), nullable=False)
    zone_type: Mapped[Optional[str]] = mapped_column(String(50))  # e.g., "ocr", "person_tracking"

    x1: Mapped[Optional[int]] = mapped_column(SmallInteger)
    y1: Mapped[Optional[int]] = mapped_column(SmallInteger)
    x2: Mapped[Optional[int]] = mapped_column(SmallInteger)
    y2: Mapped[Optional[int]] = mapped_column(SmallInteger)
    x3: Mapped[Optional[int]] = mapped_column(SmallInteger)
    y3: Mapped[Optional[int]] = mapped_column(SmallInteger)
    x4: Mapped[Optional[int]] = mapped_column(SmallInteger)
    y4: Mapped[Optional[int]] = mapped_column(SmallInteger)
    alert_rule_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("public.alert_rule.alert_rule_id"))

    camera: Mapped["Camera"] = relationship(back_populates="working_zones")
    alert_rule: Mapped[Optional["AlertRule"]] = relationship(back_populates="working_zones")
    # Many-to-many relationship with WorkStation
    work_stations: Mapped[List["WorkStation"]] = relationship(
        secondary=work_station_zone,
        back_populates="zones"
    )
    access_token: Mapped[Optional["ZoneAccessToken"]] = relationship(
        back_populates="zone", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
