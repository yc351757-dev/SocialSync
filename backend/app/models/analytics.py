import uuid
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy import BigInteger, Boolean, Date, Enum, Float, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.social_account import SocialPlatform


class AnalyticsSnapshot(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "analytics_snapshots"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    social_account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    post_target_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("post_targets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    platform: Mapped[SocialPlatform] = mapped_column(
        Enum(SocialPlatform, values_callable=lambda e: [x.value for x in e], name="social_platform"),
        nullable=False,
        index=True,
    )
    metric_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # Nullable metrics: unavailable metrics remain NULL and are NEVER invented
    views: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    likes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    comments: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    shares: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    followers: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    reach: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    impressions: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    engagement_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    raw_metrics: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    social_account = relationship("SocialAccount", back_populates="analytics_snapshots")

