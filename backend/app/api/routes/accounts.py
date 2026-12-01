import secrets
from datetime import datetime, timezone
from typing import List
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_workspace_roles
from app.core.config import get_settings
from app.core.security import create_oauth_state, encrypt_token, verify_oauth_state
from app.db.session import get_db
from app.models.notification import Notification
from app.models.social_account import AccountStatus, SocialAccount, SocialPlatform
from app.models.user import User
from app.models.workspace import WorkspaceRole
from app.schemas.account import (
    IntegrationConfigStatusResponse,
    MockConnectRequest,
    OAuthStartResponse,
    PlatformConfigInfo,
    SocialAccountResponse,
)
from app.services.platforms.base import PlatformAPIError
from app.services.platforms.facebook import (
    build_facebook_oauth_url,
    compute_meta_expiry,
    exchange_facebook_code,
    fetch_facebook_pages,
    get_facebook_scopes,
)
from app.services.platforms.instagram import (
    build_instagram_oauth_url,
    compute_instagram_expiry,
    exchange_instagram_code,
    fetch_instagram_professional_accounts,
    get_instagram_scopes,
)
from app.services.platforms.youtube import (
    YOUTUBE_SCOPES,
    build_youtube_oauth_url,
    compute_google_expiry,
    exchange_youtube_code,
    fetch_youtube_channels,
)

router = APIRouter(prefix="/api/accounts", tags=["Social Accounts"])


def _error_redirect(frontend_url: str, message: str) -> RedirectResponse:
    return RedirectResponse(f"{frontend_url}/accounts?{urlencode({'error': message})}")


def _to_account_response(acc: SocialAccount) -> SocialAccountResponse:
    return SocialAccountResponse(
        id=acc.id,
        workspace_id=acc.workspace_id,
        platform=acc.platform,
        platform_account_id=acc.platform_account_id,
        account_name=acc.account_name,
        username=acc.username,
        profile_picture_url=acc.profile_picture_url,
        status=acc.status,
        scopes=acc.scopes,
        token_expires_at=acc.token_expires_at,
        last_synced_at=acc.last_synced_at,
        metadata=acc.account_metadata,
        is_mock=acc.is_mock,
        created_at=acc.created_at,
    )


@router.get("/integration-status", response_model=IntegrationConfigStatusResponse)
def get_integration_status(
    ctx=Depends(require_workspace_roles(
        WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR, WorkspaceRole.VIEWER
    )),
):
    settings = get_settings()
    fb_missing = [k for k, v in [("META_APP_ID", settings.META_APP_ID), ("META_APP_SECRET", settings.META_APP_SECRET)] if not v]
    ig_missing = [
        k for k, v in [
            ("META_APP_ID / META_INSTAGRAM_APP_ID", settings.effective_instagram_app_id),
            ("META_APP_SECRET / META_INSTAGRAM_APP_SECRET", settings.effective_instagram_app_secret),
        ] if not v
    ]
    yt_missing = [k for k, v in [("GOOGLE_CLIENT_ID", settings.GOOGLE_CLIENT_ID), ("GOOGLE_CLIENT_SECRET", settings.GOOGLE_CLIENT_SECRET)] if not v]
    return IntegrationConfigStatusResponse(
        facebook=PlatformConfigInfo(configured=len(fb_missing) == 0, missing=fb_missing),
        instagram=PlatformConfigInfo(configured=len(ig_missing) == 0, missing=ig_missing),
        youtube=PlatformConfigInfo(configured=len(yt_missing) == 0, missing=yt_missing),
        dev_mock_mode=settings.ENABLE_DEV_MOCK_MODE,
        storage_provider=settings.MEDIA_STORAGE_PROVIDER,
    )


