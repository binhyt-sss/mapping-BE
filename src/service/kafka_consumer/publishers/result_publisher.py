"""Result publisher for ThingsBoard."""

from __future__ import annotations

from typing import List, Optional

import redis
from loguru import logger

from src.config import settings
from src.infrastructure.redis import get_redis_client
from src.infrastructure.thingsboard import ThingsBoardHttpClient, get_thingsboard_http_client
from src.models import EnrichedOcrResult


class ResultPublisher:
    """Publish enriched OCR results to ThingsBoard."""

    def __init__(
        self,
        tb_client: ThingsBoardHttpClient,
        redis_client: redis.Redis,
        min_threshold: float
    ):
        """
        Initialize result publisher.

        Args:
            tb_client: ThingsBoard HTTP client
            redis_client: Redis client for token lookup
            min_threshold: Minimum score threshold for publishing
        """
        self.tb_client = tb_client
        self.redis_client = redis_client
        self.min_threshold = min_threshold

    def publish_results(self, results: List[EnrichedOcrResult]) -> int:
        """
        Publish enriched results to ThingsBoard.

        Args:
            results: List of enriched OCR results

        Returns:
            Count of successfully published results
        """
        if not results:
            return 0

        published_count = 0

        for result in results:
            # Check if should publish based on threshold
            if not result.should_publish(min_threshold=self.min_threshold):
                logger.debug(
                    f"result_below_threshold zone_id={result.zone_id} "
                    f"ocr_code={result.ocr_code} score={result.similarity_score}"
                )
                continue

            try:
                # Publish to ThingsBoard
                telemetry = result.to_dict()

                # Use zone_id as device identifier
                device_token = self._get_device_token(result.zone_id)

                success = self.tb_client.publish_telemetry(
                    device_token=device_token,
                    telemetry=telemetry,
                    device_id=result.zone_id
                )

                if success:
                    published_count += 1
                    logger.info(
                        f"published_to_tb zone_id={result.zone_id} "
                        f"ocr_code={result.ocr_code} FCSerial={result.FCSerial} "
                        f"score={result.similarity_score:.3f}"
                    )
                else:
                    logger.error(
                        f"publish_failed zone_id={result.zone_id} "
                        f"ocr_code={result.ocr_code}"
                    )

            except Exception as e:
                logger.error(
                    f"publish_error zone_id={result.zone_id} "
                    f"ocr_code={result.ocr_code} error={e}"
                )

        return published_count

    def _get_device_token(self, zone_id: str) -> str:
        """
        Get ThingsBoard device token for a zone.

        Args:
            zone_id: Zone ID

        Returns:
            Device token (falls back to zone_id if not found)
        """
        redis_key = f"zone:{zone_id}:tb_token"
        token = self.redis_client.get(redis_key)

        if token:
            # Decode bytes to string if needed
            if isinstance(token, bytes):
                return token.decode("utf-8")
            return token

        # Fallback: use zone_id as token
        logger.warning(f"no_device_token_found zone_id={zone_id}, using zone_id as token")
        return zone_id


# Singleton instance
_result_publisher: Optional[ResultPublisher] = None


def get_result_publisher() -> ResultPublisher:
    """
    Get or create ResultPublisher singleton.

    Returns:
        ResultPublisher instance
    """
    global _result_publisher
    if _result_publisher is None:
        _result_publisher = ResultPublisher(
            tb_client=get_thingsboard_http_client(),
            redis_client=get_redis_client(),
            min_threshold=settings.ocr_min_score_threshold
        )
    return _result_publisher
