"""Batch buffer manager for OCR events."""

from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from src.config import settings
from src.models import OcrEvent


class BatchBuffer:
    """Thread-safe batch buffer manager for OCR events."""

    def __init__(self, batch_size: int, timeout_seconds: float):
        """
        Initialize batch buffer.

        Args:
            batch_size: Batch size threshold for flush trigger
            timeout_seconds: Timeout threshold for flush trigger
        """
        self._batch_size = batch_size
        self._timeout_seconds = timeout_seconds

        # Per-zone state
        self._buffers: Dict[str, List[OcrEvent]] = {}  # zone_id -> events
        self._last_flush_ts: Dict[str, float] = {}  # zone_id -> timestamp

        # Thread safety
        self._lock = threading.RLock()

    def add_event(self, event: OcrEvent, current_time: float) -> Optional[Tuple[str, str]]:
        """
        Add event to zone buffer and check if ready to flush.

        Args:
            event: OCR event to add
            current_time: Current timestamp

        Returns:
            (zone_id, trigger) if flush needed, None otherwise
            Triggers: "batch_size", "batch_timeout", or "high_confidence"
        """
        with self._lock:
            zone_id = event.zone_id

            # Initialize buffer and timestamp for new zones
            if zone_id not in self._buffers:
                self._buffers[zone_id] = []
                self._last_flush_ts[zone_id] = current_time
                logger.info(f"zone_buffer_initialized zone_id={zone_id}")

            # Add event to zone-specific buffer
            self._buffers[zone_id].append(event)
            buffer_size = len(self._buffers[zone_id])

            logger.info(
                f"event_buffered zone_id={zone_id} buffer_size={buffer_size}/{self._batch_size} "
                f"ocr_code={event.ocr_result} camera_id={event.camera_id} confidence={event.confidence}"
            )

            # High confidence (>= 0.99) triggers immediate flush
            if event.confidence is not None and event.confidence >= 0.99:
                trigger = "high_confidence"
                logger.info(
                    f"zone_batch_ready zone_id={zone_id} trigger={trigger} "
                    f"confidence={event.confidence} buffer_size={buffer_size}"
                )
                return (zone_id, trigger)

            # Check if this zone's batch should be processed
            should_flush_size = buffer_size >= self._batch_size
            timeout_elapsed = (current_time - self._last_flush_ts[zone_id]) >= self._timeout_seconds

            if should_flush_size:
                trigger = "batch_size"
                logger.info(
                    f"zone_batch_ready zone_id={zone_id} trigger={trigger} "
                    f"buffer_size={buffer_size} batch_size={self._batch_size}"
                )
                return (zone_id, trigger)

            elif timeout_elapsed:
                trigger = "batch_timeout"
                logger.info(
                    f"zone_batch_timeout zone_id={zone_id} trigger={trigger} "
                    f"elapsed={current_time - self._last_flush_ts[zone_id]:.1f}s timeout={self._timeout_seconds}s"
                )
                return (zone_id, trigger)

            return None

    def get_ready_zones(self, current_time: float) -> Dict[str, str]:
        """
        Check all zones for timeout triggers.

        Args:
            current_time: Current timestamp

        Returns:
            Dict mapping zone_id to trigger ("batch_timeout")
        """
        zones_to_process: Dict[str, str] = {}

        with self._lock:
            for zone_id, zone_buffer in list(self._buffers.items()):
                if not zone_buffer:
                    continue

                timeout_elapsed = (current_time - self._last_flush_ts[zone_id]) >= self._timeout_seconds
                if timeout_elapsed:
                    zones_to_process[zone_id] = "batch_timeout"
                    logger.info(
                        f"zone_batch_timeout_check zone_id={zone_id} trigger=batch_timeout "
                        f"buffer_size={len(zone_buffer)} elapsed={current_time - self._last_flush_ts[zone_id]:.1f}s"
                    )

        return zones_to_process

    def take_batch(self, zone_id: str) -> List[OcrEvent]:
        """
        Extract batch from zone buffer (thread-safe).

        Args:
            zone_id: Zone ID to extract batch from

        Returns:
            List of OcrEvent objects (up to batch_size events)
        """
        with self._lock:
            if zone_id not in self._buffers or not self._buffers[zone_id]:
                logger.debug(f"zone_batch_empty zone_id={zone_id}")
                return []

            # Take up to batch_size events from this zone's buffer
            batch_events = list(self._buffers[zone_id][: self._batch_size])

            # Remove processed events from buffer
            self._buffers[zone_id] = self._buffers[zone_id][self._batch_size :]

            # Update last flush time
            self._last_flush_ts[zone_id] = time.time()

            # Clean up empty buffers
            if not self._buffers[zone_id]:
                del self._buffers[zone_id]
                del self._last_flush_ts[zone_id]

            return batch_events

    def flush_all(self) -> Dict[str, List[OcrEvent]]:
        """
        Flush all zones on shutdown.

        Returns:
            Dict mapping zone_id to list of remaining events
        """
        with self._lock:
            zones_to_flush = list(self._buffers.keys())

        if not zones_to_flush:
            logger.info("no_zones_to_flush")
            return {}

        logger.info(f"flushing_all_zones zone_count={len(zones_to_flush)}")

        result: Dict[str, List[OcrEvent]] = {}

        for zone_id in zones_to_flush:
            batch = self.take_batch(zone_id)
            if batch:
                result[zone_id] = batch
                logger.info(f"flushing_zone zone_id={zone_id} remaining_events={len(batch)}")

        logger.info(f"all_zones_flushed total_zones={len(result)}")
        return result

    def get_stats(self) -> Dict[str, Any]:
        """
        Get buffer statistics for monitoring.

        Returns:
            Dict with buffer statistics
        """
        with self._lock:
            return {
                "total_zones": len(self._buffers),
                "zone_buffer_sizes": {zone_id: len(events) for zone_id, events in self._buffers.items()},
                "batch_size_threshold": self._batch_size,
                "timeout_threshold": self._timeout_seconds,
            }


# Singleton instance
_batch_buffer: Optional[BatchBuffer] = None


def get_batch_buffer() -> BatchBuffer:
    """
    Get or create BatchBuffer singleton.

    Returns:
        BatchBuffer instance
    """
    global _batch_buffer
    if _batch_buffer is None:
        _batch_buffer = BatchBuffer(
            batch_size=settings.ocr_batch_size,
            timeout_seconds=settings.ocr_batch_timeout_s
        )
    return _batch_buffer
