"""Camera SQLAlchemy model."""
from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

if TYPE_CHECKING:
    from .working_zone import Working_zone


class Camera(Base):
    __tablename__ = "camera"
    __table_args__ = {"schema": "public"}

    camera_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    camera_name: Mapped[Optional[str]] = mapped_column(String(255))
    camera_url: Mapped[Optional[str]] = mapped_column(String(255))
    frame_width: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1920")
    frame_height: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1080")

    working_zones: Mapped[List["Working_zone"]] = relationship(
        back_populates="camera", cascade="all, delete-orphan", passive_deletes=True
    )
