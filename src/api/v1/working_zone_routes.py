from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from src.api.dependencies import get_db, get_redis
from src.api.v1.schemas.working_zone import WorkingZonePayload, WorkingZoneResponse
from src.api.api_service.v1 import working_zone_service

router = APIRouter(prefix="/working-zones", tags=["Working Zones"])


@router.get("", response_model=List[WorkingZoneResponse])
def list_working_zones(camera_id: Optional[int] = None, db: Session = Depends(get_db)):
    """List all working zones, optionally filtered by camera_id."""
    try:
        return working_zone_service.list_working_zones(db, camera_id)
    except SQLAlchemyError as exc:
        logger.exception("Failed to list zones")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve zones",
        ) from exc


@router.get("/types", response_model=List[str], status_code=status.HTTP_200_OK)
def list_zone_types(db: Session = Depends(get_db)):
    """List distinct zone types."""
    try:
        return working_zone_service.list_zone_types(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to list zone types")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve zone types",
        ) from exc


@router.post("", response_model=WorkingZoneResponse, status_code=status.HTTP_201_CREATED)
def create_working_zone(
    payload: WorkingZonePayload,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Create a new working zone."""
    try:
        return working_zone_service.create_working_zone(db, payload, redis_client)
    except FileExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Zone '{payload.zone_id}' already exists",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to create zone")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create zone",
        ) from exc


@router.put("/{zone_id}", response_model=WorkingZoneResponse)
def update_working_zone(
    zone_id: str,
    payload: WorkingZonePayload,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Update an existing working zone."""
    try:
        return working_zone_service.update_working_zone(db, zone_id, payload, redis_client)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone '{zone_id}' not found",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to update zone")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update zone",
        ) from exc


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_working_zone(
    zone_id: str,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Delete a working zone."""
    try:
        working_zone_service.delete_working_zone(db, zone_id, redis_client)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone '{zone_id}' not found",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to delete zone")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete zone",
        ) from exc
