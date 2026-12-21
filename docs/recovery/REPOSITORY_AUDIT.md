# SonicDNA-2 — Independent Repository Audit (M0)

**Audit Date:** 2026-12-21  
**Repository:** `https://github.com/ApaarAg/SonicDNA-2`  
**Audited Commit:** `b334308` (`main`)  
**Audit Scope:** Complete static and dynamic reconnaissance of codebase, git history, documentation, dependencies, runtime startup, tests, and live endpoint behavior without modifying application code.

---

## 1. Executive Summary

SonicDNA-2 is **not production-ready** and its previous repair/deployment reports (`REPAIR_PLAN.md`, `REPAIR_LOG.md`, `FEATURE_ACCEPTANCE_MATRIX.md`, `PRODUCTION_DEPLOYMENT_REPORT.md`) significantly overstate system health.

While the core FastAPI server boots in development mode and a narrow guest-mode happy path (`POST /user/session` -> `GET /clips/round1` -> `POST /analyze_adaptive` -> `POST /user/save_snapshot` -> `POST /playlist/session/{cluster_id}` -> `POST /share/create` -> `POST /compatibility/compare`) returns HTTP 200, independent verification uncovered:

- **Clean-checkout test suite failure:** `pytest` fails 5 of 109 collected unit/integration tests on a fresh clone (`PYTEST_EXIT=1`), because previous passing runs relied on local untracked state (`sonic_dna_dev.db`, `.ENV` secrets, and gitignored audio files in `backend/data/clips/`).
- **Hardcoded database credentials & personal data in Git:** `backend/app_database.py:77` contains a hardcoded PostgreSQL connection string with embedded credentials, and `backend/test_evolution_scheduler.py:14-15` contains a hardcoded personal email address and name.
- **Broken core user journeys disguised by fallbacks or untested endpoints:**
  - All 8 fallback audio preview URLs in `backend/dynamic_clips.py` return **HTTP 404** (`backend/data/clips/` is gitignored and absent).
  - `GET /recommendations/{user_id}` crashes with `HTTP 500` (`NameError: name 'SessionLocal' is not defined` at `backend/main.py:2608`), despite `REPAIR_LOG.md` claiming it was fixed.
  - `POST /auth/register`, `POST /auth/login`, `POST /auth/reset-request`, and `POST /auth/reset` fail (`HTTP 500`/`401`) due to missing `password_hash` column on `users` and `pyodbc`-style `cursor.execute(..., arg)` calls (`backend/main.py:2020-2053`).
  - `GET /api/evolution/{user_id}` crashes with `HTTP 500` for users without `TasteDriftSnapshot` rows (`GenomeSnapshot.timestamp` is a Python `@property`, not a SQLAlchemy column, at `backend/app_database.py:667`).
  - `GET /atlas/countries` crashes with `HTTP 500` (`ValidationError` on `CountryNodeOut` at `backend/music_atlas.py:694`).
  - `GET /share/analytics/global` returns `HTTP 410 Gone` because it is shadowed by `@app.get("/share/analytics/{user_id}")` (`backend/main.py:2394-2400`).
  - `POST /recommendations/generate` (shadowed by `backend/recommendations.py`) passes a SQLAlchemy `Session` as `GeminiService(api_key=db)` (`backend/recommendations.py:56`), returns only 3 hardcoded mock tracks (`gemini_service.py:194-199`), and caches them so `POST /playlist/session/{cluster_id}` short-circuits to the same 3 mock tracks.
  - `POST /recommendations/playlist` (called by the frontend playlist generator button) is registered after `if __name__ == "__main__": uvicorn.run(...)` (`backend/main.py:3398`), calls non-existent `spotify_oauth._post()`, and omits `playlist-modify-private` OAuth scope.
  - All 4 new feature modules (`genome_evolution.py`, `share_manager.py`, `music_atlas.py`, `identity_narratives.py`) declare `user_id: int` while `users.id` is a UUID string (`GUID()`), causing `HTTP 422` on real user IDs.

---

## 2. Repository Inventory & Git History

### 2.1 Branch, Tags, and LFS Status
- **Branches:** `main` only (no feature/release branches).
- **Tags:** None.
- **Commit History:** 21 commits total on `main`, spanning `e1840e9` ("Initial clean release for deployment") through `b334308` ("docs: add verified production deployment report and test suite runner").
- **Git LFS Objects (`.gitattributes`):**
  - `backend/data/user_genome_clustered.csv` (~127.0 MB)
  - `backend/data/user_genre_similarity.csv` (~183.5 MB)
