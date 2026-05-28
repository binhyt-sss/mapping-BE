"""CV service helper routes (v2)."""
from __future__ import annotations

from typing import Any, Dict, List

import requests
from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.api.dependencies import get_db
from src.config.settings import settings
from src.repository.camera_repo import CameraRepository

router = APIRouter(tags=["CV Service"])


class CameraId(BaseModel):
    camera_id: int


class CameraURLResponse(BaseModel):
    camera_url: str
    cv_service_url: str | None = Field(
        default=None,
        description="Base URL of CV service (from env CV_SERVICE_URL)",
        example="http://localhost:8003",
    )


class CameraURLRequest(BaseModel):
    """Request camera URLs and start CV processing."""

    stream_urls: List[CameraId] = Field(
        ...,
        description="List of camera IDs to get URLs for",
        examples=[[{"camera_id": 1}, {"camera_id": 2}]],
    )
    conf_thresh: float = Field(
        0.5,
        description="Confidence threshold (default 0.5)",
        example=0.7,
    )
    track_thresh: float = Field(
        0.5,
        description="Tracking threshold (default 0.5)",
        example=0.6,
    )
    max_frames: int = Field(
        -1,
        description="Maximum frames to process (-1 for unlimited, default -1)",
    )
    enable_livestream: bool = Field(
        False,
        description="Whether to enable live stream to take frames",
    )


def _is_valid_stream_url(url: str) -> bool:
    """Basic sanity check for stream URL scheme."""
    if not url:
        return False
    allowed_prefixes = ("udp://", "rtsp://", "http://", "https://", "srt://")
    return any(url.startswith(prefix) for prefix in allowed_prefixes)


@router.post("/start-service-ps")
def start_ps_service(payload: CameraURLRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Resolve camera URLs, then call CV service /detect/multi with validated streams.
    """
    if not settings.cv_service_url:
        raise HTTPException(status_code=500, detail="CV_SERVICE_URL not configured")

    repo = CameraRepository(db)
    stream_urls: List[str] = []
    url_map: Dict[int, CameraURLResponse] = {}

    for item in payload.stream_urls:
        camera = repo.get_by_id(item.camera_id)
        if not camera or not camera.camera_url:
            raise HTTPException(
                status_code=404,
                detail=f"Camera {item.camera_id} not found or missing url",
            )
        if not _is_valid_stream_url(camera.camera_url):
            logger.warning(
                "cv_service_invalid_stream_url",
                camera_id=camera.camera_id,
                url=camera.camera_url,
            )
            continue
        url_map[camera.camera_id] = CameraURLResponse(
            camera_url=camera.camera_url,
            cv_service_url=settings.cv_service_url,
        )
        stream_urls.append(camera.camera_url)

    if not stream_urls:
        raise HTTPException(status_code=400, detail="No valid stream URLs found")

    cv_endpoint = f"{settings.cv_service_url.rstrip('/')}/detect/multi"
    form_data = {
        "stream_urls": ",".join(stream_urls),
        "conf_thresh": payload.conf_thresh,
        "track_thresh": payload.track_thresh,
        "max_frames": payload.max_frames,
        "enable_livestream": str(payload.enable_livestream).lower(),
    }

    try:
        resp = requests.post(cv_endpoint, data=form_data, timeout=30)
        resp.raise_for_status()
        try:
            body: Any = resp.json()
        except Exception:
            body = resp.text
    except requests.RequestException as exc:
        logger.error("cv_service_request_failed", error=str(exc), endpoint=cv_endpoint)
        raise HTTPException(status_code=502, detail=f"CV service call failed: {exc}")

    return {
        "cv_service_url": settings.cv_service_url,
        "cv_endpoint": cv_endpoint,
        "stream_urls": url_map,
        "cv_response": body,
    }

@router.post("/cancel-all-jobs")
def cancel_all_jobs() -> Dict[str, Any]:
    """Cancel all jobs running in CV service."""
    if not settings.cv_service_url:
        raise HTTPException(status_code=500, detail="CV_SERVICE_URL not configured")

    endpoint = f"{settings.cv_service_url.rstrip('/')}/cancel-all-jobs"
    try:
        resp = requests.post(endpoint, timeout=10)
        resp.raise_for_status()
        try:
            body: Any = resp.json()
        except Exception:
            body = resp.text
    except requests.RequestException as exc:
        logger.error("cv_service_cancel_jobs_failed", error=str(exc), endpoint=endpoint)
        raise HTTPException(status_code=502, detail=f"CV service cancel jobs failed: {exc}")

    return {
        "cv_service_url": settings.cv_service_url,
        "cv_endpoint": endpoint,
        "cv_response": body,
    }
