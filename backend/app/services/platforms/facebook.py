from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.services.platforms.base import PlatformAPIError, PublishResult

FB_SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
]


def get_facebook_scopes() -> List[str]:
    settings = get_settings()
    scopes = [s.strip() for s in settings.META_FACEBOOK_SCOPES.split(",") if s.strip()]
    # Never request deprecated read_insights; only include pages_manage_posts when explicitly enabled
    filtered = [
        s for s in scopes
        if s != "read_insights"
        and (s != "pages_manage_posts" or settings.META_FACEBOOK_ENABLE_PUBLISH_SCOPE)
    ]
    if settings.META_FACEBOOK_ENABLE_PUBLISH_SCOPE and "pages_manage_posts" not in filtered:
        filtered.append("pages_manage_posts")
    return filtered or list(FB_SCOPES)


def build_facebook_oauth_url(state: str) -> str:
    settings = get_settings()
    if not settings.is_facebook_configured:
        raise PlatformAPIError(
            "Meta App credentials (META_APP_ID, META_APP_SECRET) are not configured.",
            status_code=400,
            error_code="MISSING_CREDENTIALS",
        )
    params: Dict[str, str] = {
        "client_id": settings.META_APP_ID,
        "redirect_uri": settings.META_FACEBOOK_REDIRECT_URI,
        "state": state,
        "response_type": "code",
    }
    if settings.META_FACEBOOK_CONFIG_ID.strip():
        params["config_id"] = settings.META_FACEBOOK_CONFIG_ID.strip()
        params["override_default_response_type"] = "true"
    else:
        params["scope"] = ",".join(get_facebook_scopes())
    return f"https://www.facebook.com/{settings.META_GRAPH_API_VERSION}/dialog/oauth?{urlencode(params)}"


async def exchange_facebook_code(code: str, redirect_uri: Optional[str] = None) -> Dict[str, Any]:
    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"
    target_redirect = redirect_uri or settings.META_FACEBOOK_REDIRECT_URI

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{graph_base}/oauth/access_token",
            params={
                "client_id": settings.META_APP_ID,
                "client_secret": settings.META_APP_SECRET,
                "redirect_uri": target_redirect,
                "code": code,
            },
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            err = data.get("error", {})
            raise PlatformAPIError(
                err.get("message", "Failed to exchange Facebook OAuth code."),
                status_code=resp.status_code,
                error_code=str(err.get("code", "OAUTH_EXCHANGE_FAILED")),
                raw_response=data,
            )

        short_token = data["access_token"]

        # Exchange for long-lived user token (60 days)
        ll_resp = await client.get(
            f"{graph_base}/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": settings.META_APP_ID,
                "client_secret": settings.META_APP_SECRET,
                "fb_exchange_token": short_token,
            },
        )
        ll_data = ll_resp.json()
        if ll_resp.status_code == 200 and "access_token" in ll_data:
            return ll_data
        return data


async def fetch_facebook_pages(user_access_token: str) -> List[Dict[str, Any]]:
    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{graph_base}/me/accounts",
            params={
                "fields": "id,name,access_token,picture{url},fan_count,instagram_business_account{id,username,profile_picture_url,followers_count}",
                "access_token": user_access_token,
            },
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            err = data.get("error", {})
            raise PlatformAPIError(
                err.get("message", "Failed to fetch Facebook Pages. Ensure pages_show_list permission is granted."),
                status_code=resp.status_code,
                error_code=str(err.get("code", "FB_PAGES_ERROR")),
                raw_response=data,
            )
        return data.get("data", [])


def _handle_meta_error(resp: httpx.Response, data: Dict[str, Any], default_msg: str) -> PlatformAPIError:
    err = data.get("error", {})
    code = err.get("code")
    retryable = code in {1, 2, 4, 17, 32, 613} or resp.status_code >= 500
    msg = err.get("message", default_msg)
    if code in {190}:
        msg = f"Facebook access token expired or revoked: {msg}"
    elif code in {200, 10}:
        msg = f"Missing Facebook Page permission or App Review approval: {msg}"
    elif code in {4, 17, 32, 613}:
        msg = f"Meta Graph API rate limit reached: {msg}"
    return PlatformAPIError(
        msg,
        status_code=resp.status_code,
        error_code=str(code) if code is not None else None,
        retryable=retryable,
        raw_response=data,
    )


