# SonicDNA-2 — Master Recovery Plan

**Prepared:** 2026-12-21 (Milestone M0 Output)  
**Target State:** Verified, secure, reproducible, CI-gated production release preserving all working recommendation, genome, flow, and UI functionality.

---

## 1. Recovery Principles & Guardrails

1. **Preserve working assets:** Keep `engine.py`, `Compatibility.py`, `playlist_generator.py`, `playlist_flow_engine.py`, `track_graph.py`, `exploration_engine.py`, `evaluation.py`, `flow_evaluation.py`, `adaptive_questions.py`, `persistence_sanitizer.py`, `contracts/`, `diagnostics/`, `monitoring/`, `calibration/`, `feedback/`, and the existing visual design in `frontend/`.
2. **No blind rewrites:** Fix broken contracts, auth boundaries, and wiring surgically in place before attempting any UI framework migration.
3. **No falsified verification:** Every milestone requires automated tests running from a clean checkout without pre-populated local databases or silent mock-masking.

---

## 2. Critical Blockers & Required Architectural Decisions

### Blockers Before Any Public Deployment
1. **Credential Exposure (`SD2-001`):** Hardcoded Supabase password in `backend/app_database.py:77` must be removed and the credential rotated.
2. **Auth / IDOR Vulnerability (`SD2-002`):** `resolve_payload_user()` and unauthenticated user-ID endpoints allow any caller to read or mutate any user's data.
3. **Broken Audio Clips (`SD2-004`):** Calibration audio fails 100% on clean checkout (missing `backend/data/clips/`, 404 on all 8 fallback URLs).
4. **Database Resilience vs. Data Loss (`SD2-003`):** Production must fail fast when PostgreSQL is unreachable instead of silently storing user accounts on ephemeral container disk.

### Required Architectural Decisions (Must Be Locked in M1)
| Decision | Options | Recommended Choice |
|---|---|---|
| **A1. Canonical Identity & Auth** | A) Session-token-only (`sd1.*`) + Spotify OAuth; B) Add full email/password accounts | **Implement A cleanly first, then fix B (`users.password_hash` + DB reset tokens)** so `/auth/register` and `/auth/login` either work securely or are explicitly removed if guest+Spotify is chosen. |
| **A2. Recommendation Engine Owner** | A) `PlaylistGenerator` + `PlaylistFlowEngine` (`main.py`); B) `recommendations.py` LLM cache pipeline | **Decouple them cleanly:** Use `PlaylistGenerator` + `PlaylistFlowEngine` as the primary engine for `/playlist/session/*` (remove `RecommendationCache` short-circuit of 3 mock tracks), and fix `recommendations.py` to generate real Spotify/catalog tracks for `/recommendations/generate`. |
| **A3. Audio Calibration Assets** | A) Commit small normalized MP3 clips via Git LFS / CDN; B) Rely on Spotify search previews | **Option A:** Spotify deprecated `preview_url` across many tracks; host reliable licensed calibration clips (or small LFS-tracked files in `backend/data/clips/`). |
| **A4. Frontend Delivery** | A) Stabilize `frontend/index.html` + `login.html` modularizing JS; B) Rebuild React `website/` | **Option A for M1–M3:** Fix the live vanilla frontend first so production recovers fast; defer any React migration to a separate post-recovery epic. |

---

## 3. Dependency-Ordered Recovery Milestones

### Milestone M1: Security, Credentials & Persistence Foundation (Blocker Removal)
**Goal:** Eliminate credential leaks, enforce authentication, and ensure reliable PostgreSQL + clean-checkout test isolation.

