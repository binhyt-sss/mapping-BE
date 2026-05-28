from __future__ import annotations

from typing import List, Optional
from sqlalchemy.orm import Session

from src.models import WorkStation
from .base import BaseRepository


class WorkStationRepository(BaseRepository[WorkStation]):
    """Repository for WorkStation model."""

    def __init__(self, db: Session):
        super().__init__(WorkStation, db)

    def get_by_erp_id(self, ws_id: str) -> Optional[WorkStation]:
        return self.get_by_id(ws_id)

    def get_all_work_stations(self) -> List[WorkStation]:
        return self.get_all()
