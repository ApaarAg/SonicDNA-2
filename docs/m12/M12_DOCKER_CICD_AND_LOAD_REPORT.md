# M12 Docker, CI/CD, Deployment & Load Testing Report

**Files:** `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `render.yaml`, `.github/workflows/ci.yml`, `backend/test_m12_load_and_container.py`

---

## 1. Container & Blueprint Hardening
- **`.dockerignore`:** Excludes `backend/test_*.py`, `backend/*_test.py`, `backend/conftest.py`, `backend/run_m8_benchmark.py`, `backend/.pytest_cache/`, `.env*`, `*.db`, `*.sqlite*`, and `docs/` from production images.
- **`Dockerfile`:** Non-root `USER sonicdna`, `STOPSIGNAL SIGTERM`, `HEALTHCHECK` polling `http://127.0.0.1:8000/health`, and `uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1 --timeout-graceful-shutdown 15`.
- **`docker-compose.yml`:** Adds `security_opt: ["no-new-privileges:true"]`, `stop_grace_period: 20s`, `mem_limit: 1g`, `cpus: "1.0"`, removes legacy `GROQ_*`/`OPENROUTER_*` vars, and passes `docker compose -f docker-compose.yml config --quiet` (`exit 0`).
- **`render.yaml`:** Managed PostgreSQL 16 (`plan: starter`) + Python web service (`healthCheckPath: /health`, `--workers 1 --timeout-graceful-shutdown 15`, `sync: false` for all secrets).

---

## 2. CI/CD Pipeline Upgrades (`.github/workflows/ci.yml`)
- **`backend-and-frontend`:** Runs full offline test suite, `py_compile`, route uniqueness check, secret-hygiene scan, and HTML inline `<script>` `node --check` without requiring `GEMINI_API_KEY`.
- **`postgres16-schema-check`:** Boots `postgres:16-alpine`, runs `alembic upgrade head`, verifies core tables and M12 hot-path indexes, and runs `python scripts/backup_restore.py` backup/restore verification against real PostgreSQL 16.
- **`docker-build`:** Builds `sonicdna-2:ci`, boots the container cleanly on CI, verifies `http://127.0.0.1:8000/health` returns `200`, and executes graceful `docker stop --time 20`.
- **`gemini-live-integration`:** Runs key-gated live Gemini verification (`${{ secrets.GEMINI_API_KEY }}`) on trusted non-fork events.
- **`release-readiness-gate`:** Manual `workflow_dispatch`-gated release readiness summary (no automatic production deploy).

---

## 3. Concurrent Load & Rate-Limit Verification (`test_m12_load_and_container.py`)
Executed via multi-threaded `TestClient` against the FastAPI app (local Windows workstation, `tracemalloc` peak heap: **`34.04 MB`** across 72 concurrent requests):

| Endpoint / Flow | Sample Count | P50 (ms) | P95 (ms) | P99 (ms) | Observed Behavior |
|---|---:|---:|---:|---:|---|
| `GET /health` | 24 | `31.93` | `37.54` | `37.64` | 100% HTTP `200` |
| `GET /catalog/real` | 24 | `496.62` | `2050.91` | `2057.58` | 100% HTTP `200` (534 real tracks) |
| `POST /recommendations/nl` | 12 | `2206.93` | `2603.30` | `2943.31` | 100% HTTP `200` (deterministic fallback) |
| `POST /playlists/generate-from-prompt` | 12 | `3488.96` | `4056.62` | `4254.66` | 100% HTTP `200` |
| `POST /auth/login` burst (`RPM=5`) | 10 | `103.10` | `209.33` | — | `[200, 200, 200, 200, 200, 429, 429, 429, 429, 429]` |
