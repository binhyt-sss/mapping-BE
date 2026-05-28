"""Processors for Kafka consumers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .batch_buffer import BatchBuffer
    from .event_enricher import EventEnricher
    from .count_state import CountStateManager
    from .alert_tracker import AlertConfig, AlertEvent, AlertTracker

__all__ = [
    "BatchBuffer",
    "get_batch_buffer",
    "EventEnricher",
    "get_event_enricher",
    "CountStateManager",
    "get_count_state_manager",
    "AlertConfig",
    "AlertEvent",
    "AlertTracker",
]


def __getattr__(name: str):
    if name == "BatchBuffer":
        from .batch_buffer import BatchBuffer
        return BatchBuffer
    if name == "get_batch_buffer":
        from .batch_buffer import get_batch_buffer
        return get_batch_buffer
    if name == "EventEnricher":
        from .event_enricher import EventEnricher
        return EventEnricher
    if name == "get_event_enricher":
        from .event_enricher import get_event_enricher
        return get_event_enricher
    if name == "CountStateManager":
        from .count_state import CountStateManager
        return CountStateManager
    if name == "get_count_state_manager":
        from .count_state import get_count_state_manager
        return get_count_state_manager
    if name == "AlertConfig":
        from .alert_tracker import AlertConfig
        return AlertConfig
    if name == "AlertEvent":
        from .alert_tracker import AlertEvent
        return AlertEvent
    if name == "AlertTracker":
        from .alert_tracker import AlertTracker
        return AlertTracker
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
