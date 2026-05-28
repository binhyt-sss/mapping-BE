from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from kafka import KafkaConsumer
from loguru import logger
from redis.exceptions import RedisError

from src.config import settings
from src.service.core.iob_caculator import compute_iob_for_mask
from src.service.core.iop_caculator import bbox_to_rectangle
from src.service.kafka_consumer.config import CameraConfigManager, get_tracking_config_reloader
from src.service.kafka_consumer.models import FrameData, JobConfig
from src.service.kafka_consumer.processors import AlertConfig, AlertTracker
from src.service.kafka_consumer.publishers import AlertEventPublisher
from src.repository.db_manager import get_db_manager
from src.service.tracking_zone_loader import TrackingZoneMask, get_tracking_zone_loader


class PSConsumer:
    """Kafka consumer for person segmentation alert processing."""

    CAMERA_URL_HASH = "camera:url:map"
    CAMERA_UPDATE_CHANNEL = "camera_updates"
    ALERT_CLEAR_CHANNEL = "alert_clear"

    def __init__(self, redis_client, kafka_config: Dict[str, Any], topic: str):
        self.redis_client = redis_client
        self.pubsub = redis_client.pubsub(ignore_subscribe_messages=True)
        self.config_manager = CameraConfigManager(redis_client)

        self.kafka_topic = kafka_config.get("topic", settings.kafka_ps_topic or topic)
        self.kafka_group_id = kafka_config.get("group_id", settings.kafka_ps_group_id)
        self.kafka_servers = kafka_config.get("servers", settings.kafka_bootstrap_servers.split(","))

        self.kafka_consumer = KafkaConsumer(
            self.kafka_topic,
            bootstrap_servers=self.kafka_servers,
            group_id=self.kafka_group_id,
            auto_offset_reset=kafka_config.get("auto_offset_reset", settings.kafka_auto_offset_reset),
            max_poll_records=kafka_config.get("max_poll_records", settings.kafka_max_poll_records),
            enable_auto_commit=True,
        )
        logger.info(
            "ps_kafka_consumer_init",
            topic=self.kafka_topic,
            group_id=self.kafka_group_id,
            servers=self.kafka_servers,
        )

        self._config_cache: Dict[int, List[JobConfig]] = {}
        self._cache_lock = threading.RLock()

        self._running = False
        self._pubsub_thread: Optional[threading.Thread] = None

        self.alert_tracker = AlertTracker(redis_client)
        self.event_publisher = AlertEventPublisher(redis_client)
        self.zone_loader = get_tracking_zone_loader()
        self.config_reloader = get_tracking_config_reloader()

        self._published_alerts: Dict[str, bool] = {}
        self._camera_lookup_cache: Dict[str, int] = {}

    def load_initial_config(self) -> None:
        """Load all camera configs into RAM."""
        try:
            active_cameras = self.config_manager.get_all_active_cameras()
            logger.info("ps_load_initial_config", cameras=list(active_cameras))
            with self._cache_lock:
                for cam_id in active_cameras:
                    self._reload_camera_config(cam_id)
            logger.info("ps_initial_config_cache_size", cameras=len(self._config_cache))
        except Exception as exc:  # noqa: BLE001
            logger.exception("ps_load_initial_config_failed", error=str(exc))
            raise

    def _reload_camera_config(self, camera_id: int) -> None:
        try:
            raw_config = self.redis_client.hgetall(self.config_manager._config_key(camera_id))
        except RedisError as exc:
            logger.error("ps_camera_config_reload_failed", error=str(exc), camera_id=camera_id)
            return

        if not raw_config:
            self._config_cache.pop(camera_id, None)
            return

        jobs: List[JobConfig] = []
        for field, value in raw_config.items():
            if not str(field).startswith("job:"):
                continue
            try:
                job_data = json.loads(value)
            except (TypeError, ValueError) as exc:
                logger.error("ps_camera_job_parse_failed", error=str(exc), camera_id=camera_id, field=field)
                continue

            if job_data.get("alert_config", {}).get("enabled", True):
                try:
                    jobs.append(JobConfig.from_dict(job_data, camera_id))
                except Exception as exc:  # noqa: BLE001
                    logger.error("ps_camera_job_invalid", error=str(exc), camera_id=camera_id, job=job_data)

        if jobs:
            self._config_cache[camera_id] = jobs
        elif camera_id in self._config_cache:
            del self._config_cache[camera_id]

    def _start_pubsub_listener(self) -> None:
        """Redis pub/sub listener for config updates."""
        try:
            self.pubsub.subscribe(
                self.config_manager.CONFIG_CHANNEL,
                self.CAMERA_UPDATE_CHANNEL,
                self.ALERT_CLEAR_CHANNEL,
            )
            logger.debug(
                "ps_config_pubsub_subscribed",
                channels=[self.config_manager.CONFIG_CHANNEL, self.CAMERA_UPDATE_CHANNEL, self.ALERT_CLEAR_CHANNEL],
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("ps_config_pubsub_subscribe_failed", error=str(exc))
            return

        while self._running:
            try:
                message = self.pubsub.get_message(timeout=1.0)
                if not message or message.get("type") != "message":
                    continue

                channel = message.get("channel")
                if isinstance(channel, bytes):
                    channel = channel.decode()

                if channel == self.config_manager.CONFIG_CHANNEL:
                    try:
                        event = json.loads(message.get("data"))
                        camera_id = int(event["camera_id"])
                    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
                        logger.error("ps_config_pubsub_parse_failed", error=str(exc), message=message)
                        continue

                    with self._cache_lock:
                        self._reload_camera_config(camera_id)
                    logger.debug("ps_config_reloaded", camera_id=camera_id, event=event)
                elif channel == self.CAMERA_UPDATE_CHANNEL:
                    try:
                        event = json.loads(message.get("data"))
                        camera_url = event.get("camera_url")
                        camera_id = event.get("camera_id")
                    except (TypeError, json.JSONDecodeError) as exc:
                        logger.error("ps_camera_update_parse_failed", error=str(exc), message=message)
                        continue

                    if camera_url:
                        with self._cache_lock:
                            self._camera_lookup_cache.pop(camera_url, None)
                        logger.debug("ps_camera_url_cache_invalidated", camera_url=camera_url, camera_id=camera_id)
                elif channel == self.ALERT_CLEAR_CHANNEL:
                    try:
                        event = json.loads(message.get("data"))
                        zone_id = event.get("zone_id")
                        clear_all = event.get("clear_all", False)
                    except (TypeError, json.JSONDecodeError) as exc:
                        logger.error("ps_alert_clear_parse_failed", error=str(exc), message=message)
                        continue

                    with self._cache_lock:
                        if clear_all:
                            cleared_count = len(self._published_alerts)
                            self._published_alerts.clear()
                            logger.info("ps_published_alerts_cleared_all", count=cleared_count)
                        elif zone_id:
                            removed = self._published_alerts.pop(zone_id, None)
                            logger.info("ps_published_alert_cleared", zone_id=zone_id, was_present=removed is not None)
                else:
                    logger.debug("ps_pubsub_unknown_channel", channel=channel)
            except Exception as exc:  # noqa: BLE001
                logger.error("ps_config_pubsub_error", error=str(exc))
                time.sleep(1)

    def _consume_loop(self) -> None:
        poll_timeout_ms = 1000

        while self._running:
            try:
                msg_pack = self.kafka_consumer.poll(timeout_ms=poll_timeout_ms)
            except Exception as exc:  # noqa: BLE001
                logger.error("ps_kafka_poll_error", error=str(exc))
                time.sleep(1)
                continue

            for messages in msg_pack.values():
                for message in messages:
                    payload = self._decode_message(message.value)
                    if not payload:
                        continue

                    camera_id = self._resolve_camera_id(payload)
                    if camera_id is None:
                        logger.debug("ps_payload_missing_camera_url")
                        continue
                    # Force camera_id from URL mapping, ignore any incoming id
                    payload["camera_id"] = camera_id

                    frame_data = self._parse_frame(payload)
                    if frame_data is None:
                        continue

                    if not self.zone_loader.has_camera_zones(frame_data.camera_id):
                        logger.debug("ps_skip_no_tracking_zones", camera_id=frame_data.camera_id)
                        continue

                    self._process_frame(frame_data)

        logger.info("ps_consumer_shutdown")

    @staticmethod
    def _decode_message(raw_value: Any) -> Optional[dict]:
        try:
            raw_text = raw_value.decode("utf-8") if isinstance(raw_value, bytes) else raw_value
            payload = json.loads(raw_text)
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError, ValueError) as exc:
            raw_preview = raw_value[:200] if isinstance(raw_value, bytes) else str(raw_value)[:200]
            logger.error("ps_message_decode_error", error=str(exc), raw_value=raw_preview)
            return None
        if not isinstance(payload, dict):
            logger.debug("ps_message_invalid_payload_type", payload_type=type(payload).__name__)
            return None
        return payload

    @staticmethod
    def _parse_frame(payload: dict) -> Optional[FrameData]:
        camera_id = payload.get("camera_id")
        if camera_id is None:
            logger.debug("ps_payload_missing_camera_id")
            return None
        try:
            camera_id = int(camera_id)
        except (TypeError, ValueError):
            logger.debug("ps_payload_invalid_camera_id", camera_id=camera_id)
            return None

        timestamp = payload.get("timestamp", "")
        frame_id = payload.get("frame_id") or payload.get("frameid")
        tracks = payload.get("tracks") or payload.get("trackings") or []

        if not isinstance(tracks, list):
            logger.debug("ps_payload_invalid_tracks_type", camera_id=camera_id)
            return None

        return FrameData(
            camera_id=camera_id,
            timestamp=timestamp,
            frame_id=frame_id,
            tracks=tracks,
        )

    def _process_frame(self, frame: FrameData) -> None:
        with self._cache_lock:
            jobs = list(self._config_cache.get(frame.camera_id, []))

        if not jobs:
            logger.debug("ps_no_jobs_for_camera", camera_id=frame.camera_id)
            return

        for job in jobs:
            self._apply_job_logic(frame, job)

    def _apply_job_logic(self, frame: FrameData, job: JobConfig) -> None:
        tracks_in_zone = self._filter_tracks_in_zone(frame.camera_id, job, frame.tracks)
        current_count = len(tracks_in_zone)

        if tracks_in_zone:
            track_ids = [track.get("track_id") for track in tracks_in_zone]
            logger.debug(
                "ps_zone_occupancy",
                zone_id=job.zone_id,
                camera_id=job.camera_id,
                count=current_count,
                track_ids=track_ids,
            )

        try:
            message_ts = datetime.fromisoformat(frame.timestamp)
        except (ValueError, TypeError):
            message_ts = datetime.utcnow()

        config = AlertConfig(
            threshold_people=job.threshold_people,
            threshold_seconds=job.threshold_seconds,
            noise_filter_sec=job.noise_filter_sec,
            enabled=job.enabled,
        )

        alert_event = self.alert_tracker.update_zone_count(
            zone_id=job.zone_id,
            camera_id=job.camera_id,
            message_timestamp=message_ts,
            current_count=current_count,
            config=config,
        )

        if not alert_event:
            return

        event_type = alert_event.event_type
        if event_type == "SHORTAGE_START":
            logger.debug(
                "ps_shortage_start",
                zone_id=job.zone_id,
                camera_id=job.camera_id,
                frame_id=getattr(frame, "frame_id", None),
                current_count=current_count,
                threshold=job.threshold_people,
            )
        elif event_type == "ALERT":
            logger.warning(
                "ps_alert",
                zone_id=job.zone_id,
                camera_id=job.camera_id,
                frame_id=getattr(frame, "frame_id", None),
                current_count=current_count,
                threshold_people=job.threshold_people,
                threshold_seconds=job.threshold_seconds,
                duration=alert_event.shortage_duration,
            )
        elif event_type == "RECOVERING":
            logger.info(
                "ps_recovering",
                zone_id=job.zone_id,
                camera_id=job.camera_id,
                frame_id=getattr(frame, "frame_id", None),
                current_count=current_count,
                threshold=job.threshold_people,
            )
        elif event_type == "RECOVERY":
            logger.warning(
                "ps_recovery",
                zone_id=job.zone_id,
                camera_id=job.camera_id,
                frame_id=getattr(frame, "frame_id", None),
                total_duration=alert_event.total_shortage_duration,
            )

        if event_type == "ALERT":
            if not self._published_alerts.get(job.zone_id, False):
                self.event_publisher.publish(alert_event)
                self._published_alerts[job.zone_id] = True
                logger.info("ps_alert_published", zone_id=job.zone_id)
            else:
                logger.debug("ps_alert_skipped_duplicate", zone_id=job.zone_id)
        elif event_type == "RECOVERY":
            self.event_publisher.publish(alert_event)
            self._published_alerts.pop(job.zone_id, None)
            logger.info("ps_recovery_published", zone_id=job.zone_id)

    def _filter_tracks_in_zone(self, camera_id: int, job: JobConfig, tracks: List[dict]) -> List[dict]:
        zone_mask = self._get_zone_mask(job.zone_id)
        filtered: List[dict] = []

        for track in tracks or []:
            bbox = track.get("bbox") or track.get("bbox_coordinate")
            points = self._parse_bbox_points(bbox)
            if not points:
                continue

            if zone_mask:
                iob = compute_iob_for_mask(zone_mask.mask, bbox_to_rectangle(points))
                if iob <= settings.cv_iob_threshold_ps:
                    continue
            else:
                center = self._bbox_center(points)
                if not self._point_in_polygon(center, job.zone_polygon, zone_id=job.zone_id):
                    continue

            filtered.append(track)

        return filtered

    def _get_zone_mask(self, zone_id: str) -> Optional[TrackingZoneMask]:
        return self.zone_loader.get_zone_mask(zone_id)

    def _resolve_camera_id(self, payload: dict) -> Optional[int]:
        """
        Resolve camera_id using camera_url only (ignore incoming camera_id).

        Args:
            payload: decoded Kafka message

        Returns:
            camera_id as int or None if not found
        """
        camera_url = payload.get("camera_url")
        if not camera_url:
            return None

        if camera_url in self._camera_lookup_cache:
            return self._camera_lookup_cache[camera_url]

        # Redis-backed lookup for hot updates
        try:
            redis_id = self.redis_client.hget(self.CAMERA_URL_HASH, camera_url)
            if redis_id is not None:
                try:
                    cam_id_int = int(redis_id)
                    self._camera_lookup_cache[camera_url] = cam_id_int
                    return cam_id_int
                except (TypeError, ValueError):
                    logger.debug("ps_camera_url_invalid_redis_value", camera_url=camera_url, value=redis_id)
        except Exception as exc:  # noqa: BLE001
            logger.error("ps_camera_url_redis_lookup_failed", error=str(exc), camera_url=camera_url)

        try:
            with get_db_manager() as db_mgr:
                camera = db_mgr.cameras.get_by_url(camera_url)
                if camera:
                    self._camera_lookup_cache[camera_url] = camera.camera_id
                    try:
                        self.redis_client.hset(self.CAMERA_URL_HASH, camera_url, camera.camera_id)
                    except Exception as exc:  # noqa: BLE001
                        logger.error("ps_camera_url_redis_set_failed", error=str(exc), camera_url=camera_url)
                    return camera.camera_id
        except Exception as exc:  # noqa: BLE001
            logger.error("ps_camera_lookup_failed", error=str(exc), camera_url=camera_url)

        logger.debug("ps_camera_not_found_for_url", camera_url=camera_url)
        return None

    @staticmethod
    def _parse_bbox_points(bbox: object) -> Optional[List[List[float]]]:
        if bbox is None:
            return None

        if isinstance(bbox, list):
            if len(bbox) == 8 and all(isinstance(v, (int, float)) for v in bbox):
                return [
                    [float(bbox[0]), float(bbox[1])],
                    [float(bbox[2]), float(bbox[3])],
                    [float(bbox[4]), float(bbox[5])],
                    [float(bbox[6]), float(bbox[7])],
                ]

            if len(bbox) == 4 and all(isinstance(pt, (list, tuple)) and len(pt) == 2 for pt in bbox):
                return [[float(pt[0]), float(pt[1])] for pt in bbox]

        return None

    @staticmethod
    def _bbox_center(points: Sequence[Sequence[float]]) -> Tuple[float, float]:
        xs = [pt[0] for pt in points]
        ys = [pt[1] for pt in points]
        return (sum(xs) / len(xs), sum(ys) / len(ys))

    @staticmethod
    def _point_in_polygon(point: Tuple[float, float], job_polygon: Sequence[Sequence[float]], zone_id: str) -> bool:
        if not job_polygon:
            return False
        x, y = point
        inside = False
        n = len(job_polygon)
        p1x, p1y = job_polygon[0]
        for i in range(n + 1):
            p2x, p2y = job_polygon[i % n]
            if min(p1y, p2y) < y <= max(p1y, p2y) and x <= max(p1x, p2x):
                if p1y != p2y:
                    xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                else:
                    xinters = p1x
                if p1x == p2x or x <= xinters:
                    inside = not inside
            p1x, p1y = p2x, p2y
        if not inside:
            logger.debug("ps_point_not_in_polygon", zone_id=zone_id, point=point)
        return inside

    def start(self) -> None:
        if self._running:
            logger.warning("ps_consumer_already_running")
            return

        self._running = True
        logger.info("ps_consumer_starting")

        try:
            self.zone_loader.load_zones_from_db()
        except Exception as exc:  # noqa: BLE001
            logger.error("ps_zone_load_failed", error=str(exc))

        try:
            self.load_initial_config()
        except Exception as exc:  # noqa: BLE001
            logger.error("ps_initial_config_failed", error=str(exc))

        try:
            self.config_reloader.start()
        except Exception as exc:  # noqa: BLE001
            logger.error("ps_zone_reloader_start_failed", error=str(exc))

        self._pubsub_thread = threading.Thread(
            target=self._start_pubsub_listener,
            name="PSConsumer-ConfigPubSub",
            daemon=True,
        )
        self._pubsub_thread.start()

        try:
            self._consume_loop()
        except Exception as exc:  # noqa: BLE001
            import traceback
            logger.error("ps_consumer_error", error=str(exc))
            logger.error("ps_traceback", detail=traceback.format_exc())
            raise
        finally:
            self._running = False

    def stop(self) -> None:
        if not self._running:
            logger.warning("ps_consumer_not_running")
            return

        logger.info("ps_consumer_stopping")
        self._running = False

        if self._pubsub_thread and self._pubsub_thread.is_alive():
            try:
                self.pubsub.unsubscribe()
                self.pubsub.close()
                self._pubsub_thread.join(timeout=5.0)
            except Exception as exc:  # noqa: BLE001
                logger.error("ps_pubsub_stop_error", error=str(exc))
            finally:
                self._pubsub_thread = None

        try:
            self.config_reloader.stop()
        except Exception as exc:  # noqa: BLE001
            logger.error("ps_zone_reloader_stop_error", error=str(exc))

        if self.kafka_consumer:
            self.kafka_consumer.close()
            logger.info("ps_kafka_consumer_closed")


if __name__ == "__main__":
    from src.infrastructure.redis import get_redis_client

    logger.info("Starting PS consumer service...")

    redis_client = get_redis_client()

    kafka_config = {
        "topic": settings.kafka_ps_topic,
        "servers": settings.kafka_bootstrap_servers.split(","),
        "group_id": settings.kafka_ps_group_id,
        "auto_offset_reset": settings.kafka_auto_offset_reset,
        "max_poll_records": settings.kafka_max_poll_records,
    }

    consumer = PSConsumer(
        redis_client=redis_client,
        kafka_config=kafka_config,
        topic=settings.kafka_ps_topic or "",
    )

    try:
        consumer.start()
    except KeyboardInterrupt:
        logger.info("ps_consumer_shutdown_signal")
        consumer.stop()
    except Exception as exc:  # noqa: BLE001
        logger.error("ps_consumer_fatal", error=str(exc))
        consumer.stop()
        raise
