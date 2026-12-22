# SonicDNA-2 — Verified Bug & Defect Register (M0)

All defects below were verified by direct source inspection, test execution, or live endpoint probing during M0. No secrets, tokens, or personal data are reproduced in this register.

---

## P0 — Critical Security, Data Integrity, or Application Failures

### SD2-001
- **Severity:** P0
- **Title:** Hardcoded PostgreSQL Database Credentials Committed to Source Control
- **Affected Files:** `backend/app_database.py` (line 77), `backend/main.py` (line 326), `REPAIR_PLAN.md` (line 11), `REPAIR_LOG.md` (line 12), `PRODUCTION_DEPLOYMENT_REPORT.md` (line 103)
- **Exact Evidence:** `resolve_database_url()` in `backend/app_database.py:77` embeds a full `postgresql+psycopg2://` connection URI including username, password, Supabase project ref, and host when `DATABASE_URL` / `SUPABASE_DATABASE_URL` is unset.
- **Root Cause:** Fallback connection string with production credentials was written directly into code instead of failing fast when `DATABASE_URL` is missing.
- **Reproduction Procedure:** Inspect `backend/app_database.py:77` or start backend without `DATABASE_URL` set; logs print the host/project ref and attempt authentication with the embedded password.
- **Proposed Remediation:** Remove the hardcoded URI completely; require `DATABASE_URL` in production and default explicitly to local SQLite only in development/test. Rotate the exposed Supabase database password immediately and scrub git history if repo remains shared/public.
- **Regression Tests Required:** Test that `resolve_database_url()` raises or returns a local SQLite URL in dev without any embedded remote credentials, and fails startup in production when `DATABASE_URL` is absent.

### SD2-002
- **Severity:** P0
- **Title:** Pervasive Insecure Direct Object Reference (IDOR) via `resolve_payload_user` & Unauthenticated User Endpoints
- **Affected Files:** `backend/main.py` (lines 750, 1831, 1874, 1891, 1899, 2248, 2289, 2327, 2383, 2413, 2606, 2681, 2900, 2920, 2956, 3307, 3398), `backend/recommendations.py` (lines 491, 501)
- **Exact Evidence:** `resolve_payload_user(session_token, user_id)` returns `resolve_session_token(session_token) or user_id`. Any caller can omit `session_token` and pass an arbitrary `user_id` UUID to read timelines/drift, overwrite snapshots, compare genomes, create/complete share links, disconnect Spotify, generate playlists, or clear recommendation caches. Additionally, `GET /api/evolution/{user_id}`, `GET /recommendations/{user_id}`, `POST /recommendations/generate`, `DELETE /recommendations/cache/{user_id}`, `POST /leaderboard/user/location`, and `POST /api/email/trigger-reminders` perform no authentication check at all.
- **Root Cause:** Test convenience (`test_live_e2e_suite.py` passes raw `user_id` without `session_token`) and legacy endpoints bypassed token enforcement.
- **Reproduction Procedure:** Send `POST /share/create` or `POST /user/timeline` with `{"user_id": "<target-uuid>"}` and no `session_token`; server returns HTTP 200 with target user's data.
- **Proposed Remediation:** Require verified `session_token` (preferably `Authorization: Bearer <token>`) on all user-scoped mutations and private reads; remove `or user_id` fallback from `resolve_payload_user`; gate `/admin/*`, `/api/debug/*`, and `/api/email/*` behind admin auth.
- **Regression Tests Required:** Assert HTTP 401 on all private endpoints when `session_token` is missing, forged, or belongs to a different user than the target resource.

### SD2-003
- **Severity:** P0
- **Title:** Production Database Outage Check Bypassed (`and False`), Allowing Silent Ephemeral SQLite Writes
- **Affected Files:** `backend/main.py` (lines 323-330), `backend/app_database.py` (lines 103-146)
- **Exact Evidence:** `validate_deployment_environment()` computes `message` when `db_status.get("fallback_active")` is true, then executes `(errors if production and not bool(os.getenv("SONICDNA_ALLOW_SQLITE_PERSISTENCE")) and False else warnings).append(message)`. Because of `and False`, production startups never treat PostgreSQL failure as an error unless `SONICDNA_REQUIRE_POSTGRES=1` is separately set.
- **Root Cause:** Commit `e93f5fb` bypassed the production guard so the Render deployment would boot while Supabase was paused.
- **Reproduction Procedure:** Run `python -c "import os; os.environ['SONICDNA_ENV']='production'; import main; print(main.validate_deployment_environment()['errors'])"`; DB unreachable error is omitted from `errors` and placed only in `warnings`.
- **Proposed Remediation:** Remove `and False`; fail startup in production whenever `DATABASE_URL` is unreachable unless `SONICDNA_ALLOW_SQLITE_PERSISTENCE=1` is explicitly configured for single-instance ephemeral demos.
- **Regression Tests Required:** Assert `validate_deployment_environment()` populates `errors` when `SONICDNA_ENV=production` and PostgreSQL connection fails without explicit SQLite opt-in.