- **Targets:**
  - `backend/app_database.py`: Remove hardcoded connection string (`line 77`), fix `get_taste_drift_history()` (`taken_at` instead of `timestamp`, parse `genome_json` — `SD2-007`), add `password_hash` + `PasswordResetToken` model (or remove dead raw SQL auth), replace `datetime.utcnow()` (`SD2-023`).
  - `backend/main.py`: Remove `and False` DB outage bypass (`line 330` — `SD2-003`), eliminate `or user_id` fallback in `resolve_payload_user()` (`line 750` — `SD2-002`), protect all user/admin/debug/email endpoints with auth checks, import `SessionLocal` at top (`SD2-006`), fix `update_spotify_tokens()` kwargs (`line 3337` — `SD2-014`), sanitize 500 error details (`line 3350` — `SD2-024`).
  - `backend/token_security.py`: Remove hardcoded fallback key in production mode.
  - `backend/test_evolution_scheduler.py`: Scrub personal email/name (`lines 14-15` — `SD2-018`).
  - `backend/conftest.py` (new): Provide isolated per-session temporary SQLite DB with `migrate_database()` run automatically before tests (`SD2-013`).
- **Acceptance Criteria:**
  - Zero credentials or PII in codebase (`git grep` clean).
  - Unauthenticated requests to user/admin routes return `401`/`403`.
  - `SONICDNA_ENV=production` refuses startup without valid `DATABASE_URL`, `SESSION_TOKEN_SECRET`, `SPOTIFY_TOKEN_ENCRYPTION_KEY`, and `CORS_ALLOW_ORIGINS`.

### Milestone M2: Backend Contract & Route Repair
**Goal:** Eliminate all HTTP 500/422/410 crashes, route shadowing, and dead hotfix scripts.

- **Targets:**
  - `backend/main.py`:
    - Remove shadowed duplicate routes (`/recommendations/generate`, `/leaderboard/global`, `/leaderboard/city/{city}`, duplicate `auth_login` naming) (`SD2-020`).
    - Move `/share/analytics/global` above `/share/analytics/{user_id}` (`SD2-012`).
    - Move `/recommendations/playlist` above `__main__` (or into `recommendations.py`), implement `SpotifyOAuthService._post()`, add required write scopes (`SD2-009`).
    - Reconcile `analyze_adaptive` `archetype.name` vs `archetype_name` (`SD2-015`).
    - Fix `seasonal`/`discovery` `archetype_id` lookup (`SD2-016`).
    - Rewrite `/auth/register`, `/auth/login`, `/auth/reset-request`, `/auth/reset` with SQLAlchemy ORM (`SD2-005`).
  - `backend/genome_evolution.py`, `backend/share_manager.py`, `backend/music_atlas.py`, `backend/leaderboards.py`, `backend/identity_narratives.py`:
    - Change `user_id: int` -> `user_id: str` across all schemas, services, and routes (`SD2-010`).
  - `backend/music_atlas.py`: Fix `CountryNodeOut` field names in `get_countries()` (`SD2-011`).
  - `backend/recommendations.py` & `backend/gemini_service.py`:
    - Fix `GeminiService()` constructor call (`SD2-008`), replace 3-track hardcoded mock in `generate_candidates()`, and remove `RecommendationCache` bypass from `_generate_user_playlist_internal` (`main.py:2764`).
  - `backend/user_profile_encoder.py` & `requirements.txt`: Resolve `sentence_transformers` missing dependency (`SD2-017`).
  - Repo root: Remove obsolete `fix_*.py` scripts (`SD2-020`) and consolidate duplicate `Email_service.py` / `Share_link.py` / `Leaderboard.py` implementations.
- **Acceptance Criteria:**
  - Every registered route in `app.routes` is unique `(method, path)`.
  - Zero HTTP 500 or unexpected 422 responses across the full endpoint contract matrix.

### Milestone M3: Audio Calibration Assets & Frontend Parity
**Goal:** Restore playable audio calibration and wire every frontend flow to working backend contracts.

