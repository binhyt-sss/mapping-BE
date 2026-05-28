from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.responses import Response
from loguru import logger
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from src.api.dependencies import get_db, get_redis
from src.api.v1.schemas.camera import (
    CameraBase,
    CameraCreate,
    CameraUpdate,
    CameraResponse,
)
from src.api.api_service.v1 import camera_service
from src.infrastructure.minio import get_camera_image, list_camera_images, upload_camera_image

router = APIRouter(prefix="/cameras", tags=["Cameras"])


@router.get("", response_model=List[CameraResponse], status_code=status.HTTP_200_OK)
def list_cameras(db: Session = Depends(get_db)):
    """List all cameras."""
    try:
        return camera_service.list_cameras(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to list cameras")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve cameras",
        ) from exc

@router.get("/{camera_id}", response_model=CameraResponse, status_code=status.HTTP_200_OK)
def get_camera(camera_id: int, db: Session = Depends(get_db)):
    """Get camera by ID."""
    try:
        camera = camera_service.get_camera(db, camera_id)
        if not camera:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Camera with ID {camera_id} not found",
            )
        return camera
    except SQLAlchemyError as exc:
        logger.exception(f"Failed to get camera with ID {camera_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve camera",
        ) from exc
@router.post("", response_model=CameraResponse, status_code=status.HTTP_201_CREATED)
def create_camera(camera: CameraCreate, db: Session = Depends(get_db), redis=Depends(get_redis)):
    """Create a new camera."""
    try:
        return camera_service.create_camera(
            db,
            camera_name=camera.camera_name,
            camera_url=camera.camera_url,
            frame_width=camera.frame_width,
            frame_height=camera.frame_height,
            redis=redis,
        )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to create camera")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create camera",
        ) from exc
    
@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_camera(camera_id: int, db: Session = Depends(get_db), redis=Depends(get_redis)):
    """Delete a camera by ID."""
    try:
        try:
            camera_service.delete_camera(db, camera_id, redis=redis)
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Camera with ID {camera_id} not found",
            )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(f"Failed to delete camera with ID {camera_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete camera",
        ) from exc

@router.put("/{camera_id}", response_model=CameraResponse, status_code=status.HTTP_200_OK)
def update_camera(
    camera_id: int,
    camera: CameraUpdate,
    db: Session = Depends(get_db),
    redis=Depends(get_redis),
):
    """Update a camera by ID."""
    try:
        try:
            db_camera = camera_service.update_camera(
                db,
                camera_id=camera_id,
                camera_name=camera.camera_name,
                camera_url=camera.camera_url,
                frame_width=camera.frame_width,
                frame_height=camera.frame_height,
                redis=redis,
            )
        except LookupError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Camera with ID {camera_id} not found",
            )
        return db_camera
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(f"Failed to update camera with ID {camera_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update camera",
        ) from exc


@router.get("/{camera_id}/picture", status_code=status.HTTP_200_OK)
def get_camera_picture(
    camera_id: int,
    image_name: str = "1.jpg",
    db: Session = Depends(get_db),
):
    """
    Get camera picture from MinIO.

    Args:
        camera_id: Camera ID
        image_name: Image filename (default: 1.jpg)

    Returns:
        Image bytes with content-type image/jpeg
    """
    # Verify camera exists
    camera = camera_service.get_camera(db, camera_id)
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera with ID {camera_id} not found",
        )

    # Get image from MinIO
    image_data = get_camera_image(camera_id, image_name)
    if image_data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Image '{image_name}' not found for camera {camera_id}",
        )

    return Response(
        content=image_data,
        media_type="image/jpeg",
        headers={"Content-Disposition": f"inline; filename={image_name}"},
    )


@router.get("/{camera_id}/pictures", status_code=status.HTTP_200_OK)
def list_camera_pictures(
    camera_id: int,
    db: Session = Depends(get_db),
):
    """
    List all pictures for a camera in MinIO.

    Args:
        camera_id: Camera ID

    Returns:
        List of image filenames
    """
    # Verify camera exists
    camera = camera_service.get_camera(db, camera_id)
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera with ID {camera_id} not found",
        )

    images = list_camera_images(camera_id)
    return {"camera_id": camera_id, "images": images}


@router.post("/{camera_id}/picture", status_code=status.HTTP_201_CREATED)
async def upload_camera_picture(
    camera_id: int,
    file: UploadFile = File(...),
    image_name: str = "1.jpg",
    db: Session = Depends(get_db),
):
    """
    Upload camera picture to MinIO.

    Args:
        camera_id: Camera ID
        file: Image file to upload
        image_name: Image filename (default: 1.jpg)

    Returns:
        Upload status
    """
    # Verify camera exists
    camera = camera_service.get_camera(db, camera_id)
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera with ID {camera_id} not found",
        )

    # Validate file type
    if file.content_type not in ["image/jpeg", "image/png", "image/jpg"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG/PNG images are allowed",
        )

    # Read file content
    image_data = await file.read()

    # Upload to MinIO
    success = upload_camera_image(
        camera_id,
        image_data,
        image_name,
        content_type=file.content_type or "image/jpeg",
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload image to storage",
        )

    return {
        "camera_id": camera_id,
        "image_name": image_name,
        "message": "Image uploaded successfully",
    }