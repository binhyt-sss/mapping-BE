"""ZoneAccessToken SQLAlchemy model."""
from __future__ import annotations

from typing import Optional, TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

if TYPE_CHECKING:
    from .working_zone import Working_zone


class ZoneAccessToken(Base):
    """Zone-specific ThingsBoard access token storage."""

    __tablename__ = "zone_access_token"
    __table_args__ = {"schema": "public"}

    zone_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("public.working_zone.zone_id", ondelete="CASCADE"), primary_key=True
    )
    tb_access_token: Mapped[str] = mapped_column(String(255), nullable=False)
    tb_device_id: Mapped[Optional[str]] = mapped_column(String(255))

    zone: Mapped["Working_zone"] = relationship(back_populates="access_token")
