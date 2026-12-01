import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.services.platforms.base import PlatformAPIError, PublishResult

# Valid permissions for Instagram API with Unified Login (never Facebook-only pages_manage_posts or read_insights)
IG_SCOPES = [
    "instagram_basic",
    "instagram_content_publish",
    "instagram_manage_insights",
    "pages_show_list",
    "pages_read_engagement",
]

FORBIDDEN_IG_SCOPES = {"pages_manage_posts", "read_insights"}


def get_instagram_scopes() -> List[str]:
    settings = get_settings()
    raw = [s.strip() for s in settings.META_INSTAGRAM_SCOPES.split(",") if s.strip()]
    filtered = [s for s in raw if s not in FORBIDDEN_IG_SCOPES]
    return filtered or list(IG_SCOPES)


def _handle_instagram_meta_error(
    resp: httpx.Response, data: Dict[str, Any], default_msg: str
) -> PlatformAPIError:
    err = data.get("error", {}) if isinstance(data, dict) else {}
    code = err.get("code")
    retryable = code in {1, 2, 4, 17, 32, 613} or resp.status_code >= 500
    msg = err.get("message", default_msg)
    if code == 190:
        msg = f"Instagram access token expired or revoked: {msg}"
    elif code in {10, 200}:
        msg = f"Missing Instagram API permission or Meta App Review approval: {msg}"
    elif code in {4, 17, 32, 613}:
        msg = f"Instagram Graph API rate limit reached: {msg}"
    return PlatformAPIError(
        msg,
        status_code=resp.status_code,
        error_code=str(code) if code is not None else None,
        retryable=retryable,
        raw_response=data if isinstance(data, dict) else {},
    )


def build_instagram_oauth_url(state: str) -> str:
    """
    Builds the Meta OAuth authorization URL dedicated to Instagram Professional accounts
    (Instagram API with Unified Login).
    - When META_INSTAGRAM_CONFIG_ID is set, uses Meta's Unified Login `config_id` flow.
    - Otherwise requests only Instagram-compatible permissions (never Facebook-only scopes).
    """
    settings = get_settings()
    app_id = settings.effective_instagram_app_id
    if not settings.is_instagram_configured:
        raise PlatformAPIError(
            "Meta App credentials (META_APP_ID/META_INSTAGRAM_APP_ID and secret) are not configured for Instagram.",
            status_code=400,
            error_code="MISSING_CREDENTIALS",
        )

    params: Dict[str, str] = {
        "client_id": app_id,
        "redirect_uri": settings.META_INSTAGRAM_REDIRECT_URI,
        "state": state,
        "response_type": "code",
    }

    if settings.META_INSTAGRAM_CONFIG_ID.strip():
        params["config_id"] = settings.META_INSTAGRAM_CONFIG_ID.strip()
        params["override_default_response_type"] = "true"
    else:
        params["scope"] = ",".join(get_instagram_scopes())

    return f"https://www.facebook.com/{settings.META_GRAPH_API_VERSION}/dialog/oauth?{urlencode(params)}"


async def exchange_instagram_code(code: str) -> Dict[str, Any]:
    """
    Exchanges an Instagram OAuth authorization code using META_INSTAGRAM_REDIRECT_URI.
    Handles both Unified Login SUAT responses and standard short-lived -> long-lived token exchange.
    """
    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"
    app_id = settings.effective_instagram_app_id
    app_secret = settings.effective_instagram_app_secret

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{graph_base}/oauth/access_token",
            params={
                "client_id": app_id,
                "client_secret": app_secret,
                "redirect_uri": settings.META_INSTAGRAM_REDIRECT_URI,
                "code": code,
            },
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            raise _handle_instagram_meta_error(
                resp, data, "Failed to exchange Instagram OAuth authorization code."
            )

        access_token = data["access_token"]

        # If a short-lived user token was returned (expires_in present), exchange for 60-day token.
        # Unified Login System User Access Tokens (SUAT) typically do not expire and return no expires_in.
        if data.get("expires_in"):
            ll_resp = await client.get(
                f"{graph_base}/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": app_id,
                    "client_secret": app_secret,
                    "fb_exchange_token": access_token,
                },
            )
            if ll_resp.status_code == 200:
                ll_data = ll_resp.json()
                if "access_token" in ll_data:
                    return ll_data

        return data


