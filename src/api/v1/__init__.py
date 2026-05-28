"""API v1 - Legacy routes."""
from __future__ import annotations

from .camera_route import router as camera_router
from .working_zone_routes import router as working_zone_router
from .zone_token_routes import router as zone_token_router
from .work_station_routes import router as work_station_router
from .alert_rule_routes import router as alert_rule_router
from .counter_routes import router as counter_router
from .alert_routes import router as alert_router

__all__ = [
    "camera_router",
    "working_zone_router",
    "zone_token_router",
    "work_station_router",
    "alert_rule_router",
    "counter_router",
    "alert_router",
]
