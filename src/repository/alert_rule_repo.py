from __future__ import annotations

from typing import List, Optional
from sqlalchemy.orm import Session

from src.models import AlertRule
from .base import BaseRepository


class AlertRuleRepository(BaseRepository[AlertRule]):
    """Repository for AlertRule model."""

    def __init__(self, db: Session):
        super().__init__(AlertRule, db)

    def get_by_id(self, alert_rule_id: int) -> Optional[AlertRule]:
        return super().get_by_id(alert_rule_id)

    def get_all_alert_rules(self) -> List[AlertRule]:
        return self.get_all()
