from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple
import math

import numpy as np

from src.service.mark_manager import ZoneMask


@dataclass
class IoPResult:
    camera_id: int
    track_id: int | str
    zone_id: str
    iop_ratio: float
    timestamp: str


def bbox_to_rectangle(bbox_coords: Sequence[Sequence[int]]) -> Tuple[int, int, int, int]:
    xs = [pt[0] for pt in bbox_coords]
    ys = [pt[1] for pt in bbox_coords]
    return (
        math.floor(min(xs)),
        math.floor(min(ys)),
        math.ceil(max(xs)),
        math.ceil(max(ys)),
    )


def compute_iop_for_zone(zone_mask: ZoneMask, bbox_rect: Tuple[int, int, int, int]) -> float:
    x1, y1, x2, y2 = bbox_rect
    rect_mask = np.zeros_like(zone_mask.mask, dtype=np.uint8)
    rect_mask[y1:y2, x1:x2] = 1
    intersection = np.logical_and(zone_mask.mask, rect_mask)
    inter_area = float(np.count_nonzero(intersection))
    if zone_mask.area == 0:
        return 0.0
    return inter_area / zone_mask.area


def find_best_zone_for_bbox(
    camera_id: int,
    track_id: int | str,
    timestamp: str,
    bbox_coords: Sequence[Sequence[int]],
    zone_masks: List[ZoneMask],
    threshold: float,
) -> Optional[IoPResult]:
    bbox_rect = bbox_to_rectangle(bbox_coords)
    best_zone: Optional[ZoneMask] = None
    best_iop = 0.0
    for zm in zone_masks:
        iop = compute_iop_for_zone(zm, bbox_rect)
        if iop > best_iop:
            best_iop = iop
            best_zone = zm
    if best_zone and best_iop > threshold:
        return IoPResult(
            camera_id=camera_id,
            track_id=track_id,
            zone_id=best_zone.zone_id,
            iop_ratio=round(best_iop, 4),
            timestamp=timestamp,
        )
    return None