- **Total Cloned Size:** ~296 MiB download; datasets present in `backend/data/`.

### 2.2 Top-Level Directory Structure
| Path | Purpose | Condition / Observations |
|---|---|---|
| `backend/` | FastAPI v3.0 monolith + 40+ Python modules + subpackages (`app/`, `calibration/`, `config/`, `contracts/`, `data/`, `debug/`, `diagnostics/`, `docs/`, `feedback/`, `models/`, `monitoring/`) | Contains active services, duplicate legacy/v2 modules, 18 test files, and `backend/data/`. |
| `frontend/` | Vanilla HTML/Tailwind CDN/JS (`index.html` 372 KB, 7,695 lines; `login.html` 6.5 KB, 143 lines) | Moved from root `index.html` in `7fb94b2`. No build pipeline, no bundler, no frontend tests. |
| `images/` | 6 regional PNG images (`brazil.png`, `default_region.png`, `france.png`, `india.png`, `japan.png`, `south_korea.png`) | Covers 6 regions vs 13 keys in `REGIONS`. |
| `docs/` | Deployment, launch, runbook, migration audits, `superpowers/plans/`, `superpowers/specs/` | **Severely stale:** references non-existent `website/` React/Vite directory and `OPENROUTER_API_KEY` / `backend/.env.production.example`. |
| Root `fix_*.py` | 6 ad-hoc patch scripts (`fix_engine.py`, `fix_engine2.py`, `fix_engine3.py`, `fix_html.py`, `fix_main_playlist.py`, `fix_observe.py`) | Committed in `899d686`; dead hotfix scripts left at repo root. |
| Root reports | `REPAIR_PLAN.md`, `REPAIR_LOG.md`, `FEATURE_ACCEPTANCE_MATRIX.md`, `PRODUCTION_DEPLOYMENT_REPORT.md`, `README.md` | `README.md` is 30 bytes (`# SonicDNA-2`). Repair/deployment reports claim 100% pass rates contradicted by clean-checkout execution. |
| Missing infra | No `Dockerfile`, no `docker-compose.yml`, no `.github/workflows/` CI/CD, no `.env.example` / `.env.production.example` | Deployment currently depends on manual Render/Vercel configuration. |

---

## 3. Actual Technology Stack & Entry Points

### 3.1 Verified Stack
- **Backend Framework:** FastAPI (`0.168.3` resolved from `>=0.115.0,<1.0.0`), Uvicorn (`0.58.0`), Pydantic (`2.14.4`).
- **Persistence:** SQLAlchemy (`2.1.10`), `psycopg2-binary` (`2.9.13`), targeting Supabase PostgreSQL with automatic fallback to local SQLite (`backend/sonic_dna_dev.db`).
- **AI / LLM Providers:**
  - `groq` (`0.37.1`, `qwen/qwen3.8-27b` default in `main.py` / `engine.py`, replacing earlier `llama-3.3-70b-versatile`)
  - `google-genai` (`2.34.0`, `gemini-2.5-flash` in `gemini_service.py`)
  - Raw `requests` to OpenRouter (`adaptive_questions.py`, `recommendations.py`)
  - Deterministic heuristic fallbacks (`_heuristic_text_genome` in `engine.py`, `GeminiService` fallback in `gemini_service.py`, `LocalQuestionProvider` in `adaptive_questions.py`)
  - `sentence_transformers` is dynamically imported by `user_profile_encoder.py` but **missing** from `requirements.txt` (`No module named 'sentence_transformers'`).
- **ML / Data:** `numpy`, `pandas`, `scikit-learn` (used for cluster centroids and CSV loading in `GenomeEngine`).
- **Security:** `cryptography` (Fernet token encryption in `token_security.py`), `bcrypt` (optional password hashing in `main.py`), HMAC-SHA256 stateless session tokens (`sd1.<b64_uuid>.<sig>`).
- **Frontend:** Unbundled static HTML (`frontend/index.html`, `frontend/login.html`) using Tailwind CDN (`cdn.tailwindcss.com`), Google Fonts, inline `<script>` tags (24 blocks in `index.html`, 3 in `login.html`), and Cloudflare Web Analytics beacon.

