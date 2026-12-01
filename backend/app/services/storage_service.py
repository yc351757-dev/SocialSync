import os
import secrets
from pathlib import Path
from typing import Optional, Tuple

import boto3
import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.models.media import MediaType, StorageProvider

ALLOWED_IMAGE_MIMES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

ALLOWED_VIDEO_MIMES = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
    "video/x-m4v": ".m4v",
}


def validate_upload_file(file: UploadFile, content_length: int) -> Tuple[MediaType, str]:
    settings = get_settings()
    mime = (file.content_type or "").lower()

    if mime in ALLOWED_IMAGE_MIMES:
        max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
        if content_length > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Image exceeds maximum allowed size of {settings.MAX_IMAGE_SIZE_MB} MB.",
            )
        return MediaType.IMAGE, ALLOWED_IMAGE_MIMES[mime]

    if mime in ALLOWED_VIDEO_MIMES:
        max_bytes = settings.MAX_VIDEO_SIZE_MB * 1024 * 1024
        if content_length > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Video exceeds maximum allowed size of {settings.MAX_VIDEO_SIZE_MB} MB.",
            )
        return MediaType.VIDEO, ALLOWED_VIDEO_MIMES[mime]

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported file type '{mime}'. Allowed: JPEG, PNG, WEBP, GIF, MP4, MOV, WEBM, M4V.",
    )


def save_media_bytes(
    data: bytes,
    workspace_id: str,
    extension: str,
    media_type: MediaType,
    mime_type: str,
) -> Tuple[StorageProvider, str, str, str, Optional[str]]:
    """
    Saves media bytes to configured storage provider (Cloudinary, S3, or local disk).
    Returns: (provider, filename, storage_key, url, thumbnail_url)
    """
    settings = get_settings()
    filename = f"{secrets.token_hex(16)}{extension}"
    storage_key = f"workspaces/{workspace_id}/{filename}"
    provider_name = settings.MEDIA_STORAGE_PROVIDER.lower()

    if provider_name == "cloudinary" and settings.is_cloudinary_configured:
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            api_secret=settings.CLOUDINARY_API_SECRET,
            secure=True,
        )
        res = cloudinary.uploader.upload(
            data,
            public_id=storage_key.rsplit(".", 1)[0],
            resource_type="video" if media_type == MediaType.VIDEO else "image",
        )
        url = res["secure_url"]
        thumb = res.get("thumbnail_url")
        if media_type == MediaType.VIDEO and not thumb:
            thumb = url.rsplit(".", 1)[0] + ".jpg"
        return StorageProvider.CLOUDINARY, filename, res["public_id"], url, thumb

    if provider_name == "s3" and settings.is_s3_configured:
        s3 = boto3.client(
            "s3",
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION,
        )
        s3.put_object(
            Bucket=settings.AWS_S3_BUCKET,
            Key=storage_key,
            Body=data,
            ContentType=mime_type,
        )
        url = f"https://{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{storage_key}"
        return StorageProvider.S3, filename, storage_key, url, None

    # Local storage fallback
    upload_root = Path(settings.LOCAL_UPLOAD_DIR)
    dest_dir = upload_root / "workspaces" / workspace_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / filename
    dest_path.write_bytes(data)

    url = f"/uploads/workspaces/{workspace_id}/{filename}"
    return StorageProvider.LOCAL, filename, storage_key, url, None


def delete_media_from_storage(provider: StorageProvider, storage_key: str, media_type: MediaType) -> None:
    settings = get_settings()
    try:
        if provider == StorageProvider.CLOUDINARY and settings.is_cloudinary_configured:
            cloudinary.config(
                cloud_name=settings.CLOUDINARY_CLOUD_NAME,
                api_key=settings.CLOUDINARY_API_KEY,
                api_secret=settings.CLOUDINARY_API_SECRET,
                secure=True,
            )
            cloudinary.uploader.destroy(
                storage_key,
                resource_type="video" if media_type == MediaType.VIDEO else "image",
            )
        elif provider == StorageProvider.S3 and settings.is_s3_configured:
            s3 = boto3.client(
                "s3",
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_REGION,
            )
            s3.delete_object(Bucket=settings.AWS_S3_BUCKET, Key=storage_key)
        else:
            local_path = Path(settings.LOCAL_UPLOAD_DIR) / storage_key
            if local_path.exists():
                os.remove(local_path)
    except Exception:
        # Don't fail DB cleanup if remote file was already removed
        pass


def get_local_media_path(storage_key: str) -> Optional[Path]:
    settings = get_settings()
    path = Path(settings.LOCAL_UPLOAD_DIR) / storage_key
    return path if path.exists() else None