### SD2-004
- **Severity:** P0
- **Title:** Audio Clip Calibration Completely Broken on Clean Checkout (Missing Assets + All 8 Fallback URLs Return HTTP 404)
- **Affected Files:** `backend/dynamic_clips.py` (lines 41-114), `backend/clip_rotation.py` (lines 275-344), `backend/end_to_end_flow_test.py` (lines 12-26), `backend/session_quality_test.py` (lines 67-88), `.gitignore` (lines 89-93)
- **Exact Evidence:** `backend/data/clips/` is gitignored and absent. `requests.head()` against all 8 URLs in `CURATED_FALLBACK_PREVIEWS` (`ambient_01`, `electronic_01`, `jazz_01`, `classical_01`, `latin_01`, `hiphop_01`, `orchestral_01`, `acoustic_01`) returned **HTTP 404**. `pytest` fails `test_round1_clip_endpoint_returns_requested_playable_audio` (`404 == 200`) and `test_clip_asset_rotation_uses_all_files_before_repeating` (`0 >= 3`).
- **Root Cause:** Local MP3 clips were excluded from git/LFS, Spotify preview URLs expired/404'd, and `test_live_e2e_suite.py` never verified HTTP 200 on returned `audio_url`s.
- **Reproduction Procedure:** Run `pytest end_to_end_flow_test.py session_quality_test.py` or `HEAD` each URL in `CURATED_FALLBACK_PREVIEWS`.
- **Proposed Remediation:** Host verified, licensed audio calibration clips (object storage/CDN or small LFS-tracked repo fixtures under `backend/data/clips/`), update `dynamic_clips.py` fallbacks, and make `test_live_e2e_suite.py` verify `GET audio_url` returns HTTP 200 and audio bytes.
- **Regression Tests Required:** Un-mocked clip round-1 and adaptive clip checks asserting HTTP 200 and valid `audio/*` content on every returned `audio_url`.

### SD2-005
- **Severity:** P0
- **Title:** Email/Password Registration, Login, and Password Reset Completely Broken
- **Affected Files:** `backend/main.py` (lines 2017-2180), `backend/app_database.py` (lines 189-203)
- **Exact Evidence:** `POST /auth/register` returns **HTTP 500**: `{"detail":"Registration failed: Could not persist password hash: execute expected at most 2 arguments, got 3"}`. `POST /auth/login` returns **HTTP 401**. `User` ORM model has no `password_hash` column; `_get_user_password_hash`, `_set_user_password_hash`, and `_find_user_by_email_strict` call `cursor.execute("... ?", arg1, arg2)` (legacy `pyodbc` syntax incompatible with SQLite and PostgreSQL `psycopg2`), and `_get_user_password_hash` swallows all exceptions returning `None`. Reset tokens are stored in in-memory dict `_reset_tokens`.
- **Root Cause:** Email/password auth endpoints were added using `pyodbc` patterns against an ORM schema lacking `password_hash`, with zero test coverage.
- **Reproduction Procedure:** `POST /auth/register` with `{"email":"a@example.com","password":"Password123!"}`.
- **Proposed Remediation:** Add `password_hash` column to `User` (and DB migration), add a persistent `password_reset_tokens` table, rewrite helpers using SQLAlchemy ORM, and add full auth integration tests.
- **Regression Tests Required:** Integration tests for register -> login -> duplicate register (409) -> reset request -> reset -> login with new password.

### SD2-006
- **Severity:** P0
- **Title:** `GET /recommendations/{user_id}` Crashes with `NameError: name 'SessionLocal' is not defined`
- **Affected Files:** `backend/main.py` (lines 42-55, 2605-2680), `frontend/index.html` (line 3149)
- **Exact Evidence:** Calling `GET /recommendations/<uuid>` raises `NameError: name 'SessionLocal' is not defined` at `backend/main.py:2608` and returns HTTP 500. `REPAIR_LOG.md` erroneously reported this defect as resolved.
- **Root Cause:** `SessionLocal` is not imported in `backend/main.py`'s top-level import block from `app_database` (only imported inside `_generate_user_playlist_internal`).
- **Reproduction Procedure:** `GET /recommendations/<valid-or-any-user-id>`.
- **Proposed Remediation:** Import `SessionLocal` at module top-level (or use `Depends(get_db)`), require session auth on user-specific recommendations, and remove hardcoded placeholder playlist URL (`main.py:2673`).
- **Regression Tests Required:** End-to-end test covering `GET /recommendations/{user_id}` (or authenticated equivalent) after snapshot save.

