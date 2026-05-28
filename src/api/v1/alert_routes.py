from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from loguru import logger
from redis.exceptions import RedisError
from sqlalchemy.orm import Session

from src.api.dependencies import get_db, get_redis
from src.api.v1.schemas.alert_config import AlertConfigPayload, AlertConfigResponse
from src.api.api_service.v1 import alert_config_service
from src.service.kafka_consumer.publishers.alert_event_publisher import AlertEventPublisher
from src.service.kafka_consumer.processors.alert_tracker import AlertTracker


router = APIRouter(tags=["Alerts"])


@router.get("/zones/{zone_id}/alert-config", response_model=AlertConfigResponse)
def get_alert_config(
    zone_id: str,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    try:
        cfg = alert_config_service.get_alert_config(db, redis_client, zone_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone '{zone_id}' not found",
        ) from exc

    if cfg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert config for zone '{zone_id}' not found",
        )
    return cfg


@router.put("/zones/{zone_id}/alert-config", response_model=AlertConfigResponse)
def upsert_alert_config(
    zone_id: str,
    payload: AlertConfigPayload,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    try:
        return alert_config_service.upsert_alert_config(db, redis_client, zone_id, payload)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone '{zone_id}' not found",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save alert config",
        ) from exc


@router.delete("/zones/{zone_id}/alert-config", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert_config(
    zone_id: str,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    try:
        deleted = alert_config_service.delete_alert_config(db, redis_client, zone_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone '{zone_id}' not found",
        ) from exc

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert config for zone '{zone_id}' not found",
        )


@router.get("/alerts/active")
def list_active_alerts(redis_client=Depends(get_redis)) -> List[Dict[str, Any]]:
    try:
        raw = redis_client.hgetall(AlertEventPublisher.ACTIVE_ALERTS_HASH)
    except RedisError as exc:
        logger.error("alert_active_read_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve active alerts",
        ) from exc

    alerts: List[Dict[str, Any]] = []
    for _, value in raw.items():
        try:
            if isinstance(value, bytes):
                value = value.decode("utf-8")
            alerts.append(json.loads(value))
        except (TypeError, ValueError):
            continue
    return alerts


@router.get("/alerts/history")
def list_alert_history(limit: int = 100, redis_client=Depends(get_redis)) -> List[Dict[str, Any]]:
    try:
        raw = redis_client.zrevrange(AlertEventPublisher.HISTORY_SORTED_SET, 0, max(limit - 1, 0))
    except RedisError as exc:
        logger.error("alert_history_read_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve alert history",
        ) from exc

    history: List[Dict[str, Any]] = []
    for value in raw:
        try:
            if isinstance(value, bytes):
                value = value.decode("utf-8")
            history.append(json.loads(value))
        except (TypeError, ValueError):
            continue
    return history


@router.get("/alerts/stats")
def alert_stats(redis_client=Depends(get_redis)) -> Dict[str, Any]:
    try:
        active_count = redis_client.hlen(AlertEventPublisher.ACTIVE_ALERTS_HASH)
        history_count = redis_client.zcard(AlertEventPublisher.HISTORY_SORTED_SET)
    except RedisError as exc:
        logger.error("alert_stats_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve alert stats",
        ) from exc
    return {
        "active": active_count,
        "history": history_count,
    }


@router.get("/alerts/stream")
async def stream_alerts(request: Request, redis_client=Depends(get_redis)):
    pubsub = redis_client.pubsub(ignore_subscribe_messages=True)
    pubsub.subscribe(AlertEventPublisher.PUBSUB_CHANNEL)

    async def event_stream():
        try:
            while True:
                if await request.is_disconnected():
                    break
                message = pubsub.get_message(timeout=1.0)
                if message and message.get("type") == "message":
                    data = message.get("data", "")
                    if isinstance(data, bytes):
                        data = data.decode("utf-8")
                    yield f"data: {data}\n\n"
                await asyncio.sleep(0.1)
        finally:
            try:
                pubsub.unsubscribe()
                pubsub.close()
            except Exception:
                pass

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


ALERT_CLEAR_CHANNEL = "alert_clear"


@router.delete("/alerts/active", status_code=status.HTTP_200_OK)
def clear_all_active_alerts(redis_client=Depends(get_redis)) -> Dict[str, Any]:
    """Clear all active alerts and their tracking state."""
    publisher = AlertEventPublisher(redis_client)
    tracker = AlertTracker(redis_client)

    # Get all active alert zone_ids before clearing
    try:
        active_alerts = redis_client.hgetall(AlertEventPublisher.ACTIVE_ALERTS_HASH)
        zone_ids = list(active_alerts.keys())
    except RedisError as exc:
        logger.error("alert_clear_read_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not read active alerts",
        ) from exc

    # Clear tracking state for each zone
    cleared_zones = []
    for zone_id in zone_ids:
        if isinstance(zone_id, bytes):
            zone_id = zone_id.decode("utf-8")
        tracker._cleanup_state(zone_id)
        cleared_zones.append(zone_id)

    # Clear all active alerts
    count = publisher.clear_active_alerts()

    # Notify consumers to clear their in-memory cache
    try:
        redis_client.publish(ALERT_CLEAR_CHANNEL, json.dumps({"clear_all": True}))
    except RedisError as exc:
        logger.warning("alert_clear_notify_failed", error=str(exc))

    logger.info("alerts_cleared_all", count=count, zones=cleared_zones)
    return {
        "cleared_count": count,
        "cleared_zones": cleared_zones,
    }


@router.delete("/alerts/active/{zone_id}", status_code=status.HTTP_200_OK)
def clear_zone_alert(zone_id: str, redis_client=Depends(get_redis)) -> Dict[str, Any]:
    """Clear active alert and tracking state for a specific zone."""
    tracker = AlertTracker(redis_client)

    # Clear tracking state
    tracker._cleanup_state(zone_id)

    # Remove from active alerts
    try:
        removed = redis_client.hdel(AlertEventPublisher.ACTIVE_ALERTS_HASH, zone_id)
    except RedisError as exc:
        logger.error("alert_clear_failed", error=str(exc), zone_id=zone_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not clear alert",
        ) from exc

    # Notify consumers to clear their in-memory cache for this zone
    try:
        redis_client.publish(ALERT_CLEAR_CHANNEL, json.dumps({"zone_id": zone_id}))
    except RedisError as exc:
        logger.warning("alert_clear_notify_failed", error=str(exc), zone_id=zone_id)

    logger.info("alert_cleared", zone_id=zone_id, removed=bool(removed))
    return {
        "zone_id": zone_id,
        "cleared": bool(removed),
        "state_reset": True,
    }


@router.delete("/alerts/history", status_code=status.HTTP_200_OK)
def cleanup_alert_history(days: int = 7, redis_client=Depends(get_redis)) -> Dict[str, Any]:
    """Remove alert history older than specified days."""
    publisher = AlertEventPublisher(redis_client)
    removed = publisher.cleanup_history(days=days)

    return {
        "removed_count": removed,
        "older_than_days": days,
    }
