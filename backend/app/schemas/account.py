from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel

from app.models.social_account import AccountStatus, SocialPlatform


class SocialAccountResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    platform: SocialPlatform
    platform_account_id: str
    account_name: str
    username: Optional[str] = None
    profile_picture_url: Optional[str] = None
    status: AccountStatus
    scopes: Optional[List[str]] = None
    token_expires_at: Optional[datetime] = None
    last_synced_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None
    is_mock: bool = False
    created_at: datetime


class PlatformConfigInfo(BaseModel):
    configured: bool
    missing: List[str]


class IntegrationConfigStatusResponse(BaseModel):
    facebook: PlatformConfigInfo
    instagram: PlatformConfigInfo
    youtube: PlatformConfigInfo
    dev_mock_mode: bool
    storage_provider: str


class OAuthStartResponse(BaseModel):
    authorization_url: str
    platform: SocialPlatform


class MockConnectRequest(BaseModel):
    account_name: str
    username: Optional[str] = None

