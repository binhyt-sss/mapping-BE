"""Service layer for OCR code mappings (v2 API)."""
from __future__ import annotations

from typing import Dict

from loguru import logger

from src.config.settings import settings
from src.infrastructure.redis import get_redis_client
from src.infrastructure.thingsboard import get_thingsboard_http_client
from src.service.job_manager import get_job_manager


def get_all_mappings() -> Dict[str, str]:
    """Return all OCR mappings from Redis."""
    job_manager = get_job_manager()
    return job_manager.get_mappings()


def get_mapping_by_ocr_code(ocr_code: str) -> str | None:
    """Return FCSerial for a given OCR code, or None if not found."""
    job_manager = get_job_manager()
    return job_manager.get_mappings().get(ocr_code)


def add_or_update_mappings(mappings_dict: Dict[str, str]) -> bool:
    """
    Merge and upsert mappings, then trigger reload and push to ThingsBoard.

    Args:
        mappings_dict: mapping of ocr_code -> fcserial
    """
    if not mappings_dict:
        return True

    job_manager = get_job_manager()
    success = job_manager.set_mappings(mappings_dict)
    if not success:
        return False

    _trigger_consumer_reload()
    _send_full_mapping_to_thingsboard()
    return True


def delete_mapping(ocr_code: str) -> bool:
    """Delete single mapping and propagate changes."""
    job_manager = get_job_manager()
    success = job_manager.delete_mapping(ocr_code)
    if not success:
        return False

    _trigger_consumer_reload()
    _send_full_mapping_to_thingsboard()
    return True


def delete_by_fcserial(fcserial: str) -> int:
    """Delete mappings with a given FCSerial and propagate changes."""
    job_manager = get_job_manager()
    deleted_count = job_manager.delete_by_fcserial(fcserial)
    if deleted_count == 0:
        return 0

    _trigger_consumer_reload()
    _send_full_mapping_to_thingsboard()
    return deleted_count


def clear_all_mappings() -> bool:
    """Clear all mappings and notify downstream services."""
    job_manager = get_job_manager()
    success = job_manager.clear_all()
    if success:
        _trigger_consumer_reload()
        _send_mappings_to_thingsboard({})
    return success


def _send_full_mapping_to_thingsboard() -> None:
    """Send the entire mapping list to ThingsBoard."""
    job_manager = get_job_manager()
    all_mappings = job_manager.get_mappings()
    _send_mappings_to_thingsboard(all_mappings)


def _send_mappings_to_thingsboard(mappings_dict: Dict[str, str]) -> None:
    """Push mappings to ThingsBoard as telemetry time-series."""
    try:
        tb_client = get_thingsboard_http_client()
        telemetry = {"mapping": mappings_dict}
        success = tb_client.publish_telemetry_timeseries(
            device_token=settings.tb_mapping_access_token,
            telemetry=telemetry,
            device_id="mapping_device",
        )
        if success:
            logger.info("mappings_sent_to_thingsboard", count=len(mappings_dict))
        else:
            logger.warning("failed_to_send_mappings_to_thingsboard")
    except Exception as exc:  # noqa: BLE001
        logger.error("error_sending_mappings_to_thingsboard", error=str(exc))


def _trigger_consumer_reload() -> None:
    """Publish reload signal so consumers refresh cache."""
    try:
        redis_client = get_redis_client()
        redis_client.publish("mappings:reload", "")
    except Exception as exc:  # noqa: BLE001
        logger.error("failed_to_trigger_reload", error=str(exc))


__all__ = [
    "get_all_mappings",
    "get_mapping_by_ocr_code",
    "add_or_update_mappings",
    "delete_mapping",
    "delete_by_fcserial",
    "clear_all_mappings",
]
