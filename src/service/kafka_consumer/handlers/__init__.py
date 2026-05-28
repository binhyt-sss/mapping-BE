"""Kafka message handlers for consumers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .message_parser import MessageParser
    from .tracking_parser import TrackingMessageParser

__all__ = [
    "MessageParser",
    "get_message_parser",
    "TrackingMessageParser",
    "get_tracking_parser",
]


def __getattr__(name: str):
    if name == "MessageParser":
        from .message_parser import MessageParser
        return MessageParser
    if name == "get_message_parser":
        from .message_parser import get_message_parser
        return get_message_parser
    if name == "TrackingMessageParser":
        from .tracking_parser import TrackingMessageParser
        return TrackingMessageParser
    if name == "get_tracking_parser":
        from .tracking_parser import get_tracking_parser
        return get_tracking_parser
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
