from __future__ import annotations

import signal
import sys
from loguru import logger

from src.config import settings
from src.infrastructure.redis import get_redis_client
from src.service.counting_zone_loader import get_counting_zone_loader
from src.service.kafka_consumer.count_consumer import CountConsumer
from src.service.token_sync import sync_zone_tokens_to_redis


_consumer: CountConsumer | None = None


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


def load_counting_zones() -> int:
    zone_loader = get_counting_zone_loader()
    count = zone_loader.load_zones_from_db()
    if count == 0:
        logger.warning("no_counting_zones_loaded")
    return count


def create_consumer() -> CountConsumer:
    redis_conn = get_redis_client()
    kafka_config = {
        "topic": settings.kafka_counting_topic,
        "servers": settings.kafka_bootstrap_servers.split(","),
        "group_id": settings.kafka_counting_group_id,
        "auto_offset_reset": settings.kafka_auto_offset_reset,
        "max_poll_records": settings.kafka_max_poll_records,
    }
    return CountConsumer(redis_conn, kafka_config, settings.kafka_counting_topic)


def handle_shutdown_signal(signum, frame) -> None:
    logger.debug(f"count_consumer_shutdown_signal signal={signum}")
    if _consumer:
        _consumer.stop()


def run_service() -> None:
    global _consumer
    _consumer = create_consumer()
    signal.signal(signal.SIGINT, handle_shutdown_signal)
    signal.signal(signal.SIGTERM, handle_shutdown_signal)

    try:
        logger.debug("count_consumer_starting")
        _consumer.start()
    finally:
        if _consumer:
            _consumer.stop()
        logger.debug("count_consumer_stopped")


def main() -> int:
    setup_logging(settings.cv_service_log_level)
    logger.debug("count_service_bootstrap")

    if not settings.kafka_counting_topic or not settings.kafka_counting_group_id:
        logger.error("count_service_missing_kafka_settings")
        return 1

    load_counting_zones()
    sync_zone_tokens_to_redis()
    run_service()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
