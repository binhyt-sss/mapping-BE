from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .ocr_consumer import OcrConsumer
    from .count_consumer import CountConsumer
    from .ps_consumer import PSConsumer

__all__ = ["OcrConsumer", "CountConsumer", "PSConsumer"]


def __getattr__(name: str):
    if name == "OcrConsumer":
        from .ocr_consumer import OcrConsumer
        return OcrConsumer
    if name == "CountConsumer":
        from .count_consumer import CountConsumer
        return CountConsumer
    if name == "PSConsumer":
        from .ps_consumer import PSConsumer
        return PSConsumer
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
