"""AlertRule SQLAlchemy model."""

from __future__ import annotations

from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

if TYPE_CHECKING:
    from .working_zone import Working_zone


class AlertRule(Base):
    __tablename__ = "alert_rule"
    __table_args__ = {"schema": "public"}

    alert_rule_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_name: Mapped[Optional[str]] = mapped_column(String(255))
    rule_type: Mapped[str] = mapped_column(String(50), default="default")
    noise_filter_sec: Mapped[int] = mapped_column(Integer, default=0)
    threshold_seconds: Mapped[Optional[int]] = mapped_column(Integer)

    working_zones: Mapped[List["Working_zone"]] = relationship(back_populates="alert_rule")
