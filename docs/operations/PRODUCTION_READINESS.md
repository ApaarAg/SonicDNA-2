# SonicDNA-2 M7 — Production Readiness & Operations Guide

**Branch:** `recovery/integration` (`0252eb9`)  
**Verdict:** **CONDITIONALLY READY** (code, security, tests, Compose validation, and CI schema checks prepared; live cloud Postgres, Docker daemon build, external secrets, and Spotify Business Tier approvals remain external prerequisites).

---

## 1. Infrastructure Hardening Completed in M7

- **`.dockerignore`**: Excludes `.git`, `.github/`, `.pytest_cache/`, `__pycache__/`, `*.db`, `*.sqlite*`, `feedback_events.jsonl`, `docs/`, `.env*` (keeping examples), and scratch artifacts.
- **`Dockerfile`**: Non-root `USER sonicdna` with `--chown=sonicdna:sonicdna` and stdlib `urllib.request` `HEALTHCHECK` against `http://127.0.0.1:8000/health`.
- **`docker-compose.yml`**: Passes through `GEMINI_*`, `OPENROUTER_*`, `SONICDNA_REQUIRE_POSTGRES`, and `SMTP_*` env vars, aligns `SPOTIFY_REDIRECT_URI` to `/auth/callback`, adds `api` healthcheck. Validated locally with `docker compose config --quiet` (exit `0`).
- **`.github/workflows/ci.yml`**: Added `postgres16-schema-check` job running `app_database.migrate_database()` against `postgres:16-alpine` with `SONICDNA_REQUIRE_POSTGRES=1` and `SONICDNA_ENV=production`.
- **Fail-Closed DB Guard (`backend/app_database.py`)**: `SONICDNA_REQUIRE_POSTGRES=1` raises `RuntimeError` whenever `DATABASE_URL` is absent or SQLite.
- **Environment Templates:** Updated `.env.example` and `backend/.env.production.example` with Gemini, SMTP, Postgres, and backup/recovery RPO/RTO notes.

## 2. External Blockers Not Executed Locally

- **Docker Engine Daemon:** `docker compose config --quiet` exited `0`, but Docker Desktop daemon (`dockerDesktopLinuxEngine`) was offline locally during M7, so live `docker build` was not executed in this environment (CI workflow covers `docker-build`).
- **Live PostgreSQL 16 Instance:** No local `psql` / live Postgres server running; CI job `postgres16-schema-check` validates schema creation against `postgres:16-alpine` on push.
- **Secrets & Backup Automation:** Provision `DATABASE_URL`, `SESSION_TOKEN_SECRET`, `SPOTIFY_TOKEN_ENCRYPTION_KEY`, `SONICDNA_ADMIN_TOKEN`, `GEMINI_API_KEY`, SMTP creds, and automated daily PostgreSQL `pg_dump`/PITR backups prior to production cutover.
