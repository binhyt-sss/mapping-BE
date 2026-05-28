from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from src.models import ZoneAccessToken
from .base import BaseRepository


class ZoneTokenRepository(BaseRepository[ZoneAccessToken]):
    """Repository for ZoneAccessToken model."""

    def __init__(self, db: Session):
        super().__init__(ZoneAccessToken, db)

    def get_by_zone_id(self, zone_id: str) -> Optional[ZoneAccessToken]:
        return self.get_by_id(zone_id)

    def get_all_tokens(self) -> List[ZoneAccessToken]:
        return self.get_all()
