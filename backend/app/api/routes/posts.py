from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_workspace_roles
from app.db.session import get_db
from app.models.media import Media
from app.models.post import Post, PostMedia, PostStatus, PostTarget, TargetStatus
from app.models.publishing import JobStatus, PublishingJob
from app.models.social_account import SocialAccount
from app.models.user import User
from app.models.workspace import WorkspaceRole
from app.schemas.media import MediaResponse
from app.schemas.post import (
    PostCreate,
    PostResponse,
    PostTargetResponse,
    PostUpdate,
    PostValidationRequest,
    TargetValidationIssue,
)
from app.services.platforms.base import PlatformAPIError
from app.services.publishing_service import (
    build_caption_with_hashtags,
    execute_target_publish,
    validate_target_requirements,
)

router = APIRouter(prefix="/api/posts", tags=["Posts"])


def serialize_post(db: Session, post: Post) -> PostResponse:
    media_rows = (
        db.query(PostMedia, Media)
        .join(Media, Media.id == PostMedia.media_id)
        .filter(PostMedia.post_id == post.id)
        .order_by(PostMedia.display_order.asc())
        .all()
    )
    media_items = [MediaResponse.model_validate(m) for _, m in media_rows]

    target_rows = (
        db.query(PostTarget, SocialAccount)
        .join(SocialAccount, SocialAccount.id == PostTarget.social_account_id)
        .filter(PostTarget.post_id == post.id)
        .all()
    )
    targets = [
        PostTargetResponse(
            id=t.id,
            post_id=t.post_id,
            social_account_id=t.social_account_id,
            platform=t.platform,
            account_name=acc.account_name,
            custom_caption=t.custom_caption,
            custom_title=t.custom_title,
            custom_description=t.custom_description,
            platform_config=t.platform_config,
            status=t.status,
            platform_post_id=t.platform_post_id,
            platform_post_url=t.platform_post_url,
            error_message=t.error_message,
            published_at=t.published_at,
        )
        for t, acc in target_rows
    ]

    return PostResponse(
        id=post.id,
        workspace_id=post.workspace_id,
        created_by=post.created_by,
        title=post.title,
        base_caption=post.base_caption,
        hashtags=post.hashtags or [],
        status=post.status,
        scheduled_at=post.scheduled_at,
        timezone=post.timezone,
        published_at=post.published_at,
        media_items=media_items,
        targets=targets,
        created_at=post.created_at,
        updated_at=post.updated_at,
    )


