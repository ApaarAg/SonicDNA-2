# SonicDNA-2 — Architecture Assessment (M0)

**Audit Date:** 2026-12-21  
**Baseline:** Commit `b334308` (`main`)

---

## 1. Intended vs. Actual Architecture

Documentation in `docs/` (`deployment.md`, `website-migration-audit-2026-06-02.md`, `plans/2026-06-08-production-integration-plan.md`) describes a split React/Vite + TypeScript frontend in `website/` talking to a clean FastAPI backend. In reality:

- **The `website/` React/Vite app does not exist in this repository.** Commit `7fb94b2` consolidated the UI into two static HTML files: `frontend/index.html` (7,695 lines) and `frontend/login.html` (143 lines), served directly by `backend/main.py` (or optionally hosted on Vercel).
- **The backend (`backend/main.py`, 3,438 lines) is an overgrown monolith** surrounded by three partially integrated generations of modules:
  1. **Legacy/Core v1-v2:** `engine.py`, `Compatibility.py`, `Share_link.py`, `Leaderboard.py`, `Email_service.py`, `playlist_generator.py`, `spotify_service_fixed.py`.
  2. **Hardening & Quality Pipeline:** `app_database.py`, `token_security.py`, `spotify_oauth_service.py`, `adaptive_questions.py`, `clip_rotation.py`, `dynamic_clips.py`, `playlist_flow_engine.py`, `track_graph.py`, `exploration_engine.py`, `evaluation.py`, `flow_evaluation.py`, `persistence_sanitizer.py`, `contracts/`, `diagnostics/`, `monitoring/`, `calibration/`, `feedback/`, `models/`.
  3. **Partially Wired Feature Modules:** `social_constellation.py`, `genome_evolution.py`, `share_manager.py`, `music_atlas.py`, `leaderboards.py`, `identity_narratives.py`, `recommendations.py`, `taste_evolution.py`, `gemini_service.py`, `email_scheduler.py`.

---

## 2. Structural & Architectural Defects

### 2.1 Route Collisions and Shadowed Endpoints
`backend/main.py` registers modular `APIRouter`s at lines 473-503 **before** declaring legacy `@app.*` routes at lines 1170-3400, creating silent route shadowing:

| Path | Registered First (Active) | Shadowed (Dead Code) | Impact |
|---|---|---|---|
| `POST /recommendations/generate` | `recommendations.py:491` | `main.py:2681` | Active route has broken `GeminiService(db)` constructor and 3-track mock output; `main.py` repair was dead code. |
| `GET /leaderboard/global` | `leaderboards.py:910` | `main.py:2461` | Active route reads `leaderboard_entries` (empty unless recalculated); legacy `UserLocation` aggregation is unreachable. |
| `GET /leaderboard/city/{city}` | `leaderboards.py:947` | `main.py:2426` | Same split-brain between `LeaderboardEntry` and `UserLocation`. |
| `GET /share/analytics/global` | `main.py:2394` (`/share/analytics/{user_id}`) | `main.py:2400` (`/share/analytics/global`) | `{user_id}` wildcard matches `"global"` first and returns **410 Gone**. |
| `POST /recommendations/playlist` | `main.py:3398` (after `if __name__ == "__main__":`) | N/A | Never registered when run via `python main.py`; only exists under `uvicorn main:app` and crashes on `spotify_oauth._post()`. |

Additionally, `main.py:481` logs `Share Manager router registered (/share/...)`, while `share_manager.py:673` uses `prefix="/share-manager"`.

### 2.2 Identity Type Split-Brain (`GUID` UUID vs. `int`)
- Canonical `users.id` in `app_database.py:194` is a `GUID()` UUID string (`str(uuid.uuid4())`).
- New ORM tables in `social_constellation.py`, `genome_evolution.py`, `share_manager.py`, `music_atlas.py`, `leaderboards.py`, `identity_narratives.py` correctly inherit `USER_ID_TYPE = User.id.type` for SQL columns, **but** their Pydantic schemas, service methods, and FastAPI path/query parameters type `user_id` as `int` (`genome_evolution.py`, `share_manager.py`, `music_atlas.py`, `leaderboards.py`, `identity_narratives.py`).
- Result: All requests passing real UUID user IDs fail FastAPI validation with **HTTP 422**.

### 2.3 Authentication & Authorization Architecture Flaws
- **Unauthenticated `user_id` fallback (`IDOR`):** `resolve_payload_user(session_token, user_id)` (`main.py:750`) falls back to trusting raw client-supplied `user_id` whenever `session_token` is absent or invalid.
- **Unauthenticated endpoints accepting raw `user_id`:** `GET /api/evolution/{user_id}`, `GET /recommendations/{user_id}`, `POST /recommendations/generate`, `POST /recommendations/playlist`, `DELETE /recommendations/cache/{user_id}`, `POST /leaderboard/user/location`, `POST /admin/process_email_queue`, `POST /api/email/trigger-reminders`, `GET|POST /api/debug/verify-genome`.
- **Broken email/password auth:** `main.py:2017-2180` queries/updates `users.password_hash` via raw SQL (`get_conn()` + `pyodbc`-style `?` placeholders + bare string argument), while `User` in `app_database.py` has no `password_hash` column.
- **In-memory password reset tokens:** `_reset_tokens` (`main.py:1994`) is process-local and non-persistent.
- **Token encryption key derivation fallback:** `token_security.py:13-19` falls back to `SESSION_TOKEN_SECRET`, `GROQ_API_KEY`, or a hardcoded literal `"sonicdna-local-token-encryption"`.

