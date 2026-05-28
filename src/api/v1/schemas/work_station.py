from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class WorkStationBase(BaseModel):
    name: str


class WorkStationCreate(WorkStationBase):
    erp_work_station_id: str


class WorkStationUpdate(WorkStationBase):
    pass


class WorkStationResponse(WorkStationBase):
    erp_work_station_id: str

    class Config:
        from_attributes = True