@router.get("", response_model=List[PostResponse])
def list_posts(
    status_filter: Optional[PostStatus] = Query(default=None, alias="status"),
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    query = db.query(Post).filter(Post.workspace_id == workspace.id)
    if status_filter:
        query = query.filter(Post.status == status_filter)
    posts = query.order_by(Post.created_at.desc()).all()
    return [serialize_post(db, p) for p in posts]


@router.post("/validate", response_model=List[TargetValidationIssue])
def validate_post_targets(
    payload: PostValidationRequest,
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    media_items = (
        db.query(Media)
        .filter(Media.workspace_id == workspace.id, Media.id.in_(payload.media_ids))
        .all()
        if payload.media_ids
        else []
    )
    results: List[TargetValidationIssue] = []
    for t in payload.targets:
        acc = (
            db.query(SocialAccount)
            .filter(SocialAccount.id == t.social_account_id, SocialAccount.workspace_id == workspace.id)
            .first()
        )
        if not acc:
            results.append(
                TargetValidationIssue(
                    social_account_id=t.social_account_id,
                    platform="facebook",
                    valid=False,
                    errors=["Selected social account does not belong to this workspace."],
                    warnings=[],
                )
            )
            continue
        caption = build_caption_with_hashtags(
            t.custom_caption if t.custom_caption is not None else payload.base_caption,
            payload.hashtags,
        )
        outcome = validate_target_requirements(
            platform=acc.platform,
            caption=caption,
            title=t.custom_title,
            hashtags=payload.hashtags,
            media_items=media_items,
            platform_config=t.platform_config,
        )
        results.append(
            TargetValidationIssue(
                social_account_id=acc.id,
                platform=acc.platform,
                valid=outcome.valid,
                errors=outcome.errors,
                warnings=outcome.warnings,
            )
        )
    return results


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: PostCreate,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx

    if payload.action in {"schedule", "publish_now"} and not payload.targets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one connected social account to publish or schedule.",
        )

    scheduled_utc = None
    if payload.action == "schedule":
        if not payload.scheduled_at:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="scheduled_at timestamp is required when scheduling a post.",
            )
        scheduled_utc = (
            payload.scheduled_at.replace(tzinfo=timezone.utc)
            if payload.scheduled_at.tzinfo is None
            else payload.scheduled_at.astimezone(timezone.utc)
        )
        if scheduled_utc <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scheduled time must be in the future.",
            )

    media_ids = [m.media_id for m in payload.media]
    media_map = {}
    if media_ids:
        rows = (
            db.query(Media)
            .filter(Media.workspace_id == workspace.id, Media.id.in_(media_ids))
            .all()
        )
        media_map = {m.id: m for m in rows}
        if len(media_map) != len(set(media_ids)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid media reference.")

    media_list = [media_map[m.media_id] for m in payload.media]

    # Validate each target platform requirements for non-draft actions
    account_map = {}
    for t in payload.targets:
        acc = (
            db.query(SocialAccount)
            .filter(SocialAccount.id == t.social_account_id, SocialAccount.workspace_id == workspace.id)
            .first()
        )
        if not acc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid social account target.")
        account_map[acc.id] = acc

        if payload.action in {"schedule", "publish_now"}:
            caption = build_caption_with_hashtags(
                t.custom_caption if t.custom_caption is not None else payload.base_caption,
                payload.hashtags,
            )
            outcome = validate_target_requirements(
                platform=acc.platform,
                caption=caption,
                title=t.custom_title or payload.title,
                hashtags=payload.hashtags,
                media_items=media_list,
                platform_config=t.platform_config,
            )
            if not outcome.valid:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{acc.platform.value.title()} ({acc.account_name}): {'; '.join(outcome.errors)}",
                )

    initial_status = PostStatus.DRAFT
    if payload.action == "schedule":
        initial_status = PostStatus.SCHEDULED
    elif payload.action == "publish_now":
        initial_status = PostStatus.PUBLISHING

    post = Post(
        workspace_id=workspace.id,
        created_by=current_user.id,
        title=payload.title,
        base_caption=payload.base_caption,
        hashtags=payload.hashtags,
        status=initial_status,
        scheduled_at=scheduled_utc,
        timezone=payload.timezone or current_user.timezone or "UTC",
    )
    db.add(post)
    db.flush()

    for idx, m_in in enumerate(payload.media):
        db.add(
            PostMedia(
                post_id=post.id,
                media_id=m_in.media_id,
                display_order=m_in.display_order or idx,
                role=m_in.role,
            )
        )

    created_targets: List[PostTarget] = []
    for t_in in payload.targets:
        acc = account_map[t_in.social_account_id]
        pt = PostTarget(
            post_id=post.id,
            social_account_id=acc.id,
            platform=acc.platform,
            custom_caption=t_in.custom_caption,
            custom_title=t_in.custom_title,
            custom_description=t_in.custom_description,
            platform_config=t_in.platform_config or {},
            status=TargetStatus.PENDING,
        )
        db.add(pt)
        created_targets.append(pt)

    db.commit()
    db.refresh(post)

    # Execute immediate publishing per target if publish_now
    if payload.action == "publish_now":
        for pt in created_targets:
            job = PublishingJob(
                post_id=post.id,
                post_target_id=pt.id,
                workspace_id=workspace.id,
                status=JobStatus.PENDING,
                idempotency_key=f"now:{post.id}:{pt.id}:{int(datetime.now(timezone.utc).timestamp())}",
            )
            db.add(job)
            db.commit()
            try:
                await execute_target_publish(db, pt.id, job.id)
            except PlatformAPIError:
                # Target error is already recorded on PostTarget & PublishingLog; continue remaining targets
                pass

    return serialize_post(db, post)


@router.get("/{post_id}", response_model=PostResponse)
def get_post(
    post_id: UUID,
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    post = db.query(Post).filter(Post.id == post_id, Post.workspace_id == workspace.id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    return serialize_post(db, post)


@router.patch("/{post_id}", response_model=PostResponse)
def update_post(
    post_id: UUID,
    payload: PostUpdate,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    post = db.query(Post).filter(Post.id == post_id, Post.workspace_id == workspace.id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    if post.status in {PostStatus.PUBLISHING, PostStatus.PUBLISHED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot edit a post that is already publishing or published.",
        )

    if payload.title is not None:
        post.title = payload.title
    if payload.base_caption is not None:
        post.base_caption = payload.base_caption
    if payload.hashtags is not None:
        post.hashtags = payload.hashtags
    if payload.timezone is not None:
        post.timezone = payload.timezone
    if payload.scheduled_at is not None:
        sched = (
            payload.scheduled_at.replace(tzinfo=timezone.utc)
            if payload.scheduled_at.tzinfo is None
            else payload.scheduled_at.astimezone(timezone.utc)
        )
        post.scheduled_at = sched
        if post.status == PostStatus.DRAFT:
            post.status = PostStatus.SCHEDULED

    if payload.targets is not None:
        db.query(PostTarget).filter(PostTarget.post_id == post.id).delete()
        for t_in in payload.targets:
            acc = (
                db.query(SocialAccount)
                .filter(SocialAccount.id == t_in.social_account_id, SocialAccount.workspace_id == workspace.id)
                .first()
            )
            if not acc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid social account.")
            db.add(
                PostTarget(
                    post_id=post.id,
                    social_account_id=acc.id,
                    platform=acc.platform,
                    custom_caption=t_in.custom_caption,
                    custom_title=t_in.custom_title,
                    custom_description=t_in.custom_description,
                    platform_config=t_in.platform_config or {},
                    status=TargetStatus.PENDING,
                )
            )

    db.commit()
    db.refresh(post)
    return serialize_post(db, post)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: UUID,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    post = db.query(Post).filter(Post.id == post_id, Post.workspace_id == workspace.id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    db.delete(post)
    db.commit()

