from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Sequence, Tuple
import math
import numpy as np
from loguru import logger

from src.models import Working_zone
from src.utils.uc_mask_generator import generate_mask_from_zone
from src.config import settings
from src.service.core.iob_caculator import compute_iob_for_mask


LOG = logger.bind(component="zone_mapper")


@dataclass(frozen=True)
class ZoneMask:
    zone_id: str
    camera_id: int
    mask: np.ndarray
    area: float


class ZoneMaskManager:
    def __init__(self) -> None:
        self._masks: Dict[str, ZoneMask] = {}
        self._by_camera: Dict[int, Set[str]] = {}

    @staticmethod
    def _build_zone_mask(zone: Working_zone) -> ZoneMask:
        # Validate zone has required fields
        if not hasattr(zone, 'camera_id') or zone.camera_id is None:
            raise ValueError(f"Zone {zone.zone_id} missing camera_id")

        max_x = max(zone.x1 or 0, zone.x2 or 0, zone.x3 or 0, zone.x4 or 0)
        max_y = max(zone.y1 or 0, zone.y2 or 0, zone.y3 or 0, zone.y4 or 0)
        canvas_wh = (max_x + 1, max_y + 1)
        mask, area = generate_mask_from_zone(zone, canvas_wh)
        return ZoneMask(zone.zone_id, zone.camera_id, mask, area)

    def load_all(self, zones: List[Working_zone]) -> None:
        self._masks.clear()
        self._by_camera.clear()
        for zone in zones:
            try:
                zm = self._build_zone_mask(zone)
                self._masks[zm.zone_id] = zm
                self._by_camera.setdefault(zm.camera_id, set()).add(zm.zone_id)
            except ValueError as e:
                # Skip zones with missing camera_id
                LOG.warning(
                    "zone_missing_camera_id",
                    zone_id=getattr(zone, "zone_id", None),
                    error=str(e),
                )
                continue

    def upsert_zone(self, zone: Working_zone) -> None:
        try:
            zm = self._build_zone_mask(zone)
        except ValueError:
            # Skip zone with missing camera_id
            return

        # if zone existed, remove old camera index if changed
        old = self._masks.get(zm.zone_id)
        if old is not None and old.camera_id != zm.camera_id:
            s = self._by_camera.get(old.camera_id)
            if s:
                s.discard(old.zone_id)
                if not s:
                    self._by_camera.pop(old.camera_id, None)

        self._masks[zm.zone_id] = zm
        self._by_camera.setdefault(zm.camera_id, set()).add(zm.zone_id)

    def remove_zone(self, zone_id: str) -> None:
        old = self._masks.pop(zone_id, None)
        if old is None:
            return
        s = self._by_camera.get(old.camera_id)
        if s:
            s.discard(zone_id)
            if not s:
                self._by_camera.pop(old.camera_id, None)

    def get_masks_for_camera(self, camera_id: int) -> List[ZoneMask]:
        zone_ids = self._by_camera.get(camera_id)
        if not zone_ids:
            return []
        return [self._masks[zid] for zid in zone_ids]

    def get_zone_mask(self, zone_id: str) -> Optional[ZoneMask]:
        return self._masks.get(zone_id)

    @staticmethod
    def _normalize_bbox(bbox: Sequence) -> List[List[float]]:
        """Normalize bbox to nested format [[x1,y1], [x2,y2], [x3,y3], [x4,y4]].

        Handles both formats:
        - Flat array: [x1, y1, x2, y2, x3, y3, x4, y4] (8 elements)
        - Nested array: [[x1,y1], [x2,y2], [x3,y3], [x4,y4]] (4 points)
        """
        if len(bbox) == 8 and all(isinstance(v, (int, float)) for v in bbox):
            # Flat array format: [x1, y1, x2, y2, x3, y3, x4, y4]
            return [[bbox[i], bbox[i + 1]] for i in range(0, 8, 2)]
        # Already nested format
        return list(bbox)

    @staticmethod
    def _bbox_to_rectangle(bbox_coords: Sequence[Sequence[float]]) -> Tuple[int, int, int, int]:
        """Convert bbox coordinates to rectangle format (x1, y1, x2, y2).

        Uses floor for min and ceil for max to ensure the rectangle fully covers
        the original bounding box without missing any pixels.
        """
        xs = [pt[0] for pt in bbox_coords]
        ys = [pt[1] for pt in bbox_coords]
        # floor for min (expand left/up), ceil for max (expand right/down)
        return math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))

    @staticmethod
    def _compute_iop_for_zone(zone_mask: ZoneMask, bbox_rect: Tuple[int, int, int, int]) -> float:
        """
        Compute Intersection over Polygon (IoP) ratio for a bbox and zone mask.

        Args:
            zone_mask: Zone mask with mask array and area
            bbox_rect: Bounding box as (x1, y1, x2, y2)

        Returns:
            IoP ratio (intersection_area / zone_area)
        """
        x1, y1, x2, y2 = bbox_rect
        rect_mask = np.zeros_like(zone_mask.mask, dtype=np.uint8)
        rect_mask[y1:y2, x1:x2] = 1
        intersection = np.logical_and(zone_mask.mask, rect_mask)
        inter_area = float(np.count_nonzero(intersection))
        if zone_mask.area == 0:
            return 0.0
        return inter_area / zone_mask.area

    @staticmethod
    def _bbox_center(bbox_rect: Tuple[int, int, int, int]) -> Tuple[int, int]:
        x1, y1, x2, y2 = bbox_rect
        cx = int((x1 + x2) / 2)
        cy = int((y1 + y2) / 2)
        return cx, cy

    @staticmethod
    def _point_in_mask(zone_mask: ZoneMask, x: int, y: int) -> bool:
        if x < 0 or y < 0:
            return False
        height, width = zone_mask.mask.shape
        if x >= width or y >= height:
            return False
        return bool(zone_mask.mask[y, x])

    def map_ocr_results_to_zones(self, camera_id: str, ocr_results: List[dict]) -> List[dict]:
        """
        Map OCR results to zones using centroid-in-polygon + IoB tie-break.

        Args:
            camera_id: Camera ID (as string)
            ocr_results: List of OCR results with bbox, text, confidence

        Returns:
            List of OCR results with zone_id added
        """
        camera_id_int = int(camera_id)
        zone_masks = self.get_masks_for_camera(camera_id_int)

        if not zone_masks:
            return []

        mapped_results = []

        for ocr_result in ocr_results:
            bbox = ocr_result.get("bbox")
            if not bbox or len(bbox) not in (4, 8):
                LOG.debug(
                    "ocr_bbox_invalid",
                    camera_id=camera_id_int,
                    bbox=bbox,
                )
                continue

            # Normalize bbox to nested format and convert to rectangle
            bbox_normalized = self._normalize_bbox(bbox)
            bbox_rect = self._bbox_to_rectangle(bbox_normalized)
            center_x, center_y = self._bbox_center(bbox_rect)
            iob_threshold = settings.cv_iob_threshold_ocr

            # Filter candidates by centroid-in-polygon (mask check)
            candidates: List[Tuple[ZoneMask, float]] = []
            for zone_mask in zone_masks:
                if not self._point_in_mask(zone_mask, center_x, center_y):
                    continue
                iob = compute_iob_for_mask(zone_mask.mask, bbox_rect)
                candidates.append((zone_mask, iob))

            if not candidates:
                LOG.debug(
                    "zone_candidates_empty",
                    camera_id=camera_id_int,
                    center_x=center_x,
                    center_y=center_y,
                )
                continue

            # Pick best candidate: highest IoB, then smaller zone area
            best_zone, best_iob = max(
                candidates,
                key=lambda item: (item[1], -item[0].area),
            )

            # Only add if found zone with meaningful overlap (IoB threshold)
            if best_iob > iob_threshold:
                LOG.debug(
                    "zone_match_selected",
                    camera_id=camera_id_int,
                    zone_id=best_zone.zone_id,
                    iob=round(best_iob, 4),
                    threshold=iob_threshold,
                )
                mapped_results.append({
                    "zone_id": best_zone.zone_id,
                    "text": ocr_result.get("text"),
                    "confidence": ocr_result.get("confidence"),
                    "bbox": bbox,
                })
            else:
                LOG.debug(
                    "zone_match_rejected",
                    camera_id=camera_id_int,
                    zone_id=best_zone.zone_id,
                    iob=round(best_iob, 4),
                    threshold=iob_threshold,
                )

        return mapped_results
