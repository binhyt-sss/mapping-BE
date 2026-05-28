from __future__ import annotations

import json
from typing import List, Optional
from loguru import logger
from redis import Redis

from sqlalchemy.orm import Session

from src.models.camera import Camera
from src.repository.camera_repo import CameraRepository


def list_cameras(db: Session) -> List[Camera]:
    repo = CameraRepository(db)
    return repo.get_all()


def get_camera(db: Session, camera_id: int) -> Optional[Camera]:
    repo = CameraRepository(db)
    return repo.get_by_id(camera_id)


def create_camera(
    db: Session,
    camera_name: Optional[str],
    camera_url: Optional[str],
    frame_width: int,
    frame_height: int,
    redis: Redis | None = None,
) -> Camera:
    repo = CameraRepository(db)
    db_camera = repo.create(
        camera_name=camera_name,
        camera_url=camera_url,
        frame_width=frame_width,
        frame_height=frame_height,
    )

    _sync_camera_cache(redis, db_camera)
    return db_camera


def delete_camera(db: Session, camera_id: int, redis: Redis | None = None) -> None:
    repo = CameraRepository(db)
    camera = repo.get_by_id(camera_id)
    deleted = repo.delete_by_id(camera_id)
    if not deleted:
        raise LookupError("camera_not_found")
    if camera and camera.camera_url:
        _invalidate_camera_cache(redis=redis, camera_url=camera.camera_url)


def update_camera(
    db: Session,
    camera_id: int,
    camera_name: Optional[str],
    camera_url: Optional[str],
    frame_width: int,
    frame_height: int,
    redis: Redis | None = None,
) -> Camera:
    repo = CameraRepository(db)
    old_camera = repo.get_by_id(camera_id)
    updated = repo.update_by_id(
        camera_id,
        camera_name=camera_name,
        camera_url=camera_url,
        frame_width=frame_width,
        frame_height=frame_height,
    )
    if not updated:
        raise LookupError("camera_not_found")

    camera = repo.get_by_id(camera_id)
    if not camera:
        raise LookupError("camera_not_found")

    # Update cache if URL changed or present
    if redis:
        if old_camera and old_camera.camera_url and old_camera.camera_url != camera.camera_url:
            _invalidate_camera_cache(redis, old_camera.camera_url)
        _sync_camera_cache(redis, camera)
    return camera


# Cache helpers for camera_url -> camera_id mapping used by PS consumer
_CAMERA_URL_HASH = "camera:url:map"
_CAMERA_UPDATE_CHANNEL = "camera_updates"


def _sync_camera_cache(redis: Redis | None, camera: Camera) -> None:
    if not redis or not camera or not camera.camera_url:
        return
    try:
        redis.hset(_CAMERA_URL_HASH, camera.camera_url, camera.camera_id)
        redis.publish(
            _CAMERA_UPDATE_CHANNEL,
            json.dumps({"camera_url": camera.camera_url, "camera_id": camera.camera_id}),
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("camera_cache_sync_failed", error=str(exc), camera_id=camera.camera_id, camera_url=camera.camera_url)


def _invalidate_camera_cache(redis: Redis | None, camera_url: str) -> None:
    if not redis or not camera_url:
        return
    try:
        redis.hdel(_CAMERA_URL_HASH, camera_url)
        redis.publish(_CAMERA_UPDATE_CHANNEL, json.dumps({"camera_url": camera_url}))
    except Exception as exc:  # noqa: BLE001
        logger.error("camera_cache_invalidate_failed", error=str(exc), camera_url=camera_url)
