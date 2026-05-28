from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class CounterPayload(BaseModel):
    zone_id: str
    count: int


class CounterResponse(BaseModel):
    zone_id: str
    camera_id: int
    zone_name: Optional[str] = None
    zone_type: Optional[str] = None
    count: int

    class Config:
        from_attributes = True
