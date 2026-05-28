from __future__ import annotations

from typing import Tuple

import numpy as np
import cv2

from src.models import working_zone
from loguru import logger

def generate_mask_from_zone(zone: working_zone, canvas_size: Tuple[int, int]) -> Tuple[np.ndarray, float]:
    """
    Generate a binary mask and area for a zone polygon.
    canvas_size: (width, height)
    """
    width, height = canvas_size
    mask = np.zeros((height, width), dtype=np.uint8)
    points = np.array(
        [
            [zone.x1 or 0, zone.y1 or 0],
            [zone.x2 or 0, zone.y2 or 0],
            [zone.x3 or 0, zone.y3 or 0],
            [zone.x4 or 0, zone.y4 or 0],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(mask, [points], 1)
    area = float(np.count_nonzero(mask))
    logger.info(f"Generated mask for zone {zone.zone_id} with area {area}")
    return mask, area

# pytest src/test/test_mask_generator.py