### 3.2 Entry Points
- **ASGI App:** `backend/main.py:app` (run from `backend/` as `uvicorn main:app --host 0.0.0.0 --port $PORT`, or `python main.py` on port `8010`).
- **Web UI Served by Backend:**
  - `GET /` (browser `Accept` header returns `frontend/index.html`; `Accept: application/json` or `?format=json` returns API index JSON)
  - `GET /index.html` -> `frontend/index.html`
  - `GET /login.html` -> `frontend/login.html`
  - Static mounts: `/static`, `/audio` (if `backend/data/clips` exists), `/frontend`, `/images`.

---

## 4. Verification Execution Record (Phase 3)

All tests were executed without modifying any application source code, using an isolated Python 3.14.10 scratch virtual environment created from `backend/requirements.txt`.

### 4.1 Dependency Installation & Compilation
| Check | Command | Exit Code | Result |
|---|---|---|---|
| Clean `pip install` | `pip install -r backend/requirements.txt` (in clean venv) | `0` | All declared dependencies installed cleanly on Python 3.14.10. Note: `sentence_transformers` is omitted from `requirements.txt` despite being imported at runtime by `user_profile_encoder.py`. |
| Python syntax compilation | `python -m py_compile <all backend .py files>` | `0` | All Python files compile without syntax errors. |
| Frontend JS syntax check | `node --check` on all 24 inline `<script>` blocks (`index.html`) and 3 blocks (`login.html`) | `0` | Zero JS syntax errors in static inline scripts. (Runtime execution/browser DOM tests do not exist.) |
| Frontend Vite build / lint | N/A | N/A | **No frontend build or lint setup exists.** `website/` referenced in `docs/deployment.md` is absent from the repository. |
| Docker / CI workflows | N/A | N/A | **No `Dockerfile`, `docker-compose.yml`, or `.github/workflows/` files exist.** |

### 4.2 Backend Test Suite (`pytest`)
- **Command:** `pytest -v --ignore=test_live_e2e_suite.py` (from `backend/`)
- **Exit Code:** `1`
- **Summary:** **104 passed, 5 failed, 44 warnings** in 27.06s.
- **Failing Tests & Verified Causes:**
  1. `auth_and_email_test.py::test_auth_login_redirect_and_json` -> `assert 503 == 200` (unmocked dependency on `SPOTIFY_CLIENT_ID`/`SPOTIFY_CLIENT_SECRET`/`SPOTIFY_REDIRECT_URI`).
  2. `auth_and_email_test.py::test_trigger_recalibration_reminders_structure` -> `sqlite3.OperationalError: no such table: users` (`TestClient(app)` instantiated without `with` lifespan context; schema never initialized on clean checkout).
  3. `auth_and_email_test.py::test_genome_verification_endpoint` -> `assert 500 == 200` (`sqlite3.OperationalError: no such table: users` / `genome_snapshots`; same root cause).
  4. `end_to_end_flow_test.py::test_round1_clip_endpoint_returns_requested_playable_audio` -> `assert 404 == 200` on `client.get(clip["audio_url"])` (`backend/data/clips/` missing; fallback Spotify CDN URLs fail in `TestClient` and return 404 externally).
  5. `session_quality_test.py::test_clip_asset_rotation_uses_all_files_before_repeating` -> `assert 0 >= 3` (`backend/data/clips/Upbeat latinafrobeats/*.mp3` missing on clean checkout).

### 4.3 Live Server Boot & `test_live_e2e_suite.py`
- **Command:** Started `uvicorn main:app --host 127.0.0.1 --port 8010` (`DISABLE_EMAIL_SCHEDULER=1`), ran `SONICDNA_TEST_URL=http://127.0.0.1:8010 pytest test_live_e2e_suite.py -v -s`.
- **Exit Code:** `0` (**4 passed in 0.75s**).
- **Critical Audit Note:** `test_live_e2e_suite.py` creates a false sense of health because it:
  - Does not verify whether returned `audio_url` values are playable (HTTP 200).
  - Bypasses session authentication by sending raw `user_id` payloads.
  - Does not test `/auth/register`, `/auth/login`, `/recommendations/{user_id}`, `/recommendations/generate`, `/recommendations/playlist`, `/api/evolution/{user_id}`, `/atlas/*`, `/leaderboard/*`, `/share/analytics/global`, or `SONICDNA_ENV=production`.

