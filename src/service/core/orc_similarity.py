"""OCR Similarity Service - Fuzzy matching with batch context for OCR code to FC serial mapping."""
from typing import List, Dict, Tuple
from dataclasses import dataclass
from loguru import logger

from rapidfuzz import fuzz, process

from src.config.settings import settings


@dataclass
class SimilarityMatch:
    """Result of similarity matching."""
    ocr_code: str  # Original OCR code from input
    matched_code: str  # Best matching code from mappings (may differ from ocr_code if fuzzy/clustered)
    FCSerial: str  # Final FCSerial mapped from matched_code
    similarity_score: float  # Final score (always clamped to [0, 1])
    match_type: str  # "exact", "fuzzy", "batch", "none"
    metadata: Dict[str, any]


class OcrSimilarityService:
    """
    OCR code similarity matching with batch context:

    1. Fuzzy clustering (group similar OCR codes together)
    2. Frequency analysis (detect majority vs outliers in batch)
    3. Confidence weighting (trust high-confidence OCR more)
    4. Exact lookup (map best cluster representative to FCSerial)

    Strategy:
    - Process entire batch at once for context-aware matching
    - Select best scoring result per zone based on fuzzy+frequency+confidence
    - Publish if best_score >= min_threshold (default 0.5)
    - Discard if best_score < min_threshold (noise filtering)
    """

    def __init__(
        self,
        min_score_threshold: float | None = None,
        fuzzy_similarity_threshold: float | None = None
    ):
        """
        Initialize similarity service.

        Args:
            min_score_threshold: Minimum score to publish (default from settings)
            fuzzy_similarity_threshold: Minimum fuzzy similarity to cluster codes (default 0.8 or settings override)
        """
        self.min_score_threshold = (
            min_score_threshold if min_score_threshold is not None else settings.ocr_min_score_threshold
        )
        self.fuzzy_similarity_threshold = (
            fuzzy_similarity_threshold if fuzzy_similarity_threshold is not None else 0.8
        )

    def _fuzzy_match(self, ocr_code: str, mappings: Dict[str, str]) -> SimilarityMatch:
        """
        Use fuzzy string matching (Levenshtein) to find best match.
        Falls back to simple difflib if rapidfuzz not available.
        """
        # Use RapidFuzz for fast fuzzy matching
        corpus_codes = list(mappings.keys())

        # Use ratio (Levenshtein distance-based)
        matches = process.extract(
            ocr_code,
            corpus_codes,
            scorer=fuzz.ratio,
            limit=1
        )

        if not matches:
            return self._create_no_match_result(ocr_code)

        best_code, best_score, _ = matches[0]
        normalized_score = best_score / 100.0  # RapidFuzz returns 0-100

        return SimilarityMatch(
            ocr_code=ocr_code,
            matched_code=best_code,
            FCSerial=mappings[best_code],
            similarity_score=normalized_score,
            match_type="fuzzy",
            metadata={
                "levenshtein_score": best_score,
                "candidates_count": len(corpus_codes)
            }
        )

    def _create_no_match_result(self, ocr_code: str) -> SimilarityMatch:
        """Create result for no match found."""
        return SimilarityMatch(
            ocr_code=ocr_code,
            matched_code="",
            FCSerial="",
            similarity_score=0.0,
            match_type="none",
            metadata={"reason": "no_mappings_available"}
        )

    def _fuzzy_cluster(
        self,
        ocr_codes: List[str],
        confidences: List[float]
    ) -> Dict[str, List[Tuple[str, float]]]:
        """
        Cluster similar OCR codes using fuzzy matching.

        Args:
            ocr_codes: List of OCR codes to cluster (with duplicates)
            confidences: Corresponding confidence scores

        Returns:
            Dict mapping representative_code -> [(code, confidence), ...]
            Each cluster contains ALL instances including duplicates
        """
        if not ocr_codes:
            return {}

        # Build clusters: {representative_code: [(code, confidence), ...]}
        clusters: Dict[str, List[Tuple[str, float]]] = {}
        code_to_rep: Dict[str, str] = {}  # Unique code -> representative (for fuzzy matching)

        # Sort by confidence (process high-confidence codes first as cluster centers)
        sorted_items = sorted(
            zip(ocr_codes, confidences),
            key=lambda x: x[1],
            reverse=True
        )

        for code, conf in sorted_items:
            # Check if this exact code already has a representative assigned
            if code in code_to_rep:
                # Add this instance to the existing cluster
                rep_code = code_to_rep[code]
                clusters[rep_code].append((code, conf))
                continue

            # Try to find existing cluster with high similarity
            best_cluster_rep = None
            best_similarity = 0.0

            for rep_code in clusters.keys():
                similarity = fuzz.ratio(code, rep_code) / 100.0
                if similarity >= self.fuzzy_similarity_threshold and similarity > best_similarity:
                    best_similarity = similarity
                    best_cluster_rep = rep_code

            if best_cluster_rep:
                # Add to existing cluster
                clusters[best_cluster_rep].append((code, conf))
                code_to_rep[code] = best_cluster_rep
            else:
                # Create new cluster with this code as representative
                clusters[code] = [(code, conf)]
                code_to_rep[code] = code

        return clusters

    def match_batch(
        self,
        ocr_codes: List[str],
        confidences: List[float],
        mappings: Dict[str, str]
    ) -> Dict[str, SimilarityMatch]:
        """
        Match entire batch with fuzzy clustering + frequency analysis.

        This is the recommended method for batch processing.

        Args:
            ocr_codes: List of OCR codes in the batch (raw codes without prefix)
            confidences: Corresponding OCR confidence scores (0-1)
            mappings: Dict of {ocr_code: FCSerial} with "OCR-" prefix keys

        Returns:
            Dict mapping ocr_code -> SimilarityMatch for each input code
        """
        if not ocr_codes:
            return {}

        if not mappings:
            # No mappings available - return no-match for all
            return {
                code: self._create_no_match_result(code)
                for code in ocr_codes
            }

        # 1. Fuzzy clustering: Group similar codes (using raw codes)
        # This selects the best code from batch based on similarity + frequency
        clusters = self._fuzzy_cluster(ocr_codes, confidences)

        # 2. Frequency + Confidence analysis per cluster
        cluster_scores: Dict[str, Tuple[str, str, float, str, Dict]] = {}  # rep_code -> (matched_code, fcserial, score, match_type, metadata)

        for rep_code, members in clusters.items():
            # Frequency in batch
            frequency = len(members)
            total_codes = len(ocr_codes)
            frequency_ratio = frequency / total_codes

            # Average confidence for this cluster
            avg_confidence = sum(conf for _, conf in members) / len(members)

            # Add "OCR-" prefix to selected code for lookup
            prefixed_code = f"OCR-{rep_code}"

            # Lookup in mappings (EXACT match only - no fuzzy with mappings!)
            if prefixed_code in mappings:
                matched_code = prefixed_code
                fcserial = mappings[prefixed_code]
                base_score = 1.0
                match_type = "exact"
            else:
                # No exact match found - skip this cluster
                matched_code = ""
                fcserial = ""
                base_score = 0.0
                match_type = "none"

            # Apply frequency boost/penalty
            if frequency_ratio >= 0.5:
                # Majority code (>50%) - boost
                frequency_multiplier = 1.0 + settings.ocr_batch_majority_boost
                is_outlier = False
            elif frequency_ratio < settings.ocr_batch_outlier_threshold:
                # Outlier code (<20%) - penalty
                frequency_multiplier = 1.0 - settings.ocr_batch_outlier_penalty
                is_outlier = True
            else:
                # Normal frequency
                frequency_multiplier = 1.0
                is_outlier = False

            # Final score = base_score × confidence × frequency_multiplier (clamped to [0, 1])
            final_score = min(1.0, base_score * avg_confidence * frequency_multiplier)

            metadata = {
                "frequency": frequency,
                "frequency_ratio": frequency_ratio,
                "avg_confidence": avg_confidence,
                "is_outlier": is_outlier,
                "frequency_multiplier": frequency_multiplier,
                "base_score": base_score,
                "cluster_size": len(members)
            }

            cluster_scores[rep_code] = (matched_code, fcserial, final_score, match_type, metadata)

        # 3. Map each input code to its cluster's result
        results: Dict[str, SimilarityMatch] = {}

        for code, conf in zip(ocr_codes, confidences):
            # Find which cluster this code belongs to
            rep_code = None
            for rep, members in clusters.items():
                if any(c == code for c, _ in members):
                    rep_code = rep
                    break

            if rep_code and rep_code in cluster_scores:
                matched_code, fcserial, score, match_type, metadata = cluster_scores[rep_code]
                results[code] = SimilarityMatch(
                    ocr_code=code,
                    matched_code=matched_code,
                    FCSerial=fcserial,
                    similarity_score=score,
                    match_type="batch",  # Mark as batch-processed
                    metadata=metadata
                )
            else:
                # Fallback: no cluster found (shouldn't happen)
                results[code] = self._create_no_match_result(code)

        return results

    def should_publish(self, match: SimilarityMatch) -> bool:
        """Check if match score meets minimum threshold for publishing."""
        return match.similarity_score >= self.min_score_threshold