@router.get("", response_model=List[SocialAccountResponse])
def list_accounts(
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
    return [_to_account_response(a) for a in accounts]


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_account(
    account_id: UUID,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: Session = Depends(get_db),
):
    workspace, _ = ctx
    acc = (
        db.query(SocialAccount)
        .filter(SocialAccount.id == account_id, SocialAccount.workspace_id == workspace.id)
        .first()
    )
    if not acc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Social account not found.")
    db.delete(acc)
    db.commit()


def _upsert_account(
    db: Session,
    *,
    workspace_id: UUID,
    platform: SocialPlatform,
    platform_account_id: str,
    account_name: str,
    username: str | None,
    profile_picture_url: str | None,
    access_token: str,
    refresh_token: str | None,
    token_expires_at: datetime | None,
    scopes: List[str],
    metadata: dict,
    is_mock: bool = False,
) -> SocialAccount:
    acc = (
        db.query(SocialAccount)
        .filter(
            SocialAccount.workspace_id == workspace_id,
            SocialAccount.platform == platform,
            SocialAccount.platform_account_id == platform_account_id,
        )
        .first()
    )
    now = datetime.now(timezone.utc)
    if acc:
        acc.account_name = account_name
        acc.username = username
        acc.profile_picture_url = profile_picture_url
        acc.access_token_encrypted = encrypt_token(access_token)
        if refresh_token:
            acc.refresh_token_encrypted = encrypt_token(refresh_token)
        acc.token_expires_at = token_expires_at
        acc.scopes = scopes
        acc.status = AccountStatus.CONNECTED
        acc.account_metadata = metadata
        acc.is_mock = is_mock
        acc.last_synced_at = now
    else:
        acc = SocialAccount(
            workspace_id=workspace_id,
            platform=platform,
            platform_account_id=platform_account_id,
            account_name=account_name,
            username=username,
            profile_picture_url=profile_picture_url,
            access_token_encrypted=encrypt_token(access_token),
            refresh_token_encrypted=encrypt_token(refresh_token) if refresh_token else None,
            token_expires_at=token_expires_at,
            scopes=scopes,
            status=AccountStatus.CONNECTED,
            account_metadata=metadata,
            is_mock=is_mock,
            last_synced_at=now,
        )
        db.add(acc)
    return acc


# ================= FACEBOOK =================

@router.get("/facebook/oauth-url", response_model=OAuthStartResponse)
def facebook_oauth_url(
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    current_user: User = Depends(get_current_user),
):
    workspace, _ = ctx
    state = create_oauth_state(str(workspace.id), str(current_user.id), "facebook")
    try:
        url = build_facebook_oauth_url(state)
    except PlatformAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return OAuthStartResponse(authorization_url=url, platform=SocialPlatform.FACEBOOK)


@router.get("/facebook/callback")
async def facebook_oauth_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if error:
        return _error_redirect(settings.FRONTEND_URL, error_description or error)
    if not code or not state:
        return _error_redirect(settings.FRONTEND_URL, "Missing OAuth code or state")

    payload = verify_oauth_state(state, expected_platform="facebook")
    if not payload:
        return _error_redirect(settings.FRONTEND_URL, "Invalid or expired OAuth state")

    workspace_id = UUID(payload["workspace_id"])
    user_id = UUID(payload["user_id"])

    try:
        token_data = await exchange_facebook_code(code, settings.META_FACEBOOK_REDIRECT_URI)
        user_token = token_data["access_token"]
        expires_at = compute_meta_expiry(token_data.get("expires_in"))
        pages = await fetch_facebook_pages(user_token)
        if not pages:
            return _error_redirect(
                settings.FRONTEND_URL,
                "No Facebook Pages found for this account",
            )

        for page in pages:
            pic = page.get("picture", {}).get("data", {}).get("url")
            _upsert_account(
                db,
                workspace_id=workspace_id,
                platform=SocialPlatform.FACEBOOK,
                platform_account_id=page["id"],
                account_name=page["name"],
                username=page.get("name"),
                profile_picture_url=pic,
                access_token=page.get("access_token") or user_token,
                refresh_token=None,
                token_expires_at=expires_at,
                scopes=get_facebook_scopes(),
                metadata={"fan_count": page.get("fan_count")},
            )

        db.add(
            Notification(
                workspace_id=workspace_id,
                user_id=user_id,
                type="account_connected",
                title="Facebook Pages Connected",
                message=f"Connected {len(pages)} Facebook Page(s) via Meta Graph API.",
                link="/accounts",
            )
        )
        db.commit()
        return RedirectResponse(f"{settings.FRONTEND_URL}/accounts?connected=facebook")
    except PlatformAPIError as exc:
        return _error_redirect(settings.FRONTEND_URL, exc.message)


# ================= INSTAGRAM =================

@router.get("/instagram/oauth-url", response_model=OAuthStartResponse)
def instagram_oauth_url(
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    current_user: User = Depends(get_current_user),
):
    workspace, _ = ctx
    state = create_oauth_state(str(workspace.id), str(current_user.id), "instagram")
    try:
        url = build_instagram_oauth_url(state)
    except PlatformAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return OAuthStartResponse(authorization_url=url, platform=SocialPlatform.INSTAGRAM)


@router.get("/instagram/callback")
async def instagram_oauth_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if error:
        return _error_redirect(settings.FRONTEND_URL, error_description or error)
    if not code or not state:
        return _error_redirect(settings.FRONTEND_URL, "Missing OAuth code or state")

    payload = verify_oauth_state(state, expected_platform="instagram")
    if not payload:
        return _error_redirect(settings.FRONTEND_URL, "Invalid or expired OAuth state")

    workspace_id = UUID(payload["workspace_id"])
    user_id = UUID(payload["user_id"])

    try:
        token_data = await exchange_instagram_code(code)
        ig_token = token_data["access_token"]
        expires_at = compute_instagram_expiry(token_data.get("expires_in"))
        ig_accounts = await fetch_instagram_professional_accounts(ig_token)
        if not ig_accounts:
            return _error_redirect(
                settings.FRONTEND_URL,
                "No Instagram Professional accounts found for this Meta authorization",
            )

        for ig in ig_accounts:
            _upsert_account(
                db,
                workspace_id=workspace_id,
                platform=SocialPlatform.INSTAGRAM,
                platform_account_id=ig["ig_user_id"],
                account_name=f"@{ig['username']}" if ig.get("username") else ig["name"],
                username=ig.get("username"),
                profile_picture_url=ig.get("profile_picture_url"),
                access_token=ig["access_token"],
                refresh_token=None,
                token_expires_at=expires_at,
                scopes=get_instagram_scopes(),
                metadata={
                    "linked_page_id": ig.get("linked_page_id"),
                    "client_business_id": ig.get("client_business_id"),
                    "followers_count": ig.get("followers_count"),
                },
            )

        db.add(
            Notification(
                workspace_id=workspace_id,
                user_id=user_id,
                type="account_connected",
                title="Instagram Connected",
                message=f"Connected {len(ig_accounts)} Instagram Professional account(s).",
                link="/accounts",
            )
        )
        db.commit()
        return RedirectResponse(f"{settings.FRONTEND_URL}/accounts?connected=instagram")
    except PlatformAPIError as exc:
        return _error_redirect(settings.FRONTEND_URL, exc.message)


# ================= YOUTUBE =================

@router.get("/youtube/oauth-url", response_model=OAuthStartResponse)
def youtube_oauth_url(
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    current_user: User = Depends(get_current_user),
):
    workspace, _ = ctx
    state = create_oauth_state(str(workspace.id), str(current_user.id), "youtube")
    try:
        url = build_youtube_oauth_url(state)
    except PlatformAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return OAuthStartResponse(authorization_url=url, platform=SocialPlatform.YOUTUBE)


@router.get("/youtube/callback")
async def youtube_oauth_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if error:
        return _error_redirect(settings.FRONTEND_URL, error)
    if not code or not state:
        return _error_redirect(settings.FRONTEND_URL, "Missing OAuth code or state")

    payload = verify_oauth_state(state, expected_platform="youtube")
    if not payload:
        return _error_redirect(settings.FRONTEND_URL, "Invalid or expired OAuth state")

    workspace_id = UUID(payload["workspace_id"])
    user_id = UUID(payload["user_id"])

    try:
        token_data = await exchange_youtube_code(code)
        access_token = token_data["access_token"]
        refresh_token = token_data.get("refresh_token")
        expires_at = compute_google_expiry(token_data.get("expires_in"))
        channels = await fetch_youtube_channels(access_token)
        if not channels:
            return _error_redirect(
                settings.FRONTEND_URL,
                "No YouTube channels found for this Google account",
            )

        for ch in channels:
            snippet = ch.get("snippet", {})
            stats = ch.get("statistics", {})
            thumb = snippet.get("thumbnails", {}).get("default", {}).get("url")
            _upsert_account(
                db,
                workspace_id=workspace_id,
                platform=SocialPlatform.YOUTUBE,
                platform_account_id=ch["id"],
                account_name=snippet.get("title", "YouTube Channel"),
                username=snippet.get("customUrl"),
                profile_picture_url=thumb,
                access_token=access_token,
                refresh_token=refresh_token,
                token_expires_at=expires_at,
                scopes=YOUTUBE_SCOPES,
                metadata={
                    "subscriber_count": stats.get("subscriberCount"),
                    "video_count": stats.get("videoCount"),
                },
            )

        db.add(
            Notification(
                workspace_id=workspace_id,
                user_id=user_id,
                type="account_connected",
                title="YouTube Channel Connected",
                message=f"Connected {len(channels)} YouTube channel(s) via Google OAuth 2.0.",
                link="/accounts",
            )
        )
        db.commit()
        return RedirectResponse(f"{settings.FRONTEND_URL}/accounts?connected=youtube")
    except PlatformAPIError as exc:
        return _error_redirect(settings.FRONTEND_URL, exc.message)


# ================= DEVELOPMENT MOCK CONNECT (Explicitly Labelled) =================

@router.post("/{platform}/mock-connect", response_model=SocialAccountResponse, status_code=status.HTTP_201_CREATED)
def connect_dev_mock_account(
    platform: SocialPlatform,
    payload: MockConnectRequest,
    ctx=Depends(require_workspace_roles(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not settings.ENABLE_DEV_MOCK_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Development mock mode is disabled.",
        )

    workspace, _ = ctx
    mock_pid = f"mock_{platform.value}_{secrets.token_hex(4)}"
    acc = _upsert_account(
        db,
        workspace_id=workspace.id,
        platform=platform,
        platform_account_id=mock_pid,
        account_name=f"{payload.account_name.strip()} [DEV MOCK]",
        username=payload.username or mock_pid,
        profile_picture_url=None,
        access_token=f"mock-token-{secrets.token_hex(8)}",
        refresh_token=None,
        token_expires_at=None,
        scopes=["dev_mock_mode"],
        metadata={"dev_mock": True, "warning": "Simulated account for local development only."},
        is_mock=True,
    )
    db.commit()
    db.refresh(acc)
    return _to_account_response(acc)

