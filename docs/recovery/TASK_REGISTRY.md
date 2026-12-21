# SonicDNA-2 — Authoritative CTO Task Registry

**Branch:** `recovery/integration`  
**CTO Authority:** All shared API contracts, DB schemas, and file ownership below are locked before Phase 4 execution.

---

## Locked Shared Contracts

1. **Identity Type:** `User.id` is UUID `str` (`GUID()`). All modular routers (`genome_evolution`, `share_manager`, `music_atlas`, `leaderboards`, `identity_narratives`) must accept and return `str` for `user_id` and `snapshot_id`.
2. **Authentication:**
   - Private user endpoints require a valid HMAC `session_token` (`sd1.*`). Raw `user_id` fallback (`resolve_payload_user` `or user_id`) is prohibited.
   - Admin/debug endpoints (`/admin/*`, `/api/debug/*`, `/api/email/*`) require `SONICDNA_ADMIN_TOKEN` (header `X-Admin-Token` or `Authorization: Bearer <token>`) when set, or explicit dev-only gating (`SONICDNA_ENV != "production"`).
3. **Playlist & Recommendations:**
   - `POST /playlist/session/{cluster_id}` is the canonical flow-sequenced playlist generator (must NOT be short-circuited by `RecommendationCache` mock tracks).
   - `POST /recommendations/generate` is owned by `recommendations.py` (duplicate in `main.py` removed).
   - `POST /recommendations/playlist` exports to Spotify only when user explicitly triggers Spotify playlist export.
4. **Audio Calibration:**
   - `GET /clips/round1` and `POST /clips/adaptive` must return clips with playable `audio_url`s returning HTTP 200 (`audio/mpeg` or `audio/wav`, `> 100KB` for local MP3 fixtures).

---

## Task Registry

| Task ID | Wave | Dept | Assigned Agent | Scope & Acceptance Criteria | Files Owned | Dependencies | Priority | Status | Review | Test Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| **T-M1-SEC** | Wave 1 | Security | `dept-security` | Remove hardcoded Supabase creds (`app_database.py:77`), fix `get_taste_drift_history()` (`taken_at` + `genome_json`), add `User.password_hash` + `PasswordResetToken`, harden `token_security.py`, fix `spotify_oauth_service.py` (`_post`, scopes, `_safe_return_to`), scrub PII in `test_evolution_scheduler.py`. | `backend/app_database.py`, `backend/token_security.py`, `backend/spotify_oauth_service.py`, `backend/test_evolution_scheduler.py` | None | P0 | `IN_PROGRESS` | `PENDING` | — |
| **T-M2-AIML** | Wave 1 | AI/ML | `dept-aiml` | Fix `engine.py` (`ENV_PATH`, negative-rating repulsion in `analyze_clips_ratings`/`get_adaptive_clips`, dead `if False`), fix `gemini_service.py` (canonical 7 archetypes, non-stub candidate/narrative fallback), fix `recommendations.py` (`GeminiService()`, `_fetch_audio_features_batch` replacement, scale normalization, `genome_snapshot_id` cache check), fix `playlist_generator.py` (all 13 `REGIONS` seeds, `intent` in fallback), fix `playlist_flow_engine.py` (`seasonal` profile, head `flow_trace`), fix `user_profile_encoder.py`, fix `dynamic_clips.py` & `clip_rotation.py` + generate valid local MP3 calibration clips in `backend/data/clips/`. | `backend/engine.py`, `backend/gemini_service.py`, `backend/recommendations.py`, `backend/playlist_generator.py`, `backend/playlist_flow_engine.py`, `backend/user_profile_encoder.py`, `backend/dynamic_clips.py`, `backend/clip_rotation.py`, `backend/data/clips/` | None | P0/P1 | `IN_PROGRESS` | `PENDING` | — |
| **T-M2-ROUTERS** | Wave 1 | Backend | `dept-backend` | Fix `user_id: int` -> `str` across all 5 modular routers; fix `CountryNodeOut` & `DiscoveryPathOut` in `music_atlas.py`; fix raw SQL in `identity_narratives.py` & `leaderboards.py`; fix `Email_service.py` (delegate to `email_client`, retry status, safe `display_name`). | `backend/genome_evolution.py`, `backend/share_manager.py`, `backend/music_atlas.py`, `backend/leaderboards.py`, `backend/identity_narratives.py`, `backend/Email_service.py` | None | P1 | `IN_PROGRESS` | `PENDING` | — |
| **T-M3-FE** | Wave 1 | Frontend | `dept-frontend` | Unify API base URL in `frontend/index.html` & `login.html`; fix duplicate `#gen-playlist` / `#btn-pl-*` listeners; fix `err.error \|\| err.detail`; fix `updateEvolutionScene` scope & `#scene-5` duality selector; rewire `#gen-playlist` to `POST /playlist/session/{cluster_id}`; fix `/assets/flags/default.svg` -> `/images/*.png` & inline/local world-map SVG; escape `innerHTML` XSS sinks; remove raw IP from geo-tracking. | `frontend/index.html`, `frontend/login.html` | Contracts locked | P1 | `IN_PROGRESS` | `PENDING` | — |
| **T-M4-DEVOPS** | Wave 1 | DevOps | `dept-devops` | Add `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `.env.example`, `backend/.env.production.example`; fix `backend/import_spotify_clips.py` BOM; remove root `fix_*.py` scripts; update `.gitignore` to allow `backend/data/clips/*.mp3` calibration fixtures; update `README.md` & `docs/*.md`. | `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `.env.example`, `backend/.env.production.example`, `.gitignore`, `README.md`, `docs/*.md`, `backend/import_spotify_clips.py`, root `fix_*.py` | None | P2 | `IN_PROGRESS` | `PENDING` | — |
| **T-M1-M2-MAIN** | Wave 2 | Backend + Security | `dept-backend` | Integrate `main.py` with Wave 1: remove `and False` DB guard bypass, fix prod CORS wildcard, enforce `session_token` (remove `or user_id`), protect admin/debug/email endpoints, import `SessionLocal`/`GenomeSnapshot`/`secrets`, fix `/auth/register`, `/auth/login`, `/auth/reset*` via ORM, remove shadowed routes, fix `/share/analytics/global` order, move `/recommendations/playlist` above `__main__`, fix `/ready` 503 status, fix `update_spotify_tokens` kwargs, fix `seasonal`/`discovery` `archetype_id`, remove `RecommendationCache` bypass in `_generate_user_playlist_internal`, reconcile `analyze_adaptive` archetype, support lowercase `.env`. | `backend/main.py` | Wave 1 integrated | P0/P1 | `PENDING` | `PENDING` | — |
| **T-M1-M3-QA** | Wave 2 | QA | `dept-qa` | Create `backend/conftest.py` (isolated temp SQLite + schema migration); fix `auth_and_email_test.py`, `end_to_end_flow_test.py`, `hybrid_recommendation_test.py` (`dependency_overrides` cleanup), `intent_resolution_test.py` (real `assert`s), `test_comparison.py` (real `assert`s + teardown), `feedback_test.py` (`tmp_path`), `test_live_e2e_suite.py` (`session_token` auth + audio HTTP 200 check); add regression tests for all P0/P1 fixes. | `backend/conftest.py`, `backend/*test*.py` | `T-M1-M2-MAIN` | P0/P1 | `PENDING` | `PENDING` | — |
