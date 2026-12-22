# SonicDNA-2 — Chronological Fix Log (M1–M5)

**Branch:** `recovery/integration` (integrated head: `c0c4715`)  
**Base (`main`):** `b334308`

---

## M1–M4 Recovery Baseline (`00f8165`)

- Removed hardcoded database credentials and fixed `validate_deployment_environment()` production Postgres check in `backend/app_database.py` and `backend/main.py`.
- Removed `resolve_payload_user` IDOR bypasses, enforced verified `session_token` / bearer auth across user-scoped endpoints, and gated admin/debug/email endpoints.
- Added ORM `User.password_hash`, `PasswordResetToken` persistence, and Alembic-compatible DB migrations.
- Fixed `GET /api/evolution/{user_id}` (`GenomeSnapshot.taken_at` ordering + JSON parsing), `SessionLocal` import in `backend/main.py`, and route collisions across routers.
- Seeded playable audio MP3 fixtures under `backend/data/clips/` (mounted at `/audio`) and updated fallback clip resolution in `backend/dynamic_clips.py` & `backend/clip_rotation.py`.
- Fixed XSS escaping and dynamic `window.SONIC_API_BASE` resolution in `frontend/index.html`, Docker/CI configs, and isolated test fixtures in `backend/conftest.py` (`119 passed`).

---

## M5 Product Completion Fixes (`2ea0e20` .. `c0c4715`)

### Wave 1 — Core Product Completion
- **`m5/backend-auth-demo` (`90b92c4`, `b6ca279` -> merged `ba9741a`)**
  - Modified `backend/main.py`, `backend/app_database.py`.
  - Implemented `GET /spotify/capabilities`, `POST /spotify/demo/connect` (`DEMO_LISTENING_PRESETS`), explicit `connection_mode` / `demo_mode` / `top_tracks` payloads, and demo write guards on `/spotify/save_track` & `/recommendations/playlist`.
  - Added `GET /playlist/my`, `POST /auth/logout`, `GET /reset-password`, `genome_snapshot_id` persistence during playlist generation, explicit `archetype_id == 0` preservation, `RecommendationService` delegation in `GET /recommendations/{user_id}`.
  - Review fixes (`b6ca279`): prevented passwordless account takeover in `POST /auth/register` (`409` unless authenticated owner), returned HTTP `400` on invalid email domains (`_is_valid_email`), and deleted stale `RecommendationCache` rows before deleting merged anonymous `User` rows in `attach_email_to_session_user`.

- **`m5/music-intelligence` (`4912ab5`, `eb48a9b` -> merged `e947653`)**
  - Modified `backend/recommendations.py`, `backend/gemini_service.py`, `backend/playlist_generator.py`.
  - Replaced `0.5/0.6/0.4` constant mock features with `_heuristic_audio_features` and local `/audio/.../*.mp3` fallback `preview_url` resolution.
  - Added `disliked_tracks`, `disliked_artists`, `bpm`, `match_score`, `region`, `source`; conditioned `context_key` on `region` and dislikes; enforced 7D alignment, mood/intent scoring, artist diversity caps, and grounded `reason` strings.
  - Review fixes (`eb48a9b`): switched snapshot query to `app_database.GenomeSnapshot` so `.region` is preserved (via `_resolve_region_pool_key`), queried `AppUser` explicitly, and hardened `_is_disliked` to match both track names and URIs/IDs.

- **`m5/frontend-product` (`ff3fe81`, `4e64d27` -> merged `d91e3f4`)**
  - Modified `frontend/login.html`, `frontend/index.html`.
  - Built Sign In / Create Account / Password Reset / Demo / Guest UI in `login.html` with capability-aware Spotify OAuth button state.
  - Added `#header-account-pill` + `#btn-signout`, Step 01 explicit Demo Mode UI (`DEMO MODE · SAMPLE LISTENING HISTORY`), `loadRegions()` `SELECTED` badge, `#quiz-prev` navigation, `#rec-controls-bar` + `.rec-dislike-btn`, `#saved-playlists-wrap` / `#saved-playlists-list` + `#btn-pl-save`, PNG Card export & Share actions, and hygiene cleanup.
  - Review & cross-contract fixes (`4e64d27`): read `prof.top_tracks` first, added `resolveAudioUrl` for `/audio/...` previews, aligned `dislikedTracks` track names, hydrated `sonicState.user_id` inside `ensureSessionToken()` + awaited it in `runAnalysis()`/`analyzeWithBackend()`, updated `#rec-mood` `"happy"`, wired `[data-share="download"]` to `downloadIdentityCardPng()`, escaped `reading.primary`, and filtered `fallback_` URIs before Spotify export.

### Wave 2 — Taste Drift Fix, QA Suites & Live Browser Polish
- **`m5/taste-drift-fix` (`01ef8f9` -> merged `9c9310c`)**
  - Modified `backend/taste_evolution.py`: excluded `demo:%` `SpotifyConnection` rows from `_get_eligible_users()` SQL query and loop.
- **`m5/qa-workflows` (`095dde1`, `52b36b9` -> merged `dcbfa52`)**
  - Created `backend/test_m5_product_workflows.py` (Workflows 1–6) and `backend/test_recommendation_evaluation.py` (6 measurable quality/diversity/conditioning checks); strengthened strict `bpm_energetic > bpm_calm` and `discovery` vs `familiarity` assertions in `52b36b9`.
- **`m5/frontend-polish` (`bbdf299` -> merged `c0c4715`)**
  - Modified `frontend/index.html`: added session guard inside `updateUserLocation()` before/after `ipapi.co` lookup to eliminate post-sign-out `401` console errors, and added `@media (max-width: 640px)` header rules eliminating `390px` brand wrapping and `#header-begin-cta` right-edge clipping.