def compute_instagram_expiry(expires_in: Optional[int]) -> Optional[datetime]:
    if not expires_in:
        return None
    return datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))


async def fetch_instagram_professional_accounts(access_token: str) -> List[Dict[str, Any]]:
    """
    Discovers authorized Instagram Professional (Business/Creator) accounts independently:
    1. Unified Login Business Portfolio assets (via /me?fields=client_business_id -> owned/client Instagram accounts).
    2. Page-linked Instagram Professional accounts (via /me/accounts?fields=...,instagram_business_account{...}).
    """
    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"
    discovered: Dict[str, Dict[str, Any]] = {}

    async with httpx.AsyncClient(timeout=20.0) as client:
        # 1. Check Unified Login Business Portfolio context (/me?fields=client_business_id)
        me_resp = await client.get(
            f"{graph_base}/me",
            params={"fields": "id,client_business_id", "access_token": access_token},
        )
        if me_resp.status_code == 200:
            me_data = me_resp.json()
            biz_id = me_data.get("client_business_id")
            if biz_id:
                for edge in ("owned_instagram_accounts", "client_instagram_accounts"):
                    ig_resp = await client.get(
                        f"{graph_base}/{biz_id}/{edge}",
                        params={
                            "fields": "id,username,profile_picture_url,followers_count",
                            "access_token": access_token,
                        },
                    )
                    if ig_resp.status_code == 200:
                        for ig in ig_resp.json().get("data", []):
                            if ig.get("id"):
                                discovered[ig["id"]] = {
                                    "ig_user_id": ig["id"],
                                    "username": ig.get("username"),
                                    "name": ig.get("username") or "Instagram Professional",
                                    "profile_picture_url": ig.get("profile_picture_url"),
                                    "followers_count": ig.get("followers_count"),
                                    "linked_page_id": None,
                                    "client_business_id": biz_id,
                                    "access_token": access_token,
                                }

        # 2. Discover Instagram Professional accounts linked to authorized Facebook Pages
        pages_resp = await client.get(
            f"{graph_base}/me/accounts",
            params={
                "fields": "id,name,access_token,instagram_business_account{id,username,profile_picture_url,followers_count}",
                "access_token": access_token,
            },
        )
        pages_data = pages_resp.json()
        if pages_resp.status_code == 200:
            for page in pages_data.get("data", []):
                ig = page.get("instagram_business_account")
                if ig and ig.get("id") and ig["id"] not in discovered:
                    discovered[ig["id"]] = {
                        "ig_user_id": ig["id"],
                        "username": ig.get("username"),
                        "name": ig.get("username") or page.get("name"),
                        "profile_picture_url": ig.get("profile_picture_url"),
                        "followers_count": ig.get("followers_count"),
                        "linked_page_id": page["id"],
                        "client_business_id": None,
                        "access_token": page.get("access_token") or access_token,
                    }
        elif not discovered and "error" in pages_data:
            raise _handle_instagram_meta_error(
                pages_resp,
                pages_data,
                "Failed to fetch authorized Instagram Professional accounts.",
            )

    return list(discovered.values())


