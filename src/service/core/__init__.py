from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .orc_similarity import OcrSimilarityService
    from .ocr_batch_optimizer import OcrBatchOptimizer

__all__ = [
    "OcrSimilarityService",
    "OcrBatchOptimizer",
]


def __getattr__(name: str):
    if name == "OcrSimilarityService":
        from .orc_similarity import OcrSimilarityService
        return OcrSimilarityService
    if name == "OcrBatchOptimizer":
        from .ocr_batch_optimizer import OcrBatchOptimizer
        return OcrBatchOptimizer
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
