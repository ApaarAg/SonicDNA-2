# SonicDNA-2 Production Deployment

SonicDNA-2 deploys as a single FastAPI service (`backend/main.py`) that serves the API endpoints alongside the static frontend (`frontend/index.html`, `frontend/login.html`, `/frontend/*`) and image assets (`/images/*`).

---

## Container Deployment (Recommended)

1. Build the production image from the repository root:
   ```bash
   docker build -t sonicdna-2:latest .
   ```
   The `Dockerfile` uses `python:3.12-slim`, sets `WORKDIR /app/backend`, installs `backend/requirements.txt`, copies `backend/`, `frontend/`, and `images/`, exposes port `8000`, and runs:
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000
   ```
2. Provide all required environment variables from [`backend/.env.production.example`](../backend/.env.production.example) via your orchestrator or hosting secret manager.
3. For local full-stack verification with PostgreSQL 16, run:
   ```bash
   docker compose up --build
   ```

---

## Direct Host Deployment (Render, Railway, Fly.io, VM)

1. Set all variables from `backend/.env.production.example` in the hosting secret manager (`SONICDNA_ENV=production`, `DATABASE_URL`, `SESSION_TOKEN_SECRET`, `SPOTIFY_TOKEN_ENCRYPTION_KEY`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI`, `FRONTEND_URL`, `CORS_ALLOW_ORIGINS`, `GROQ_API_KEY`, `GROQ_MODEL`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `SONICDNA_ADMIN_TOKEN`, `SMTP_*`).
2. Run the FastAPI app from `backend/main.py` with the working directory set to `backend/`:
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000
   ```
   `backend/main.py` resolves `../frontend` and `../images` relative to `backend/`.
3. Expose HTTPS through your hosting provider or load balancer.
4. Configure health and readiness probes:
   - `/ready` for deploy readiness checks (returns HTTP 200 when production config, database, and core engines are ready, or 503 if production config has errors).
   - `/health` for lightweight service health booleans.
   - `/admin/health` only with `SONICDNA_MONITOR=1` for internal operations.

---

## Release Gate

Run these checks before promoting a release (matching `.github/workflows/ci.yml`):

```bash
python -m py_compile backend/*.py
cd backend && pytest
cd ..
docker build -t sonicdna-2:release-check .
```

Also verify inline JavaScript syntax in `frontend/index.html` and `frontend/login.html` with `node --check`.

---

## Production Safety

- Never commit real values for `SESSION_TOKEN_SECRET`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_TOKEN_ENCRYPTION_KEY`, `SONICDNA_ADMIN_TOKEN`, or provider API keys.
- Keep `CORS_ALLOW_ORIGINS` restricted to your public HTTPS frontend origin(s) — never `*`.
- Keep `FRONTEND_URL` and `SPOTIFY_REDIRECT_URI` on public HTTPS.
- Use a managed PostgreSQL database (`DATABASE_URL`); `validate_deployment_environment()` blocks unsafe production startups.
- Rotate secrets immediately if they appear in logs, screenshots, issue trackers, or chat.
- Treat `feedback_events.jsonl` as internal operational data only.
