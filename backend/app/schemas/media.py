from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from app.models.media import MediaType, StorageProvider


class MediaResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    filename: str
    original_filename: str
    mime_type: str
    media_type: MediaType
    file_size_bytes: int
    width: Optional[int] = None
    height: Optional[int] = None
    duration_seconds: Optional[float] = None
    storage_provider: StorageProvider
    url: str
    thumbnail_url: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}

