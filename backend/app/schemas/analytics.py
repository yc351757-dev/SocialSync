from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel

from app.models.social_account import SocialPlatform
from app.schemas.account import SocialAccountResponse
from app.schemas.post import PostResponse


class PlatformAnalyticsSummary(BaseModel):
    platform: SocialPlatform
    views: Optional[int] = None
    likes: Optional[int] = None
    comments: Optional[int] = None
    shares: Optional[int] = None
    followers: Optional[int] = None
    reach: Optional[int] = None
    impressions: Optional[int] = None
    engagement_rate: Optional[float] = None
    is_mock: bool = False


class AnalyticsTimeseriesPoint(BaseModel):
    date: str
    views: int
    engagement: int
    reach: int


class TopPostAnalyticsItem(BaseModel):
    post_id: UUID
    title: str
    platform: SocialPlatform
    published_at: datetime
    views: Optional[int] = None
    likes: Optional[int] = None
    comments: Optional[int] = None
    platform_post_url: Optional[str] = None


class AnalyticsOverviewResponse(BaseModel):
    total_views: Optional[int] = None
    total_likes: Optional[int] = None
    total_comments: Optional[int] = None
    total_shares: Optional[int] = None
    total_followers: Optional[int] = None
    total_reach: Optional[int] = None
    total_impressions: Optional[int] = None
    engagement_rate: Optional[float] = None
    has_data: bool
    unavailable_metrics: List[str]
    platform_breakdown: List[PlatformAnalyticsSummary]
    timeseries: List[AnalyticsTimeseriesPoint]
    top_posts: List[TopPostAnalyticsItem]


class DashboardPerformancePoint(BaseModel):
    date: str
    views: int
    engagement: int


class DashboardSummaryResponse(BaseModel):
    connected_accounts_count: int
    published_posts_count: int
    scheduled_posts_count: int
    total_views: Optional[int] = None
    total_engagement: Optional[int] = None
    accounts: List[SocialAccountResponse]
    recent_activity: List[PostResponse]
    upcoming_scheduled: List[PostResponse]
    performance_series: List[DashboardPerformancePoint]