### 2.4 Persistence & Cache Coupling
- **Ephemeral production DB fallback:** `app_database.py:103-146` falls back to container-local `sonic_dna_dev.db` when PostgreSQL fails; `main.py:330` neutralizes production enforcement with `and False`.
- **Hardcoded DB credentials:** `app_database.py:77` embeds a PostgreSQL connection string with password directly in source code.
- **RecommendationCache short-circuit:** `POST /recommendations/generate` writes 3 mock tracks to `recommendation_cache`; `_generate_user_playlist_internal` (`main.py:2764`) consumes `RecommendationCache` first, completely bypassing `PlaylistGenerator` and `PlaylistFlowEngine`.
- **Dual evolution subsystems:** `genome_evolution.py` (`GenomeSnapshot` + `/evolution/*`) and `taste_evolution.py` (`TasteDriftSnapshot` + `/api/evolution/{user_id}`) operate independently without unified read/write contracts.
- **Dual email subsystems:** `Email_service.py` (with `EmailQueue` and hardcoded legacy links like `/results/{share_code}`, `/quiz`) coexists with `email_client.py` + `email_templates.py` + `email_scheduler.py`.

### 2.5 AI & Recommendation Pipeline Architecture
- **Broken Gemini wiring:** `recommendations.py:56` calls `GeminiService(db)` passing a SQLAlchemy `Session` as `api_key`.
- **Contradictory archetype outputs:** `main.py:1639-1657` blends Gemini + clip vectors, calls `_build_profile_from_genome()` (computing `cluster_id` and `archetype` dict from centroids), and injects `archetype_name: gemini_profile.archetype` from Gemini's independent classification—producing conflicting archetypes in the same response.
- **Missing embedding dependency:** `user_profile_encoder.py` requires `sentence_transformers` (not in `requirements.txt`), causing silent fallback on every playlist generation.
- **3-track mock ceiling in `GeminiService.generate_candidates()`:** `gemini_service.py:194-199` returns a static 3-item list instead of calling an LLM or candidate generator.
- **Unmapped regional seeds:** `playlist_generator.py` lacks regional seed entries for several regions (e.g., `japan`), silently falling back to `global_english` Western pop tracks when Spotify is unavailable.

### 2.6 Frontend Architecture (`frontend/index.html`)
- **7,695-line single HTML file** mixing CSS, Tailwind CDN config, 24 inline `<script>` blocks, static mock datasets, and multiple overlapping API helpers:
  - `API_URL` (`line 966`) vs `API` (`line 6037`) vs `apiBase` (`line 3707`, which resolves to `''` in production—breaking cross-origin calls when hosted on Vercel).
- **Broken/mismatched backend bindings:**
  - Calls `GET /recommendations/${sonicState.user_id}` (`line 3149`) -> backend crashes `HTTP 500`.
  - Calls `POST /recommendations/playlist` (`lines 3125, 6861`) instead of `POST /playlist/session/{cluster_id}`.
  - Calls `GET /atlas/countries` (`line 4773`) -> backend crashes `HTTP 500`.
  - Calls `GET /share/analytics/global` (`line 7087`) -> backend returns `HTTP 410`.
  - Fetches `/assets/world-map.svg` (`line 4421`) -> path does not exist / not mounted.
- **Client-side geo-IP leak:** `frontend/index.html:6089` calls external `https://ipapi.co/json/` from the browser and posts user IP + location to `/leaderboard/user/location`.

---

## 3. Subsystem Preservation Assessment

| Subsystem | Value to Preserve | Recommendation |
|---|---|---|
| `engine.py`, `Compatibility.py` | Strong pure-math 7D genome & archetype centroid model | **Preserve**, clean out conflicting Gemini `archetype_name` overrides and dead `fix_engine*.py` scripts. |
| `playlist_generator.py`, `playlist_flow_engine.py`, `track_graph.py`, `exploration_engine.py`, `evaluation.py`, `flow_evaluation.py` | Sophisticated, well-tested scoring, emotional arc, and anti-monotony pipeline (`104` passing unit tests) | **Preserve**, decouple from broken `RecommendationCache` mock short-circuit and complete regional seed coverage. |
| `contracts/`, `diagnostics/`, `monitoring/`, `calibration/`, `feedback/`, `persistence_sanitizer.py`, `models/` | Clean observability, boundary sanitization, and regression harnesses | **Preserve**, align `models/` and route handlers so boundaries are actually enforced. |
| `spotify_oauth_service.py`, `token_security.py` | Solid PKCE OAuth state signing + Fernet encryption | **Preserve**, fix `_post` / scopes / `update_spotify_tokens` call mismatches and remove dev key fallbacks in prod. |
| `adaptive_questions.py` | Solid question bank, duplicate detection, and OpenRouter fallback | **Preserve**. |
| `frontend/index.html` & `login.html` | Complete cinematic UI & UX choreography | **Preserve UI/styling**, extract inline JS into modular files or systematically fix broken endpoints/API base vars. |
| Root `fix_*.py`, shadowed routes, `Email_service.py` duplicates | Ad-hoc hotfixes & dead code | **Retire / consolidate** during recovery milestones. |
