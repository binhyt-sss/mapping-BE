from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class AlertRuleBase(BaseModel):
    rule_name: Optional[str] = None
    rule_type: str = "default"
    noise_filter_sec: int = 0
    threshold_seconds: Optional[int] = None


class AlertRuleCreate(AlertRuleBase):
    pass


class AlertRuleUpdate(AlertRuleBase):
    pass


class AlertRuleResponse(AlertRuleBase):
    alert_rule_id: int

    class Config:
        from_attributes = True
