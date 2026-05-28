from __future__ import annotations

from typing import Tuple

import numpy as np


def compute_iob_for_mask(mask: np.ndarray, bbox_rect: Tuple[int, int, int, int]) -> float:
    """
    Compute Intersection over Bbox (IoB) ratio for a mask and bbox.

    IoB = intersection_area / bbox_area
    """
    x1, y1, x2, y2 = bbox_rect
    bbox_w = max(0, x2 - x1)
    bbox_h = max(0, y2 - y1)
    bbox_area = float(bbox_w * bbox_h)
    if bbox_area == 0:
        return 0.0

    height, width = mask.shape
    x1c = max(0, min(x1, width))
    x2c = max(0, min(x2, width))
    y1c = max(0, min(y1, height))
    y2c = max(0, min(y2, height))
    if x2c <= x1c or y2c <= y1c:
        return 0.0

    intersection = mask[y1c:y2c, x1c:x2c]
    inter_area = float(np.count_nonzero(intersection))
    return inter_area / bbox_area
