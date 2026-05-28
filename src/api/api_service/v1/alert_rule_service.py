from __future__ import annotations

from typing import List

from sqlalchemy.orm import Session

from src.api.v1.schemas.alert_rule import AlertRuleCreate, AlertRuleUpdate
from src.models.alert_rule import AlertRule
from src.repository.alert_rule_repo import AlertRuleRepository


def list_alert_rules(db: Session) -> List[AlertRule]:
    repo = AlertRuleRepository(db)
    return repo.get_all_alert_rules()


def get_alert_rule(db: Session, alert_rule_id: int) -> AlertRule | None:
    repo = AlertRuleRepository(db)
    return repo.get_by_id(alert_rule_id)


def create_alert_rule(db: Session, payload: AlertRuleCreate) -> AlertRule:
    repo = AlertRuleRepository(db)
    rule = repo.create(
        rule_name=payload.rule_name,
        rule_type=payload.rule_type,
        noise_filter_sec=payload.noise_filter_sec,
        threshold_seconds=payload.threshold_seconds,
    )
    return rule


def update_alert_rule(db: Session, alert_rule_id: int, payload: AlertRuleUpdate) -> AlertRule:
    repo = AlertRuleRepository(db)
    updated = repo.update_by_id(
        alert_rule_id,
        rule_name=payload.rule_name,
        rule_type=payload.rule_type,
        noise_filter_sec=payload.noise_filter_sec,
        threshold_seconds=payload.threshold_seconds,
    )
    if not updated:
        raise LookupError("alert_rule_not_found")
    rule = repo.get_by_id(alert_rule_id)
    if not rule:
        raise LookupError("alert_rule_not_found")
    return rule


def delete_alert_rule(db: Session, alert_rule_id: int) -> None:
    repo = AlertRuleRepository(db)
    deleted = repo.delete_by_id(alert_rule_id)
    if not deleted:
        raise LookupError("alert_rule_not_found")
