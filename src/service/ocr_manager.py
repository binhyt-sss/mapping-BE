from __future__ import annotations

import signal
from typing import Optional
import sys
import argparse
from pathlib import Path
from loguru import logger

from src.service.zone_loader import get_zone_loader
from src.repository.db_manager import get_db_manager
from src.service.kafka_consumer import OcrConsumer
from src.config import settings
from src.infrastructure.redis import redis_client
from src.service.token_sync import sync_zone_tokens_to_redis

ROOT = Path(__file__).resolve().parent

_consumer: OcrConsumer


def create_consumer() -> OcrConsumer:
    global _consumer
    redis_conn = redis_client()
    _consumer = OcrConsumer(
        redis_conn,
        {
            "topic": settings.kafka_ocr_topic,
            "servers": settings.kafka_bootstrap_servers.split(","),
            "group_id": settings.kafka_ocr_group_id,
            "auto_offset_reset": settings.kafka_auto_offset_reset,
            "max_poll_records": settings.kafka_max_poll_records,
        },
        settings.kafka_ocr_topic,
    )
    return _consumer


def handle_shutdown_signal(signum, frame):
    """Handle shutdown signals to gracefully stop the OCR consumer."""
    global _consumer
    logger.info(f"Received shutdown signal ({signum}). Stopping OCR consumer...")
    if _consumer:
        _consumer.stop()
    logger.info("OCR consumer stopped. Exiting now.")


def run_service():
    """Run the OCR Kafka consumer."""
    consumer = create_consumer()
    signal.signal(signal.SIGINT, handle_shutdown_signal)
    signal.signal(signal.SIGTERM, handle_shutdown_signal)

    try:
        logger.info("Starting OCR Kafka consumer...")
        consumer.start()
    except Exception as e:  # noqa: BLE001
        logger.error(f"OCR consumer encountered an error: {e}")
    finally:
        if consumer:
            consumer.stop()
        logger.info("OCR consumer has been stopped.")


def setup_logging(log_level: str = "INFO"):
    """
    Configure logging.

    Args:
        log_level: Log level (DEBUG, INFO, WARNING, ERROR)
    """
    logger.remove()  # Remove default handler

    # Console output
    logger.add(
        sys.stdout,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | <cyan>{name}</cyan>:"
            "<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        level=log_level,
        colorize=True,
    )

    # File output (optional)
    if not settings.dev:
        logger.add(
            "logs/ocr_service_{time:YYYY-MM-DD}.log",
            rotation="1 day",
            retention="30 days",
            level="INFO",
            format=(
                "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | "
                "{name}:{function}:{line} - {message}"
            ),
        )


def check_zones(zone_ids: Optional[list[str]] = None):
    """
    Check and display zone information.

    Args:
        zone_ids: Optional list of specific zone IDs to check. If None, check all.
    """
    logger.info("Checking zones...")

    with get_db_manager() as db_mgr:
        if zone_ids:
            logger.info(f"Checking {len(zone_ids)} specific zones: {zone_ids}")
            for zone_id in zone_ids:
                zone = db_mgr.zones.get_by_zone_id(zone_id)
                if zone:
                    logger.info(
                        f"Zone ID: {zone.zone_id}"
                    )
                else:
                    logger.warning(f"Zone ID {zone_id} not found.")
        else:
            active_zones = db_mgr.zones.get_active_zones()
            logger.info(f"Found {len(active_zones)} active zones")
            by_camera = {}
            for zone in active_zones:
                by_camera.setdefault(zone.camera_id, []).append(zone)
            for camera_id, zones in sorted(by_camera.items()):
                logger.info(f"Camera ID: {camera_id} has {len(zones)} zones:")
                for zone in zones:
                    logger.info(f"  - Zone ID: {zone.zone_id}")


def load_zones():
    """
    Load zones from database into zone mask manager.

    Returns:
        Number of zones loaded
    """
    logger.info("Loading zones from database...")

    zone_loader = get_zone_loader()
    count = zone_loader.load_zones_from_db()

    if count == 0:
        logger.warning("No zones loaded! Service may not function properly.")
        return 0

    # Display stats
    stats = zone_loader.get_stats()
    logger.info("Zone loading complete:")
    logger.info(f"   Total zones: {stats['total_zones']}")
    logger.info(f"   Cameras with zones: {stats['cameras']}")

    for camera_id, zone_count in stats["zones_by_camera"].items():
        logger.info(f"   Camera {camera_id}: {zone_count} zones")

    return count


def start_ocr_service():
    """Main entry point to start the OCR service."""
    setup_logging(settings.cv_service_log_level)
    logger.info("Starting OCR Service...")
    try:
        zone_count = load_zones()
        token_count = sync_zone_tokens_to_redis()

        logger.info("Connecting to Kafka...")
        logger.info(f"   Bootstrap servers: {settings.kafka_bootstrap_servers}")
        logger.info(f"   Topic: {settings.kafka_ocr_topic}")
        logger.info(f"   Group ID: {settings.kafka_ocr_group_id}")
        run_service()
    except KeyboardInterrupt:
        logger.info("OCR Service interrupted by user. Shutting down...")
        return 0
    except Exception as e:  # noqa: BLE001
        logger.error(f"OCR Service encountered an error: {e}")
        return 1


def main():
    start_ocr_service()


if __name__ == "__main__":
    main()
