"""Simple OCR Mappings API (v2)."""
from __future__ import annotations

from typing import Dict, List

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from src.api.api_service.v2 import (
    add_or_update_mappings as svc_add_or_update_mappings,
    clear_all_mappings as svc_clear_all_mappings,
    delete_by_fcserial as svc_delete_by_fcserial,
    delete_mapping as svc_delete_mapping,
    get_all_mappings as svc_get_all_mappings,
    get_mapping_by_ocr_code as svc_get_mapping_by_ocr_code,
)


router = APIRouter(tags=["OCR Mappings"])


class MappingItem(BaseModel):
    """Single mapping item."""

    ocr_code: str
    fcserial: str


class MappingRequest(BaseModel):
    """Request model that supports list format."""

    mappings: List[MappingItem] = Field(
        ...,
        description="List of OCR code to FCSerial mappings",
        examples=[[{"ocr_code": "12345", "fcserial": "FC001"}]],
    )

    def to_dict(self) -> Dict[str, str]:
        """Convert list format to dict format."""
        return {item.ocr_code: item.fcserial for item in self.mappings}


class MappingResponse(BaseModel):
    mappings: List[MappingItem] = Field(
        ...,
        description="List of OCR code to FCSerial mappings",
    )
    count: int

    @classmethod
    def from_dict(cls, mappings_dict: Dict[str, str]) -> "MappingResponse":
        """Create response from dict format."""
        mappings_list = [
            MappingItem(ocr_code=code, fcserial=serial) for code, serial in mappings_dict.items()
        ]
        return cls(mappings=mappings_list, count=len(mappings_list))


@router.get("/mappings", response_model=MappingResponse)
def get_all_mappings_route():
    """Get all OCR code ƒ+' FCSerial mappings."""
    mappings_dict = svc_get_all_mappings()
    return MappingResponse.from_dict(mappings_dict)


@router.get("/mappings/{ocr_code}")
def get_mapping_by_ocr_code_route(ocr_code: str):
    """Get FCSerial for a specific OCR code."""
    fcserial = svc_get_mapping_by_ocr_code(ocr_code)
    if fcserial is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mapping for '{ocr_code}' not found",
        )
    return MappingItem(ocr_code=ocr_code, fcserial=fcserial)


@router.post("/mappings", status_code=status.HTTP_201_CREATED)
def add_or_update_mappings_route(request: MappingRequest):
    """
    Add or update OCR code ƒ+' FCSerial mappings.

    Accepts mappings as a list of objects:
    ```json
    {
        "mappings": [
            {"ocr_code": "12345", "fcserial": "FC001"},
            {"ocr_code": "67890", "fcserial": "FC002"}
        ]
    }
    ```
    """
    mappings_dict = request.to_dict()

    success = svc_add_or_update_mappings(mappings_dict)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update mappings",
        )

    return {
        "message": "Mappings updated successfully",
        "detail": f"{mappings_dict}",
    }


@router.delete("/mappings/{ocr_code}")
def delete_mapping_route(ocr_code: str):
    """Delete a single OCR code mapping."""
    success = svc_delete_mapping(ocr_code)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mapping for '{ocr_code}' not found",
        )
    return {"message": f"Mapping for '{ocr_code}' deleted"}


@router.delete("/mappings/by-fcserial/{fcserial}")
def delete_by_fcserial_route(fcserial: str):
    """Delete all mappings with matching FCSerial value."""
    deleted_count = svc_delete_by_fcserial(fcserial)
    if deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No mappings found for FCSerial '{fcserial}'",
        )
    return {"success": f"Deleted mapping for FCSerial '{fcserial}'"}


@router.delete("/mappings")
def clear_all_mappings_route():
    """Clear all OCR code mappings."""
    success = svc_clear_all_mappings()
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear mappings",
        )
    return {"message": "All mappings cleared"}
