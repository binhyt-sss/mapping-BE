from __future__ import annotations

import json
from datetime import datetime
from typing import List, Optional, Set

from loguru import logger
from redis import Redis
from redis.exceptions import RedisError


class CameraConfigManager:
    """Manage per-camera job configs stored in Redis."""

    CONFIG_CHANNEL = "config_updates"

    def __init__(self, redis_client: Redis):
        self.redis = redis_client

    def _config_key(self, camera_id: int) -> str:
        return f"camera_config:{camera_id}"

    def _version_key(self, camera_id: int) -> str:
        return f"camera_version:{camera_id}"

    def _job_field(self, zone_id: str) -> str:
        return f"job:{zone_id}"

    def _publish_update(self, action: str, camera_id: int, zone_id: str | None = None) -> None:
        payload = {
            "action": action,
            "camera_id": camera_id,
            "zone_id": zone_id,
            "timestamp": datetime.utcnow().isoformat(),
        }
        try:
            self.redis.publish(self.CONFIG_CHANNEL, json.dumps(payload))
        except RedisError as exc:
            logger.error("camera_config_publish_failed", error=str(exc), payload=payload)

    def add_or_update_job(self, camera_id: int, zone_id: str, job_config: dict) -> bool:
        """Persist a job config for a camera and notify listeners."""
        if not isinstance(job_config, dict):
            logger.warning("camera_config_invalid_type", camera_id=camera_id, zone_id=zone_id)
            return False

        if job_config.get("zone_id") and str(job_config["zone_id"]) != str(zone_id):
            logger.warning(
                "camera_config_zone_mismatch",
                camera_id=camera_id,
                zone_id=zone_id,
                payload_zone=job_config.get("zone_id"),
            )

        try:
            payload = json.dumps(job_config)
        except (TypeError, ValueError) as exc:
            logger.error("camera_config_serialize_failed", error=str(exc), camera_id=camera_id, zone_id=zone_id)
            return False

        now = datetime.utcnow().isoformat()
        config_key = self._config_key(camera_id)
        try:
            pipe = self.redis.pipeline()
            pipe.hset(config_key, self._job_field(zone_id), payload)
            pipe.hset(config_key, "last_updated", now)
            pipe.sadd("active_cameras", camera_id)
            pipe.incr(self._version_key(camera_id))
            pipe.execute()
            self._publish_update("update", camera_id, zone_id)
            logger.info("camera_config_saved", camera_id=camera_id, zone_id=zone_id)
            return True
        except RedisError as exc:
            logger.error("camera_config_save_failed", error=str(exc), camera_id=camera_id, zone_id=zone_id)
            return False

    def delete_job(self, camera_id: int, zone_id: str) -> bool:
        """Delete a job config for a camera and notify listeners."""
        now = datetime.utcnow().isoformat()
        config_key = self._config_key(camera_id)
        try:
            pipe = self.redis.pipeline()
            pipe.hdel(config_key, self._job_field(zone_id))
            pipe.hset(config_key, "last_updated", now)
            pipe.incr(self._version_key(camera_id))
            results = pipe.execute()
            deleted = bool(results[0])

            if deleted:
                self._cleanup_active_flag(camera_id)
                self._publish_update("delete", camera_id, zone_id)
                logger.info("camera_config_deleted", camera_id=camera_id, zone_id=zone_id)
            return deleted
        except RedisError as exc:
            logger.error("camera_config_delete_failed", error=str(exc), camera_id=camera_id, zone_id=zone_id)
            return False

    def _cleanup_active_flag(self, camera_id: int) -> None:
        """Remove camera from active set when no jobs remain."""
        try:
            fields = self.redis.hkeys(self._config_key(camera_id))
            has_jobs = any(str(field).startswith("job:") for field in fields)
            if not has_jobs:
                self.redis.srem("active_cameras", camera_id)
        except RedisError as exc:
            logger.error("camera_config_cleanup_failed", error=str(exc), camera_id=camera_id)

    def get_camera_jobs(self, camera_id: int) -> List[dict]:
        """Return list of job configs for a camera."""
        try:
            raw_config = self.redis.hgetall(self._config_key(camera_id))
        except RedisError as exc:
            logger.error("camera_config_read_failed", error=str(exc), camera_id=camera_id)
            return []

        jobs: List[dict] = []
        for field, value in raw_config.items():
            if not str(field).startswith("job:"):
                continue
            try:
                jobs.append(json.loads(value))
            except (TypeError, ValueError) as exc:
                logger.error("camera_config_parse_failed", error=str(exc), camera_id=camera_id, field=field)
        return jobs

    def get_all_active_cameras(self) -> Set[int]:
        try:
            cameras = self.redis.smembers("active_cameras")
        except RedisError as exc:
            logger.error("camera_config_active_scan_failed", error=str(exc))
            return set()

        active: Set[int] = set()
        for camera in cameras:
            try:
                active.add(int(camera))
            except (TypeError, ValueError):
                continue
        return active

    def get_last_updated(self, camera_id: int) -> Optional[str]:
        try:
            return self.redis.hget(self._config_key(camera_id), "last_updated")
        except RedisError as exc:
            logger.error("camera_config_last_updated_failed", error=str(exc), camera_id=camera_id)
            return None


__all__ = ["CameraConfigManager"]
