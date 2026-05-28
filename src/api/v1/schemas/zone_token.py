from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ZoneTokenRequest(BaseModel):
    """Request model for creating/updating zone access token."""
    zone_id: str = Field(..., description="Zone ID")
    tb_access_token: str = Field(..., description="ThingsBoard access token")
    tb_device_id: Optional[str] = Field(None, description="ThingsBoard device ID")


class ZoneTokenResponse(BaseModel):
    """Response model for zone access token."""
    zone_id: str
    tb_access_token: str
    tb_device_id: Optional[str] = None

    class Config:
        from_attributes = True
