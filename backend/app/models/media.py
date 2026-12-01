import enum
import uuid
from typing import Optional

from sqlalchemy import BigInteger, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class MediaType(str, enum.Enum):
    IMAGE = "image"
    VIDEO = "video"


class StorageProvider(str, enum.Enum):
    LOCAL = "local"
    CLOUDINARY = "cloudinary"
    S3 = "s3"


class Media(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "media"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    media_type: Mapped[MediaType] = mapped_column(
        Enum(MediaType, values_callable=lambda e: [x.value for x in e], name="media_type"),
        nullable=False,
        index=True,
    )
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    storage_provider: Mapped[StorageProvider] = mapped_column(
        Enum(StorageProvider, values_callable=lambda e: [x.value for x in e], name="storage_provider"),
        default=StorageProvider.LOCAL,
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    workspace = relationship("Workspace", back_populates="media_items")
    post_links = relationship("PostMedia", back_populates="media", cascade="all, delete-orphan")

