from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from src.api.dependencies import get_db
from src.api.v1.schemas.work_station import (
    WorkStationCreate,
    WorkStationUpdate,
    WorkStationResponse,
)
from src.api.api_service.v1 import work_station_service

router = APIRouter(prefix="/work-stations", tags=["Work Stations"])


@router.get("", response_model=List[WorkStationResponse], status_code=status.HTTP_200_OK)
def list_work_stations(db: Session = Depends(get_db)):
    try:
        return work_station_service.list_work_stations(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve work stations",
        ) from exc


@router.get("/{ws_id}", response_model=WorkStationResponse, status_code=status.HTTP_200_OK)
def get_work_station(ws_id: str, db: Session = Depends(get_db)):
    try:
        ws = work_station_service.get_work_station(db, ws_id)
        if not ws:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Work station '{ws_id}' not found",
            )
        return ws
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve work station",
        ) from exc


@router.post("", response_model=WorkStationResponse, status_code=status.HTTP_201_CREATED)
def create_work_station(payload: WorkStationCreate, db: Session = Depends(get_db)):
    try:
        try:
            return work_station_service.create_work_station(db, payload)
        except FileExistsError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Work station '{payload.erp_work_station_id}' already exists",
            )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create work station",
        ) from exc


@router.put("/{ws_id}", response_model=WorkStationResponse, status_code=status.HTTP_200_OK)
def update_work_station(
    ws_id: str,
    payload: WorkStationUpdate,
    db: Session = Depends(get_db),
):
    try:
        try:
            return work_station_service.update_work_station(db, ws_id, payload)
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Work station '{ws_id}' not found",
            )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update work station",
        ) from exc


@router.delete("/{ws_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_work_station(ws_id: str, db: Session = Depends(get_db)):
    try:
        try:
            work_station_service.delete_work_station(db, ws_id)
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Work station '{ws_id}' not found",
            )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete work station",
        ) from exc
