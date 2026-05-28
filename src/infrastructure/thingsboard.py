from __future__ import annotations

import requests
from loguru import logger

from src.config.settings import settings


class ThingsBoardHttpClient:
    """ThingsBoard HTTP client wrapper."""

    def __init__(self, base_url: str = settings.tb_url):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.timeout = 10

    def publish_telemetry(self, device_token: str, telemetry: dict, device_id: str | None = None) -> bool:
        """Publish telemetry data to ThingsBoard via HTTP API."""
        try:
            url = f"{self.base_url}/api/v1/{device_token}/attributes"

            response = self.session.post(url, json=telemetry, timeout=self.timeout)

            if response.status_code == 200:
                logger.info(
                    "thingsboard_http_published",
                    device_id=device_id,
                    token_prefix=device_token[:8] + "...",
                    status_code=response.status_code,
                )
                return True

            logger.error(
                "thingsboard_http_failed",
                device_id=device_id,
                status_code=response.status_code,
                response=response.text,
            )
            return False

        except requests.exceptions.Timeout:
            logger.error("thingsboard_http_timeout", device_id=device_id, timeout=self.timeout)
            return False
        except requests.exceptions.ConnectionError as exc:
            logger.error("thingsboard_http_connection_error", device_id=device_id, error=str(exc))
            return False
        except Exception as exc:  # noqa: BLE001
            logger.error("thingsboard_http_exception", device_id=device_id, error=str(exc))
            return False

    def publish_telemetry_timeseries(self, device_token: str, telemetry: dict, device_id: str | None = None) -> bool:
        """
        Publish time-series telemetry data to ThingsBoard via HTTP API.

        This endpoint is used for time-series data that will be stored with timestamps.

        Args:
            device_token: ThingsBoard device access token
            telemetry: Dictionary of telemetry data to send
            device_id: Optional device ID for logging

        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.base_url}/api/v1/{device_token}/attributes"

            response = self.session.post(url, json=telemetry, timeout=self.timeout)

            if response.status_code == 200:
                logger.info(
                    "thingsboard_telemetry_published",
                    device_id=device_id,
                    token_prefix=device_token[:8] + "...",
                    status_code=response.status_code,
                )
                return True

            logger.error(
                "thingsboard_telemetry_failed",
                device_id=device_id,
                status_code=response.status_code,
                response=response.text,
            )
            return False

        except requests.exceptions.Timeout:
            logger.error("thingsboard_telemetry_timeout", device_id=device_id, timeout=self.timeout)
            return False
        except requests.exceptions.ConnectionError as exc:
            logger.error("thingsboard_telemetry_connection_error", device_id=device_id, error=str(exc))
            return False
        except Exception as exc:  # noqa: BLE001
            logger.error("thingsboard_telemetry_exception", device_id=device_id, error=str(exc))
            return False


_tb_http_client: ThingsBoardHttpClient | None = None


def get_thingsboard_http_client() -> ThingsBoardHttpClient:
    """Get singleton ThingsBoard HTTP client."""
    global _tb_http_client
    if _tb_http_client is None:
        _tb_http_client = ThingsBoardHttpClient()
    return _tb_http_client


__all__ = ["ThingsBoardHttpClient", "get_thingsboard_http_client"]
