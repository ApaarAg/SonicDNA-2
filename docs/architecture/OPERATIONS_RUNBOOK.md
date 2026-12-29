# Operations Runbook

## 1. Local Setup (Docker Compose)

```bash
cp .env.example .env
# Optionally set GEMINI_API_KEY, YOUTUBE_API_KEY, JAMENDO_CLIENT_ID in .env
docker compose up --build
```

- Web app: `http://localhost:8000`
- Login page: `http://localhost:8000/login.html`
- Health check: `http://localhost:8000/health`
- API docs: `http://localhost:8000/docs`

## 2. Local Setup (Without Docker)

```bash
# 1. Backend
python -m venv .venv
pip install -r backend/requirements.txt
# Set SONICDNA_ENV=development, DISABLE_EMAIL_SCHEDULER=1, SONICDNA_ALLOW_SQLITE_PERSISTENCE=1
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000 --reload

# 2. Frontend Atlas Globe bundle (only needed if rebuilding Originkit mount)
npm ci
npm run typecheck
npm run build
```

## 3. Core Environment Variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `SONICDNA_ENV` | Yes | `development` or `production` |
| `DATABASE_URL` | Prod | PostgreSQL 16 connection URI |
| `SONICDNA_REQUIRE_POSTGRES` | Prod (`1`) | Fail fast if not PostgreSQL |
| `SONICDNA_ALLOW_SQLITE_PERSISTENCE` | Dev (`1`) | Allow SQLite fallback locally |
| `SESSION_TOKEN_SECRET` | Yes | Random >=32-char signing secret |
| `FRONTEND_URL` / `CORS_ALLOW_ORIGINS` | Yes | Allowed origin(s) for redirects & CORS |
| `GEMINI_API_KEY` | Optional | Live Gemini NL intent & personalized quotes |
| `GEMINI_MODEL` | Optional | Primary Gemini model ID |
| `GEMINI_FALLBACK_MODELS` | Optional | Comma-separated retryable fallback models |
| `GEMINI_MAX_RETRIES` | Optional | Bounded retries per model (capped at `2`) |
| `YOUTUBE_API_KEY` | Optional | Official YouTube Data API v3 |
| `JAMENDO_CLIENT_ID` | Optional | Jamendo API v3 licensed indie catalog |
| `DISABLE_EMAIL_SCHEDULER` | Optional | Set `1` to disable background email worker |
| `SONICDNA_MONITOR` / `SONICDNA_ADMIN_TOKEN` | Optional | Enable `/admin/health` diagnostics |

## 4. Verification & Testing Commands

```bash
# TypeScript check + Vite production build
npm run typecheck && npm run build

# Python syntax / critical lint
ruff check backend --select E9,F63,F7,F82

# Backend test suite
cd backend && pytest --ignore=test_live_e2e_suite.py

# Validate Docker Compose config
docker compose config --quiet
```

## 5. Troubleshooting & Provider Outages

- **Gemini 503 / 429 outages**: `gemini_adapter.py` automatically retries up to 3 attempts per model with jitter, respects `Retry-After`, tries `GEMINI_FALLBACK_MODELS` if configured, and falls back deterministically (`nl_discovery.extract_multi_facet_nl_intent` / `quote_engine` fallback). Music discovery continues without crashing.
- **YouTube track fails to play**: `handleYouTubePlayerError` surfaces the exact error class and triggers `POST /playback/recover`. Non-embeddable or region-locked tracks show an honest unavailable state with a YouTube Music link.
- **PostgreSQL startup failure**: Confirm `postgres` container passes `pg_isready` (`docker compose ps`) and `DATABASE_URL` matches `POSTGRES_*` values.
- **Legacy startup warnings (`SpotifyService` / `Groq`)**: Expected and non-fatal when those legacy env vars are unset.

## 6. Backup & Recovery

- Schedule automated daily `pg_dump` backups (>=14-day retention) or managed PostgreSQL Point-in-Time Recovery (PITR).
- Periodically verify restores into a staging PostgreSQL 16 database and check table row counts (mirrors CI's `postgres16-schema-check` backup/restore round-trip).
- Store `SESSION_TOKEN_SECRET` in a separate secret manager from database backups.
