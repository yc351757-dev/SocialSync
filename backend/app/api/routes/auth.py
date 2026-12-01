import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_random_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    MeResponse,
    ResetPasswordRequest,
    UserCreate,
    UserLogin,
    UserResponse,
    VerifyEmailRequest,
    WorkspaceResponse,
)
from app.services.email_service import send_email

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base}-{secrets.token_hex(3)}"


def _get_user_workspaces(db: Session, user_id) -> List[WorkspaceResponse]:
    rows = (
        db.query(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .filter(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.created_at.asc())
        .all()
    )
    return [
        WorkspaceResponse(
            id=ws.id,
            name=ws.name,
            slug=ws.slug,
            owner_id=ws.owner_id,
            plan=ws.plan,
            role=role,
            created_at=ws.created_at,
        )
        for ws, role in rows
    ]


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key="socialsync_access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    response.set_cookie(
        key="socialsync_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, response: Response, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    verification_token = generate_random_token(24)
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_verified=False,
        verification_token=verification_token,
        timezone=payload.timezone or "UTC",
    )
    db.add(user)
    db.flush()

    ws_name = (payload.workspace_name or f"{user.full_name}'s Workspace").strip()
    workspace = Workspace(
        name=ws_name,
        slug=_slugify(ws_name),
        owner_id=user.id,
        plan="pro",
    )
    db.add(workspace)
    db.flush()

    membership = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=user.id,
        role=WorkspaceRole.OWNER,
        invited_by=user.id,
    )
    db.add(membership)
    db.commit()
    db.refresh(user)

    settings = get_settings()
    verify_link = f"{settings.FRONTEND_URL}/verify-email?token={verification_token}"
    send_email(
        user.email,
        "Verify your SocialSync email",
        f"<p>Welcome to SocialSync, {user.full_name}!</p><p>Verify your email: <a href='{verify_link}'>{verify_link}</a></p>",
    )

    access_token = create_access_token(str(user.id))
    refresh_token = create_refresh_token(str(user.id))
    _set_auth_cookies(response, access_token, refresh_token)

    return AuthResponse(
        access_token=access_token,
        user=UserResponse.model_validate(user),
        workspaces=_get_user_workspaces(db, user.id),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: UserLogin, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    access_token = create_access_token(str(user.id))
    refresh_token = create_refresh_token(str(user.id))
    _set_auth_cookies(response, access_token, refresh_token)

    return AuthResponse(
        access_token=access_token,
        user=UserResponse.model_validate(user),
        workspaces=_get_user_workspaces(db, user.id),
    )


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("socialsync_access_token")
    response.delete_cookie("socialsync_refresh_token")
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=MeResponse)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return MeResponse(
        user=UserResponse.model_validate(current_user),
        workspaces=_get_user_workspaces(db, current_user.id),
    )


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    settings = get_settings()
    if user:
        token = generate_random_token(24)
        user.reset_token = token
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        reset_link = f"{settings.FRONTEND_URL}/forgot-password?token={token}"
        send_email(
            user.email,
            "Reset your SocialSync password",
            f"<p>Click to reset your password: <a href='{reset_link}'>{reset_link}</a></p>",
        )
        if settings.APP_ENV == "development":
            return {
                "message": "If an account exists, a password reset link has been generated.",
                "dev_reset_token": token,
            }
    return {"message": "If an account exists, a password reset link has been sent."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token.")

    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.commit()
    return {"message": "Password reset successfully."}


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == payload.token).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token.")

    user.is_verified = True
    user.verification_token = None
    db.commit()
    return {"message": "Email verified successfully."}