---

## P1 — Major Functionality or Reliability Failures

### SD2-007
- **Severity:** P1
- **Title:** `GET /api/evolution/{user_id}` Crashes with HTTP 500 on Baseline Users
- **Affected Files:** `backend/app_database.py` (lines 663-686), `backend/main.py` (lines 1916-1979), `frontend/index.html` (lines 3707-3713)
- **Exact Evidence:** `GET /api/evolution/<uuid>` returns HTTP 500: `GROUP BY / OF / etc. expression expected, got <property object>`. In `get_taste_drift_history()` (`app_database.py:667`), fallback queries `.order_by(desc(GenomeSnapshot.timestamp))` where `timestamp` is a Python `@property` rather than column `GenomeSnapshot.taken_at`. Additionally, line 670 reads `g = current_snap.genome_data` (a raw JSON string) and calls `g.get(...)`, which would raise `AttributeError`. Meanwhile, `frontend/index.html:3707` sets `apiBase = ''` in non-local environments, breaking Vercel cross-origin calls.
- **Root Cause:** Mixing ORM compatibility `@property` wrappers (`timestamp`, `genome_data`) into SQLAlchemy query expressions and forgetting to JSON-parse `genome`.
- **Reproduction Procedure:** Create a user + quiz snapshot (no `TasteDriftSnapshot` rows) and request `GET /api/evolution/<user_id>`.
- **Proposed Remediation:** Order by `GenomeSnapshot.taken_at`, parse `current_snap.genome_json`, and unify `frontend/index.html` to use `API_URL`.
- **Regression Tests Required:** Test `GET /api/evolution/{user_id}` for both quiz-only users (fallback path) and users with `TasteDriftSnapshot` rows.

### SD2-008
- **Severity:** P1
- **Title:** `POST /recommendations/generate` Broken Constructor + 3-Track Mock Output Corrupting Session Playlists
- **Affected Files:** `backend/recommendations.py` (lines 56, 397-485), `backend/gemini_service.py` (lines 194-199), `backend/main.py` (lines 2681-2716, 2760-2816), `frontend/index.html` (line 6674)
- **Exact Evidence:** `RecommendationService.__init__` executes `self.local_llm = LocalLLMClient(db)`, passing SQLAlchemy `Session` as `api_key`, logging `[gemini.init_warn] Could not initialize genai.Client: 'Session' object has no attribute 'strip'`. `GeminiService.generate_candidates()` returns only 3 hardcoded mock tracks (`Svefn-g-englar`, `Avril 14th`, `An Ending (Ascent)`), which `recommendations.py` caches in `recommendation_cache` with `mock_uri_0..2` and `preview_url: None`. Subsequent calls to `POST /playlist/session/{cluster_id}` hit `RecommendationCache` (`main.py:2764`) and short-circuit `PlaylistGenerator`/`PlaylistFlowEngine`, returning only those 3 mock tracks. Also, `recommendations.py:491` shadows `main.py:2681`.
- **Root Cause:** Incomplete migration from `local_llm.py` to `GeminiService`, combined with an aggressive cache bridge into `_generate_user_playlist_internal`.
- **Reproduction Procedure:** Save a snapshot, call `POST /recommendations/generate`, then call `POST /playlist/session/2` -> playlist returns `size: 3` with `mock_uri_0..2`.
- **Proposed Remediation:** Remove duplicate `/recommendations/generate` in `main.py`, fix `GeminiService()` instantiation, replace hardcoded 3-track stub with real LLM/catalog candidate generation, and prevent incomplete/mock recommendation caches from bypassing `PlaylistGenerator`.
- **Regression Tests Required:** Assert `POST /recommendations/generate` and `POST /playlist/session/{cluster_id}` return >= 10 non-mock tracks with valid flow sequencing.

