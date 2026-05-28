"""Config reloader for counting zones via Redis pub/sub."""

from __future__ import annotations

import threading
import time
from typing import Optional

from loguru import logger

from src.infrastructure.redis import get_redis_client
from src.service.counting_zone_loader import get_counting_zone_loader


class CountingConfigReloader:
    """Redis pub/sub listener for counting zone reloads."""

    def __init__(self, debounce_seconds: float = 5.0):
        self.redis_client = get_redis_client()
        self.pubsub = self.redis_client.pubsub(ignore_subscribe_messages=True)
        self.debounce_seconds = debounce_seconds

        self._running = False
        self._listener_thread: Optional[threading.Thread] = None
        self._reload_pending = {
            "zones": False,
            "zones_to_update": set(),
            "last_reload_time": 0.0,
        }

    def start(self) -> None:
        if self._listener_thread is not None:
            logger.warning("count_pubsub_listener_already_running")
            return

        try:
            self.pubsub.subscribe(
                "zone:reload",
                "zone:update",
            )
            logger.debug("count_pubsub_subscribed channels=['zone:reload', 'zone:update']")
        except Exception as exc:  # noqa: BLE001
            logger.error("count_pubsub_subscribe_error", error=str(exc))
            return

        self._running = True
        self._listener_thread = threading.Thread(
            target=self._listener_loop,
            name="CountConsumer-PubSub",
            daemon=True,
        )
        self._listener_thread.start()
        logger.debug("count_pubsub_listener_started")

    def stop(self) -> None:
        if not self._running:
            return

        logger.debug("count_pubsub_listener_stopping")
        self._running = False

        if self._listener_thread and self._listener_thread.is_alive():
            try:
                self.pubsub.unsubscribe()
                self.pubsub.close()
                self._listener_thread.join(timeout=5.0)
            except Exception as exc:  # noqa: BLE001
                logger.error("count_pubsub_stop_error", error=str(exc))
            finally:
                self._listener_thread = None

    def _listener_loop(self) -> None:
        logger.debug("count_pubsub_listener_loop_started")

        try:
            while self._running:
                try:
                    message = self.pubsub.get_message(timeout=1.0)
                    if message and message.get("type") == "message":
                        self._handle_message(message)

                    if self._reload_pending["zones"] or self._reload_pending["zones_to_update"]:
                        current_time = time.time()
                        if current_time - self._reload_pending["last_reload_time"] >= self.debounce_seconds:
                            self._apply_pending_reloads()
                            self._reload_pending["last_reload_time"] = current_time

                except Exception as exc:  # noqa: BLE001
                    logger.error("count_pubsub_message_error", error=str(exc))
                    time.sleep(1)
        finally:
            logger.debug("count_pubsub_listener_loop_stopped")

    def _handle_message(self, message: dict) -> None:
        channel = message.get("channel", b"")
        if isinstance(channel, bytes):
            channel = channel.decode("utf-8")
        data = message.get("data", b"")
        if isinstance(data, bytes):
            data = data.decode("utf-8")

        logger.debug("count_pubsub_message_received", channel=channel, data=data)

        if channel == "zone:reload":
            self._reload_pending["zones"] = True
            self._reload_pending["last_reload_time"] = time.time()
        elif channel == "zone:update" and data:
            self._reload_pending["zones_to_update"].add(data)
            self._reload_pending["last_reload_time"] = time.time()

    def _apply_pending_reloads(self) -> None:
        zone_loader = get_counting_zone_loader()
        try:
            if self._reload_pending["zones"]:
                count = zone_loader.reload_zones()
                logger.debug("count_zone_reload_completed", count=count)
                self._reload_pending["zones"] = False
                self._reload_pending["zones_to_update"].clear()
            elif self._reload_pending["zones_to_update"]:
                zones_to_update = list(self._reload_pending["zones_to_update"])
                for zone_id in zones_to_update:
                    zone_loader.add_or_update_zone(zone_id)
                logger.debug("count_zone_updates_completed", count=len(zones_to_update))
                self._reload_pending["zones_to_update"].clear()
        except Exception as exc:  # noqa: BLE001
            logger.error("count_apply_reloads_error", error=str(exc))
            self._reload_pending["zones"] = False
            self._reload_pending["zones_to_update"].clear()


_count_config_reloader: Optional[CountingConfigReloader] = None


def get_count_config_reloader() -> CountingConfigReloader:
    """Get or create CountingConfigReloader singleton."""
    global _count_config_reloader
    if _count_config_reloader is None:
        _count_config_reloader = CountingConfigReloader()
    return _count_config_reloader


__all__ = ["CountingConfigReloader", "get_count_config_reloader"]
