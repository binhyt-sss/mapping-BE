from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from src.api.dependencies import get_db, get_redis
from src.api.v1.schemas.zone_token import ZoneTokenRequest, ZoneTokenResponse
from src.api.api_service.v1 import zone_token_service

router = APIRouter(prefix="/zone-tokens", tags=["Zone Tokens"])


@router.get("", response_model=List[ZoneTokenResponse], status_code=status.HTTP_200_OK)
def list_zone_tokens(db: Session = Depends(get_db)):
    """List all zone access tokens"""
    try:
        tokens = zone_token_service.list_zone_tokens(db)
        logger.info(f"listed_zone_tokens count={len(tokens)}")
        return tokens
    except SQLAlchemyError as exc:
        logger.exception("failed_to_list_zone_tokens")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve zone tokens",
        ) from exc


@router.get("/{zone_id}", response_model=ZoneTokenResponse, status_code=status.HTTP_200_OK)
def get_zone_token(zone_id: str, db: Session = Depends(get_db)):
    """Get zone access token by zone ID."""
    try:
        token = zone_token_service.get_zone_token(db, zone_id)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Zone token with zone_id '{zone_id}' not found",
            )
        logger.info(f"retrieved_zone_token zone_id={zone_id}")
        return token
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        logger.exception(f"failed_to_get_zone_token zone_id={zone_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve zone token",
        ) from exc


@router.post("", response_model=ZoneTokenResponse, status_code=status.HTTP_201_CREATED)
def create_zone_token(
    token_data: ZoneTokenRequest,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Create a new zone access token."""
    try:
        try:
            db_token = zone_token_service.create_zone_token(db, token_data, redis_client)
        except FileExistsError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Zone token with zone_id '{token_data.zone_id}' already exists",
            )

        logger.info(f"created_zone_token zone_id={token_data.zone_id}")
        return db_token
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(f"failed_to_create_zone_token zone_id={token_data.zone_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create zone token",
        ) from exc


@router.put("/{zone_id}", response_model=ZoneTokenResponse, status_code=status.HTTP_200_OK)
def update_zone_token(
    zone_id: str,
    token_data: ZoneTokenRequest,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Update a zone access token by zone ID."""
    try:
        if zone_id != token_data.zone_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zone ID in path must match zone_id in request body",
            )

        try:
            db_token = zone_token_service.update_zone_token(db, zone_id, token_data, redis_client)
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Zone token with zone_id '{zone_id}' not found",
            )

        logger.info(f"updated_zone_token zone_id={zone_id}")
        return db_token
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(f"failed_to_update_zone_token zone_id={zone_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update zone token",
        ) from exc


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_zone_token(
    zone_id: str,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Delete a zone access token by zone ID."""
    try:
        try:
            zone_token_service.delete_zone_token(db, zone_id, redis_client)
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Zone token with zone_id '{zone_id}' not found",
            )

        logger.info(f"deleted_zone_token zone_id={zone_id}")
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(f"failed_to_delete_zone_token zone_id={zone_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete zone token",
        ) from exc
