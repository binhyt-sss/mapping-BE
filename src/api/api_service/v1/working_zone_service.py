from __future__ import annotations

from typing import List, Optional

from loguru import logger
from sqlalchemy.orm import Session

from src.api.v1.schemas.working_zone import WorkingZonePayload
from src.models.working_zone import Working_zone
from src.repository.working_zone_repo import WorkingZoneRepository


def list_working_zones(db: Session, camera_id: Optional[int] = None) -> List[Working_zone]:
    repo = WorkingZoneRepository(db)
    if camera_id is not None:
        return repo.get_by_camera(camera_id)
    return repo.get_all()


def list_zone_types(db: Session) -> List[str]:
    repo = WorkingZoneRepository(db)
    return repo.get_zone_types()


def create_working_zone(db: Session, payload: WorkingZonePayload, redis_client=None) -> Working_zone:
    repo = WorkingZoneRepository(db)
    existing = repo.get_by_zone_id(payload.zone_id)
    if existing:
        raise FileExistsError("zone_exists")

    new_zone = repo.create(**payload.model_dump())

    if redis_client:
        try:
            redis_client.publish("zone:update", payload.zone_id)
        except Exception as exc:
            logger.warning(
                "redis_publish_zone_update_failed",
                error=str(exc),
                zone_id=payload.zone_id,
            )

    return new_zone


def update_working_zone(db: Session, zone_id: str, payload: WorkingZonePayload, redis_client=None) -> Working_zone:
    repo = WorkingZoneRepository(db)
    updated = repo.update_by_id(zone_id, **payload.model_dump())
    if not updated:
        raise LookupError("zone_not_found")
    zone = repo.get_by_zone_id(zone_id)
    if not zone:
        raise LookupError("zone_not_found")

    if redis_client:
        try:
            redis_client.publish("zone:update", zone_id)
        except Exception as exc:
            logger.warning(
                "redis_publish_zone_update_failed",
                error=str(exc),
                zone_id=zone_id,
            )

    return zone


def delete_working_zone(db: Session, zone_id: str, redis_client=None) -> None:
    repo = WorkingZoneRepository(db)
    deleted = repo.delete_by_id(zone_id)
    if not deleted:
        raise LookupError("zone_not_found")

    if redis_client:
        try:
            redis_client.publish("zone:reload", "")
        except Exception as exc:
            logger.warning(
                "redis_publish_zone_reload_failed",
                error=str(exc),
                zone_id=zone_id,
            )
