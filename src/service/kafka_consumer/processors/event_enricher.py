"""Event enricher for OCR batch processing."""

from __future__ import annotations

from typing import Dict, List, Optional

from loguru import logger

from src.models import EnrichedOcrResult, OcrEvent
from src.service.core import OcrSimilarityService


class EventEnricher:
    """Enrich OCR events with similarity matching and frequency analysis."""

    def __init__(self, similarity_service: OcrSimilarityService):
        """
        Initialize event enricher.

        Args:
            similarity_service: Similarity service for batch matching
        """
        self.similarity_service = similarity_service

    def enrich_batch(
        self,
        events: List[OcrEvent],
        mappings: Dict[str, str]
    ) -> List[EnrichedOcrResult]:
        """
        Enrich batch with fuzzy clustering + frequency analysis.

        Args:
            events: List of OCR events
            mappings: OCR code to FCSerial mappings

        Returns:
            List with single best enriched result (or empty if no matches)
        """
        enriched_results = []

        if not events:
            return enriched_results

        if not mappings:
            return enriched_results

        # Extract OCR codes and confidences from events
        ocr_codes = [e.ocr_result for e in events]
        confidences = [e.confidence if e.confidence is not None else 0.5 for e in events]

        # Batch matching with fuzzy clustering + frequency analysis (integrated)
        match_results = self.similarity_service.match_batch(
            ocr_codes=ocr_codes,
            confidences=confidences,
            mappings=mappings
        )

        # Find best match across all events
        best_result = self._select_best_match(events, match_results)

        if best_result is not None:
            enriched_results.append(best_result)

        return enriched_results

    def _select_best_match(
        self,
        events: List[OcrEvent],
        match_results: dict
    ) -> Optional[EnrichedOcrResult]:
        """
        Select best match from batch results.

        Args:
            events: List of OCR events
            match_results: Match results from similarity service

        Returns:
            Best enriched result or None
        """
        best_result: Optional[EnrichedOcrResult] = None
        best_score = -1.0
        best_confidence = -1.0

        for event in events:
            raw_code = event.ocr_result
            match = match_results.get(raw_code)

            if not match:
                # Shouldn't happen, but handle gracefully
                logger.warning(f"no_match_result_for_code ocr_code={raw_code} zone_id={event.zone_id}")
                continue

            # Skip empty/none matches early
            if match.similarity_score <= 0.0 and match.match_type == "none":
                continue

            # Extract batch metadata
            batch_meta = match.metadata or {}
            frequency_multiplier = batch_meta.get("frequency_multiplier", 1.0)
            batch_adjustment = frequency_multiplier - 1.0  # Convert to adjustment value

            enriched_result = EnrichedOcrResult(
                camera_id=event.camera_id,
                zone_id=event.zone_id,
                ocr_code=match.matched_code,  # Use matched code from DB
                raw_ocr_code=event.ocr_result,  # Keep original OCR input for debugging
                FCSerial=match.FCSerial,
                timestamp=event.timestamp,
                similarity_score=match.similarity_score,
                match_type=match.match_type,
                frame_id=event.frame_id,
                ocr_confidence=event.confidence,
                batch_adjustment=batch_adjustment,
                is_outlier=batch_meta.get("is_outlier"),
                frequency_in_batch=batch_meta.get("frequency"),
                metadata=batch_meta,
            )

            confidence = event.confidence if event.confidence is not None else 0.0
            if match.similarity_score > best_score or (match.similarity_score == best_score and confidence > best_confidence):
                best_result = enriched_result
                best_score = match.similarity_score
                best_confidence = confidence

        return best_result


# Singleton instance
_event_enricher: Optional[EventEnricher] = None


def get_event_enricher() -> EventEnricher:
    """
    Get or create EventEnricher singleton.

    Returns:
        EventEnricher instance
    """
    global _event_enricher
    if _event_enricher is None:
        similarity_service = OcrSimilarityService()
        _event_enricher = EventEnricher(similarity_service)
    return _event_enricher
