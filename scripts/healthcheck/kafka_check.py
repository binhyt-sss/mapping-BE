from __future__ import annotations

import sys

from kafka import KafkaAdminClient
from loguru import logger

from src.config import settings


def main() -> int:
    try:
        admin = KafkaAdminClient(bootstrap_servers=settings.kafka_bootstrap_servers.split(","))
        admin.list_topics(timeout_ms=2000)
        logger.debug("kafka_health_ok", servers=settings.kafka_bootstrap_servers)
        return 0
    except Exception as exc:  # noqa: BLE001
        logger.error("kafka_health_failed", error=str(exc))
        return 1
    finally:
        try:
            admin.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