### SD2-009
- **Severity:** P1
- **Title:** Frontend Playlist Generator Calls Broken/Unregistered Spotify Export Route Instead of Playlist Engine
- **Affected Files:** `frontend/index.html` (lines 3125, 6861), `backend/main.py` (lines 3369-3438), `backend/spotify_oauth_service.py` (lines 16, 200-388)
- **Exact Evidence:** Both `#gen-playlist` handlers in `frontend/index.html` call `POST /recommendations/playlist` instead of `POST /playlist/session/{cluster_id}`. In `backend/main.py:3398`, `@app.post("/recommendations/playlist")` is appended **after** `if __name__ == "__main__": uvicorn.run(...)`, calls `spotify_oauth._post()` (which does not exist on `SpotifyOAuthService`), and `SPOTIFY_SCOPES` omits `playlist-modify-private`/`playlist-modify-public` and `user-library-modify`.
- **Root Cause:** `fix_main_playlist.py` blindly appended an untested endpoint to the bottom of `main.py` and rewired the frontend away from `/playlist/session/{cluster_id}`.
- **Reproduction Procedure:** Click "Generate Playlist" in the UI (or inspect `spotify_oauth_service.py` for `_post`).
- **Proposed Remediation:** Rewire frontend playlist generation to `POST /playlist/session/{cluster_id}`, move any Spotify export route above `__main__` behind session auth, implement `SpotifyOAuthService._post()`, and request required Spotify scopes (`playlist-modify-private`, `user-library-modify`).
- **Regression Tests Required:** Test `POST /recommendations/playlist` with mocked Spotify HTTP transport and verify frontend calls `/playlist/session/{cluster_id}`.

### SD2-010
- **Severity:** P1
- **Title:** All 4 New Feature Routers Reject Real UUID `user_id`s with HTTP 422
- **Affected Files:** `backend/genome_evolution.py`, `backend/share_manager.py`, `backend/music_atlas.py`, `backend/leaderboards.py`, `backend/identity_narratives.py`
- **Exact Evidence:** `GET /evolution/history/<uuid>`, `GET /evolution/timeline/<uuid>`, and `GET /identity/<uuid>` all returned **HTTP 422**: `Input should be a valid integer, unable to parse string as an integer`. All schemas and route parameters in these 5 modules type `user_id` as `int` (while `users.id` is UUID `str`).
- **Root Cause:** New modules were written assuming integer primary keys before/during the UUID `GUID()` migration; only `social_constellation.py` was partially updated to `Union[int, str]`.
- **Reproduction Procedure:** Call `GET /evolution/history/<uuid>` or `GET /identity/<uuid>` with any session user UUID.
- **Proposed Remediation:** Change `user_id` in all Pydantic models, service signatures, and FastAPI routes across these 5 modules to `str` (and bind to authenticated `session_token` rather than path/query `user_id`).
- **Regression Tests Required:** Router integration tests using UUID `users.id` values across all 5 modules.

### SD2-011
- **Severity:** P1
- **Title:** `GET /atlas/countries` Crashes with HTTP 500 (Pydantic `CountryNodeOut` Schema Mismatch)
- **Affected Files:** `backend/music_atlas.py` (lines 384-403, 694-705), `frontend/index.html` (line 4773)
- **Exact Evidence:** `GET /atlas/countries` returns HTTP 500 with `5 validation errors for CountryNodeOut` (`country_code`, `country_name`, `subregion`, `coordinates`, `updated_at` required) because `get_countries()` instantiates `CountryNodeOut(iso_alpha2=..., name=..., region=..., lat=..., lon=...)`.
- **Root Cause:** Schema field names in `CountryNodeOut` were refactored without updating the fallback seed constructor in `AtlasService.get_countries()`.
- **Reproduction Procedure:** `GET /atlas/countries`.
- **Proposed Remediation:** Align `CountryNodeOut(...)` constructor fields in `get_countries()` with the model schema (or populate the DB table via migration/seed).
- **Regression Tests Required:** Test `GET /atlas/countries`, `GET /atlas/flows`, and `GET /atlas/trending-routes` return HTTP 200 with valid schema payloads.

### SD2-012
- **Severity:** P1
- **Title:** `GET /share/analytics/global` Shadowed by `/share/analytics/{user_id}` -> Returns HTTP 410
- **Affected Files:** `backend/main.py` (lines 2394-2408), `frontend/index.html` (line 7087)
- **Exact Evidence:** `GET /share/analytics/global` returns `HTTP 410: {"detail":"Raw user analytics routes are disabled."}`. `@app.get("/share/analytics/{user_id}")` is registered at line 2394 before `@app.get("/share/analytics/global")` at line 2400.
- **Root Cause:** Wildcard route ordering in FastAPI.
- **Reproduction Procedure:** `GET /share/analytics/global`.
- **Proposed Remediation:** Place `/share/analytics/global` before `/share/analytics/{user_id}` (or remove the dead 410 route).
- **Regression Tests Required:** Assert `GET /share/analytics/global` returns HTTP 200 with analytics counts.

