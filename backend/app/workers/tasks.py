import logging
from datetime import datetime, timezone
from uuid import UUID

from app.db.session import SessionLocal
from app.models.post import Post, PostStatus, PostTarget, TargetStatus
from app.models.publishing import JobStatus, PublishingJob
from app.services.platforms.base import PlatformAPIError
from app.services.publishing_service import run_target_publish_sync
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def publish_target_task(self, target_id: str, job_id: str | None = None):
    db = SessionLocal()
    try:
        tid = UUID(target_id)
        jid = UUID(job_id) if job_id else None
        result = run_target_publish_sync(db, tid, jid)
        return {
            "success": result.success,
            "platform_post_id": result.platform_post_id,
            "is_mock": result.is_mock,
        }
    except PlatformAPIError as exc:
        if exc.retryable and self.request.retries < self.max_retries:
            countdown = 30 * (2 ** self.request.retries)
            raise self.retry(exc=exc, countdown=countdown)
        return {"success": False, "error": exc.message}
    finally:
        db.close()


@celery_app.task
def dispatch_due_scheduled_posts():
    db = SessionLocal()
    dispatched = 0
    try:
        now = datetime.now(timezone.utc)
        due_posts = (
            db.query(Post)
            .filter(
                Post.status == PostStatus.SCHEDULED,
                Post.scheduled_at.isnot(None),
                Post.scheduled_at <= now,
            )
            .all()
        )
        for post in due_posts:
            # Transition atomically to prevent duplicate dispatch
            post.status = PostStatus.PUBLISHING
            targets = (
                db.query(PostTarget)
                .filter(
                    PostTarget.post_id == post.id,
                    PostTarget.status == TargetStatus.PENDING,
                )
                .all()
            )
            for target in targets:
                idem_key = f"sched:{post.id}:{target.id}"
                existing_job = (
                    db.query(PublishingJob)
                    .filter(PublishingJob.idempotency_key == idem_key)
                    .first()
                )
                if existing_job:
                    continue

                target.status = TargetStatus.QUEUED
                job = PublishingJob(
                    post_id=post.id,
                    post_target_id=target.id,
                    workspace_id=post.workspace_id,
                    status=JobStatus.PENDING,
                    scheduled_for=post.scheduled_at,
                    idempotency_key=idem_key,
                )
                db.add(job)
                db.flush()
                task = publish_target_task.delay(str(target.id), str(job.id))
                job.celery_task_id = task.id
                dispatched += 1

        db.commit()
        return {"dispatched": dispatched}
    except Exception as exc:
        logger.exception("Error dispatching scheduled posts: %s", exc)
        db.rollback()
        return {"dispatched": dispatched, "error": str(exc)}
    finally:
        db.close()