### 4.4 Independent Endpoint & Asset Probes
| Target | Verification Method | Result |
|---|---|---|
| `CURATED_FALLBACK_PREVIEWS` (all 8 genres in `dynamic_clips.py`) | `requests.head(url)` | **All 8 returned HTTP 404** (`None` content-type). |
| `SONICDNA_ENV=production` startup | `main.enforce_deployment_environment()` without production env vars | Raises `RuntimeError: Unsafe production configuration` (expected guardrail, but blocks unconfigured prod boot; additionally SQLite fallback error check is bypassed via `and False` at `main.py:330`). |
| `POST /auth/register` | `TestClient` (with lifespan) | **HTTP 500** (`Could not persist password hash: execute expected at most 2 arguments, got 3`). |
| `POST /auth/login` | `TestClient` (with lifespan) | **HTTP 401** (`Invalid email or password.`). |
| `GET /api/evolution/{user_id}` | `TestClient` (with lifespan) | **HTTP 500** (`GROUP BY / OF / etc. expression expected, got <property object>`). |
| `GET /evolution/history/{user_id}` & `/timeline/{user_id}` | `TestClient` (with lifespan) | **HTTP 422** (expects `int`, receives UUID string). |
| `GET /recommendations/{user_id}` | `TestClient` (with lifespan) | **HTTP 500** (`NameError: name 'SessionLocal' is not defined` at `main.py:2608`). |
| `POST /recommendations/generate` | `TestClient` (with lifespan) | **HTTP 200** but returns only **3 hardcoded mock tracks** (`mock_uri_0..2`) and logs `Could not initialize genai.Client: 'Session' object has no attribute 'strip'`. |
| `POST /playlist/session/{cluster_id}` (after `recommendations/generate`) | `TestClient` (with lifespan) | **HTTP 200** but short-circuits to `RecommendationCache`, returning the same **3 mock tracks** instead of 20 flow-sequenced tracks. |
| `POST /recommendations/playlist` | `TestClient` (with lifespan) | Returns `{"success": false, "export": true, "error": "No Spotify token"}`; code path with token calls non-existent `spotify_oauth._post()`. |
| `GET /atlas/countries` | `TestClient` (with lifespan) | **HTTP 500** (`5 validation errors for CountryNodeOut`). |
| `GET /share/analytics/global` | `TestClient` (with lifespan) | **HTTP 410** (`Raw user analytics routes are disabled.`). |
| `GET /identity/{user_id}` | `TestClient` (with lifespan) | **HTTP 422** (expects `int`, receives UUID string). |
| `GET /admin/health` | `TestClient` (with lifespan) | **HTTP 403** (`Monitoring disabled in this environment` when `SONICDNA_MONITOR` unset). |

---

## 5. Evaluation of Previous Repair Artifacts

Previous repair documents (`REPAIR_PLAN.md`, `REPAIR_LOG.md`, `FEATURE_ACCEPTANCE_MATRIX.md`, `PRODUCTION_DEPLOYMENT_REPORT.md`) were audited against actual repository behavior:
1. **`REPAIR_LOG.md` claim on `SessionLocal` (`DEF-03`):** Marked resolved, yet `SessionLocal` is not imported at module scope in `main.py`, causing `GET /recommendations/{user_id}` (`main.py:2608`) to still crash with `NameError`.
2. **`REPAIR_LOG.md` claim on `pytest` (113/113 pass):** Only held when local SQLite DB, local `.ENV`, and local gitignored `backend/data/clips/` existed on the operator machine. Clean clone fails 5/109 tests.
3. **`FEATURE_ACCEPTANCE_MATRIX.md` claim on Audio Clips:** Marked "PASSING" with "8 clips with playable URLs", yet gitignored `backend/data/clips/` is absent and all 8 `CURATED_FALLBACK_PREVIEWS` URLs return HTTP 404.
4. **Root patch scripts (`fix_*.py`):** Left behind in repo root; `fix_main_playlist.py` introduced an unauthenticated `POST /recommendations/playlist` endpoint after `uvicorn.run()` calling non-existent `spotify_oauth._post()`.
5. **`REPAIR_PLAN.md` DEF-01 ("Resilient DB Fallback"):** Masks PostgreSQL outages in production via `and False` in `main.py:330`, silently writing user state to ephemeral container-local SQLite (`sonic_dna_dev.db`).