### SD2-013
- **Severity:** P1
- **Title:** Clean-Checkout `pytest` Suite Fails (5 Failures Due to Uninitialized DB Schema & Unmocked/Missing Fixtures)
- **Affected Files:** `backend/auth_and_email_test.py`, `backend/end_to_end_flow_test.py`, `backend/session_quality_test.py`
- **Exact Evidence:** Running `pytest -v --ignore=test_live_e2e_suite.py` on a clean clone exits with code 1 (`5 failed, 104 passed`): `auth_and_email_test.py` fails 3 tests (`503` missing Spotify env vars; `no such table: users` because `TestClient(app)` lacks `with` lifespan context); `end_to_end_flow_test.py` and `session_quality_test.py` fail due to missing `backend/data/clips/`.
- **Root Cause:** Tests relied on pre-existing local state (`sonic_dna_dev.db`, `.ENV`, gitignored MP3s) and did not isolate test fixtures.
- **Reproduction Procedure:** Fresh `git clone` -> install `backend/requirements.txt` -> run `pytest` in `backend/`.
- **Proposed Remediation:** Add `conftest.py` with isolated temporary SQLite DB + schema migration per test session, mock external Spotify OAuth env vars in `auth_and_email_test.py`, and provide verifiable audio test fixtures.
- **Regression Tests Required:** Clean-clone CI run executing full `pytest` suite with 0 failures.

### SD2-014
- **Severity:** P1
- **Title:** `POST /spotify/save_track` Token Refresh Crashes with `TypeError`
- **Affected Files:** `backend/main.py` (lines 3337-3342), `backend/app_database.py` (lines 1110-1127)
- **Exact Evidence:** `main.py:3337` calls `update_spotify_tokens(user_id=user_id, access_token=access_token, refresh_token=..., expires_at=token_expires_at)`. `app_database.py:1110` defines `def update_spotify_tokens(user_id: str, access_token: str, expires_in: int, refresh_token: Optional[str] = None)`.
- **Root Cause:** Signature mismatch between caller and persistence helper.
- **Reproduction Procedure:** Invoke `POST /spotify/save_track` with an expired Spotify access token.
- **Proposed Remediation:** Pass `expires_in=int(tokens.get("expires_in", 3600))` instead of `expires_at`, and add `user-library-modify` to `SPOTIFY_SCOPES`.
- **Regression Tests Required:** Unit test covering expired-token refresh path in `POST /spotify/save_track`.

---

## P2 — Significant Technical Debt or Incomplete Functionality

### SD2-015
- **Severity:** P2
- **Title:** Contradictory Archetype & Cluster Returned by `analyze_adaptive`
- **Affected Files:** `backend/main.py` (lines 1639-1657, 1711-1725)
- **Exact Evidence:** Live probe showed `[analysis.adaptive.gemini_ok] archetype=The Architect of Silence` followed by `[analysis.adaptive.ok] source=adaptive_blend cluster=5` (`The Quiet Storm`). `extra` injects `"archetype_name": gemini_profile.archetype` while `_build_profile_from_genome()` computes `cluster_id: 5` and `archetype: {"name": "The Quiet Storm"}`.
- **Root Cause:** Dual classification (Gemini LLM label + centroid cosine similarity) without reconciliation.
- **Reproduction Procedure:** Call `POST /analyze_adaptive` with clip ratings and text answers.
- **Proposed Remediation:** Reconcile primary archetype selection to a single canonical source or clearly separate `centroid_archetype` vs `psychometric_archetype`.
- **Regression Tests Required:** Assert `cluster_id` and `archetype.name` / `archetype_name` always agree in `analyze_adaptive` responses.

