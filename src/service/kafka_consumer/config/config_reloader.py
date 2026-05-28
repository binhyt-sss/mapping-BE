"""Configuration reloader for hot reload via Redis pub/sub."""

from __future__ import annotations

import threading
import time
from typing import Optional

import redis
from loguru import logger

from src.infrastructure.redis import get_redis_client
from src.service.zone_loader import get_zone_loader


class ConfigReloader:
    """Redis pub/sub listener for zone/mappings hot reload."""

    def __init__(self, redis_client: redis.Redis, debounce_seconds: float = 5.0):
        """
        Initialize config reloader.

        Args:
            redis_client: Redis client for pub/sub
            debounce_seconds: Debounce time for reload triggers
        """
        self.redis_client = redis_client
        self.pubsub = redis_client.pubsub(ignore_subscribe_messages=True)
        self.debounce_seconds = debounce_seconds

        # Thread control
        self._running = False
        self._listener_thread: Optional[threading.Thread] = None

        # Reload state (protected by implicit GIL for primitives)
        self._reload_pending = {
            "zones": False,
            "zones_to_update": set(),
            "mappings": False,
            "last_reload_time": 0.0,
        }

    def start(self) -> None:
        """Start pub/sub listener thread."""
        if self._listener_thread is not None:
            logger.warning("pubsub_listener_already_running")
            return

        # Subscribe to reload channels
        try:
            self.pubsub.subscribe(
                "zone:reload",        # Reload all zones
                "zone:update",        # Update specific zone (message: zone_id)
                "mappings:reload",    # Reload global mappings
            )
            logger.info("pubsub_subscribed channels=['zone:reload', 'zone:update', 'mappings:reload']")
        except Exception as e:
            logger.error(f"pubsub_subscribe_error error={e}")
            return

        # Start listener thread
        self._running = True
        self._listener_thread = threading.Thread(
            target=self._listener_loop,
            name="OcrConsumer-PubSub",
            daemon=True
        )
        self._listener_thread.start()
        logger.info("pubsub_listener_started thread={self._listener_thread.name}")

    def stop(self) -> None:
        """Graceful shutdown of pub/sub listener."""
        if not self._running:
            return

        logger.info("stopping_pubsub_listener")
        self._running = False

        if self._listener_thread and self._listener_thread.is_alive():
            try:
                # Unsubscribe and close pubsub
                self.pubsub.unsubscribe()
                self.pubsub.close()

                # Wait for thread to finish (with timeout)
                self._listener_thread.join(timeout=5.0)

                if self._listener_thread.is_alive():
                    logger.warning("pubsub_thread_did_not_stop_gracefully")
                else:
                    logger.info("pubsub_listener_stopped")

            except Exception as e:
                logger.error(f"pubsub_stop_error error={e}")
            finally:
                self._listener_thread = None

    def _listener_loop(self) -> None:
        """Main pub/sub loop with debouncing."""
        logger.info("pubsub_listener_loop_started")

        try:
            while self._running:
                try:
                    # Non-blocking check for messages with timeout
                    message = self.pubsub.get_message(timeout=1.0)

                    if message and message.get("type") == "message":
                        self._handle_message(message)

                    # Check if we should apply pending reloads (debouncing)
                    current_time = time.time()
                    has_pending = (
                        self._reload_pending["zones"] or
                        self._reload_pending["zones_to_update"] or
                        self._reload_pending["mappings"]
                    )

                    if has_pending:
                        time_since_last = current_time - self._reload_pending["last_reload_time"]

                        if time_since_last >= self.debounce_seconds:
                            self._apply_pending_reloads()
                            self._reload_pending["last_reload_time"] = current_time

                except Exception as e:
                    logger.error(f"pubsub_message_error error={e}")
                    time.sleep(1)  # Avoid tight loop on error

        except Exception as e:
            logger.error(f"pubsub_listener_fatal_error error={e}")
        finally:
            logger.info("pubsub_listener_loop_stopped")

    def _handle_message(self, message: dict) -> None:
        """
        Handle a single reload message from Redis pub/sub.

        Args:
            message: Redis pub/sub message
        """
        channel = message.get("channel", b"").decode("utf-8") if isinstance(message.get("channel"), bytes) else message.get("channel", "")
        data = message.get("data", b"").decode("utf-8") if isinstance(message.get("data"), bytes) else message.get("data", "")

        logger.info(f"pubsub_message_received channel={channel} data={data}")

        if channel == "zone:reload":
            # Mark full zone reload as pending
            self._reload_pending["zones"] = True
            self._reload_pending["last_reload_time"] = time.time()
            logger.info("zone_reload_pending trigger=pubsub")

        elif channel == "zone:update":
            # Mark specific zone for update
            if data:
                self._reload_pending["zones_to_update"].add(data)
                self._reload_pending["last_reload_time"] = time.time()
                logger.info(f"zone_update_pending zone_id={data} trigger=pubsub")

        elif channel == "mappings:reload":
            # Mark mappings reload as pending
            self._reload_pending["mappings"] = True
            self._reload_pending["last_reload_time"] = time.time()
            logger.info("mappings_reload_pending trigger=pubsub")

    def _apply_pending_reloads(self) -> None:
        """Apply all pending reloads (with debouncing)."""
        try:
            # Reload zones if needed
            if self._reload_pending["zones"]:
                logger.info("applying_zone_reload trigger=pubsub")
                zone_loader = get_zone_loader()
                count = zone_loader.reload_zones()
                logger.info(f"zone_reload_completed count={count}")
                self._reload_pending["zones"] = False
                self._reload_pending["zones_to_update"].clear()  # Full reload includes updates

            # Update specific zones if not doing full reload
            elif self._reload_pending["zones_to_update"]:
                zone_loader = get_zone_loader()
                zones_to_update = list(self._reload_pending["zones_to_update"])
                logger.info(f"applying_zone_updates count={len(zones_to_update)} zones={zones_to_update}")

                for zone_id in zones_to_update:
                    try:
                        zone_loader.add_or_update_zone(zone_id)
                    except Exception as e:
                        logger.error(f"zone_update_error zone_id={zone_id} error={e}")

                logger.info(f"zone_updates_completed count={len(zones_to_update)}")
                self._reload_pending["zones_to_update"].clear()

            # Reload mappings if needed (no action required - next batch will fetch fresh mappings)
            if self._reload_pending["mappings"]:
                logger.info("mappings_reload_triggered trigger=pubsub")
                # Mappings are fetched fresh from Redis on each batch, so no cache to clear
                logger.info("mappings_reload_completed (will be fetched on next batch)")
                self._reload_pending["mappings"] = False

        except Exception as e:
            logger.error(f"apply_reloads_error error={e}")
            # Reset pending flags on error to avoid infinite retry
            self._reload_pending["zones"] = False
            self._reload_pending["zones_to_update"].clear()
            self._reload_pending["mappings"] = False


# Singleton instance
_config_reloader: Optional[ConfigReloader] = None


def get_config_reloader() -> ConfigReloader:
    """
    Get or create ConfigReloader singleton.

    Returns:
        ConfigReloader instance
    """
    global _config_reloader
    if _config_reloader is None:
        _config_reloader = ConfigReloader(
            redis_client=get_redis_client(),
            debounce_seconds=5.0
        )
    return _config_reloader
