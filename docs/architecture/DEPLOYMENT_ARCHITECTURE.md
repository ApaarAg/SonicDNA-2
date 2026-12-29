# Deployment Architecture

## 1. Docker Deployment Diagram

```mermaid
flowchart LR
    Client["Browser Client"]
    subgraph Host["Docker Compose / Container Runtime"]
        API["api container (python:3.12-slim, non-root sonicdna, port 8000, 1 CPU / 1GB RAM)"]
        PG["postgres container (postgres:16-alpine, port 5432, pg_isready healthcheck)"]
        VOL[("sonicdna_pgdata volume")]
    end

    Ext["External APIs (YouTube Music, YouTube v3, Jamendo, Gemini, SMTP)"]

    Client -->|"HTTP/HTTPS :8000"| API
    API -->|"DATABASE_URL (depends_on: service_healthy)"| PG
    PG --> VOL
    API -->|"Outbound HTTPS"| Ext
```

## 2. Container Image (`Dockerfile`)

- Base image: `python:3.12-slim`.
- Security: Dedicated non-root system user `sonicdna`.
- Copies `backend/`, `frontend/` (including pre-built `frontend/assets/photo-card-globe.js`), and `images/` into `/app/`.
- Startup command: `uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1 --timeout-graceful-shutdown 15`.
- `STOPSIGNAL SIGTERM` with 20s Compose `stop_grace_period`.
- Health check: `GET http://127.0.0.1:8000/health` every 30s (`timeout: 5s`, `retries: 3`, `start_period: 20s`).

## 3. CI/CD Pipeline (`.github/workflows/ci.yml`)

Six core/live jobs (plus the summary `release-readiness-gate` job) are defined in `.github/workflows/ci.yml`:

1. **`backend-and-frontend`**: Node 20 (`npm ci`, `npm run typecheck`, `npm run build`), Python 3.12 (`pip install`, `py_compile`, route uniqueness check, secret hygiene scan, `pytest`, inline HTML script `node --check`).
2. **`postgres16-schema-check`**: Real PostgreSQL 16 service container — Alembic migrations, table/index verification, backup/restore round-trip.
3. **`docker-build`**: Builds `sonicdna-2:ci`, boots container, verifies `/health`, validates graceful shutdown.
4. **`gemini-live-integration`**: Authenticated live Gemini check via `secrets.GEMINI_API_KEY`.
5. **`youtube-data-v3-live-integration`**: Authenticated live YouTube Data API v3 check.
6. **`jamendo-live-integration`**: Authenticated live Jamendo API v3 check.
7. **`release-readiness-gate`**: Aggregates results of `backend-and-frontend`, `postgres16-schema-check`, and `docker-build`.

## 4. Runtime Configuration Requirements

- **Required in production**: `SONICDNA_ENV=production`, `DATABASE_URL` (PostgreSQL 16), `SONICDNA_REQUIRE_POSTGRES=1`, strong random `SESSION_TOKEN_SECRET`, public HTTPS `FRONTEND_URL`, exact `CORS_ALLOW_ORIGINS`.
- **Optional feature credentials**: `GEMINI_API_KEY` (with `GEMINI_MODEL`, optional `GEMINI_FALLBACK_MODELS`, `GEMINI_MAX_RETRIES`), `YOUTUBE_API_KEY`, `JAMENDO_CLIENT_ID`, `SMTP_*`, `SONICDNA_ADMIN_TOKEN`.
- **No secrets in images**: Always inject runtime secrets via host environment / secret manager. GitHub Actions secrets apply only to CI jobs and do not automatically reach deployment hosts.