### SD2-016
- **Severity:** P2
- **Title:** `seasonal` and `discovery` Playlists Always Default to `cluster_id = 3`
- **Affected Files:** `backend/main.py` (lines 2925, 2961), `backend/app_database.py` (lines 1425-1435)
- **Exact Evidence:** `generate_seasonal_playlist` and `generate_discovery_playlist` read `timeline[0].get("cluster_id") or 3`, whereas `get_user_timeline()` returns `"archetype_id"`, never `"cluster_id"`.
- **Root Cause:** Key name mismatch between `get_user_timeline()` and playlist handlers.
- **Reproduction Procedure:** Save snapshot with `cluster_id=0`, call `POST /playlist/seasonal` -> uses cluster `3`.
- **Proposed Remediation:** Use `timeline[0].get("archetype_id") if timeline[0].get("archetype_id") is not None else 3` (note `0` is a valid cluster ID!).
- **Regression Tests Required:** Verify `cluster_id=0` is preserved for seasonal and discovery playlists.

### SD2-017
- **Severity:** P2
- **Title:** Missing `sentence_transformers` Dependency Causes Silent Embedding Failure
- **Affected Files:** `backend/requirements.txt`, `requirements.txt`, `backend/user_profile_encoder.py`
- **Exact Evidence:** Server logs emit `[user_profile_encoder.encode_error] error=No module named 'sentence_transformers'` during playlist generation.
- **Root Cause:** Optional/heavy ML dependency used without declaration or graceful feature flag.
- **Reproduction Procedure:** Call `POST /playlist/session/{cluster_id}` in clean venv.
- **Proposed Remediation:** Either switch to a lightweight/API embedding or make the missing package check explicit without noisy error logs on fallback.
- **Regression Tests Required:** Verify `get_user_embedding()` behavior with and without `sentence_transformers`.

### SD2-018
- **Severity:** P2
- **Title:** Hardcoded Personal Email & Name in Committed Test File
- **Affected Files:** `backend/test_evolution_scheduler.py` (lines 14-15)
- **Exact Evidence:** Lines 14-15 contain a real personal `@gmail.com` address and full name in a test script.
- **Root Cause:** Developer testing data committed directly to repository.
- **Reproduction Procedure:** Inspect `backend/test_evolution_scheduler.py:14-15`.
- **Proposed Remediation:** Replace with RFC 2606 synthetic test domain (`@example.com` / `@sonicdna-test.local`) and convert to proper `pytest` test.
- **Regression Tests Required:** Automated secret/PII lint check in CI.

### SD2-019
- **Severity:** P2
- **Title:** Missing Frontend Asset (`/assets/world-map.svg`) & Incomplete Regional Images (`images/`)
- **Affected Files:** `frontend/index.html` (line 4421), `images/`
- **Exact Evidence:** `frontend/index.html:4421` fetches `/assets/world-map.svg` (which does not exist; `/assets` is not mounted in `main.py`). `images/` contains 6 PNGs while `REGIONS` defines 13 regions.
- **Root Cause:** Incomplete asset migration from prior `website/` structure.
- **Reproduction Procedure:** Open Music Atlas view in browser or request `/assets/world-map.svg`.
- **Proposed Remediation:** Add and mount `world-map.svg` (or replace with inline/local asset under `/static` or `/images`) and ensure every `REGIONS` key has an image mapping.
- **Regression Tests Required:** Smoke check verifying all referenced frontend asset URLs return HTTP 200.

### SD2-020
- **Severity:** P2
- **Title:** Duplicate/Conflicting Subsystems & Dead Root Scripts
- **Affected Files:** `Email_service.py` vs `email_client.py`/`email_scheduler.py`; `Share_link.py` vs `share_manager.py`; `Leaderboard.py` vs `leaderboards.py`; `genome_evolution.py` vs `taste_evolution.py`; root `fix_*.py` (6 files); `main.py` duplicate `auth_login`, `generate_recommendations`, `get_global_stats`, `get_city_stats`.
- **Exact Evidence:** Multiple active implementations of the same features write to different tables or shadow each other's routes; 6 one-off patch scripts reside in repo root.
- **Root Cause:** Iterative AI-assisted feature additions without retiring superseded modules.
- **Proposed Remediation:** Consolidate to one canonical implementation per domain and delete dead scripts/shadowed handlers.
- **Regression Tests Required:** Route uniqueness check in CI verifying zero duplicate `(method, path)` registrations in FastAPI `app.routes`.

### SD2-021
- **Severity:** P2
- **Title:** Missing CI/CD, Containerization, and `.env.example` Templates; Stale `docs/`
- **Affected Files:** Repo root (missing `.github/workflows/`, `Dockerfile`, `.env.example`), `docs/*.md`
- **Exact Evidence:** `docs/deployment.md`, `docs/launch-checklist.md`, and `docs/launch-readiness.md` instruct operators to run `npm run build` in non-existent `website/` and copy non-existent `backend/.env.production.example` with `OPENROUTER_API_KEY`.
- **Root Cause:** Documentation and operational scaffolding were not updated after `7fb94b2` moved away from `website/`.
- **Reproduction Procedure:** Follow `docs/deployment.md` step 2 (`cd website` fails).
- **Proposed Remediation:** Add `.env.example`, `Dockerfile` + `docker-compose.yml` (Postgres + backend), GitHub Actions CI workflow, and update `docs/`.
- **Regression Tests Required:** CI pipeline running `py_compile`, `pytest`, route-uniqueness check, and container build.

