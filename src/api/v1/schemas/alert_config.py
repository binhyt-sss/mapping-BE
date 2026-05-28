from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class AlertConfigPayload(BaseModel):
    threshold_people: int
    threshold_seconds: int
    noise_filter_sec: int
    enabled: bool = True


class AlertConfigResponse(AlertConfigPayload):
    zone_id: str
    camera_id: int
    zone_name: Optional[str] = None
    zone_type: Optional[str] = None

    class Config:
        from_attributes = True
