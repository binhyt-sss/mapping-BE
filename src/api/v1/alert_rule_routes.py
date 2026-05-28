from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from src.api.dependencies import get_db
from src.api.v1.schemas.alert_rule import AlertRuleCreate, AlertRuleUpdate, AlertRuleResponse
from src.api.api_service.v1 import alert_rule_service

router = APIRouter(prefix="/alert-rules", tags=["Alert Rules"])


@router.get("", response_model=List[AlertRuleResponse], status_code=status.HTTP_200_OK)
def list_alert_rules(db: Session = Depends(get_db)):
    try:
        return alert_rule_service.list_alert_rules(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve alert rules",
        ) from exc


@router.get("/{alert_rule_id}", response_model=AlertRuleResponse, status_code=status.HTTP_200_OK)
def get_alert_rule(alert_rule_id: int, db: Session = Depends(get_db)):
    try:
        rule = alert_rule_service.get_alert_rule(db, alert_rule_id)
        if not rule:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert rule '{alert_rule_id}' not found",
            )
        return rule
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve alert rule",
        ) from exc


@router.post("", response_model=AlertRuleResponse, status_code=status.HTTP_201_CREATED)
def create_alert_rule(payload: AlertRuleCreate, db: Session = Depends(get_db)):
    try:
        return alert_rule_service.create_alert_rule(db, payload)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create alert rule",
        ) from exc


@router.put("/{alert_rule_id}", response_model=AlertRuleResponse, status_code=status.HTTP_200_OK)
def update_alert_rule(
    alert_rule_id: int,
    payload: AlertRuleUpdate,
    db: Session = Depends(get_db),
):
    try:
        try:
            return alert_rule_service.update_alert_rule(db, alert_rule_id, payload)
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert rule '{alert_rule_id}' not found",
            )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update alert rule",
        ) from exc


@router.delete("/{alert_rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert_rule(alert_rule_id: int, db: Session = Depends(get_db)):
    try:
        try:
            alert_rule_service.delete_alert_rule(db, alert_rule_id)
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert rule '{alert_rule_id}' not found",
            )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete alert rule",
        ) from exc