---

## P3 — Quality, Usability, and Maintainability Improvements

### SD2-022
- **Severity:** P3
- **Title:** Hardcoded `https://sonicdna-2.onrender.com` & Multi-Variable API Base in Monolithic `frontend/index.html`
- **Affected Files:** `frontend/index.html` (lines 966, 3707, 6037), `frontend/login.html` (line 112)
- **Exact Evidence:** Three separate fetch/base URL implementations (`API_URL`, `API`, `apiBase`) exist across `frontend/index.html`; `apiBase` falls back to `''` instead of backend origin in production.
- **Root Cause:** Multiple `<script>` patches appended independently.
- **Proposed Remediation:** Centralize API client configuration in a single shared JS module.
- **Regression Tests Required:** Frontend unit/integration check verifying unified API base resolution.

### SD2-023
- **Severity:** P3
- **Title:** Widespread `datetime.utcnow()` Deprecation Warnings (Python 3.14)
- **Affected Files:** `backend/app_database.py`, `backend/main.py`, `backend/recommendations.py`, `backend/genome_verification.py`, `backend/spotify_oauth_service.py`, tests
- **Exact Evidence:** `pytest` emitted 44 warnings (`datetime.datetime.utcnow() is deprecated`).
- **Root Cause:** Naive UTC timestamps used across ORM defaults and services.
- **Proposed Remediation:** Standardize on timezone-aware `datetime.now(timezone.utc)` or consistent UTC helper.
- **Regression Tests Required:** Run `pytest -W error::DeprecationWarning` on core modules once cleaned.

### SD2-024
- **Severity:** P3
- **Title:** Raw Exception Messages & Unvalidated `ipapi.co` Client Geo-Tracking
- **Affected Files:** `backend/main.py` (line 3350), `backend/recommendations.py` (line 508), `frontend/index.html` (line 6089)
- **Exact Evidence:** `save_spotify_track` and `clear_rec_cache` return raw `str(e)` in HTTP 500 `detail`; `frontend/index.html` sends raw client IP to `/leaderboard/user/location` without consent notice.
- **Root Cause:** Endpoints added without `_production_safe_detail()` and privacy review.
- **Proposed Remediation:** Wrap all 500 responses with `_production_safe_detail()` and drop raw IP storage (store coarse city/country only with opt-in).
- **Regression Tests Required:** Test production error responses contain no exception class/message details.

### SD2-025
- **Severity:** P3
- **Title:** `playlist_generator.py` Missing Regional Seeds for `japan` (and Other Non-Western Regions)
- **Affected Files:** `backend/playlist_generator.py` (lines 1608-1639)
- **Exact Evidence:** Requesting `POST /playlist/session/5` with `region=japan` while Spotify is unavailable returned Western English pop tracks (`Blinding Lights`, `Not Like Us`, `Anti-Hero`) because `japan` fell back to `global_english` seeds.
- **Root Cause:** Incomplete `CURATED_FAMILIAR_SEEDS` / `INTERNAL_DISCOVERY_POOLS` keys.
- **Proposed Remediation:** Populate authentic regional fallback seeds for every key in `REGIONS`.
- **Regression Tests Required:** Parameterized test over all 13 `REGIONS` verifying non-empty region-matched fallback seeds.

---

## M5 Product Completion Defects Discovered & Resolved (`2ea0e20` .. `c0c4715`)

*Primary M0–M4 P0/P1 findings in `main.py` and `recommendations.py` (`SD2-001`, primary `SD2-002` routes, `SD2-003` through `SD2-008`, `SD2-016` cluster 0, `SD2-025` regional pools) were resolved across M1–M4 (`00f8165`) and M5 (`c0c4715`). Note that secondary modular routers (`genome_evolution.py`, `share_manager.py`, `leaderboards.py`, `identity_narratives.py`, `social_constellation.py`, `music_atlas.py`) still accept raw `user_id` parameters and remain tracked in `docs/recovery/REMAINING_WORK.md` for pre-production auth hardening. The defects below were newly identified and resolved during M5 product engineering, independent code review, and live Chrome QA.*

