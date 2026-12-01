from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_workspace_roles
from app.db.session import get_db
from app.models.media import Media, MediaType
from app.models.user import User
from app.models.workspace import WorkspaceRole
from app.schemas.media import MediaResponse
from app.services.storage_service import (
    delete_media_from_storage,
    save_media_bytes,
    validate_upload_file,
)

router = APIRouter(prefix="/api/media", tags=["Media Library"])


@router.get("", response_model=List[MediaResponse])
def list_media(
    q: Optional[str] = Query(default=None),
    media_type: Optional[MediaType] = Query(default=None),
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    query = db.query(Media).filter(Media.workspace_id == workspace.id)
    if media_type:
        query = query.filter(Media.media_type == media_type)
    if q:
        like_term = f"%{q.strip()}%"
        query = query.filter(Media.original_filename.ilike(like_term))
    return query.order_by(Media.created_at.desc()).all()


@router.post("/upload", response_model=MediaResponse, status_code=status.HTTP_201_CREATED)
async def upload_media(
    file: UploadFile = File(...),
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    content = await file.read()
    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    media_type, ext = validate_upload_file(file, size_bytes)
    mime_type = (file.content_type or "application/octet-stream").lower()

    provider, filename, storage_key, url, thumbnail_url = save_media_bytes(
        data=content,
        workspace_id=str(workspace.id),
        extension=ext,
        media_type=media_type,
        mime_type=mime_type,
    )

    media = Media(
        workspace_id=workspace.id,
        uploaded_by=current_user.id,
        filename=filename,
        original_filename=file.filename or filename,
        mime_type=mime_type,
        media_type=media_type,
        file_size_bytes=size_bytes,
        storage_provider=provider,
        storage_key=storage_key,
        url=url,
        thumbnail_url=thumbnail_url,
    )
    db.add(media)
    db.commit()
    db.refresh(media)
    return media


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_media(
    media_id: UUID,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    media = (
        db.query(Media)
        .filter(Media.id == media_id, Media.workspace_id == workspace.id)
        .first()
    )
    if not media:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media item not found.")

    delete_media_from_storage(media.storage_provider, media.storage_key, media.media_type)
    db.delete(media)
    db.commit()

