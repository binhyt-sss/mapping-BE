"""Configuration and reload management for Kafka consumers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config_reloader import ConfigReloader
    from .count_config_reloader import CountingConfigReloader
    from .ps_config_reloader import TrackingConfigReloader
    from .camera_config_manager import CameraConfigManager

__all__ = [
    "ConfigReloader",
    "get_config_reloader",
    "CountingConfigReloader",
    "get_count_config_reloader",
    "TrackingConfigReloader",
    "get_tracking_config_reloader",
    "CameraConfigManager",
]


def __getattr__(name: str):
    if name == "ConfigReloader":
        from .config_reloader import ConfigReloader
        return ConfigReloader
    if name == "get_config_reloader":
        from .config_reloader import get_config_reloader
        return get_config_reloader
    if name == "CountingConfigReloader":
        from .count_config_reloader import CountingConfigReloader
        return CountingConfigReloader
    if name == "get_count_config_reloader":
        from .count_config_reloader import get_count_config_reloader
        return get_count_config_reloader
    if name == "TrackingConfigReloader":
        from .ps_config_reloader import TrackingConfigReloader
        return TrackingConfigReloader
    if name == "get_tracking_config_reloader":
        from .ps_config_reloader import get_tracking_config_reloader
        return get_tracking_config_reloader
    if name == "CameraConfigManager":
        from .camera_config_manager import CameraConfigManager
        return CameraConfigManager
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
