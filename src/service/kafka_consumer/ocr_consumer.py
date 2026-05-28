from __future__ import annotations

import json
import time
from typing import Any, Dict

from kafka import KafkaConsumer
from loguru import logger

from src.config import settings
from src.service.job_manager import get_job_manager
from src.service.kafka_consumer.handlers import get_message_parser
from src.service.kafka_consumer.processors import get_batch_buffer, get_event_enricher
from src.service.kafka_consumer.publishers import get_result_publisher
from src.service.kafka_consumer.config import get_config_reloader


class OcrConsumer: 
    """Kafka consumer for OCR tag results enrichment (batch-aware)."""

    def __init__(self, redis_client, kafka_config: Dict[str, Any], topic: str):
        self.redis_client = redis_client

        self.kafka_topic = kafka_config.get("topic", settings.kafka_ocr_topic)
        self.kafka_group_id = kafka_config.get("group_id", settings.kafka_ocr_group_id)
        self.kafka_servers = kafka_config.get("servers", settings.kafka_bootstrap_servers.split(","))

        self.kafka_consumer = KafkaConsumer(
            self.kafka_topic,
            bootstrap_servers=self.kafka_servers,
            group_id=self.kafka_group_id,
            auto_offset_reset=kafka_config.get("auto_offset_reset", settings.kafka_auto_offset_reset),
            max_poll_records=kafka_config.get("max_poll_records", settings.kafka_max_poll_records),
            enable_auto_commit=True
        )
        logger.info(
            f"kafka_consumer_init topic={self.kafka_topic} group_id={self.kafka_group_id} "
            f"servers={self.kafka_servers}"
        )

        # Thread control
        self._running = False

        # Components
        self.message_parser = get_message_parser()
        self.batch_buffer = get_batch_buffer()
        self.event_enricher = get_event_enricher()
        self.result_publisher = get_result_publisher()
        self.config_reloader = get_config_reloader()

        # Get job manager
        self.job_manager = get_job_manager()


    def _consume_loop(self) -> None:
        """Consume Kafka stream (bbox-only payload) and buffer into per-zone batches."""
        poll_timeout_ms = 1000

        while self._running:
            try:
                msg_pack = self.kafka_consumer.poll(timeout_ms=poll_timeout_ms)
            except Exception as exc:  # noqa: BLE001
                logger.error(f"kafka_poll_error error={exc}")
                time.sleep(1)
                continue

            current_time = time.time()
            zones_to_process: Dict[str, str] = {}

            for messages in msg_pack.values():
                for message in messages:
                    raw_value = message.value
                    try:
                        raw_text = raw_value.decode("utf-8") if isinstance(raw_value, bytes) else raw_value
                        payload = json.loads(raw_text)
                    except (json.JSONDecodeError, UnicodeDecodeError, TypeError, ValueError) as exc:
                        raw_preview = raw_value[:200] if isinstance(raw_value, bytes) else str(raw_value)[:200]
                        logger.error(f"kafka_message_decode_error: {exc} | raw_value: {raw_preview}")
                        continue

                    if not payload or "ocr_results" not in payload:
                        logger.debug(
                            f"ocr_payload_invalid_format {payload}",
                            reason="missing_ocr_results",
                            payload_keys=list(payload.keys()) if isinstance(payload, dict) else None,
                        )
                        continue

                    if not isinstance(payload.get("ocr_results"), list) or not payload.get("ocr_results"):
                        logger.debug(
                            "ocr_payload_empty_results",
                            payload_keys=list(payload.keys()) if isinstance(payload, dict) else None,
                            camera_id=payload.get("camera_id") if isinstance(payload, dict) else None,
                        )
                        continue

                    first_result = payload["ocr_results"][0]
                    if not isinstance(first_result, dict) or "bbox" not in first_result:
                        logger.error(
                            f"ocr_payload_missing_bbox {payload}",
                            camera_id=payload.get("camera_id") if isinstance(payload, dict) else None,
                            payload_keys=list(payload.keys()) if isinstance(payload, dict) else None,
                        )
                        continue

                    try:
                        # Bbox-based format only - use IOP mapping
                        events = self.message_parser.parse_message(payload)
                    except Exception as exc:  # noqa: BLE001
                        logger.error("ocr_event_parse_failed", error=str(exc), payload_keys=list(payload.keys()) if isinstance(payload, dict) else None)
                        continue

                    if not events:
                        continue

                    # Add events to batch buffer and check for ready batches
                    for event in events:
                        result = self.batch_buffer.add_event(event, current_time)
                        if result:
                            zone_id, trigger = result
                            zones_to_process[zone_id] = trigger

            # Check for timeout-triggered batches
            timeout_zones = self.batch_buffer.get_ready_zones(current_time)
            for zone_id, trigger in timeout_zones.items():
                if zone_id not in zones_to_process:
                    zones_to_process[zone_id] = trigger

            # Process batches for zones that are ready
            for zone_id, trigger in zones_to_process.items():
                self._process_zone_batch(zone_id, trigger)

        # Final flush on shutdown - process all remaining zone buffers
        logger.info("consumer_shutdown_flushing_all_zones")
        self._flush_all_zones(trigger="shutdown")

    def _process_zone_batch(self, zone_id: str, trigger: str) -> None:
        """Process a batch of events for a specific zone."""
        # Take batch from buffer
        batch_events = self.batch_buffer.take_batch(zone_id)

        if not batch_events:
            return

        logger.info(
            f"zone_batch_processing zone_id={zone_id} trigger={trigger} "
            f"batch_size={len(batch_events)}"
        )

        # Get global mappings
        mappings = self.job_manager.get_mappings()
        if not mappings:
            logger.warning(f"no_global_mappings zone_id={zone_id}")
            return

        # Enrich events
        enriched_results = self.event_enricher.enrich_batch(batch_events, mappings)

        # Publish to ThingsBoard
        self.result_publisher.publish_results(enriched_results)

        logger.info(
            f"zone_batch_completed zone_id={zone_id} trigger={trigger} "
            f"processed_events={len(batch_events)}"
        )

    def _flush_all_zones(self, trigger: str) -> None:
        """Flush all remaining zone buffers on shutdown."""
        # Flush all zones from batch buffer
        remaining_batches = self.batch_buffer.flush_all()

        # Process each remaining batch
        for zone_id, batch_events in remaining_batches.items():
            if batch_events:
                logger.info(
                    f"zone_batch_processing zone_id={zone_id} trigger={trigger} "
                    f"batch_size={len(batch_events)}"
                )

                # Get global mappings
                mappings = self.job_manager.get_mappings()
                if not mappings:
                    logger.warning(f"no_global_mappings zone_id={zone_id}")
                    continue

                # Enrich events
                enriched_results = self.event_enricher.enrich_batch(batch_events, mappings)

                # Publish to ThingsBoard
                self.result_publisher.publish_results(enriched_results)

                logger.info(
                    f"zone_batch_completed zone_id={zone_id} trigger={trigger} "
                    f"processed_events={len(batch_events)}"
                )



    def start(self) -> None:
        """Start the Kafka consumer."""
        if self._running:
            logger.warning("ocr_consumer_already_running")
            return

        self._running = True
        logger.info("ocr_consumer_starting")

        # Start config reloader for hot reload triggers
        try:
            self.config_reloader.start()
        except Exception as e:
            logger.error(f"config_reloader_start_failed error={e}")
            # Continue even if config reloader fails - it's not critical

        try:
            self._consume_loop()
        except Exception as e:
            import traceback
            logger.error(f"ocr_consumer_error error={e}")
            logger.error(f"traceback:\n{traceback.format_exc()}")
            raise
        finally:
            self._running = False

    def stop(self) -> None:
        """Stop the Kafka consumer gracefully."""
        if not self._running:
            logger.warning("ocr_consumer_not_running")
            return

        logger.info("ocr_consumer_stopping")
        self._running = False

        # Stop config reloader
        try:
            self.config_reloader.stop()
        except Exception as e:
            logger.error(f"config_reloader_stop_error error={e}")

        # Stop Kafka consumer
        if self.kafka_consumer:
            self.kafka_consumer.close()
            logger.info("kafka_consumer_closed")


if __name__ == "__main__":
    from src.infrastructure.redis import get_redis_client
    
    logger.info("🚀 Starting OCR Consumer Service...")
    
    # Get Redis client
    redis_client = get_redis_client()
    
    # Kafka configuration
    kafka_config = {
        "topic": settings.kafka_ocr_topic,
        "servers": settings.kafka_bootstrap_servers.split(","),
        "group_id": settings.kafka_ocr_group_id,
        "auto_offset_reset": settings.kafka_auto_offset_reset,
        "max_poll_records": settings.kafka_max_poll_records,
    }
    
    # Create and start consumer
    consumer = OcrConsumer(
        redis_client=redis_client,
        kafka_config=kafka_config,
        topic=settings.kafka_ocr_topic
    )
    
    try:
        consumer.start()
    except KeyboardInterrupt:
        logger.info("⚠️ Received shutdown signal")
        consumer.stop()
    except Exception as e:
        logger.error(f"❌ Consumer error: {e}")
        consumer.stop()
        raise
    finally:
        logger.info("✅ OCR Consumer Service stopped")
