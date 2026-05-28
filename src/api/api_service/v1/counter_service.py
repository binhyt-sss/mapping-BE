from __future__ import annotations

from typing import Dict, List, Optional

from loguru import logger
from sqlalchemy.orm import Session

from src.api.v1.schemas.counter import CounterPayload, CounterResponse
from src.models.working_zone import Working_zone
from src.repository.working_zone_repo import WorkingZoneRepository


COUNTING_ZONE_TYPE = "counting_item"


def list_counters(
    db: Session,
    redis_client,
    camera_id: Optional[int] = None,
) -> List[CounterResponse]:
    repo = WorkingZoneRepository(db)
    zones = repo.get_active_counting_zones()
    if camera_id is not None:
        zones = [zone for zone in zones if zone.camera_id == camera_id]

    counts = _fetch_counts(redis_client, zones)
    return [
        _to_response(zone, counts.get(zone.zone_id, 0))
        for zone in zones
    ]


def get_counter(db: Session, redis_client, zone_id: str) -> CounterResponse:
    zone = _get_counting_zone(db, zone_id)
    count = _get_count(redis_client, zone.zone_id)
    return _to_response(zone, count)


def create_counter(
    db: Session,
    redis_client,
    payload: CounterPayload,
) -> CounterResponse:
    zone = _get_counting_zone(db, payload.zone_id)
    key = _counter_key(payload.zone_id)
    created = bool(redis_client.setnx(key, payload.count))
    if not created:
        raise FileExistsError("counter_exists")
    return _to_response(zone, payload.count)


def update_counter(
    db: Session,
    redis_client,
    zone_id: str,
    payload: CounterPayload,
) -> CounterResponse:
    zone = _get_counting_zone(db, zone_id)
    key = _counter_key(zone_id)
    if not redis_client.exists(key):
        raise LookupError("counter_not_found")
    redis_client.set(key, payload.count)
    return _to_response(zone, payload.count)


def delete_counter(db: Session, redis_client, zone_id: str) -> None:
    _get_counting_zone(db, zone_id)
    deleted = redis_client.delete(_counter_key(zone_id))
    if not deleted:
        raise LookupError("counter_not_found")


def _get_counting_zone(db: Session, zone_id: str) -> Working_zone:
    repo = WorkingZoneRepository(db)
    zone = repo.get_by_zone_id(zone_id)
    if not zone:
        raise LookupError("zone_not_found")
    if zone.zone_type != COUNTING_ZONE_TYPE:
        raise LookupError("zone_not_counting")
    return zone


def _fetch_counts(redis_client, zones: List[Working_zone]) -> Dict[str, int]:
    if not zones:
        return {}

    pipe = redis_client.pipeline()
    for zone in zones:
        pipe.get(_counter_key(zone.zone_id))
    raw_counts = pipe.execute()

    counts: Dict[str, int] = {}
    for zone, raw in zip(zones, raw_counts):
        counts[zone.zone_id] = _parse_count(raw, zone.zone_id)
    return counts


def _get_count(redis_client, zone_id: str) -> int:
    raw = redis_client.get(_counter_key(zone_id))
    return _parse_count(raw, zone_id)


def _parse_count(value: Optional[str], zone_id: str) -> int:
    if value is None:
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        logger.warning("counter_value_invalid", zone_id=zone_id, value=value)
        return 0


def _counter_key(zone_id: str) -> str:
    return f"count:zone:{zone_id}"


def _to_response(zone: Working_zone, count: int) -> CounterResponse:
    return CounterResponse(
        zone_id=zone.zone_id,
        camera_id=zone.camera_id,
        zone_name=zone.zone_name,
        zone_type=zone.zone_type,
        count=count,
    )


__all__ = [
    "list_counters",
    "get_counter",
    "create_counter",
    "update_counter",
    "delete_counter",
]
