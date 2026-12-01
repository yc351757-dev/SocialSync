from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.routes import (
    accounts,
    analytics,
    auth,
    media,
    notifications,
    posts,
    publishing,
    scheduler,
    users,
    workspaces,
)
from app.core.config import get_settings
from app.db.session import check_db_connection

settings = get_settings()
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.LOCAL_UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="SocialSync API",
    description="Production-ready Multi-Platform Social Media Management SaaS API",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount local uploads directory when using local storage
upload_path = Path(settings.LOCAL_UPLOAD_DIR)
upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

# Register all API routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(workspaces.router)
app.include_router(accounts.router)
app.include_router(media.router)
app.include_router(posts.router)
app.include_router(publishing.router)
app.include_router(scheduler.router)
app.include_router(analytics.router)
app.include_router(notifications.router)


@app.get("/api/health", tags=["System"])
@limiter.limit("60/minute")
def health_check(request: Request):
    db_ok, db_info = check_db_connection()
    return JSONResponse(
        status_code=200 if db_ok else 503,
        content={
            "status": "healthy" if db_ok else "degraded",
            "app": settings.APP_NAME,
            "environment": settings.APP_ENV,
            "database": {"connected": db_ok, "dialect": db_info},
            "integrations": {
                "facebook": settings.is_facebook_configured,
                "instagram": settings.is_instagram_configured,
                "youtube": settings.is_youtube_configured,
                "dev_mock_mode": settings.ENABLE_DEV_MOCK_MODE,
            },
        },
    )

