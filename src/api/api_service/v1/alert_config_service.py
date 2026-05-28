from __future__ import annotations

import json
from typing import Optional

from loguru import logger
from redis import Redis
from sqlalchemy.orm import Session

from src.api.v1.schemas.alert_config import AlertConfigPayload, AlertConfigResponse
from src.models import Working_zone
from src.repository.working_zone_repo import WorkingZoneRepository
from src.service.kafka_consumer.config.camera_config_manager import CameraConfigManager


def _build_zone_polygon(zone: Working_zone) -> list[list[int]]:
    return [
        [int(zone.x1 or 0), int(zone.y1 or 0)],
        [int(zone.x2 or 0), int(zone.y2 or 0)],
        [int(zone.x3 or 0), int(zone.y3 or 0)],
        [int(zone.x4 or 0), int(zone.y4 or 0)],
    ]


def _load_job_config(redis_client: Redis, camera_id: int, zone_id: str) -> Optional[dict]:
    manager = CameraConfigManager(redis_client)
    key = manager._config_key(camera_id)
    field = manager._job_field(zone_id)
    raw = redis_client.hget(key, field)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError) as exc:
        logger.error("alert_config_job_parse_failed", error=str(exc), camera_id=camera_id, zone_id=zone_id)
        return None


def get_alert_config(db: Session, redis_client: Redis, zone_id: str) -> Optional[AlertConfigResponse]:
    zone_repo = WorkingZoneRepository(db)
    zone = zone_repo.get_by_zone_id(zone_id)
    if not zone:
        raise LookupError("zone_not_found")

    job = _load_job_config(redis_client, zone.camera_id, zone_id)
    if not job:
        return None

    alert_cfg = job.get("alert_config", {}) or {}
    return AlertConfigResponse(
        zone_id=zone.zone_id,
        camera_id=zone.camera_id,
        zone_name=zone.zone_name,
        zone_type=zone.zone_type,
        threshold_people=int(alert_cfg.get("threshold_people", 0)),
        threshold_seconds=int(alert_cfg.get("threshold_seconds", 0)),
        noise_filter_sec=int(alert_cfg.get("noise_filter_sec", 0)),
        enabled=bool(alert_cfg.get("enabled", True)),
    )


def upsert_alert_config(
    db: Session,
    redis_client: Redis,
    zone_id: str,
    payload: AlertConfigPayload,
) -> AlertConfigResponse:
    zone_repo = WorkingZoneRepository(db)
    zone = zone_repo.get_by_zone_id(zone_id)
    if not zone:
        raise LookupError("zone_not_found")

    manager = CameraConfigManager(redis_client)
    job_config = {
        "zone_id": zone.zone_id,
        "zone_name": zone.zone_name,
        "zone_polygon": _build_zone_polygon(zone),
        "alert_config": payload.model_dump(),
    }

    saved = manager.add_or_update_job(zone.camera_id, zone.zone_id, job_config)
    if not saved:
        raise RuntimeError("alert_config_save_failed")

    return AlertConfigResponse(
        zone_id=zone.zone_id,
        camera_id=zone.camera_id,
        zone_name=zone.zone_name,
        zone_type=zone.zone_type,
        threshold_people=payload.threshold_people,
        threshold_seconds=payload.threshold_seconds,
        noise_filter_sec=payload.noise_filter_sec,
        enabled=payload.enabled,
    )


def delete_alert_config(db: Session, redis_client: Redis, zone_id: str) -> bool:
    zone_repo = WorkingZoneRepository(db)
    zone = zone_repo.get_by_zone_id(zone_id)
    if not zone:
        raise LookupError("zone_not_found")

    manager = CameraConfigManager(redis_client)
    deleted = manager.delete_job(zone.camera_id, zone.zone_id)
    return deleted
