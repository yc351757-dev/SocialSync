from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_workspace_roles
from app.db.session import get_db
from app.models.notification import Notification
from app.models.workspace import WorkspaceRole
from app.schemas.notification import NotificationResponse

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationResponse])
def list_notifications(
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    return (
        db.query(Notification)
        .filter(Notification.workspace_id == workspace.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )


@router.post("/{notification_id}/read", response_model=NotificationResponse)
def mark_read(
    notification_id: UUID,
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.workspace_id == workspace.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif


@router.post("/read-all")
def mark_all_read(
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    db.query(Notification).filter(
        Notification.workspace_id == workspace.id, Notification.is_read.is_(False)
    ).update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"message": "All notifications marked as read."}

