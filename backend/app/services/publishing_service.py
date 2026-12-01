import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_token, encrypt_token
from app.models.media import Media, MediaType, StorageProvider
from app.models.notification import Notification
from app.models.post import MediaRole, Post, PostMedia, PostStatus, PostTarget, TargetStatus
from app.models.publishing import JobStatus, LogLevel, PublishingJob, PublishingLog
from app.models.social_account import AccountStatus, SocialAccount, SocialPlatform
from app.services.platforms.base import PlatformAPIError, PublishResult, ValidationOutcome
from app.services.platforms.facebook import publish_facebook_page_post
from app.services.platforms.instagram import publish_instagram_media
from app.services.platforms.youtube import (
    compute_google_expiry,
    refresh_youtube_access_token,
    upload_youtube_video,
)
from app.services.storage_service import get_local_media_path


def build_caption_with_hashtags(caption: Optional[str], hashtags: List[str]) -> str:
    text = (caption or "").strip()
    clean_tags = [t if t.startswith("#") else f"#{t}" for t in hashtags if t and t.strip()]
    if clean_tags:
        tag_str = " ".join(clean_tags)
        return f"{text}\n\n{tag_str}".strip() if text else tag_str
    return text


def validate_target_requirements(
    platform: SocialPlatform,
    caption: str,
    title: Optional[str],
    hashtags: List[str],
    media_items: List[Media],
    platform_config: Optional[Dict[str, Any]] = None,
) -> ValidationOutcome:
    errors: List[str] = []
    warnings: List[str] = []
    cfg = platform_config or {}
    settings = get_settings()

    videos = [m for m in media_items if m.media_type == MediaType.VIDEO]
    images = [m for m in media_items if m.media_type == MediaType.IMAGE]

    if platform == SocialPlatform.YOUTUBE:
        if not videos:
            errors.append("YouTube requires a video file (MP4, MOV, or WEBM). Image-only or text-only posts are unsupported.")
        effective_title = (title or "").strip()
        if not effective_title:
            errors.append("YouTube requires a video title.")
        elif len(effective_title) > 100:
            errors.append("YouTube video title cannot exceed 100 characters.")
        if len(caption) > 5000:
            errors.append("YouTube description cannot exceed 5,000 characters.")

    elif platform == SocialPlatform.INSTAGRAM:
        if not media_items:
            errors.append("Instagram Professional publishing requires at least one image or video.")
        if len(caption) > 2200:
            errors.append("Instagram caption cannot exceed 2,200 characters.")
        if len(hashtags) > 30:
            errors.append("Instagram supports a maximum of 30 hashtags per post.")
        if media_items and settings.MEDIA_STORAGE_PROVIDER == "local":
            warnings.append(
                "Local storage URLs are not reachable by Meta servers. Configure Cloudinary or Amazon S3 for live Instagram publishing."
            )

    elif platform == SocialPlatform.FACEBOOK:
        post_type = cfg.get("post_type", "feed")
        if post_type == "reel" and not videos:
            errors.append("Facebook Reels require a video file.")
        if not caption and not media_items:
            errors.append("Facebook posts require either text content or media.")
        if len(caption) > 63206:
            errors.append("Facebook post message exceeds 63,206 character limit.")

    return ValidationOutcome(valid=len(errors) == 0, errors=errors, warnings=warnings)


async def _load_media_bytes(media: Media) -> bytes:
    if media.storage_provider == StorageProvider.LOCAL:
        path = get_local_media_path(media.storage_key)
        if not path:
            raise PlatformAPIError(f"Local media file not found: {media.original_filename}")
        return path.read_bytes()

    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.get(media.url)
        if resp.status_code >= 400:
            raise PlatformAPIError(f"Failed to download media from cloud storage ({resp.status_code}).")
        return resp.content


def _resolve_public_url(media: Media) -> str:
    if media.url.startswith("http://") or media.url.startswith("https://"):
        return media.url
    settings = get_settings()
    return f"{settings.BACKEND_URL.rstrip('/')}{media.url}"


