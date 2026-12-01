from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_workspace_roles
from app.api.routes.accounts import _to_account_response
from app.api.routes.posts import serialize_post
from app.core.security import decrypt_token
from app.db.session import get_db
from app.models.analytics import AnalyticsSnapshot
from app.models.post import Post, PostStatus, PostTarget, TargetStatus
from app.models.social_account import AccountStatus, SocialAccount, SocialPlatform
from app.models.workspace import WorkspaceRole
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    AnalyticsTimeseriesPoint,
    DashboardPerformancePoint,
    DashboardSummaryResponse,
    PlatformAnalyticsSummary,
    TopPostAnalyticsItem,
)
from app.services.platforms.base import PlatformAPIError
from app.services.platforms.facebook import fetch_facebook_page_insights
from app.services.platforms.instagram import fetch_instagram_insights
from app.services.platforms.youtube import fetch_youtube_channel_metrics

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


def _sum_optional(values: List[Optional[int]]) -> Optional[int]:
    present = [v for v in values if v is not None]
    return sum(present) if present else None


@router.get("/dashboard", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx

    accounts = (
        db.query(SocialAccount)
        .filter(SocialAccount.workspace_id == workspace.id)
        .order_by(SocialAccount.created_at.desc())
        .all()
    )
    published_count = (
        db.query(Post)
        .filter(
            Post.workspace_id == workspace.id,
            Post.status.in_([PostStatus.PUBLISHED, PostStatus.PARTIALLY_PUBLISHED]),
        )
        .count()
    )
    scheduled_count = (
        db.query(Post)
        .filter(Post.workspace_id == workspace.id, Post.status == PostStatus.SCHEDULED)
        .count()
    )

    recent_posts = (
        db.query(Post)
        .filter(Post.workspace_id == workspace.id)
        .order_by(Post.updated_at.desc())
        .limit(5)
        .all()
    )
    upcoming_posts = (
        db.query(Post)
        .filter(Post.workspace_id == workspace.id, Post.status == PostStatus.SCHEDULED)
        .order_by(Post.scheduled_at.asc())
        .limit(5)
        .all()
    )

    snapshots = (
        db.query(AnalyticsSnapshot)
        .filter(AnalyticsSnapshot.workspace_id == workspace.id)
        .order_by(AnalyticsSnapshot.metric_date.asc())
        .all()
    )

    total_views = _sum_optional([s.views for s in snapshots])
    likes = _sum_optional([s.likes for s in snapshots])
    comments = _sum_optional([s.comments for s in snapshots])
    shares = _sum_optional([s.shares for s in snapshots])
    eng_parts = [x for x in [likes, comments, shares] if x is not None]
    total_engagement = sum(eng_parts) if eng_parts else None

    by_date: Dict[str, Dict[str, int]] = defaultdict(lambda: {"views": 0, "engagement": 0})
    for s in snapshots:
        key = s.metric_date.isoformat()
        by_date[key]["views"] += s.views or 0
        by_date[key]["engagement"] += (s.likes or 0) + (s.comments or 0) + (s.shares or 0)

    series = [
        DashboardPerformancePoint(date=d, views=vals["views"], engagement=vals["engagement"])
        for d, vals in sorted(by_date.items())
    ]

    return DashboardSummaryResponse(
        connected_accounts_count=len(accounts),
        published_posts_count=published_count,
        scheduled_posts_count=scheduled_count,
        total_views=total_views,
        total_engagement=total_engagement,
        accounts=[_to_account_response(a) for a in accounts],
        recent_activity=[serialize_post(db, p) for p in recent_posts],
        upcoming_scheduled=[serialize_post(db, p) for p in upcoming_posts],
        performance_series=series,
    )


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(
    days: int = Query(default=30, ge=1, le=365),
    platform: Optional[SocialPlatform] = Query(default=None),
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    cutoff = date.today() - timedelta(days=days)

    query = db.query(AnalyticsSnapshot).filter(
        AnalyticsSnapshot.workspace_id == workspace.id,
        AnalyticsSnapshot.metric_date >= cutoff,
    )
    if platform:
        query = query.filter(AnalyticsSnapshot.platform == platform)
    snapshots = query.order_by(AnalyticsSnapshot.metric_date.asc()).all()

    total_views = _sum_optional([s.views for s in snapshots])
    total_likes = _sum_optional([s.likes for s in snapshots])
    total_comments = _sum_optional([s.comments for s in snapshots])
    total_shares = _sum_optional([s.shares for s in snapshots])
    total_followers = _sum_optional([s.followers for s in snapshots])
    total_reach = _sum_optional([s.reach for s in snapshots])
    total_impressions = _sum_optional([s.impressions for s in snapshots])

    engagement_rate = None
    if total_reach and total_reach > 0:
        eng_total = (total_likes or 0) + (total_comments or 0) + (total_shares or 0)
        engagement_rate = round((eng_total / total_reach) * 100, 2)

    metric_map = {
        "views": total_views,
        "likes": total_likes,
        "comments": total_comments,
        "shares": total_shares,
        "followers": total_followers,
        "reach": total_reach,
        "impressions": total_impressions,
        "engagement_rate": engagement_rate,
    }
    unavailable_metrics = [k for k, v in metric_map.items() if v is None]

    by_platform: Dict[SocialPlatform, List[AnalyticsSnapshot]] = defaultdict(list)
    for s in snapshots:
        by_platform[s.platform].append(s)

    platform_breakdown: List[PlatformAnalyticsSummary] = []
    for plat, items in by_platform.items():
        p_reach = _sum_optional([i.reach for i in items])
        p_likes = _sum_optional([i.likes for i in items])
        p_comments = _sum_optional([i.comments for i in items])
        p_shares = _sum_optional([i.shares for i in items])
        p_eng_rate = None
        if p_reach and p_reach > 0:
            p_eng_rate = round((((p_likes or 0) + (p_comments or 0) + (p_shares or 0)) / p_reach) * 100, 2)
        platform_breakdown.append(
            PlatformAnalyticsSummary(
                platform=plat,
                views=_sum_optional([i.views for i in items]),
                likes=p_likes,
                comments=p_comments,
                shares=p_shares,
                followers=_sum_optional([i.followers for i in items]),
                reach=p_reach,
                impressions=_sum_optional([i.impressions for i in items]),
                engagement_rate=p_eng_rate,
                is_mock=any(i.is_mock for i in items),
            )
        )

    by_date: Dict[str, Dict[str, int]] = defaultdict(lambda: {"views": 0, "engagement": 0, "reach": 0})
    for s in snapshots:
        k = s.metric_date.isoformat()
        by_date[k]["views"] += s.views or 0
        by_date[k]["engagement"] += (s.likes or 0) + (s.comments or 0) + (s.shares or 0)
        by_date[k]["reach"] += s.reach or 0

    timeseries = [
        AnalyticsTimeseriesPoint(date=d, views=v["views"], engagement=v["engagement"], reach=v["reach"])
        for d, v in sorted(by_date.items())
    ]

    # Top published posts (real DB records; metrics shown only if recorded in snapshots)
    pub_targets = (
        db.query(PostTarget, Post)
        .join(Post, Post.id == PostTarget.post_id)
        .filter(
            Post.workspace_id == workspace.id,
            PostTarget.status == TargetStatus.PUBLISHED,
        )
        .order_by(PostTarget.published_at.desc().nullslast())
        .limit(10)
        .all()
    )
    top_posts: List[TopPostAnalyticsItem] = []
    for t, p in pub_targets:
        snap = (
            db.query(AnalyticsSnapshot)
            .filter(AnalyticsSnapshot.post_target_id == t.id)
            .order_by(AnalyticsSnapshot.metric_date.desc())
            .first()
        )
        top_posts.append(
            TopPostAnalyticsItem(
                post_id=p.id,
                title=t.custom_title or p.title or (p.base_caption or "Untitled Post")[:50],
                platform=t.platform,
                published_at=t.published_at or p.created_at,
                views=snap.views if snap else None,
                likes=snap.likes if snap else None,
                comments=snap.comments if snap else None,
                platform_post_url=t.platform_post_url,
            )
        )

    return AnalyticsOverviewResponse(
        total_views=total_views,
        total_likes=total_likes,
        total_comments=total_comments,
        total_shares=total_shares,
        total_followers=total_followers,
        total_reach=total_reach,
        total_impressions=total_impressions,
        engagement_rate=engagement_rate,
        has_data=len(snapshots) > 0,
        unavailable_metrics=unavailable_metrics,
        platform_breakdown=platform_breakdown,
        timeseries=timeseries,
        top_posts=top_posts,
    )


@router.post("/sync")
async def sync_platform_analytics(
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    """
    Syncs available metrics from official Meta Graph API & YouTube Data API v3 for real connected accounts.
    Unavailable metrics are stored as NULL (never fabricated).
    """
    workspace, _ = ctx
    accounts = (
        db.query(SocialAccount)
        .filter(
            SocialAccount.workspace_id == workspace.id,
            SocialAccount.status == AccountStatus.CONNECTED,
        )
        .all()
    )
    synced = 0
    errors: List[str] = []
    today = date.today()

    for acc in accounts:
        if acc.is_mock:
            # Never invent fake analytics for mock accounts; report cleanly
            continue
        token = decrypt_token(acc.access_token_encrypted)
        try:
            views = likes = comments = shares = followers = reach = impressions = None
            raw = {}
            if acc.platform == SocialPlatform.FACEBOOK:
                data = await fetch_facebook_page_insights(acc.platform_account_id, token)
                views = data.get("views")
                followers = data.get("followers")
                impressions = data.get("impressions")
                raw = data
            elif acc.platform == SocialPlatform.INSTAGRAM:
                data = await fetch_instagram_insights(acc.platform_account_id, token)
                followers = data.get("followers")
                reach = data.get("reach")
                impressions = data.get("impressions")
                raw = data
            elif acc.platform == SocialPlatform.YOUTUBE:
                data = await fetch_youtube_channel_metrics(token, acc.platform_account_id)
                views = data.get("views")
                followers = data.get("followers")
                raw = data

            snap = AnalyticsSnapshot(
                workspace_id=workspace.id,
                social_account_id=acc.id,
                platform=acc.platform,
                metric_date=today,
                views=views,
                likes=likes,
                comments=comments,
                shares=shares,
                followers=followers,
                reach=reach,
                impressions=impressions,
                raw_metrics=raw,
                is_mock=False,
            )
            db.add(snap)
            acc.last_synced_at = datetime.now(timezone.utc)
            synced += 1
        except PlatformAPIError as exc:
            errors.append(f"{acc.account_name}: {exc.message}")

    db.commit()
    return {"synced_accounts": synced, "errors": errors}

