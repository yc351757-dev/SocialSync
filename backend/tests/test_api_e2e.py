import io
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import create_oauth_state, verify_oauth_state
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_socialsync.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _register_user(client: TestClient, email: str, name: str = "Creator One"):
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": name,
            "password": "StrongPassword123!",
            "workspace_name": f"{name} Studio",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    token = data["access_token"]
    ws_id = data["workspaces"][0]["id"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Workspace-Id": ws_id,
    }, data


def test_health_endpoint(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["app"] == "SocialSync"


def test_oauth_state_signing_and_tamper_rejection():
    state = create_oauth_state("ws-123", "user-456", "youtube")
    verified = verify_oauth_state(state, expected_platform="youtube")
    assert verified is not None
    assert verified["workspace_id"] == "ws-123"
    assert verify_oauth_state(state, expected_platform="facebook") is None
    assert verify_oauth_state(state + "tamper") is None


def test_auth_workspace_isolation_and_rbac(client: TestClient):
    headers_a, user_a = _register_user(client, "alice@example.com", "Alice")
    headers_b, user_b = _register_user(client, "bob@example.com", "Bob")

    # Alice cannot access Bob's workspace
    cross = client.get(
        "/api/posts",
        headers={
            "Authorization": headers_a["Authorization"],
            "X-Workspace-Id": headers_b["X-Workspace-Id"],
        },
    )
    assert cross.status_code == 403

    # Alice adds Bob as viewer
    invite = client.post(
        "/api/workspaces/members",
        headers=headers_a,
        json={"email": "bob@example.com", "role": "viewer"},
    )
    assert invite.status_code == 201

    # Bob as viewer can list posts in Alice's workspace, but cannot create a post
    bob_in_alice = {
        "Authorization": headers_b["Authorization"],
        "X-Workspace-Id": headers_a["X-Workspace-Id"],
    }
    assert client.get("/api/posts", headers=bob_in_alice).status_code == 200
    create_denied = client.post(
        "/api/posts",
        headers=bob_in_alice,
        json={"base_caption": "Should fail", "action": "draft"},
    )
    assert create_denied.status_code == 403


def test_media_upload_validation_composer_and_scheduler(client: TestClient):
    headers, _ = _register_user(client, "creator@example.com", "Creator")

    # Reject unsupported file mime
    bad_upload = client.post(
        "/api/media/upload",
        headers=headers,
        files={"file": ("script.txt", b"hello", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # Upload valid image
    img_upload = client.post(
        "/api/media/upload",
        headers=headers,
        files={"file": ("cover.png", b"\x89PNG\r\n\x1a\nfakeimg", "image/png")},
    )
    assert img_upload.status_code == 201
    img_id = img_upload.json()["id"]

    # Connect dev mock accounts for Facebook & YouTube
    fb_acc = client.post(
        "/api/accounts/facebook/mock-connect",
        headers=headers,
        json={"account_name": "Test FB Page"},
    )
    assert fb_acc.status_code == 201
    fb_id = fb_acc.json()["id"]

    yt_acc = client.post(
        "/api/accounts/youtube/mock-connect",
        headers=headers,
        json={"account_name": "Test YT Channel"},
    )
    assert yt_acc.status_code == 201
    yt_id = yt_acc.json()["id"]

    # YouTube must reject image-only post during validation & publish
    yt_invalid = client.post(
        "/api/posts",
        headers=headers,
        json={
            "title": "Image on YouTube",
            "base_caption": "Test",
            "action": "publish_now",
            "media": [{"media_id": img_id, "display_order": 0, "role": "primary"}],
            "targets": [{"social_account_id": yt_id}],
        },
    )
    assert yt_invalid.status_code == 422

    # Publish image to Facebook mock account
    fb_pub = client.post(
        "/api/posts",
        headers=headers,
        json={
            "title": "Launch Photo",
            "base_caption": "Hello Facebook!",
            "hashtags": ["SocialSync", "Launch"],
            "action": "publish_now",
            "media": [{"media_id": img_id, "display_order": 0, "role": "primary"}],
            "targets": [{"social_account_id": fb_id}],
        },
    )
    assert fb_pub.status_code == 201, fb_pub.text
    pub_data = fb_pub.json()
    assert pub_data["status"] == "published"
    assert pub_data["targets"][0]["status"] == "published"

    # Schedule future post, then reschedule and cancel
    future_time = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    sched = client.post(
        "/api/posts",
        headers=headers,
        json={
            "title": "Scheduled Post",
            "base_caption": "Scheduled update",
            "action": "schedule",
            "scheduled_at": future_time,
            "targets": [{"social_account_id": fb_id}],
        },
    )
    assert sched.status_code == 201
    sched_id = sched.json()["id"]
    assert sched.json()["status"] == "scheduled"

    cancel = client.post(f"/api/scheduler/posts/{sched_id}/cancel", headers=headers)
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"

    # Analytics never invents metrics when no real API snapshots exist
    analytics = client.get("/api/analytics/overview", headers=headers)
    assert analytics.status_code == 200
    a_body = analytics.json()
    assert a_body["has_data"] is False
    assert a_body["total_views"] is None
    assert "views" in a_body["unavailable_metrics"]

    # Notifications recorded for publish
    notifs = client.get("/api/notifications", headers=headers)
    assert notifs.status_code == 200
    assert len(notifs.json()) >= 1


def test_separated_facebook_and_instagram_oauth_flows(client: TestClient, monkeypatch):
    from urllib.parse import parse_qs, urlparse
    from app.core.config import get_settings

    headers, _ = _register_user(client, "meta_sep@example.com", "Meta Tester")
    settings = get_settings()
    monkeypatch.setattr(settings, "META_APP_ID", "test-meta-app-id")
    monkeypatch.setattr(settings, "META_APP_SECRET", "test-meta-app-secret")
    monkeypatch.setattr(settings, "META_FACEBOOK_CONFIG_ID", "")
    monkeypatch.setattr(settings, "META_FACEBOOK_ENABLE_PUBLISH_SCOPE", False)
    monkeypatch.setattr(settings, "META_INSTAGRAM_CONFIG_ID", "")
    monkeypatch.setattr(
        settings,
        "META_INSTAGRAM_SCOPES",
        "instagram_basic,instagram_content_publish,pages_manage_posts,read_insights",
    )

    fb_res = client.get("/api/accounts/facebook/oauth-url", headers=headers)
    assert fb_res.status_code == 200
    fb_qs = parse_qs(urlparse(fb_res.json()["authorization_url"]).query)
    assert fb_qs["redirect_uri"] == [settings.META_FACEBOOK_REDIRECT_URI]
    fb_scopes = fb_qs["scope"][0].split(",")
    assert "read_insights" not in fb_scopes
    assert "pages_manage_posts" not in fb_scopes
    assert "pages_show_list" in fb_scopes
    assert "pages_read_engagement" in fb_scopes

    monkeypatch.setattr(settings, "META_FACEBOOK_ENABLE_PUBLISH_SCOPE", True)
    fb_pub_res = client.get("/api/accounts/facebook/oauth-url", headers=headers)
    assert fb_pub_res.status_code == 200
    fb_pub_scopes = parse_qs(urlparse(fb_pub_res.json()["authorization_url"]).query)["scope"][0].split(",")
    assert "pages_manage_posts" in fb_pub_scopes

    ig_res = client.get("/api/accounts/instagram/oauth-url", headers=headers)
    assert ig_res.status_code == 200
    ig_qs = parse_qs(urlparse(ig_res.json()["authorization_url"]).query)
    assert ig_qs["redirect_uri"] == [settings.META_INSTAGRAM_REDIRECT_URI]
    ig_scopes = ig_qs["scope"][0].split(",")
    assert "pages_manage_posts" not in ig_scopes
    assert "read_insights" not in ig_scopes
    assert "instagram_basic" in ig_scopes
    assert "instagram_content_publish" in ig_scopes

    # Unified Login config_id flow for Instagram
    monkeypatch.setattr(settings, "META_INSTAGRAM_CONFIG_ID", "1234567890")
    ig_unified = client.get("/api/accounts/instagram/oauth-url", headers=headers)
    assert ig_unified.status_code == 200
    ig_u_qs = parse_qs(urlparse(ig_unified.json()["authorization_url"]).query)
    assert ig_u_qs["config_id"] == ["1234567890"]
    assert ig_u_qs["override_default_response_type"] == ["true"]
    assert "scope" not in ig_u_qs

