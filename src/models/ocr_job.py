"""OCR Job related models and data structures."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Dict, Any
from datetime import datetime


@dataclass
class OcrJobConfig:
    """Simplified OCR configuration - global mappings only."""
    mappings: Dict[str, str]  # ocr_code -> FCSerial mapping


@dataclass
class OcrEvent:
    """OCR event from Kafka."""
    camera_id: int
    zone_id: str
    ocr_result: str
    timestamp: str
    confidence: Optional[float] = None
    frame_id: Optional[str] = None


@dataclass
class EnrichedOcrResult:
    """
    Enriched OCR result after similarity matching and batch optimization.

    This is the final output that gets published to ThingsBoard.
    """
    # Original event data
    camera_id: int
    zone_id: str
    ocr_code: str  # Matched OCR code from DB (after fuzzy clustering)
    timestamp: str

    # Enrichment data
    FCSerial: str
    similarity_score: float
    match_type: str  # "exact", "fuzzy", "batch", "none"

    # Optional: Raw OCR input (before matching)
    raw_ocr_code: Optional[str] = None

    # Processing metadata
    frame_id: Optional[str] = None
    ocr_confidence: Optional[float] = None

    # Batch optimization metadata
    batch_adjustment: Optional[float] = None
    is_outlier: Optional[bool] = None
    frequency_in_batch: Optional[int] = None

    # Additional metadata
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for publishing (minimal fields)."""
        return {
            "camera_id": self.camera_id,
            "zone_id": self.zone_id,
            "ocr_code": self.ocr_code,  # Matched code from DB
            "FCSerial": self.FCSerial,
            "similarity_score": self.similarity_score,
            "timestamp": self.timestamp,
        }

    def should_publish(self, min_threshold: float = 0.5) -> bool:
        """Check if this result should be published based on score threshold."""
        return self.similarity_score >= min_threshold
