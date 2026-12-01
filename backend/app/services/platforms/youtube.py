import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.services.platforms.base import PlatformAPIError, PublishResult

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def build_youtube_oauth_url(state: str) -> str:
    settings = get_settings()
    if not settings.is_youtube_configured:
        raise PlatformAPIError(
            "Google OAuth credentials (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET) are not configured.",
            status_code=400,
            error_code="MISSING_CREDENTIALS",
        )
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.YOUTUBE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(YOUTUBE_SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"


async def exchange_youtube_code(code: str) -> Dict[str, Any]:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.YOUTUBE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            raise PlatformAPIError(
                data.get("error_description", data.get("error", "Failed to exchange Google OAuth code.")),
                status_code=resp.status_code,
                error_code=str(data.get("error", "GOOGLE_OAUTH_FAILED")),
                raw_response=data,
            )
        return data


async def refresh_youtube_access_token(refresh_token: str) -> Dict[str, Any]:
    settings = get_settings()
    if not refresh_token:
        raise PlatformAPIError(
            "YouTube refresh token is missing. Please reconnect the YouTube channel.",
            status_code=401,
            error_code="MISSING_REFRESH_TOKEN",
        )
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            raise PlatformAPIError(
                f"Failed to refresh YouTube token: {data.get('error_description', data.get('error', 'unknown'))}",
                status_code=resp.status_code,
                error_code="TOKEN_REFRESH_FAILED",
                raw_response=data,
            )
        return data


def _handle_google_error(resp: httpx.Response, default_msg: str) -> PlatformAPIError:
    try:
        data = resp.json()
    except Exception:
        data = {"raw": resp.text}
    err = data.get("error", {})
    msg = err.get("message", default_msg) if isinstance(err, dict) else default_msg
    errors_list = err.get("errors", []) if isinstance(err, dict) else []
    reason = errors_list[0].get("reason") if errors_list else None

    retryable = resp.status_code >= 500 or reason in {"backendError", "rateLimitExceeded"}
    if reason == "quotaExceeded":
        msg = "YouTube Data API daily quota exceeded. Try again after quota reset."
        retryable = False
    elif resp.status_code == 401:
        msg = f"YouTube OAuth token expired or invalid: {msg}"
    elif resp.status_code == 403:
        msg = f"YouTube API permission or quota error: {msg}"

    return PlatformAPIError(
        msg,
        status_code=resp.status_code,
        error_code=reason or str(resp.status_code),
        retryable=retryable,
        raw_response=data,
    )


async def fetch_youtube_channels(access_token: str) -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet,statistics", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if resp.status_code >= 400:
            raise _handle_google_error(resp, "Failed to retrieve YouTube channels.")
        return resp.json().get("items", [])


async def upload_youtube_video(
    access_token: str,
    video_bytes: bytes,
    mime_type: str,
    title: str,
    description: str,
    tags: Optional[List[str]] = None,
    privacy_status: str = "private",
    category_id: str = "22",
    thumbnail_bytes: Optional[bytes] = None,
    thumbnail_mime: str = "image/jpeg",
) -> PublishResult:
    metadata = {
        "snippet": {
            "title": (title or "Untitled Video")[:100],
            "description": (description or "")[:5000],
            "tags": tags or [],
            "categoryId": category_id or "22",
        },
        "status": {
            "privacyStatus": privacy_status if privacy_status in {"public", "unlisted", "private"} else "private",
            "selfDeclaredMadeForKids": False,
        },
    }

    async with httpx.AsyncClient(timeout=300.0) as client:
        # Step 1: Initiate resumable upload session
        init_resp = await client.post(
            "https://www.googleapis.com/upload/youtube/v3/videos",
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(len(video_bytes)),
                "X-Upload-Content-Type": mime_type or "video/mp4",
            },
            content=json.dumps(metadata),
        )
        if init_resp.status_code >= 400:
            raise _handle_google_error(init_resp, "Failed to initiate YouTube resumable upload.")

        upload_url = init_resp.headers.get("Location")
        if not upload_url:
            raise PlatformAPIError("YouTube resumable upload did not return a Location header.")

        # Step 2: Upload video bytes
        upload_resp = await client.put(
            upload_url,
            headers={
                "Content-Type": mime_type or "video/mp4",
                "Content-Length": str(len(video_bytes)),
            },
            content=video_bytes,
        )
        if upload_resp.status_code >= 400:
            raise _handle_google_error(upload_resp, "Failed to upload video payload to YouTube.")

        video_data = upload_resp.json()
        video_id = video_data.get("id")

        # Step 3: Optional custom thumbnail
        if thumbnail_bytes and video_id:
            thumb_resp = await client.post(
                "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                params={"videoId": video_id, "uploadType": "media"},
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": thumbnail_mime,
                },
                content=thumbnail_bytes,
            )
            if thumb_resp.status_code >= 400:
                # Non-fatal if channel is not verified for custom thumbnails; record in response
                video_data["thumbnail_warning"] = thumb_resp.text

        return PublishResult(
            success=True,
            platform_post_id=video_id,
            platform_post_url=f"https://www.youtube.com/watch?v={video_id}",
            raw_response=video_data,
        )


async def fetch_youtube_channel_metrics(access_token: str, channel_id: str) -> Dict[str, Optional[int]]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "statistics", "id": channel_id},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if resp.status_code >= 400:
            raise _handle_google_error(resp, "Failed to fetch YouTube channel statistics.")
        items = resp.json().get("items", [])
        if not items:
            return {"views": None, "followers": None}
        stats = items[0].get("statistics", {})
        return {
            "views": int(stats["viewCount"]) if "viewCount" in stats else None,
            "followers": int(stats["subscriberCount"]) if "subscriberCount" in stats else None,
        }


def compute_google_expiry(expires_in: Optional[int]) -> datetime:
    secs = int(expires_in) if expires_in else 3600
    return datetime.now(timezone.utc) + timedelta(seconds=secs)

