from __future__ import annotations

from typing import List

from loguru import logger
from sqlalchemy.orm import Session

from src.api.v1.schemas.zone_token import ZoneTokenRequest
from src.models.working_zone_access_token import ZoneAccessToken
from src.repository.zone_token_repo import ZoneTokenRepository


def list_zone_tokens(db: Session) -> List[ZoneAccessToken]:
    repo = ZoneTokenRepository(db)
    return repo.get_all_tokens()


def get_zone_token(db: Session, zone_id: str) -> ZoneAccessToken | None:
    repo = ZoneTokenRepository(db)
    return repo.get_by_zone_id(zone_id)


def create_zone_token(db: Session, token_data: ZoneTokenRequest, redis_client=None) -> ZoneAccessToken:
    repo = ZoneTokenRepository(db)
    existing = repo.get_by_zone_id(token_data.zone_id)
    if existing:
        raise FileExistsError("zone_token_exists")

    db_token = repo.create(
        zone_id=token_data.zone_id,
        tb_access_token=token_data.tb_access_token,
        tb_device_id=token_data.tb_device_id,
    )

    if redis_client:
        _sync_token_to_redis(token_data.zone_id, token_data.tb_access_token, redis_client)

    return db_token


def update_zone_token(db: Session, zone_id: str, token_data: ZoneTokenRequest, redis_client=None) -> ZoneAccessToken:
    repo = ZoneTokenRepository(db)
    updated = repo.update_by_id(
        zone_id,
        tb_access_token=token_data.tb_access_token,
        tb_device_id=token_data.tb_device_id,
    )
    if not updated:
        raise LookupError("zone_token_not_found")
    db_token = repo.get_by_zone_id(zone_id)
    if not db_token:
        raise LookupError("zone_token_not_found")

    if redis_client:
        _sync_token_to_redis(zone_id, token_data.tb_access_token, redis_client)

    return db_token


def delete_zone_token(db: Session, zone_id: str, redis_client=None) -> None:
    repo = ZoneTokenRepository(db)
    deleted = repo.delete_by_id(zone_id)
    if not deleted:
        raise LookupError("zone_token_not_found")

    if redis_client:
        _remove_token_from_redis(zone_id, redis_client)


def _sync_token_to_redis(zone_id: str, tb_access_token: str, redis_client) -> None:
    try:
        redis_key = f"zone:{zone_id}:tb_token"
        redis_client.set(redis_key, tb_access_token)
    except Exception as exc:
        logger.warning(
            "redis_sync_token_failed",
            error=str(exc),
            zone_id=zone_id,
        )


def _remove_token_from_redis(zone_id: str, redis_client) -> None:
    try:
        redis_key = f"zone:{zone_id}:tb_token"
        redis_client.delete(redis_key)
    except Exception as exc:
        logger.warning(
            "redis_delete_token_failed",
            error=str(exc),
            zone_id=zone_id,
        )
