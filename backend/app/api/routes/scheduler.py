from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_workspace_roles
from app.api.routes.posts import serialize_post
from app.db.session import get_db
from app.models.post import Post, PostStatus, PostTarget, TargetStatus
from app.models.publishing import JobStatus, PublishingJob
from app.models.workspace import WorkspaceRole
from app.schemas.post import PostResponse
from app.services.platforms.base import PlatformAPIError
from app.services.publishing_service import execute_target_publish

router = APIRouter(prefix="/api/scheduler", tags=["Scheduler"])


class RescheduleRequest(BaseModel):
    scheduled_at: datetime
    timezone: Optional[str] = None


@router.get("/calendar", response_model=List[PostResponse])
def get_calendar_posts(
    start: Optional[datetime] = Query(default=None),
    end: Optional[datetime] = Query(default=None),
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    query = db.query(Post).filter(
        Post.workspace_id == workspace.id,
        Post.status.in_([
            PostStatus.SCHEDULED,
            PostStatus.PUBLISHED,
            PostStatus.PARTIALLY_PUBLISHED,
            PostStatus.PUBLISHING,
            PostStatus.FAILED,
        ]),
    )
    if start:
        start_utc = start.replace(tzinfo=timezone.utc) if start.tzinfo is None else start.astimezone(timezone.utc)
        query = query.filter(
            (Post.scheduled_at >= start_utc) | (Post.published_at >= start_utc)
        )
    if end:
        end_utc = end.replace(tzinfo=timezone.utc) if end.tzinfo is None else end.astimezone(timezone.utc)
        query = query.filter(
            (Post.scheduled_at <= end_utc) | (Post.published_at <= end_utc)
        )

    posts = query.order_by(Post.scheduled_at.asc().nullslast(), Post.created_at.desc()).all()
    return [serialize_post(db, p) for p in posts]


@router.get("/scheduled", response_model=List[PostResponse])
def list_scheduled_posts(
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    posts = (
        db.query(Post)
        .filter(Post.workspace_id == workspace.id, Post.status == PostStatus.SCHEDULED)
        .order_by(Post.scheduled_at.asc())
        .all()
    )
    return [serialize_post(db, p) for p in posts]


@router.patch("/posts/{post_id}/reschedule", response_model=PostResponse)
def reschedule_post(
    post_id: UUID,
    payload: RescheduleRequest,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    post = db.query(Post).filter(Post.id == post_id, Post.workspace_id == workspace.id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    if post.status not in {PostStatus.SCHEDULED, PostStatus.DRAFT, PostStatus.CANCELLED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only scheduled, draft, or cancelled posts can be rescheduled.",
        )

    sched = (
        payload.scheduled_at.replace(tzinfo=timezone.utc)
        if payload.scheduled_at.tzinfo is None
        else payload.scheduled_at.astimezone(timezone.utc)
    )
    if sched <= datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Scheduled time must be in the future.")

    post.scheduled_at = sched
    post.status = PostStatus.SCHEDULED
    if payload.timezone:
        post.timezone = payload.timezone
    for t in db.query(PostTarget).filter(PostTarget.post_id == post.id).all():
        if t.status == TargetStatus.CANCELLED:
            t.status = TargetStatus.PENDING
    db.commit()
    db.refresh(post)
    return serialize_post(db, post)


@router.post("/posts/{post_id}/cancel", response_model=PostResponse)
def cancel_scheduled_post(
    post_id: UUID,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    post = db.query(Post).filter(Post.id == post_id, Post.workspace_id == workspace.id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    if post.status != PostStatus.SCHEDULED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only scheduled posts can be cancelled.")

    post.status = PostStatus.CANCELLED
    db.query(PostTarget).filter(
        PostTarget.post_id == post.id, PostTarget.status.in_([TargetStatus.PENDING, TargetStatus.QUEUED])
    ).update({"status": TargetStatus.CANCELLED}, synchronize_session=False)
    db.query(PublishingJob).filter(
        PublishingJob.post_id == post.id, PublishingJob.status.in_([JobStatus.PENDING, JobStatus.RETRYING])
    ).update({"status": JobStatus.CANCELLED}, synchronize_session=False)
    db.commit()
    db.refresh(post)
    return serialize_post(db, post)


@router.post("/run-due")
async def run_due_scheduled_posts_now(
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    """Manual/fallback trigger for environments without an active Celery Beat worker."""
    workspace, _ = ctx
    now = datetime.now(timezone.utc)
    due_posts = (
        db.query(Post)
        .filter(
            Post.workspace_id == workspace.id,
            Post.status == PostStatus.SCHEDULED,
            Post.scheduled_at.isnot(None),
            Post.scheduled_at <= now,
        )
        .all()
    )
    processed = 0
    for post in due_posts:
        post.status = PostStatus.PUBLISHING
        db.commit()
        targets = (
            db.query(PostTarget)
            .filter(PostTarget.post_id == post.id, PostTarget.status == TargetStatus.PENDING)
            .all()
        )
        for target in targets:
            idem_key = f"sched:{post.id}:{target.id}"
            if db.query(PublishingJob).filter(PublishingJob.idempotency_key == idem_key).first():
                continue
            job = PublishingJob(
                post_id=post.id,
                post_target_id=target.id,
                workspace_id=workspace.id,
                status=JobStatus.PENDING,
                scheduled_for=post.scheduled_at,
                idempotency_key=idem_key,
            )
            db.add(job)
            db.commit()
            try:
                await execute_target_publish(db, target.id, job.id)
            except PlatformAPIError:
                pass
            processed += 1
    return {"processed_targets": processed}

