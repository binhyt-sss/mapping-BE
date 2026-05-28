from __future__ import annotations

import argparse
import json
import os
import time
from copy import deepcopy
from datetime import datetime, timezone

from kafka import KafkaProducer


DEFAULT_PAYLOAD = {
    "camera_id": "1",
    "timestamp": "2026-01-05T03:23:55.536660",
    "ocr_results": [
        {
            "bbox": [
                [184.15056942215028, 399.9506296842794],
                [165.82506454800426, 354.4624348299257],
                [182.4459929005551, 347.4806914445404],
                [200.77149777470112, 392.96888629889406],
            ],
            "text": "0009",
            "confidence": 0.9968171715736389,
        }
    ],
    "total_count": 1,
}


def _load_payload(payload_file: str | None) -> dict:
    if not payload_file:
        return deepcopy(DEFAULT_PAYLOAD)
    with open(payload_file, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser(description="Kafka stress test for OCR payloads.")
    parser.add_argument("--bootstrap", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"))
    parser.add_argument("--topic", default=os.getenv("KAFKA_OCR_TOPIC", "ocr_tag_results"))
    parser.add_argument("--rate", type=float, default=10.0, help="Messages per second.")
    parser.add_argument("--duration", type=float, default=10.0, help="Duration in seconds.")
    parser.add_argument("--count", type=int, default=0, help="Total messages to send (overrides duration).")
    parser.add_argument("--payload-file", default="", help="Path to JSON payload file.")
    parser.add_argument("--camera-id", default="", help="Override camera_id.")
    parser.add_argument("--text", default="", help="Override ocr_results[0].text.")
    parser.add_argument("--confidence", type=float, default=-1.0, help="Override ocr_results[0].confidence.")
    parser.add_argument("--static-timestamp", action="store_true", help="Keep timestamp from payload.")
    parser.add_argument("--report-every", type=int, default=100, help="Print every N messages.")
    args = parser.parse_args()

    if args.rate <= 0:
        raise SystemExit("rate must be > 0")
    if args.count < 0:
        raise SystemExit("count must be >= 0")
    if args.duration <= 0 and args.count == 0:
        raise SystemExit("duration must be > 0 when count is 0")

    producer = KafkaProducer(bootstrap_servers=args.bootstrap.split(","))
    payload_template = _load_payload(args.payload_file or None)

    if args.camera_id:
        payload_template["camera_id"] = args.camera_id
    if args.text:
        payload_template.setdefault("ocr_results", [{}])
        payload_template["ocr_results"][0]["text"] = args.text
    if args.confidence >= 0:
        payload_template.setdefault("ocr_results", [{}])
        payload_template["ocr_results"][0]["confidence"] = args.confidence

    interval = 1.0 / args.rate
    start = time.perf_counter()
    next_send = start
    sent = 0

    def should_continue() -> bool:
        if args.count:
            return sent < args.count
        return (time.perf_counter() - start) < args.duration

    try:
        while should_continue():
            now = time.perf_counter()
            if now < next_send:
                time.sleep(min(0.01, next_send - now))
                continue

            payload = deepcopy(payload_template)
            if not args.static_timestamp:
                payload["timestamp"] = _now_iso()
            payload_bytes = json.dumps(payload).encode("utf-8")
            producer.send(args.topic, payload_bytes)
            sent += 1

            if args.report_every and sent % args.report_every == 0:
                elapsed = time.perf_counter() - start
                rate = sent / elapsed if elapsed > 0 else 0.0
                print(f"sent={sent} elapsed_s={elapsed:.2f} rate={rate:.2f} msg/s")

            next_send += interval
    except KeyboardInterrupt:
        pass
    finally:
        producer.flush()
        producer.close()

    elapsed = time.perf_counter() - start
    final_rate = sent / elapsed if elapsed > 0 else 0.0
    print(f"done sent={sent} elapsed_s={elapsed:.2f} rate={final_rate:.2f} msg/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
