from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.post import MediaRole, PostStatus, TargetStatus
from app.models.publishing import JobStatus, LogLevel
from app.models.social_account import SocialPlatform
from app.schemas.media import MediaResponse


class PostMediaInput(BaseModel):
    media_id: UUID
    display_order: int = 0
    role: MediaRole = MediaRole.PRIMARY


class PostTargetInput(BaseModel):
    social_account_id: UUID
    custom_caption: Optional[str] = None
    custom_title: Optional[str] = Field(None, max_length=255)
    custom_description: Optional[str] = None
    platform_config: Optional[Dict[str, Any]] = None


class PostCreate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    base_caption: Optional[str] = None
    hashtags: List[str] = Field(default_factory=list)
    action: str = Field("draft", pattern="^(draft|schedule|publish_now)$")
    scheduled_at: Optional[datetime] = None
    timezone: str = "UTC"
    media: List[PostMediaInput] = Field(default_factory=list)
    targets: List[PostTargetInput] = Field(default_factory=list)


class PostUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    base_caption: Optional[str] = None
    hashtags: Optional[List[str]] = None
    scheduled_at: Optional[datetime] = None
    timezone: Optional[str] = None
    media: Optional[List[PostMediaInput]] = None
    targets: Optional[List[PostTargetInput]] = None


class PostTargetResponse(BaseModel):
    id: UUID
    post_id: UUID
    social_account_id: UUID
    platform: SocialPlatform
    account_name: Optional[str] = None
    custom_caption: Optional[str] = None
    custom_title: Optional[str] = None
    custom_description: Optional[str] = None
    platform_config: Optional[Dict[str, Any]] = None
    status: TargetStatus
    platform_post_id: Optional[str] = None
    platform_post_url: Optional[str] = None
    error_message: Optional[str] = None
    published_at: Optional[datetime] = None


class PostResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    created_by: Optional[UUID] = None
    title: Optional[str] = None
    base_caption: Optional[str] = None
    hashtags: List[str]
    status: PostStatus
    scheduled_at: Optional[datetime] = None
    timezone: str
    published_at: Optional[datetime] = None
    media_items: List[MediaResponse]
    targets: List[PostTargetResponse]
    created_at: datetime
    updated_at: datetime


class TargetValidationIssue(BaseModel):
    social_account_id: UUID
    platform: SocialPlatform
    valid: bool
    errors: List[str]
    warnings: List[str]


class PostValidationRequest(BaseModel):
    base_caption: Optional[str] = None
    hashtags: List[str] = Field(default_factory=list)
    media_ids: List[UUID] = Field(default_factory=list)
    targets: List[PostTargetInput] = Field(default_factory=list)


class PublishingJobResponse(BaseModel):
    id: UUID
    post_id: UUID
    post_target_id: UUID
    status: JobStatus
    attempt_count: int
    max_attempts: int
    scheduled_for: Optional[datetime] = None
    next_retry_at: Optional[datetime] = None
    last_error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PublishingLogResponse(BaseModel):
    id: UUID
    job_id: Optional[UUID] = None
    post_id: UUID
    post_target_id: Optional[UUID] = None
    level: LogLevel
    event: str
    message: str
    details: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}