async def publish_facebook_page_post(
    page_id: str,
    page_access_token: str,
    message: str,
    media_type: Optional[str] = None,
    media_url: Optional[str] = None,
    local_file_bytes: Optional[bytes] = None,
    filename: Optional[str] = None,
    post_type: str = "feed",
) -> PublishResult:
    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"

    async with httpx.AsyncClient(timeout=120.0) as client:
        # 1) Video or Reel
        if media_type == "video":
            if post_type == "reel":
                # Step 1: Initialize Reels upload session
                init_resp = await client.post(
                    f"{graph_base}/{page_id}/video_reels",
                    data={
                        "upload_phase": "start",
                        "access_token": page_access_token,
                    },
                )
                init_data = init_resp.json()
                if init_resp.status_code >= 400 or "error" in init_data:
                    raise _handle_meta_error(init_resp, init_data, "Failed to start Facebook Reel upload.")

                video_id = init_data["video_id"]
                upload_url = init_data.get("upload_url", f"https://rupload.facebook.com/video-upload/{settings.META_GRAPH_API_VERSION}/{video_id}")

                if local_file_bytes:
                    up_resp = await client.post(
                        upload_url,
                        headers={
                            "Authorization": f"OAuth {page_access_token}",
                            "offset": "0",
                            "file_size": str(len(local_file_bytes)),
                        },
                        content=local_file_bytes,
                    )
                elif media_url:
                    up_resp = await client.post(
                        upload_url,
                        headers={
                            "Authorization": f"OAuth {page_access_token}",
                            "file_url": media_url,
                        },
                    )
                else:
                    raise PlatformAPIError("Video file or URL is required for Facebook Reels.")

                up_data = up_resp.json()
                if up_resp.status_code >= 400 or not up_data.get("success", True):
                    raise _handle_meta_error(up_resp, up_data, "Failed to upload Facebook Reel binary.")

                fin_resp = await client.post(
                    f"{graph_base}/{page_id}/video_reels",
                    data={
                        "upload_phase": "finish",
                        "video_id": video_id,
                        "video_state": "PUBLISHED",
                        "description": message,
                        "access_token": page_access_token,
                    },
                )
                fin_data = fin_resp.json()
                if fin_resp.status_code >= 400 or "error" in fin_data:
                    raise _handle_meta_error(fin_resp, fin_data, "Failed to finish Facebook Reel publish.")

                return PublishResult(
                    success=True,
                    platform_post_id=video_id,
                    platform_post_url=f"https://www.facebook.com/reel/{video_id}",
                    raw_response=fin_data,
                )

            # Standard Page Video
            if local_file_bytes:
                resp = await client.post(
                    f"{graph_base}/{page_id}/videos",
                    data={"description": message, "access_token": page_access_token},
                    files={"source": (filename or "video.mp4", local_file_bytes, "video/mp4")},
                )
            elif media_url:
                resp = await client.post(
                    f"{graph_base}/{page_id}/videos",
                    data={
                        "file_url": media_url,
                        "description": message,
                        "access_token": page_access_token,
                    },
                )
            else:
                raise PlatformAPIError("Video content missing for Facebook video post.")

            data = resp.json()
            if resp.status_code >= 400 or "error" in data:
                raise _handle_meta_error(resp, data, "Failed to publish Facebook Page video.")
            vid_id = data.get("id")
            return PublishResult(
                success=True,
                platform_post_id=vid_id,
                platform_post_url=f"https://www.facebook.com/{page_id}/videos/{vid_id}",
                raw_response=data,
            )

        # 2) Photo Post
        if media_type == "image":
            if local_file_bytes:
                resp = await client.post(
                    f"{graph_base}/{page_id}/photos",
                    data={"caption": message, "access_token": page_access_token},
                    files={"source": (filename or "image.jpg", local_file_bytes, "image/jpeg")},
                )
            elif media_url:
                resp = await client.post(
                    f"{graph_base}/{page_id}/photos",
                    data={
                        "url": media_url,
                        "caption": message,
                        "access_token": page_access_token,
                    },
                )
            else:
                raise PlatformAPIError("Image content missing for Facebook photo post.")

            data = resp.json()
            if resp.status_code >= 400 or "error" in data:
                raise _handle_meta_error(resp, data, "Failed to publish Facebook photo.")
            post_id = data.get("post_id") or data.get("id")
            return PublishResult(
                success=True,
                platform_post_id=post_id,
                platform_post_url=f"https://www.facebook.com/{post_id}",
                raw_response=data,
            )

        # 3) Text Feed Post
        resp = await client.post(
            f"{graph_base}/{page_id}/feed",
            data={"message": message, "access_token": page_access_token},
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            raise _handle_meta_error(resp, data, "Failed to publish Facebook feed post.")
        post_id = data.get("id")
        return PublishResult(
            success=True,
            platform_post_id=post_id,
            platform_post_url=f"https://www.facebook.com/{post_id}",
            raw_response=data,
        )


async def fetch_facebook_page_insights(page_id: str, page_access_token: str) -> Dict[str, Optional[int]]:
    settings = get_settings()
    graph_base = f"https://graph.facebook.com/{settings.META_GRAPH_API_VERSION}"
    metrics = ["page_impressions", "page_post_engagements", "page_video_views", "page_fans"]
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{graph_base}/{page_id}/insights",
            params={
                "metric": ",".join(metrics),
                "period": "day",
                "access_token": page_access_token,
            },
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            raise _handle_meta_error(resp, data, "Failed to fetch Facebook Page insights.")

        out: Dict[str, Optional[int]] = {
            "impressions": None,
            "engagements": None,
            "views": None,
            "followers": None,
        }
        for item in data.get("data", []):
            name = item.get("name")
            vals = item.get("values", [])
            val = vals[-1].get("value") if vals else None
            if isinstance(val, (int, float)):
                if name == "page_impressions":
                    out["impressions"] = int(val)
                elif name == "page_post_engagements":
                    out["engagements"] = int(val)
                elif name == "page_video_views":
                    out["views"] = int(val)
                elif name == "page_fans":
                    out["followers"] = int(val)
        return out


def compute_meta_expiry(expires_in: Optional[int]) -> Optional[datetime]:
    if not expires_in:
        return datetime.now(timezone.utc) + timedelta(days=60)
    return datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))

