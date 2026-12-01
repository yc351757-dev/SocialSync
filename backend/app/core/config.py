from pathlib import Path
from typing import List, Optional, Tuple

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SocialSync"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-only-change-in-production-secret-key"
    TOKEN_ENCRYPTION_KEY: str = ""

    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Primary PostgreSQL connection URL (falls back to local sqlite only if explicitly set)
    DATABASE_URL: str = "sqlite:///./socialsync_dev.db"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    JWT_SECRET_KEY: str = "dev-only-jwt-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    ENABLE_DEV_MOCK_MODE: bool = True

    MEDIA_STORAGE_PROVIDER: str = "local"
    LOCAL_UPLOAD_DIR: str = str(BACKEND_DIR / "uploads")
    MAX_IMAGE_SIZE_MB: int = 25
    MAX_VIDEO_SIZE_MB: int = 512

    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""

    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "us-east-1"
    AWS_S3_BUCKET: str = ""

    META_APP_ID: str = ""
    META_APP_SECRET: str = ""
    META_GRAPH_API_VERSION: str = "v21.0"

    # Facebook Pages OAuth
    META_FACEBOOK_REDIRECT_URI: str = "http://localhost:8000/api/accounts/facebook/callback"
    META_FACEBOOK_CONFIG_ID: str = ""
    META_FACEBOOK_SCOPES: str = "pages_show_list,pages_read_engagement"
    META_FACEBOOK_ENABLE_PUBLISH_SCOPE: bool = False

    # Instagram Professional OAuth (Unified Login / Business Login)
    META_INSTAGRAM_APP_ID: str = ""
    META_INSTAGRAM_APP_SECRET: str = ""
    META_INSTAGRAM_REDIRECT_URI: str = "http://localhost:8000/api/accounts/instagram/callback"
    META_INSTAGRAM_CONFIG_ID: str = ""
    META_INSTAGRAM_SCOPES: str = (
        "instagram_basic,instagram_content_publish,instagram_manage_insights,"
        "pages_show_list,pages_read_engagement"
    )

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    YOUTUBE_REDIRECT_URI: str = "http://localhost:8000/api/accounts/youtube/callback"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "noreply@socialsync.app"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def effective_instagram_app_id(self) -> str:
        return (self.META_INSTAGRAM_APP_ID or self.META_APP_ID).strip()

    @property
    def effective_instagram_app_secret(self) -> str:
        return (self.META_INSTAGRAM_APP_SECRET or self.META_APP_SECRET).strip()

    @property
    def is_facebook_configured(self) -> bool:
        return bool(self.META_APP_ID and self.META_APP_SECRET)

    @property
    def is_instagram_configured(self) -> bool:
        return bool(self.effective_instagram_app_id and self.effective_instagram_app_secret)

    @property
    def is_youtube_configured(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID and self.GOOGLE_CLIENT_SECRET)

    @property
    def is_cloudinary_configured(self) -> bool:
        return bool(
            self.CLOUDINARY_CLOUD_NAME
            and self.CLOUDINARY_API_KEY
            and self.CLOUDINARY_API_SECRET
        )

    @property
    def is_s3_configured(self) -> bool:
        return bool(
            self.AWS_ACCESS_KEY_ID
            and self.AWS_SECRET_ACCESS_KEY
            and self.AWS_S3_BUCKET
        )

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_postgres_url(cls, v: str) -> str:
        # Render / Heroku style postgres:// -> postgresql+psycopg://
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+psycopg://", 1)
        if v.startswith("postgresql://") and "+psycopg" not in v:
            return v.replace("postgresql://", "postgresql+psycopg://", 1)
        return v


_cached_settings: Optional[Settings] = None
_cached_env_mtimes: Optional[Tuple[Optional[float], Optional[float]]] = None


def _env_mtimes() -> Tuple[Optional[float], Optional[float]]:
    root_env = ROOT_DIR / ".env"
    backend_env = BACKEND_DIR / ".env"
    return (
        root_env.stat().st_mtime if root_env.exists() else None,
        backend_env.stat().st_mtime if backend_env.exists() else None,
    )


def get_settings() -> Settings:
    global _cached_settings, _cached_env_mtimes
    mtimes = _env_mtimes()
    if _cached_settings is None or _cached_env_mtimes != mtimes:
        _cached_settings = Settings()
        _cached_env_mtimes = mtimes
    return _cached_settings


def clear_settings_cache() -> None:
    global _cached_settings, _cached_env_mtimes
    _cached_settings = None
    _cached_env_mtimes = None


get_settings.cache_clear = clear_settings_cache  # type: ignore[attr-defined]

