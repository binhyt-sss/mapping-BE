from __future__ import annotations

import json
import time
from typing import Any, Dict

from kafka import KafkaConsumer
from loguru import logger

from src.config import settings
from src.service.kafka_consumer.handlers import get_tracking_parser
from src.service.counting_zone_loader import get_counting_zone_loader
from src.service.kafka_consumer.processors import get_count_state_manager
from src.service.kafka_consumer.publishers import get_count_publisher
from src.service.kafka_consumer.config import get_count_config_reloader


class CountConsumer:
    """Kafka consumer for tracking-based counting."""

    def __init__(self, redis_client, kafka_config: Dict[str, Any], topic: str):
        self.redis_client = redis_client

        self.kafka_topic = kafka_config.get("topic", settings.kafka_counting_topic)
        self.kafka_group_id = kafka_config.get("group_id", settings.kafka_counting_group_id)
        self.kafka_servers = kafka_config.get("servers", settings.kafka_bootstrap_servers.split(","))

        self.kafka_consumer = KafkaConsumer(
            self.kafka_topic,
            bootstrap_servers=self.kafka_servers,
            group_id=self.kafka_group_id,
            auto_offset_reset=kafka_config.get("auto_offset_reset", settings.kafka_auto_offset_reset),
            max_poll_records=kafka_config.get("max_poll_records", settings.kafka_max_poll_records),
            enable_auto_commit=True,
        )
        logger.debug(
            f"kafka_consumer_init topic={self.kafka_topic} group_id={self.kafka_group_id} "
            f"servers={self.kafka_servers}"
        )

        self._running = False

        self.tracking_parser = get_tracking_parser()
        self.zone_loader = get_counting_zone_loader()
        self.count_state = get_count_state_manager()
        self.publisher = get_count_publisher()
        self.config_reloader = get_count_config_reloader()

    def _consume_loop(self) -> None:
        poll_timeout_ms = 1000

        while self._running:
            try:
                msg_pack = self.kafka_consumer.poll(timeout_ms=poll_timeout_ms)
            except Exception as exc:  # noqa: BLE001
                logger.error(f"count_kafka_poll_error error={exc}")
                time.sleep(1)
                continue

            for messages in msg_pack.values():
                for message in messages:
                    raw_value = message.value
                    try:
                        raw_text = raw_value.decode("utf-8") if isinstance(raw_value, bytes) else raw_value
                        payload = json.loads(raw_text)
                    except (json.JSONDecodeError, UnicodeDecodeError, TypeError, ValueError) as exc:
                        raw_preview = raw_value[:200] if isinstance(raw_value, bytes) else str(raw_value)[:200]
                        logger.error(f"count_message_decode_error: {exc} | raw_value: {raw_preview}")
                        continue

                    camera_id = payload.get("camera_id") if isinstance(payload, dict) else None
                    if camera_id is not None:
                        try:
                            camera_id = int(camera_id)
                        except (TypeError, ValueError):
                            camera_id = None

                    if camera_id is not None and not self.zone_loader.has_camera_zones(camera_id):
                        logger.debug("count_skip_no_camera_zones", camera_id=camera_id)
                        continue

                    events = self.tracking_parser.parse_message(payload)
                    if not events:
                        continue

                    for event in events:
                        result = self.count_state.process_event(event)
                        if result:
                            self.publisher.publish(result)

        logger.debug("count_consumer_shutdown")

    def start(self) -> None:
        if self._running:
            logger.warning("count_consumer_already_running")
            return

        self._running = True
        logger.debug("count_consumer_starting")

        try:
            self.config_reloader.start()
        except Exception as exc:  # noqa: BLE001
            logger.error(f"count_config_reloader_start_failed error={exc}")

        try:
            self._consume_loop()
        except Exception as exc:  # noqa: BLE001
            import traceback
            logger.error(f"count_consumer_error error={exc}")
            logger.error(f"traceback:\n{traceback.format_exc()}")
            raise
        finally:
            self._running = False

    def stop(self) -> None:
        if not self._running:
            logger.warning("count_consumer_not_running")
            return

        logger.debug("count_consumer_stopping")
        self._running = False

        try:
            self.config_reloader.stop()
        except Exception as exc:  # noqa: BLE001
            logger.error(f"count_config_reloader_stop_error error={exc}")

        if self.kafka_consumer:
            self.kafka_consumer.close()
            logger.debug("count_kafka_consumer_closed")


if __name__ == "__main__":
    from src.infrastructure.redis import get_redis_client

    logger.debug("Starting counting consumer service...")

    redis_client = get_redis_client()

    kafka_config = {
        "topic": settings.kafka_counting_topic,
        "servers": settings.kafka_bootstrap_servers.split(","),
        "group_id": settings.kafka_counting_group_id,
        "auto_offset_reset": settings.kafka_auto_offset_reset,
        "max_poll_records": settings.kafka_max_poll_records,
    }

    consumer = CountConsumer(
        redis_client=redis_client,
        kafka_config=kafka_config,
        topic=settings.kafka_counting_topic,
    )

    try:
        consumer.start()
    except KeyboardInterrupt:
        logger.debug("count_consumer_shutdown_signal")
        consumer.stop()
    except Exception as exc:  # noqa: BLE001
        logger.error(f"count_consumer_fatal error={exc}")
        consumer.stop()
        raise
