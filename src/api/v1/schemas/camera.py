from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class CameraBase(BaseModel):
    camera_name: Optional[str] = None
    camera_url: Optional[str] = None
    frame_width: int
    frame_height: int


class CameraCreate(CameraBase):
    pass

class CameraUpdate(CameraBase):
    camera_id: int


class CameraResponse(CameraBase):
    camera_id: int

    class Config:
        from_attributes = True