def _log_event(
    db: Session,
    *,
    workspace_id: UUID,
    post_id: UUID,
    post_target_id: Optional[UUID],
    job_id: Optional[UUID],
    level: LogLevel,
    event: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    log = PublishingLog(
        workspace_id=workspace_id,
        post_id=post_id,
        post_target_id=post_target_id,
        job_id=job_id,
        level=level,
        event=event,
        message=message,
        details=details,
    )
    db.add(log)


def _refresh_post_aggregate_status(db: Session, post: Post) -> None:
    targets = db.query(PostTarget).filter(PostTarget.post_id == post.id).all()
    if not targets:
        return
    statuses = {t.status for t in targets}
    if all(s == TargetStatus.PUBLISHED for s in statuses):
        post.status = PostStatus.PUBLISHED
        post.published_at = post.published_at or datetime.now(timezone.utc)
    elif all(s == TargetStatus.CANCELLED for s in statuses):
        post.status = PostStatus.CANCELLED
    elif any(s in {TargetStatus.PENDING, TargetStatus.QUEUED, TargetStatus.PUBLISHING} for s in statuses):
        post.status = PostStatus.PUBLISHING
    elif any(s == TargetStatus.PUBLISHED for s in statuses) and any(s == TargetStatus.FAILED for s in statuses):
        post.status = PostStatus.PARTIALLY_PUBLISHED
        post.published_at = post.published_at or datetime.now(timezone.utc)
    elif all(s == TargetStatus.FAILED for s in statuses):
        post.status = PostStatus.FAILED


async def execute_target_publish(
    db: Session,
    target_id: UUID,
    job_id: Optional[UUID] = None,
) -> PublishResult:
    settings = get_settings()
    target = db.query(PostTarget).filter(PostTarget.id == target_id).first()
    if not target:
        raise PlatformAPIError("Post target not found.", status_code=404)

    # Idempotency guard against duplicate publishing
    if target.status == TargetStatus.PUBLISHED and target.platform_post_id:
        return PublishResult(
            success=True,
            platform_post_id=target.platform_post_id,
            platform_post_url=target.platform_post_url,
            raw_response=target.platform_response or {},
        )

    post = db.query(Post).filter(Post.id == target.post_id).first()
    account = db.query(SocialAccount).filter(SocialAccount.id == target.social_account_id).first()
    if not post or not account:
        raise PlatformAPIError("Associated post or social account missing.", status_code=404)

    job = db.query(PublishingJob).filter(PublishingJob.id == job_id).first() if job_id else None

    target.status = TargetStatus.PUBLISHING
    target.error_message = None
    post.status = PostStatus.PUBLISHING
    if job:
        job.status = JobStatus.RUNNING
        job.attempt_count += 1
        job.started_at = job.started_at or datetime.now(timezone.utc)
    db.commit()

    _log_event(
        db,
        workspace_id=post.workspace_id,
        post_id=post.id,
        post_target_id=target.id,
        job_id=job.id if job else None,
        level=LogLevel.INFO,
        event="publish_started",
        message=f"Starting publish to {target.platform.value} ({account.account_name}).",
    )
    db.commit()

    media_links = (
        db.query(PostMedia, Media)
        .join(Media, Media.id == PostMedia.media_id)
        .filter(PostMedia.post_id == post.id)
        .order_by(PostMedia.display_order.asc())
        .all()
    )
    primary_media = [m for link, m in media_links if link.role != MediaRole.THUMBNAIL]
    thumbnail_media = next((m for link, m in media_links if link.role == MediaRole.THUMBNAIL), None)

    caption_text = build_caption_with_hashtags(
        target.custom_caption if target.custom_caption is not None else post.base_caption,
        post.hashtags or [],
    )
    title_text = target.custom_title or post.title or ""
    cfg = target.platform_config or {}

    try:
        # Development mock mode ONLY for explicitly flagged mock accounts
        if account.is_mock:
            if not settings.ENABLE_DEV_MOCK_MODE:
                raise PlatformAPIError(
                    "This account is a development mock account and ENABLE_DEV_MOCK_MODE is disabled.",
                    status_code=400,
                )
            mock_id = f"mock_{target.platform.value}_{str(target.id)[:8]}"
            result = PublishResult(
                success=True,
                platform_post_id=mock_id,
                platform_post_url=None,
                is_mock=True,
                raw_response={
                    "mock": True,
                    "notice": "DEV MOCK MODE ONLY — Not published to real social media API.",
                    "platform": target.platform.value,
                    "account_name": account.account_name,
                    "caption_preview": caption_text[:200],
                },
            )
        else:
            if account.status != AccountStatus.CONNECTED:
                raise PlatformAPIError(
                    f"Social account '{account.account_name}' status is '{account.status.value}'. Please reconnect it.",
                    status_code=401,
                )

            access_token = decrypt_token(account.access_token_encrypted)
            refresh_token = decrypt_token(account.refresh_token_encrypted)

            # Refresh YouTube token if expired or expiring within 2 minutes
            if target.platform == SocialPlatform.YOUTUBE and account.token_expires_at:
                exp = account.token_expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp <= datetime.now(timezone.utc) + timedelta(minutes=2):
                    refreshed = await refresh_youtube_access_token(refresh_token)
                    access_token = refreshed["access_token"]
                    account.access_token_encrypted = encrypt_token(access_token)
                    account.token_expires_at = compute_google_expiry(refreshed.get("expires_in"))
                    db.commit()

            first_media = primary_media[0] if primary_media else None

            if target.platform == SocialPlatform.FACEBOOK:
                local_bytes = await _load_media_bytes(first_media) if (first_media and first_media.storage_provider == StorageProvider.LOCAL) else None
                public_url = _resolve_public_url(first_media) if (first_media and first_media.storage_provider != StorageProvider.LOCAL) else None
                result = await publish_facebook_page_post(
                    page_id=account.platform_account_id,
                    page_access_token=access_token,
                    message=caption_text,
                    media_type=first_media.media_type.value if first_media else None,
                    media_url=public_url,
                    local_file_bytes=local_bytes,
                    filename=first_media.original_filename if first_media else None,
                    post_type=cfg.get("post_type", "feed"),
                )

            elif target.platform == SocialPlatform.INSTAGRAM:
                if not first_media:
                    raise PlatformAPIError("Instagram requires an image or video.")
                result = await publish_instagram_media(
                    ig_user_id=account.platform_account_id,
                    access_token=access_token,
                    caption=caption_text,
                    media_type=first_media.media_type.value,
                    public_media_url=_resolve_public_url(first_media),
                )

            elif target.platform == SocialPlatform.YOUTUBE:
                video_item = next((m for m in primary_media if m.media_type == MediaType.VIDEO), None)
                if not video_item:
                    raise PlatformAPIError("YouTube requires a video file.")
                video_bytes = await _load_media_bytes(video_item)
                thumb_bytes = await _load_media_bytes(thumbnail_media) if thumbnail_media else None
                tags = cfg.get("tags") if isinstance(cfg.get("tags"), list) else post.hashtags
                result = await upload_youtube_video(
                    access_token=access_token,
                    video_bytes=video_bytes,
                    mime_type=video_item.mime_type,
                    title=title_text or "Untitled Video",
                    description=target.custom_description or caption_text,
                    tags=tags,
                    privacy_status=cfg.get("privacy_status", "private"),
                    category_id=str(cfg.get("category_id", "22")),
                    thumbnail_bytes=thumb_bytes,
                    thumbnail_mime=thumbnail_media.mime_type if thumbnail_media else "image/jpeg",
                )
            else:
                raise PlatformAPIError(f"Unsupported platform: {target.platform}")

        # Mark target succeeded
        now = datetime.now(timezone.utc)
        target.status = TargetStatus.PUBLISHED
        target.platform_post_id = result.platform_post_id
        target.platform_post_url = result.platform_post_url
        target.platform_response = result.raw_response
        target.published_at = now
        target.error_message = None

        if job:
            job.status = JobStatus.SUCCEEDED
            job.completed_at = now
            job.last_error = None

        _refresh_post_aggregate_status(db, post)
        _log_event(
            db,
            workspace_id=post.workspace_id,
            post_id=post.id,
            post_target_id=target.id,
            job_id=job.id if job else None,
            level=LogLevel.INFO,
            event="publish_succeeded_mock" if result.is_mock else "publish_succeeded",
            message=(
                f"[DEV MOCK] Simulated publish to {target.platform.value} ({account.account_name})."
                if result.is_mock
                else f"Successfully published to {target.platform.value} ({account.account_name})."
            ),
            details={"platform_post_id": result.platform_post_id, "is_mock": result.is_mock},
        )
        db.add(
            Notification(
                workspace_id=post.workspace_id,
                user_id=post.created_by,
                type="publish_success",
                title=f"Published to {target.platform.value.title()}" + (" (Mock)" if result.is_mock else ""),
                message=f"Post '{post.title or caption_text[:40]}' published to {account.account_name}.",
                link="/published",
            )
        )
        db.commit()
        return result

    except PlatformAPIError as exc:
        target.status = TargetStatus.FAILED
        target.error_message = exc.message
        target.platform_response = exc.raw_response

        if job:
            if exc.retryable and job.attempt_count < job.max_attempts:
                job.status = JobStatus.RETRYING
                job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=30 * job.attempt_count)
            else:
                job.status = JobStatus.FAILED
                job.completed_at = datetime.now(timezone.utc)
            job.last_error = exc.message

        _refresh_post_aggregate_status(db, post)
        _log_event(
            db,
            workspace_id=post.workspace_id,
            post_id=post.id,
            post_target_id=target.id,
            job_id=job.id if job else None,
            level=LogLevel.ERROR,
            event="publish_failed",
            message=exc.message,
            details={"error_code": exc.error_code, "retryable": exc.retryable},
        )
        db.add(
            Notification(
                workspace_id=post.workspace_id,
                user_id=post.created_by,
                type="publish_failed",
                title=f"Publish failed on {target.platform.value.title()}",
                message=exc.message,
                link="/scheduled",
            )
        )
        db.commit()
        raise

    except Exception as exc:
        target.status = TargetStatus.FAILED
        target.error_message = str(exc)
        if job:
            job.status = JobStatus.FAILED
            job.last_error = str(exc)
            job.completed_at = datetime.now(timezone.utc)
        _refresh_post_aggregate_status(db, post)
        _log_event(
            db,
            workspace_id=post.workspace_id,
            post_id=post.id,
            post_target_id=target.id,
            job_id=job.id if job else None,
            level=LogLevel.ERROR,
            event="publish_unexpected_error",
            message=str(exc),
        )
        db.commit()
        raise PlatformAPIError(str(exc), status_code=500)


def run_target_publish_sync(db: Session, target_id: UUID, job_id: Optional[UUID] = None) -> PublishResult:
    return asyncio.run(execute_target_publish(db, target_id, job_id))

