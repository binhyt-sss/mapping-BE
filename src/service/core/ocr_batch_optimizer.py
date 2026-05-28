"""OCR Batch Optimizer - Outlier detection and majority voting for batch processing."""
from collections import Counter
from typing import List, Dict, Tuple
from dataclasses import dataclass
from loguru import logger

from src.config.settings import settings


@dataclass
class BatchOptimizationResult:
    """Result of batch optimization with adjusted scores."""
    ocr_code: str
    is_outlier: bool
    frequency: int
    frequency_ratio: float
    score_adjustment: float  # Positive for boost, negative for penalty


class OcrBatchOptimizer:
    """
    Optimizes OCR batch processing using frequency analysis.

    Features:
    - Identifies outliers (codes appearing less than threshold percentage)
    - Applies majority voting boost for frequent codes
    - Penalizes rare codes that might be misreads
    """

    def __init__(
        self,
        outlier_threshold: float | None = None,
        majority_boost: float | None = None,
        outlier_penalty: float | None = None
    ):
        """
        Initialize batch optimizer.

        Args:
            outlier_threshold: Percentage below which a code is considered outlier (default from settings)
            majority_boost: Score boost for majority codes (default from settings)
            outlier_penalty: Score penalty for outliers (default from settings)
        """
        self.outlier_threshold = (
            outlier_threshold if outlier_threshold is not None else settings.ocr_batch_outlier_threshold
        )
        self.majority_boost = (
            majority_boost if majority_boost is not None else settings.ocr_batch_majority_boost
        )
        self.outlier_penalty = (
            outlier_penalty if outlier_penalty is not None else settings.ocr_batch_outlier_penalty
        )

    def analyze_batch(self, ocr_codes: List[str]) -> Dict[str, BatchOptimizationResult]:
        """
        Analyze batch to identify outliers and calculate adjustments.

        Args:
            ocr_codes: List of OCR codes in the batch

        Returns:
            Dict mapping ocr_code -> BatchOptimizationResult
        """
        if not ocr_codes:
            return {}

        total_count = len(ocr_codes)
        frequency_counter = Counter(ocr_codes)

        results = {}
        for ocr_code, frequency in frequency_counter.items():
            frequency_ratio = frequency / total_count

            # Determine if outlier
            is_outlier = frequency_ratio < self.outlier_threshold

            # Calculate score adjustment
            if is_outlier:
                # Penalize rare codes
                score_adjustment = -self.outlier_penalty
            elif frequency_ratio > 0.5:
                # Boost majority codes (>50% frequency)
                score_adjustment = self.majority_boost
            else:
                # No adjustment for normal frequency
                score_adjustment = 0.0

            results[ocr_code] = BatchOptimizationResult(
                ocr_code=ocr_code,
                is_outlier=is_outlier,
                frequency=frequency,
                frequency_ratio=frequency_ratio,
                score_adjustment=score_adjustment
            )

        # Log optimization summary
        outlier_count = sum(1 for r in results.values() if r.is_outlier)
        majority_count = sum(1 for r in results.values() if r.score_adjustment > 0)

        logger.debug(
            f"Batch optimization: {len(ocr_codes)} codes,{len(results)} unique,{outlier_count} outliers,{majority_count} majority "
        )

        return results

    def apply_adjustment(
        self,
        base_score: float,
        ocr_code: str,
        batch_results: Dict[str, BatchOptimizationResult],
        has_exact_match: bool = False
    ) -> Tuple[float, Dict[str, any]]:
        """
        Apply batch optimization adjustment to a base similarity score.

        Args:
            base_score: Original similarity score (0.0 - 1.0)
            ocr_code: The OCR code being scored
            batch_results: Results from analyze_batch()
            has_exact_match: If True, skip outlier penalty (exact matches are safe)

        Returns:
            Tuple of (adjusted_score, metadata_dict)
        """
        if ocr_code not in batch_results:
            return base_score, {"batch_adjustment": 0.0, "reason": "not_in_batch"}

        result = batch_results[ocr_code]

        # Skip penalty if exact match found
        if has_exact_match and result.is_outlier:
            logger.debug(
                f"OCR code '{ocr_code}' is outlier but has exact match"
            )
            return base_score, {
                "batch_adjustment": 0.0,
                "reason": "exact_match_bypass",
                "frequency": result.frequency,
                "frequency_ratio": result.frequency_ratio
            }

        # Apply adjustment (clamp between 0.0 and 1.0)
        adjusted_score = max(0.0, min(1.0, base_score + result.score_adjustment))

        metadata = {
            "batch_adjustment": result.score_adjustment,
            "is_outlier": result.is_outlier,
            "frequency": result.frequency,
            "frequency_ratio": result.frequency_ratio,
            "base_score": base_score,
            "adjusted_score": adjusted_score
        }

        if result.is_outlier:
            logger.warning(
                f"OCR code '{ocr_code}' flagged as outlier "
                f"(frequency: {result.frequency}/{len(batch_results)} = {result.frequency_ratio:.1%}) - "
                f"penalty: {result.score_adjustment:+.2f}"
            )
        elif result.score_adjustment > 0:
            logger.debug(
                f"OCR code '{ocr_code}' is majority "
                f"(frequency: {result.frequency_ratio:.1%}) - "
                f"boost: {result.score_adjustment:+.2f}"
            )

        return adjusted_score, metadata

    def get_metrics(self, batch_results: Dict[str, BatchOptimizationResult]) -> Dict[str, any]:
        """
        Get metrics for monitoring batch optimization performance.

        Returns:
            Dict with metrics (outlier_count, majority_count, etc.)
        """
        if not batch_results:
            return {
                "unique_codes": 0,
                "outlier_count": 0,
                "majority_count": 0,
                "outlier_ratio": 0.0
            }

        outlier_count = sum(1 for r in batch_results.values() if r.is_outlier)
        majority_count = sum(1 for r in batch_results.values() if r.score_adjustment > 0)

        return {
            "unique_codes": len(batch_results),
            "outlier_count": outlier_count,
            "majority_count": majority_count,
            "outlier_ratio": outlier_count / len(batch_results) if batch_results else 0.0
        }
