from datetime import datetime, timezone
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_workspace_roles
from app.api.routes.posts import serialize_post
from app.db.session import get_db
from app.models.post import Post, PostStatus, PostTarget, TargetStatus
from app.models.publishing import JobStatus, PublishingJob, PublishingLog
from app.models.workspace import WorkspaceRole
from app.schemas.post import PostResponse, PublishingJobResponse, PublishingLogResponse
from app.services.platforms.base import PlatformAPIError
from app.services.publishing_service import execute_target_publish

router = APIRouter(prefix="/api/publishing", tags=["Publishing"])


@router.post("/posts/{post_id}/publish-now", response_model=PostResponse)
async def publish_post_now(
    post_id: UUID,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    post = db.query(Post).filter(Post.id == post_id, Post.workspace_id == workspace.id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    targets = db.query(PostTarget).filter(PostTarget.post_id == post.id).all()
    if not targets:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Post has no target accounts.")

    post.status = PostStatus.PUBLISHING
    db.commit()

    for target in targets:
        if target.status == TargetStatus.PUBLISHED:
            continue
        job = PublishingJob(
            post_id=post.id,
            post_target_id=target.id,
            workspace_id=workspace.id,
            status=JobStatus.PENDING,
            idempotency_key=f"manual:{post.id}:{target.id}:{int(datetime.now(timezone.utc).timestamp())}",
        )
        db.add(job)
        db.commit()
        try:
            await execute_target_publish(db, target.id, job.id)
        except PlatformAPIError:
            pass

    db.refresh(post)
    return serialize_post(db, post)


@router.post("/targets/{target_id}/retry", response_model=PostResponse)
async def retry_target_publish(
    target_id: UUID,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    target = db.query(PostTarget).filter(PostTarget.id == target_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target not found.")
    post = db.query(Post).filter(Post.id == target.post_id, Post.workspace_id == workspace.id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Target does not belong to workspace.")
    if target.status == TargetStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Target is already published.")

    job = PublishingJob(
        post_id=post.id,
        post_target_id=target.id,
        workspace_id=workspace.id,
        status=JobStatus.PENDING,
        idempotency_key=f"retry:{post.id}:{target.id}:{int(datetime.now(timezone.utc).timestamp())}",
    )
    db.add(job)
    db.commit()
    try:
        await execute_target_publish(db, target.id, job.id)
    except PlatformAPIError:
        pass

    db.refresh(post)
    return serialize_post(db, post)


@router.get("/jobs", response_model=List[PublishingJobResponse])
def list_jobs(
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    return (
        db.query(PublishingJob)
        .filter(PublishingJob.workspace_id == workspace.id)
        .order_by(PublishingJob.created_at.desc())
        .limit(100)
        .all()
    )


@router.get("/logs", response_model=List[PublishingLogResponse])
def list_logs(
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    return (
        db.query(PublishingLog)
        .filter(PublishingLog.workspace_id == workspace.id)
        .order_by(PublishingLog.created_at.desc())
        .limit(150)
        .all()
    )

