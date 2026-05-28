from __future__ import annotations

from io import BytesIO
from typing import Any, Optional

from loguru import logger
from minio import Minio, S3Error

from src.config.settings import settings

_minio_client: Optional[Any] = None


def get_minio_client() -> Minio:
    """Return a singleton MinIO client."""
    global _minio_client
    if _minio_client is None:
        _minio_client = Minio(
            endpoint=settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        logger.info(
            f"minio_client_initialized endpoint={settings.minio_endpoint} bucket={settings.minio_bucket}"
        )
    return _minio_client


def get_camera_image(camera_id: int, image_name: str = "1.jpg") -> Optional[bytes]:
    """
    Get camera image from MinIO.

    Args:
        camera_id: Camera ID
        image_name: Image filename (default: 1.jpg)

    Returns:
        Image bytes if found, None otherwise
    """
    client = get_minio_client()
    object_path = f"{camera_id}/{image_name}"

    try:
        response = client.get_object(settings.minio_bucket, object_path)
        data = response.read()
        response.close()
        response.release_conn()
        logger.info(f"minio_image_fetched camera_id={camera_id} path={object_path}")
        return data
    except S3Error as exc:
        if exc.code == "NoSuchKey":
            logger.warning(f"minio_image_not_found camera_id={camera_id} path={object_path}")
        else:
            logger.error(f"minio_image_error camera_id={camera_id} error={exc}")
        return None
    except Exception as exc:
        logger.error(f"minio_image_exception camera_id={camera_id} error={exc}")
        return None


def upload_camera_image(
    camera_id: int,
    image_data: bytes,
    image_name: str = "1.jpg",
    content_type: str = "image/jpeg",
) -> bool:
    """
    Upload camera image to MinIO.

    Args:
        camera_id: Camera ID
        image_data: Image bytes
        image_name: Image filename (default: 1.jpg)
        content_type: MIME type (default: image/jpeg)

    Returns:
        True if successful, False otherwise
    """
    client = get_minio_client()
    object_path = f"{camera_id}/{image_name}"

    try:
        # Ensure bucket exists
        if not client.bucket_exists(settings.minio_bucket):
            client.make_bucket(settings.minio_bucket)
            logger.info(f"minio_bucket_created bucket={settings.minio_bucket}")

        # Upload image
        data_stream = BytesIO(image_data)
        client.put_object(
            bucket_name=settings.minio_bucket,
            object_name=object_path,
            data=data_stream,
            length=len(image_data),
            content_type=content_type,
        )
        logger.info(f"minio_image_uploaded camera_id={camera_id} path={object_path}")
        return True
    except S3Error as exc:
        logger.error(f"minio_upload_error camera_id={camera_id} error={exc}")
        return False
    except Exception as exc:
        logger.error(f"minio_upload_exception camera_id={camera_id} error={exc}")
        return False


def list_camera_images(camera_id: int) -> list[str]:
    """
    List all images for a camera in MinIO.

    Args:
        camera_id: Camera ID

    Returns:
        List of image filenames
    """
    client = get_minio_client()
    prefix = f"{camera_id}/"

    try:
        objects = client.list_objects(settings.minio_bucket, prefix=prefix)
        images = [obj.object_name.replace(prefix, "") for obj in objects]
        logger.info(f"minio_images_listed camera_id={camera_id} count={len(images)}")
        return images
    except S3Error as exc:
        logger.error(f"minio_list_error camera_id={camera_id} error={exc}")
        return []
    except Exception as exc:
        logger.error(f"minio_list_exception camera_id={camera_id} error={exc}")
        return []


def delete_camera_image(camera_id: int, image_name: str = "1.jpg") -> bool:
    """
    Delete camera image from MinIO.

    Args:
        camera_id: Camera ID
        image_name: Image filename (default: 1.jpg)

    Returns:
        True if successful, False otherwise
    """
    client = get_minio_client()
    object_path = f"{camera_id}/{image_name}"

    try:
        client.remove_object(settings.minio_bucket, object_path)
        logger.info(f"minio_image_deleted camera_id={camera_id} path={object_path}")
        return True
    except S3Error as exc:
        logger.error(f"minio_delete_error camera_id={camera_id} error={exc}")
        return False
    except Exception as exc:
        logger.error(f"minio_delete_exception camera_id={camera_id} error={exc}")
        return False


__all__ = [
    "get_minio_client",
    "get_camera_image",
    "upload_camera_image",
    "list_camera_images",
    "delete_camera_image",
]
