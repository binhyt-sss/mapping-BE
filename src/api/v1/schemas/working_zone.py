from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class WorkingZonePayload(BaseModel):
    zone_id: str
    zone_name: Optional[str] = None
    camera_id: int
    zone_type: Optional[str] = None
    x1: int
    y1: int
    x2: int
    y2: int
    x3: int
    y3: int
    x4: int
    y4: int
    alert_rule_id: Optional[int] = None


class WorkingZoneResponse(BaseModel):
    zone_id: str
    zone_name: Optional[str] = None
    camera_id: int
    zone_type: Optional[str] = None
    x1: int
    y1: int
    x2: int
    y2: int
    x3: int
    y3: int
    x4: int
    y4: int
    alert_rule_id: Optional[int] = None

    class Config:
        from_attributes = True
