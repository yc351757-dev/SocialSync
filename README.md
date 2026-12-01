# SocialSync — One Post. Everywhere.

SocialSync is a full-stack, multi-workspace Social Media Management SaaS platform built with **Next.js (TypeScript + Tailwind CSS)**, **FastAPI (Python + SQLAlchemy + Alembic)**, **PostgreSQL**, **Celery + Redis**, and official **Meta Graph API** (Facebook Pages & Instagram Professional) and **YouTube Data API v3** integrations.

---

## Core Features

- **Multi-Workspace SaaS & RBAC**: Register accounts, manage multiple brand/client workspaces, and assign `Owner`, `Admin`, `Editor`, or `Viewer` roles with strict workspace-level isolation.
- **Official OAuth 2.0 & Encrypted Token Storage**:
  - **Facebook Pages**: Meta Graph API (`pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `read_insights`) for feed posts, photos, videos, and Reels.
  - **Instagram Professional**: Instagram Graph API (`instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`) for images and Reels.
  - **YouTube Channels**: Google OAuth 2.0 + YouTube Data API v3 resumable video uploads (title, description, tags, privacy status, category, custom thumbnails) with automatic refresh token rotation.
  - **Security**: OAuth access/refresh tokens encrypted at rest via Fernet (`TOKEN_ENCRYPTION_KEY`), signed CSRF OAuth `state`, HTTP-only auth cookies + JWT Bearer tokens, `slowapi` rate limiting, and MIME/size upload validation.
  - **Development Mock Mode**: Clearly labelled `[DEV MOCK]` accounts when `ENABLE_DEV_MOCK_MODE=true` so local workflows can be tested safely without fabricating real API claims.
- **Multi-Platform Post Composer**: Upload images/videos, attach custom YouTube thumbnails, reuse assets from Media Library, write a shared caption + hashtags, customize per-platform fields, preview each network live, validate platform constraints before publishing, and save drafts, publish immediately, or schedule.
- **Scheduling Engine (Celery + Redis)**: Stores timestamps in UTC, renders in user's timezone, dispatches scheduled targets via Celery Beat + idempotency keys (preventing duplicate publishing), supports rescheduling, cancellation, exponential backoff retries, and full publishing logs.
- **Analytics Dashboard**: Syncs available official API metrics (never inventing unavailable data—unavailable fields are explicitly labelled `Unavailable`).

---

## Project Structure

```text
SocialSync/
├── .env.example              # Environment configuration template
├── docker-compose.yml        # PostgreSQL, Redis, FastAPI, Celery Worker/Beat, Next.js
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/              # Database migrations (12 tables, UUID PKs, FKs, indexes)
│   ├── tests/                # Pytest E2E integration tests
│   └── app/
│       ├── core/             # Config & security (JWT, bcrypt, Fernet, OAuth state)
│       ├── db/               # SQLAlchemy 2.0 engine & Base mixins
│       ├── models/           # 12 relational database models
│       ├── schemas/          # Pydantic v2 request/response schemas
│       ├── services/         # Storage (local/Cloudinary/S3), publishing, official APIs
│       ├── workers/          # Celery app & Beat scheduled-post dispatcher
│       └── api/routes/       # FastAPI routers (/api/auth, /api/posts, /api/accounts, ...)
└── frontend/
    ├── Dockerfile
    ├── package.json
    └── src/
        ├── app/              # Next.js App Router pages (all 11 sidebar sections + auth)
        ├── components/       # Dark mode layout shell, Sidebar, Topbar, PlatformIcon
        ├── context/          # AuthContext & workspace switcher
        ├── lib/              # Typed API client
        └── types/            # Shared TypeScript domain interfaces
```

---

## Local Development Setup

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the project root and generate secrets:

```bash
cp .env.example .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Set `SECRET_KEY`, `JWT_SECRET_KEY`, and `TOKEN_ENCRYPTION_KEY` in `.env`.

### 2. Option A: Docker Compose (Recommended — includes PostgreSQL & Redis)

```bash
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

### 2. Option B: Manual Local Run

#### Backend (FastAPI + Alembic + Celery)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

# Apply database migrations (uses DATABASE_URL from .env; PostgreSQL recommended)
python -m alembic upgrade head

# Start API server
uvicorn app.main:app --reload --port 8000
```

In separate terminals (with Redis running):

```bash
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info
```

#### Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

---

## Official Social Media API Setup

### Meta (Facebook Pages & Instagram Professional)
1. Create an app in the [Meta for Developers](https://developers.facebook.com/) portal.
2. Add **Facebook Login for Business** and **Instagram Graph API** products.
3. Configure Authorized Redirect URIs:
   - `http://localhost:8000/api/accounts/facebook/callback`
   - `http://localhost:8000/api/accounts/instagram/callback`
4. Set `META_APP_ID` and `META_APP_SECRET` in `.env`.
5. Note: Instagram publishing requires **publicly reachable HTTPS media URLs**. Configure `MEDIA_STORAGE_PROVIDER=cloudinary` or `s3` for live Instagram publishing.

### Google / YouTube Data API v3
1. Create a project in [Google Cloud Console](https://console.cloud.google.com/) and enable **YouTube Data API v3** and **YouTube Analytics API**.
2. Configure OAuth Consent Screen and create an **OAuth 2.0 Client ID (Web Application)**.
3. Add Redirect URI: `http://localhost:8000/api/accounts/youtube/callback`.
4. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`.

---

## Running Tests

### Backend Tests
```bash
cd backend
python -m pytest -v
```

### Frontend Production Build Check
```bash
cd frontend
npm run build
```

---

## Production Deployment

1. **Managed PostgreSQL & Redis**: Provision PostgreSQL (e.g., Render PostgreSQL, Supabase, or Neon) and Redis (Upstash or Render Redis).
2. **Backend & Celery (Render / Railway / Fly.io)**:
   - Deploy `backend/` as a Web Service running `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
   - Deploy Background Worker (`celery -A app.workers.celery_app worker --loglevel=info`) and Beat scheduler (`celery -A app.workers.celery_app beat --loglevel=info`).
   - Set `APP_ENV=production`, `DEBUG=false`, `COOKIE_SECURE=true`, `ENABLE_DEV_MOCK_MODE=false`, `MEDIA_STORAGE_PROVIDER=cloudinary` (or `s3`), and production `FRONTEND_URL`/`BACKEND_URL`/OAuth redirect URIs.
3. **Frontend (Vercel)**:
   - Import `frontend/` into Vercel and set `NEXT_PUBLIC_API_URL` to your production backend URL.

