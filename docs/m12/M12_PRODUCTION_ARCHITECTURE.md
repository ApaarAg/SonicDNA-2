# M12 Production Architecture & Hosting Topology

**Repository:** `https://github.com/ApaarAg/SonicDNA-2`  
**Branch:** `recovery/integration`  
**Baseline:** `cbf540c` (M11 Approved)

---

## 1. Root-Cause Diagnosis of Prior Deployment Failures
1. **Why Vercel Previews Returned an Authentication Page Instead of FastAPI:**
   - Vercel targets serverless Node/edge/static workloads with short execution windows and preview-branch SSO protection; SonicDNA-2 runs a stateful FastAPI (`uvicorn main:app`) backend serving 534-track catalog evaluation, DSP audio analysis, and local WAV assets. Routing the Python monolith into a Vercel preview project without a separate static/proxy rewrite hit Vercel's SSO login wall rather than booting `uvicorn`.
2. **Why Render Timed Out Previously:**
   - `backend/app_database.py` initialized PostgreSQL without `connect_args={"connect_timeout": 10}` or `pool_timeout=15`, allowing unreachable/waking managed DB connections to stall TCP connection setup during FastAPI lifespan startup before port binding completed.
   - `/health` lacked clean liveness separation from heavyweight runtime metadata (`groq_key_set`, `openrouter_key_set`, etc.) and no `render.yaml` Blueprint existed with explicit `--workers 1 --timeout-graceful-shutdown 15` and `healthCheckPath: /health`.

---

## 2. Verified Production Topology (`render.yaml` / Docker Compose)
- **Web Compute:** Single-container FastAPI service (`Dockerfile`, non-root `USER sonicdna`, `STOPSIGNAL SIGTERM`, `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1 --timeout-graceful-shutdown 15`) serving both API routes and static `frontend/` + `images/` + local `backend/data/*_audio/` assets over HTTPS behind platform TLS termination.
- **Primary Database:** Managed PostgreSQL 16 (`DATABASE_URL` with `SONICDNA_REQUIRE_POSTGRES=1`, `pool_size=10`, `max_overflow=20`, `pool_recycle=300`, `pool_timeout=15`, `connect_timeout=10`).
- **Schema Governance:** Alembic (`backend/alembic.ini`, `0001_m12_baseline_schema`, `0002_m12_hot_path_indexes`) with `alembic upgrade head` verified against clean and pre-existing PostgreSQL 16 databases.
- **AI & Music External Dependencies (Gracefully Degradable):**
  - **Google Gemini (`GEMINI_API_KEY`):** Optional live NL intent parsing & explanations; outages degrade dependency metadata on `/ready` without returning `503`, preserving deterministic ranking and playlists.
  - **Spotify OAuth (`SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET`):** Strictly optional; core assessment, Sonic DNA, real-catalog discovery (534 CC/PDM tracks), and playlists function with zero Spotify credentials.
- **External Audio CDN:** Internet Archive HTTPS playback streams resolved server-side with SSRF URL validation, bounded timeouts, and frontend error recovery (`Retry recovery`).
