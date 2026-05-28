"""Message parser for Kafka OCR payloads."""

from __future__ import annotations

from typing import List, Optional

from loguru import logger

from src.models import OcrEvent
from src.service.mark_manager import ZoneMaskManager
from src.service.zone_loader import get_zone_loader


class MessageParser:
    """Parse Kafka OCR messages and map to zones via IOP."""

    def __init__(self, mask_manager: ZoneMaskManager):
        """
        Initialize message parser.

        Args:
            mask_manager: ZoneMaskManager for zone mapping
        """
        self.mask_manager = mask_manager

    def parse_message(self, data: dict) -> List[OcrEvent]:
        """
        Parse OCR payload format with IOP mapping.

        New format:
        {
            "camera_id": "2",
            "timestamp": "2025-12-16T06:41:28.741863",
            "ocr_results": [
                {
                    "bbox": [[x1,y1], [x2,y2], [x3,y3], [x4,y4]],
                    "text": 1234,
                    "confidence": 0.998
                },
                ...
            ]

        }

        Args:
            data: Parsed JSON payload from Kafka

        Returns:
            List of OcrEvent objects with zone_id populated via IOP
        """
        events: List[OcrEvent] = []

        # Validate camera_id exists - skip message if missing
        if not self._validate_payload(data):
            return []

        camera_id = str(data["camera_id"])
        timestamp = data.get("timestamp", "")
        frame_id = data.get("frame_id")
        ocr_results = data.get("ocr_results") or []

        # Validate ocr_results is not null/empty - skip if no results
        if not ocr_results:
            logger.debug(f"ocr_results_empty camera_id={camera_id} skipping_message")
            return []

        # Map OCR results to zones using IOP
        mapped_results = self._map_to_zones(camera_id=camera_id, ocr_results=ocr_results)

        # Convert to OcrEvent objects
        for result in mapped_results:
            text = str(result["text"])

            # Filter: Only process results with exactly 4 digits
            if not (text.isdigit() and len(text) == 4):
                logger.debug(f"skip_non_4digit_result text={text} zone_id={result.get('zone_id')}")
                continue

            events.append(
                OcrEvent(
                    camera_id=int(camera_id),
                    zone_id=result["zone_id"],
                    ocr_result=text,
                    timestamp=timestamp,
                    frame_id=frame_id,
                    confidence=result.get("confidence")
                )
            )

        logger.debug(
            "bbox_payload_parsed",
            camera_id=camera_id,
            input_count=len(ocr_results),
            mapped_count=len(events),
        )

        return events

    def _validate_payload(self, data: dict) -> bool:
        """
        Validate payload has required fields.

        Args:
            data: Parsed JSON payload

        Returns:
            True if valid, False otherwise
        """
        if "camera_id" not in data or not data["camera_id"]:
            logger.warning("payload_missing_camera_id skipping_message")
            return False
        return True

    def _map_to_zones(self, camera_id: str, ocr_results: list) -> list:
        """
        Map OCR results to zones using mask manager.

        Args:
            camera_id: Camera ID
            ocr_results: List of OCR results with bbox

        Returns:
            List of results with zone_id populated
        """
        return self.mask_manager.map_ocr_results_to_zones(
            camera_id=camera_id,
            ocr_results=ocr_results
        )


# Singleton instance
_message_parser: Optional[MessageParser] = None


def get_message_parser() -> MessageParser:
    """
    Get or create MessageParser singleton.

    Returns:
        MessageParser instance
    """
    global _message_parser
    if _message_parser is None:
        zone_loader = get_zone_loader()
        _message_parser = MessageParser(zone_loader.get_mask_manager())
    return _message_parser