- **Targets:**
  - `backend/data/clips/` & `backend/dynamic_clips.py`: Provision verified, playable MP3 clips (or CDN-backed audio URLs returning HTTP 200) and replace dead `CURATED_FALLBACK_PREVIEWS` 404 URLs (`SD2-004`).
  - `backend/playlist_generator.py`: Populate regional seed tracks for all 13 `REGIONS` (`SD2-025`).
  - `frontend/index.html` & `frontend/login.html`:
    - Unify `API_URL` / `API` / `apiBase` into a single configuration constant (`SD2-022`).
    - Rewire `#gen-playlist` from `/recommendations/playlist` to `POST /playlist/session/{cluster_id}` (and make Spotify export an explicit secondary action) (`SD2-009`).
    - Provide/mount `/static/world-map.svg` (or fix path) and regional images for all 13 regions (`SD2-019`).
    - Remove raw client IP transmission from `ipapi.co` call (`SD2-024`).
- **Acceptance Criteria:**
  - `end_to_end_flow_test.py` and `session_quality_test.py` pass unmocked on a clean checkout with HTTP 200 audio bytes for every clip.
  - Browser walkthrough (Playwright/manual checklist) completes onboarding -> clip rating -> quiz -> DNA reading -> recommendations -> playlist -> evolution -> atlas -> share -> compatibility with zero console 404/500 errors.

### Milestone M4: CI/CD, Containerization, Documentation & Production Rollout
**Goal:** Make builds, tests, and deployments reproducible and self-verifying.

- **Deliverables:**
  - `.env.example` and `backend/.env.production.example` (zero secrets).
  - `Dockerfile` and `docker-compose.yml` (FastAPI + PostgreSQL 16).
  - `.github/workflows/ci.yml`: Runs `py_compile`, `pytest`, route-uniqueness check, `node --check`, secret scan, and Docker build on every PR/push.
  - Updated `README.md`, `docs/deployment.md`, `docs/launch-checklist.md` (remove `website/` and `OPENROUTER_API_KEY` inaccuracies — `SD2-021`).
- **Acceptance Criteria:**
  - Fresh clone + `docker compose up` passes full smoke test suite against live PostgreSQL.
  - Production Render/Vercel deployment connects to restored PostgreSQL (`/ready` returns `"status": "ready"`, `"persistent_storage": true`).

---

## 4. Testing, Security & Deployment Strategies

- **Testing Strategy:**
  - *Unit/Contract:* `pytest` with isolated temporary SQLite/PostgreSQL fixtures (`conftest.py`), strict HTTP status assertions, and zero skipped assertions.
  - *Integration:* Full lifecycle API tests using `session_token` auth (removing `user_id`-only test shortcuts from `test_live_e2e_suite.py`).
  - *Audio/Asset Verification:* Automated test asserting every clip `audio_url` and frontend asset returns HTTP 200.
  - *Browser E2E:* Add Playwright smoke check covering JS execution, audio element loading, and zero console/network errors.
- **Security Strategy:**
  - Rotate exposed Supabase password immediately; enforce secret injection via environment variables only.
  - Enforce HMAC `session_token` validation on all private endpoints; add rate limiting on auth/AI/share endpoints.
  - Sanitize all 500 error responses and remove raw IP storage.
- **Deployment Strategy:**
  - Provision/restore managed PostgreSQL (Supabase or Render Postgres) before enabling production traffic.
  - Deploy via pinned Docker image or verified Render build with `/ready` health gate (`503` if PostgreSQL unreachable).

---

## 5. Exact First Remediation Task

**Task M1.1 — Remove Hardcoded DB Credentials, Restore Production DB Guardrail, and Add Test DB Isolation (`SD2-001`, `SD2-003`, `SD2-013`):**
1. Rotate the exposed Supabase database password in Supabase Dashboard.
2. Edit `backend/app_database.py:77` to remove the hardcoded `postgresql+psycopg2://...` credential string and default to local SQLite only when `SONICDNA_ENV != "production"`.
3. Edit `backend/main.py:330` to remove `and False` so production startup fails fast if PostgreSQL is unreachable without explicit `SONICDNA_ALLOW_SQLITE_PERSISTENCE=1`.
4. Add `backend/conftest.py` to initialize an isolated temporary SQLite database with `migrate_database()` for all `pytest` runs, eliminating clean-checkout schema failures.