async def publish_instagram_media(
    ig_user_id: str,
    access_token: str,
    caption: str,
    media_type: str,
    public_media_url: str,
) -> PublishResult:
    """
    Publishes image or Reel to an Instagram Professional Account using Meta Instagram Graph API.
    Requires a publicly accessible HTTPS media URL (Meta fetches the asset from URL).
    """
    if not public_media_url.startswith("https://") and not public_media_url.startswith("http://"):
        raise PlatformAPIError(
            "Instagram Graph API requires a publicly reachable HTTPS media URL. "
            "Configure Cloudinary or Amazon S3 in .env for Instagram publishing.",
            status_code=400,
            error_code="PUBLIC_URL_REQUIRED",
        )
    if "localhost" in public_media_url or "127.0.0.1" in public_media_url:
        raise PlatformAPIError(
            "Instagram Graph API cannot fetch media from localhost URLs. "
            "Configure Cloudinary or Amazon S3 storage so media URLs are publicly reachable.",
            status_code=400,
            error_code="LOCALHOST_URL_UNSUPPORTED",
        )

    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"

    async with httpx.AsyncClient(timeout=60.0) as client:
        create_payload: Dict[str, Any] = {
            "caption": caption,
            "access_token": access_token,
        }
        if media_type == "video":
            create_payload["media_type"] = "REELS"
            create_payload["video_url"] = public_media_url
        else:
            create_payload["image_url"] = public_media_url

        container_resp = await client.post(
            f"{graph_base}/{ig_user_id}/media",
            data=create_payload,
        )
        container_data = container_resp.json()
        if container_resp.status_code >= 400 or "error" in container_data:
            raise _handle_instagram_meta_error(
                container_resp, container_data, "Failed to create Instagram media container."
            )

        creation_id = container_data["id"]

        for _ in range(15):
            status_resp = await client.get(
                f"{graph_base}/{creation_id}",
                params={"fields": "status_code,status", "access_token": access_token},
            )
            status_data = status_resp.json()
            code = status_data.get("status_code")
            if code == "FINISHED" or (media_type == "image" and code in {None, "FINISHED"}):
                break
            if code in {"ERROR", "EXPIRED"}:
                raise PlatformAPIError(
                    f"Instagram media processing failed ({code}): {status_data.get('status', '')}",
                    status_code=400,
                    error_code=f"IG_CONTAINER_{code}",
                    raw_response=status_data,
                )
            await asyncio.sleep(2)

        publish_resp = await client.post(
            f"{graph_base}/{ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": access_token},
        )
        publish_data = publish_resp.json()
        if publish_resp.status_code >= 400 or "error" in publish_data:
            raise _handle_instagram_meta_error(
                publish_resp, publish_data, "Failed to publish Instagram media."
            )

        ig_media_id = publish_data["id"]
        permalink_resp = await client.get(
            f"{graph_base}/{ig_media_id}",
            params={"fields": "permalink", "access_token": access_token},
        )
        permalink = permalink_resp.json().get("permalink") if permalink_resp.status_code == 200 else None

        return PublishResult(
            success=True,
            platform_post_id=ig_media_id,
            platform_post_url=permalink or "https://www.instagram.com/",
            raw_response=publish_data,
        )


async def fetch_instagram_insights(ig_user_id: str, access_token: str) -> Dict[str, Optional[int]]:
    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"
    async with httpx.AsyncClient(timeout=20.0) as client:
        profile_resp = await client.get(
            f"{graph_base}/{ig_user_id}",
            params={"fields": "followers_count,media_count", "access_token": access_token},
        )
        profile_data = profile_resp.json()

        insights_resp = await client.get(
            f"{graph_base}/{ig_user_id}/insights",
            params={
                "metric": "reach,impressions",
                "period": "day",
                "access_token": access_token,
            },
        )
        insights_data = insights_resp.json()
        if insights_resp.status_code >= 400 or "error" in insights_data:
            raise _handle_instagram_meta_error(
                insights_resp, insights_data, "Failed to fetch Instagram insights."
            )

        out: Dict[str, Optional[int]] = {
            "followers": profile_data.get("followers_count"),
            "reach": None,
            "impressions": None,
        }
        for item in insights_data.get("data", []):
            name = item.get("name")
            vals = item.get("values", [])
            val = vals[-1].get("value") if vals else None
            if isinstance(val, (int, float)):
                if name == "reach":
                    out["reach"] = int(val)
                elif name == "impressions":
                    out["impressions"] = int(val)
        return out
