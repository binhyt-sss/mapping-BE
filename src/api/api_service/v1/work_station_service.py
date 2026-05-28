from __future__ import annotations

from typing import List

from sqlalchemy.orm import Session

from src.api.v1.schemas.work_station import WorkStationCreate, WorkStationUpdate
from src.models.work_station import WorkStation
from src.repository.work_station_repo import WorkStationRepository


def list_work_stations(db: Session) -> List[WorkStation]:
    repo = WorkStationRepository(db)
    return repo.get_all_work_stations()


def get_work_station(db: Session, ws_id: str) -> WorkStation | None:
    repo = WorkStationRepository(db)
    return repo.get_by_erp_id(ws_id)


def create_work_station(db: Session, payload: WorkStationCreate) -> WorkStation:
    repo = WorkStationRepository(db)
    existing = repo.get_by_erp_id(payload.erp_work_station_id)
    if existing:
        raise FileExistsError("work_station_exists")

    ws = repo.create(
        erp_work_station_id=payload.erp_work_station_id,
        name=payload.name,
    )
    return ws


def update_work_station(db: Session, ws_id: str, payload: WorkStationUpdate) -> WorkStation:
    repo = WorkStationRepository(db)
    updated = repo.update_by_id(ws_id, name=payload.name)
    if not updated:
        raise LookupError("work_station_not_found")
    ws = repo.get_by_erp_id(ws_id)
    if not ws:
        raise LookupError("work_station_not_found")
    return ws


def delete_work_station(db: Session, ws_id: str) -> None:
    repo = WorkStationRepository(db)
    deleted = repo.delete_by_id(ws_id)
    if not deleted:
        raise LookupError("work_station_not_found")
