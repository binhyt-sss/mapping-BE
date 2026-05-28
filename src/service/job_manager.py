"""Job Manager - Manages global OCR mappings in Redis."""
from __future__ import annotations

import json
from typing import Dict, Optional
from loguru import logger

from src.infrastructure.redis import get_redis_client


GLOBAL_MAPPINGS_KEY = "ocr:global:mappings"


class JobManager:
    """Manages global OCR code → FCSerial mappings."""

    def __init__(self, redis_client=None):
        self.redis_client = redis_client or get_redis_client()

    def get_mappings(self) -> Dict[str, str]:
        """
        Get all OCR code → FCSerial mappings.

        Returns:
            Dict of {ocr_code: FCSerial}
        """
        try:
            mappings = self.redis_client.hgetall(GLOBAL_MAPPINGS_KEY)
            if not mappings:
                return {}

            # Decode bytes to strings
            return {
                k.decode('utf-8') if isinstance(k, bytes) else k:
                v.decode('utf-8') if isinstance(v, bytes) else v
                for k, v in mappings.items()
            }
        except Exception as e:
            logger.error(f"error_getting_mappings error={e}")
            return {}

    def set_mapping(self, ocr_code: str, fcserial: str) -> bool:
        """
        Set a single OCR code → FCSerial mapping.

        Args:
            ocr_code: OCR code
            fcserial: FCSerial value

        Returns:
            True if successful
        """
        try:
            self.redis_client.hset(GLOBAL_MAPPINGS_KEY, ocr_code, fcserial)
            logger.info(f"mapping_set ocr_code={ocr_code} fcserial={fcserial}")
            return True
        except Exception as e:
            logger.error(f"set_mapping_error ocr_code={ocr_code} error={e}")
            return False

    def set_mappings(self, mappings: Dict[str, str]) -> bool:
        """
        Set multiple mappings (merge with existing).

        Args:
            mappings: Dict of {ocr_code: FCSerial}

        Returns:
            True if successful
        """
        try:
            if not mappings:
                return True

            self.redis_client.hset(GLOBAL_MAPPINGS_KEY, mapping=mappings)
            logger.info(f"mappings_set count={len(mappings)}")
            return True
        except Exception as e:
            logger.error(f"set_mappings_error error={e}")
            return False

    def delete_mapping(self, ocr_code: str) -> bool:
        """
        Delete a single mapping.

        Args:
            ocr_code: OCR code to delete

        Returns:
            True if successful
        """
        try:
            deleted = self.redis_client.hdel(GLOBAL_MAPPINGS_KEY, ocr_code)
            if deleted:
                logger.info(f"mapping_deleted ocr_code={ocr_code}")
            return deleted > 0
        except Exception as e:
            logger.error(f"delete_mapping_error ocr_code={ocr_code} error={e}")
            return False

    def delete_by_fcserial(self, fcserial: str) -> int:
        """
        Delete all mappings with matching FCSerial value.

        Args:
            fcserial: FCSerial value to match

        Returns:
            Number of mappings deleted
        """
        try:
            mappings = self.get_mappings()
            if not mappings:
                return 0

            # Find all ocr_codes with matching fcserial
            ocr_codes_to_delete = [
                ocr_code for ocr_code, fc in mappings.items()
                if fc == fcserial
            ]

            if not ocr_codes_to_delete:
                return 0

            # Delete all matching mappings
            deleted = self.redis_client.hdel(GLOBAL_MAPPINGS_KEY, *ocr_codes_to_delete)
            logger.info(f"mappings_deleted_by_fcserial fcserial={fcserial} count={deleted}")
            return deleted
        except Exception as e:
            logger.error(f"delete_by_fcserial_error fcserial={fcserial} error={e}")
            return 0

    def clear_all(self) -> bool:
        """Clear all mappings."""
        try:
            self.redis_client.delete(GLOBAL_MAPPINGS_KEY)
            logger.info("all_mappings_cleared")
            return True
        except Exception as e:
            logger.error(f"clear_mappings_error error={e}")
            return False


# Global singleton
_job_manager: Optional[JobManager] = None


def get_job_manager() -> JobManager:
    """Get or create singleton JobManager instance."""
    global _job_manager
    if _job_manager is None:
        _job_manager = JobManager()
    return _job_manager
