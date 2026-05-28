"""
Service layer for API v2.
"""

from .mapping_service import (
    get_all_mappings,
    get_mapping_by_ocr_code,
    add_or_update_mappings,
    delete_mapping,
    delete_by_fcserial,
    clear_all_mappings,
)

__all__ = [
    "get_all_mappings",
    "get_mapping_by_ocr_code",
    "add_or_update_mappings",
    "delete_mapping",
    "delete_by_fcserial",
    "clear_all_mappings",
]
