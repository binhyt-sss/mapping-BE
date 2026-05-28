from __future__ import annotations

import signal
import sys
from loguru import logger

from src.config import settings
from src.infrastructure.redis import get_redis_client
from src.service.tracking_zone_loader import get_tracking_zone_loader
from src.service.kafka_consumer.ps_consumer import PSConsumer


_consumer: PSConsumer | None = None


def setup_logging(log_level: str = "INFO") -> None:
    logger.remove()
    logger.add(
        sys.stdout,
        format=(
            "{time:YYYY-MM-DD HH:mm:ss} | "
            "{level: <8} | {name}:{function}:{line} - "
            "{message}"
        ),
        level=log_level,
        colorize=True,
    )


def load_tracking_zones() -> int:
    zone_loader = get_tracking_zone_loader()
    count = zone_loader.load_zones_from_db()
    if count == 0:
        logger.warning("no_tracking_zones_loaded")
    return count


def create_consumer() -> PSConsumer:
    redis_conn = get_redis_client()
    kafka_config = {
        "topic": settings.kafka_ps_topic,
        "servers": settings.kafka_bootstrap_servers.split(","),
        "group_id": settings.kafka_ps_group_id,
        "auto_offset_reset": settings.kafka_auto_offset_reset,
        "max_poll_records": settings.kafka_max_poll_records,
    }
    return PSConsumer(redis_conn, kafka_config, settings.kafka_ps_topic or "")


def handle_shutdown_signal(signum, frame) -> None:
    logger.debug("ps_consumer_shutdown_signal", signal=signum)
    if _consumer:
        _consumer.stop()


def run_service() -> None:
    global _consumer
    _consumer = create_consumer()
    signal.signal(signal.SIGINT, handle_shutdown_signal)
    signal.signal(signal.SIGTERM, handle_shutdown_signal)

    try:
        logger.debug("ps_consumer_starting")
        _consumer.start()
    finally:
        if _consumer:
            _consumer.stop()
        logger.debug("ps_consumer_stopped")


def main() -> int:
    setup_logging(settings.cv_service_log_level)
    logger.debug("ps_service_bootstrap")

    if not settings.kafka_ps_topic or not settings.kafka_ps_group_id:
        logger.error("ps_service_missing_kafka_settings")
        return 1

    load_tracking_zones()
    run_service()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