### M5-001 (Resolved in `b6ca279`)
- **Severity:** P0 (Security)
- **Title:** Unauthenticated Takeover of Passwordless Accounts via `POST /auth/register`
- **Affected Files:** `backend/main.py` (`auth_register`)
- **Root Cause:** Checking only `if existing_hash:` allowed unauthenticated callers or foreign sessions to claim passwordless rows (e.g., OAuth users with `password_hash=None`) and receive their `session_token`.
- **Resolution:** Allowed password binding on existing passwordless users ONLY when `session_user_id == existing["id"]`; otherwise returns `409 Conflict`. Covered in `backend/test_m5_product_workflows.py`.

### M5-002 (Resolved in `eb48a9b`)
- **Severity:** P1 (Intelligence / Data Integrity)
- **Title:** `RecommendationService.generate()` Silently Dropped Saved Snapshot `region`
- **Affected Files:** `backend/recommendations.py`
- **Root Cause:** Queried `genome_evolution.GenomeSnapshot` (which lacks a `region` column) instead of `app_database.GenomeSnapshot`, causing `getattr(snap, "region", None)` to always default to `"global_english"`.
- **Resolution:** Switched to `app_database.GenomeSnapshot`, ordered by `taken_at.desc()`, added `_resolve_region_pool_key()`, and covered regional conditioning in `backend/test_recommendation_evaluation.py`.

### M5-003 (Resolved in `4e64d27`)
- **Severity:** P1 (Cross-Service Contract)
- **Title:** Frontend Ignored Backend `top_tracks` Key, `/audio/` Relative Preview URLs, and URI Dislikes
- **Affected Files:** `frontend/index.html`, `backend/recommendations.py` (`eb48a9b`)
- **Root Cause:** Step 01 checked `sample_tracks`/`tracks` instead of `_spotify_status_payload().top_tracks`; audio preview regex rejected relative `/audio/...` paths and skipped `API` base resolution; `disliked_tracks` sent URIs while `_is_disliked` matched track names only.
- **Resolution:** Read `prof.top_tracks` first, added `resolveAudioUrl()`, sent track names while also matching URIs/IDs in `_is_disliked()`, updated `#rec-mood` `"happy"`, wired `[data-share="download"]`, and filtered `fallback_` URIs before Spotify save.

### M5-004 (Resolved in `4e64d27`)
- **Severity:** P1 (Auth / Session Recovery)
- **Title:** Post-Sign-Out Recalibration Failed with HTTP `401` (`sonicState.user_id` Unhydrated)
- **Affected Files:** `frontend/index.html` (`ensureSessionToken`, `runAnalysis`, `analyzeWithBackend`)
- **Root Cause:** Issuing a fresh anonymous token after Sign Out left `sonicState.user_id` unset or skipped token creation on guest continue, triggering HTTP `401` on `/recommendations/generate`.
- **Resolution:** Hydrated `sonicState.user_id` via `GET /auth/me` inside `ensureSessionToken()` and awaited `ensureSessionToken()` in `runAnalysis()` & `analyzeWithBackend()`. Verified in Chrome guest workflow.

### M5-005 (Resolved in `01ef8f9`)
- **Severity:** P2 (Background Worker Hygiene)
- **Title:** Taste Drift Background Scheduler Polled Demo Mode `demo:%` Connections
- **Affected Files:** `backend/taste_evolution.py` (`_get_eligible_users`)
- **Root Cause:** Eligible-user query did not filter out `spotify_user_id` prefixed with `"demo:"`.
- **Resolution:** Excluded `demo:%` rows in both SQL query and loop guard; verified by `test_evolution_scheduler.py` + eligibility check.

### M5-006 (Resolved in `bbdf299`)
- **Severity:** P2 (Live Browser UX & Console Cleanliness)
- **Title:** Post-Sign-Out `POST /leaderboard/user/location` 401 Race & `390px` Mobile Header Clipping
- **Affected Files:** `frontend/index.html` (`updateUserLocation`, `@media (max-width: 640px)`)
- **Root Cause:** Async `ipapi.co` callback fired location `POST` with `session_token: null` after `#btn-signout`; header flex items lacked mobile sizing/nowrap constraints on `390px` screens.
- **Resolution:** Guarded `sonicState.session_token && sonicState.user_id` before/after geo fetch and added compact mobile header CSS (`0px` overflow at `390x844`, `0` console errors, `0` HTTP `>=400` responses).
