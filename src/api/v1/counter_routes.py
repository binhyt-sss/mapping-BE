from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.api.api_service.v1 import counter_service
from src.api.dependencies import get_db, get_redis
from src.api.v1.schemas.counter import CounterPayload, CounterResponse

router = APIRouter(prefix="/counters", tags=["Counters"])


@router.get("", response_model=List[CounterResponse], status_code=status.HTTP_200_OK)
def list_counters(camera_id: Optional[int] = None, db: Session = Depends(get_db), redis_client=Depends(get_redis)):
    """List counters for counting zones, optionally filtered by camera."""
    try:
        return counter_service.list_counters(db, redis_client, camera_id)
    except SQLAlchemyError as exc:
        logger.exception("failed_to_list_counters")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve counters",
        ) from exc


@router.get("/{zone_id}", response_model=CounterResponse, status_code=status.HTTP_200_OK)
def get_counter(zone_id: str, db: Session = Depends(get_db), redis_client=Depends(get_redis)):
    """Get counter for a counting zone."""
    try:
        return counter_service.get_counter(db, redis_client, zone_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Counter for zone '{zone_id}' not found",
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("failed_to_get_counter")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve counter",
        ) from exc


@router.post("", response_model=CounterResponse, status_code=status.HTTP_201_CREATED)
def create_counter(
    payload: CounterPayload,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Create a counter for a counting zone."""
    try:
        return counter_service.create_counter(db, redis_client, payload)
    except FileExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Counter for zone '{payload.zone_id}' already exists",
        ) from exc
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Counting zone '{payload.zone_id}' not found",
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("failed_to_create_counter")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create counter",
        ) from exc


@router.put("/{zone_id}", response_model=CounterResponse, status_code=status.HTTP_200_OK)
def update_counter(
    zone_id: str,
    payload: CounterPayload,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Update a counter value for a counting zone."""
    if zone_id != payload.zone_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Zone ID in path must match zone_id in request body",
        )

    try:
        return counter_service.update_counter(db, redis_client, zone_id, payload)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Counter for zone '{zone_id}' not found",
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("failed_to_update_counter")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update counter",
        ) from exc


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_counter(zone_id: str, db: Session = Depends(get_db), redis_client=Depends(get_redis)):
    """Delete/reset a counter for a counting zone."""
    try:
        counter_service.delete_counter(db, redis_client, zone_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Counter for zone '{zone_id}' not found",
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("failed_to_delete_counter")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete counter",
        ) from exc
