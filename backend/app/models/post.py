import enum
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.social_account import SocialPlatform


class PostStatus(str, enum.Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    PARTIALLY_PUBLISHED = "partially_published"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TargetStatus(str, enum.Enum):
    PENDING = "pending"
    QUEUED = "queued"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MediaRole(str, enum.Enum):
    PRIMARY = "primary"
    THUMBNAIL = "thumbnail"
    CAROUSEL = "carousel"


class Post(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "posts"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    base_caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hashtags: Mapped[List[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=list, nullable=False
    )
    status: Mapped[PostStatus] = mapped_column(
        Enum(PostStatus, values_callable=lambda e: [x.value for x in e], name="post_status"),
        default=PostStatus.DRAFT,
        nullable=False,
        index=True,
    )
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    workspace = relationship("Workspace", back_populates="posts")
    media_links = relationship(
        "PostMedia",
        back_populates="post",
        cascade="all, delete-orphan",
        order_by="PostMedia.display_order",
    )
    targets = relationship("PostTarget", back_populates="post", cascade="all, delete-orphan")


class PostMedia(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "post_media"

    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media.id", ondelete="CASCADE"), nullable=False, index=True
    )
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    role: Mapped[MediaRole] = mapped_column(
        Enum(MediaRole, values_callable=lambda e: [x.value for x in e], name="media_role"),
        default=MediaRole.PRIMARY,
        nullable=False,
    )

    post = relationship("Post", back_populates="media_links")
    media = relationship("Media", back_populates="post_links")


class PostTarget(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "post_targets"

    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    social_account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[SocialPlatform] = mapped_column(
        Enum(SocialPlatform, values_callable=lambda e: [x.value for x in e], name="social_platform"),
        nullable=False,
        index=True,
    )
    custom_caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    custom_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    custom_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    platform_config: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=dict, nullable=True
    )
    status: Mapped[TargetStatus] = mapped_column(
        Enum(TargetStatus, values_callable=lambda e: [x.value for x in e], name="target_status"),
        default=TargetStatus.PENDING,
        nullable=False,
        index=True,
    )
    platform_post_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    platform_post_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    platform_response: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    post = relationship("Post", back_populates="targets")
    social_account = relationship("SocialAccount", back_populates="post_targets")
    publishing_jobs = relationship("PublishingJob", back_populates="post_target", cascade="all, delete-orphan")

