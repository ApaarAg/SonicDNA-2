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

---

## M6 Adaptive Musical Intelligence Engine (`2c3955d` .. `57c9c67`)

### Wave 1 — Audio Intelligence, 16D Bayesian Assessment Engine & Gemini/Compliance Boundaries
- **`m6/audio-intelligence` (`2c3955d`, `59c70ad` -> merged `5ed8fa3`)**
  - Created `backend/assessment_audio.py`, `backend/data/assessment_catalog.json`, and 24 original synthesized WAV stems (`backend/data/assessment_audio/clip_a01.wav`..`clip_a24.wav`, `10.0s`, `22050 Hz` PCM 16-bit mono, `-16.0 dBFS` RMS normalized, zero Spotify refs).
  - Review fix (`59c70ad`): aligned `vocal_vs_instrumental` polarity (`0.0 = instrumental .. 1.0 = vocal`) and `language_preference` semantics with `preference_schema.py`.
- **`m6/assessment-preferences` (`3e3f4d7`, `98208fc` -> merged `dabbc8d`)**
  - Created `backend/preference_schema.py` (`SCHEMA_VERSION = "2.0"`, 16 canonical dimensions, Beta posteriors, `SonicDNAProfileV2`, softmax 7-archetype blend, `profile_to_legacy_7d_genome`, explicit vs implicit feedback, user correction/reset) and `backend/adaptive_assessment.py` (Bradley-Terry pairwise engine, EIG ceteris-paribus pair selector, 32-question conditional bank, contradiction/context detector, confidence-based stopping `8..30`, `step_back`).
  - Review fix (`98208fc`): unwrapped envelope `assessment_catalog.json` (`clips[]`, `asset_id`), preserved audio metadata on `AudioClip`, aligned `clip_a01`..`clip_a24` IDs, routed `contradiction_probe` `context_tag` options to `context_evidence`, and snapshotted `processed_interaction_ids` before mutation for clean `step_back()`.
- **`m6/gemini-spotify-boundaries` (`f44b187` -> merged `050b136`)**
  - Created `backend/gemini_adapter.py` (`GeminiProviderAdapter` with `assert_no_spotify_data`, `sanitize_ai_payload`, timeouts, 429/5xx exponential backoff retries, Pydantic validation, privacy-safe `UsageLogEntry`, 5 M6 capabilities, offline fallbacks) and `backend/independent_catalog.py` (104 curated 16D tracks across 13 regions).
  - Updated `backend/gemini_service.py` (delegating to adapter while preserving M0–M5 symbols) and `backend/taste_evolution.py` (removing Spotify OAuth/API taste-drift scraping).

### Wave 2 — Backend API/DB, Non-Spotify Recommendations & Adaptive Frontend UI
- **`m6/backend-assessment-api` (`8a0946e`, `0eb156e` -> merged `bbf07bb`)**
  - Added `AssessmentSession`, `AssessmentEvent`, `ProfileVersion`, `PreferenceFeedbackEvent` ORM tables, safe migrations, merge re-indexing, `/assessment-audio` mount, authenticated `/assessment/*`, `/profile/*`, `/feedback/signal` endpoints, `profile_v2` in `/auth/me`, and removed `_blend_spotify_taste_into_result` from analysis/snapshot routes.
  - Review fix (`0eb156e`): returned `profile_v2`, `profile_version`, and `implicit_counts` in `POST /feedback/signal` and preserved region cleanly on `POST /profile/reset`.
- **`m6/recommendations-upgrade` (`33d9851`, `286bcb4` -> merged `95d83e4`)**
  - Upgraded `backend/recommendations.py` (non-Spotify `independent_catalog` + regional pools, 16D profile/context/feedback scoring, 5 discovery modes, grounded explanations, compact `track_features`), `backend/playlist_generator.py` (uncapped `experimental_discovery` exploration, 8 unified moods), and `backend/evaluation.py` (Precision@K, Recall@K, NDCG@K, duplicate rate, negative-preference violation rate, scalar genre ILD).
  - Review fix (`286bcb4`): read `track_features_json`, `version_number`, and `secondary_archetype` matching ORM columns, prevented feedback double-counting, and moved `context_tag` conditioning after feedback updates.
- **`m6/frontend-adaptive-ui` (`4028018`, `2d515f1` -> merged `d9007ae`)**
  - Upgraded `frontend/index.html` with A/B pairwise WAV comparison player (`Play`, `Replay`, 6 response buttons, `#pair-why-banner`), adaptive question UI with back-step preservation, honest adaptive telemetry (`8–30`), 16D posterior/confidence/uncertainty/contradiction/context/version/correction/reset panel (`#sonic-16d-panel`), blended archetype bars, 5 discovery modes, and explicit/implicit feedback buttons.
  - Review fix (`2d515f1`): fixed `POST /profile/correct` `corrected_value`, non-Spotify `sonicdna:track:` card click / `toggleRecPreview` / `#btn-pl-spotify`, duplicate snapshot suppression, `stopAllAudio()` completeness, `POST /profile/reset` `region`, and `POST /feedback/signal` `track_features` + live refresh.

### Wave 3 — Feedback Epoch Fix & Phase 11 QA Validation Suites
- **`m6/recs-feedback-epoch-fix` (`f90a8e8` -> merged `cf8cff2`)**
  - Fixed pre-epoch DB feedback replay across all `ProfileVersion` sources and cleared pre-reset DB feedback signals when `pv_source == "reset"`.
- **`m6/qa-adaptive-suites` (`0d2de5c`, `d156cfc` -> merged `57c9c67`)**
  - Created `backend/test_m6_adaptive_listeners.py` (all 10 Phase 11 synthetic listener personas, 24-WAV streaming, replay idempotency, mocked Gemini retries/compliance/logging), expanded `backend/test_recommendation_evaluation.py` (9 tests incl. IR metrics, 5 modes, context conditioning), and updated `backend/hybrid_recommendation_test.py` for non-Spotify compliance.
  - Review fix (`d156cfc`): fixed `_default_question_chooser` bank lookup, Listener 2 polarity, Listener 5/2 non-vacuous branch/probe assertions, `/assessment/answer` idempotency, `mode` field name, and `SonicDnaExplanationResponse` mock keys.

---

## M7 Recommendation Intelligence, Catalog Expansion & Production Readiness (`d8ec82d` .. `0252eb9`)

- **`m7/router-auth-hardening` (`e562554`, `08f362e` -> merged `eeb4a0d`)**
  - Created `backend/router_auth.py` (`require_authenticated_user`, `require_admin_request`).
  - Hardened all 6 secondary modular routers (`genome_evolution.py`, `share_manager.py`, `leaderboards.py`, `identity_narratives.py`, `social_constellation.py`, `music_atlas.py`), fixing `share_manager.get_share_stats` scoping leak, sanitizing `leaderboards` HTTP `500` details, replacing undefined `WEIGHT_ENGAGEMENT` with `WEIGHT_SOCIAL_ENGAGEMENT`, and closing `POST /identity/compatibility/generate` `comparison_id` IDOR (`08f362e`).
- **`m7/spotify-and-mobile-fixes` (`d8ec82d` -> merged `7401b45`)**
  - Fixed `POST /feedback/events` raw `session_token` logging (`sha256[:16]`), fixed `share_mgr_router` startup log typo (`/share-manager/...`), hardened `POST /recommendations/playlist` token refresh (`401`), added `access_tier_note` to `GET /spotify/capabilities`, removed `GROQ_API_KEY` from `backend/token_security.py`, and honored `SONICDNA_REQUIRE_POSTGRES=1` in `backend/app_database.py`.
- **`m7/infra-and-mobile-ui` (`afe730c` -> merged `76610e2`)**
  - Created `.dockerignore`, hardened `Dockerfile` (`USER sonicdna`, `HEALTHCHECK`), updated `docker-compose.yml` env pass-through & healthcheck, added `postgres16-schema-check` job in `.github/workflows/ci.yml`, aligned `.env.example` & `backend/.env.production.example`, fixed `390px` `#sonic-16d-panel` `.dim-adjust-slider` + `Adjust` vertical stacking & tap targets, and added `:focus-visible` & `aria-label` accessibility polish in `frontend/index.html`.
- **`m7/catalog-and-ranking` (`25d05b9`, `bbb41ac` -> merged `0252eb9`)**
  - Expanded `backend/independent_catalog.py` from 104 to **260** zero-duplicate tracks (20 × 13 regions, 260 artists, 33 languages, `availability`, `album`, `subgenre`, `duration_sec`, integrity validators).
  - Hardened `backend/preference_schema.py` (deduplication, decay, weighting, context isolation, long-term vs short-term EMA separation).
  - Structured `backend/recommendations.py` into 8 deterministic ranking stages supporting `m7_v2`, `m6_v1`, and `baseline_popularity`, standardized canonical `acoustic_vs_electronic` polarity across catalog/recs/benchmark, and forwarded `event_id` + 30-day `decay_factor` (`bbb41ac`).
  - Added `compute_catalog_coverage`, `compute_artist_concentration`, `compute_context_relevance` to `backend/evaluation.py` and created `backend/run_m7_benchmark.py`.
- **M7 QA & Regression Updates (`backend/test_m7_security_and_catalog.py`, `hybrid_recommendation_test.py`, `test_m5_product_workflows.py`, `test_evolution_scheduler.py`, `test_recovery_regressions.py`):**
  - Added 6 targeted M7 tests, added `sonicdna_original_catalog_v2` to `hybrid_recommendation_test.py` allowlist, and updated legacy router tests to supply valid owner `session_token` headers after enforcing `SD2-002` auth.

---

## M8 Real-World Validation, Music Intelligence & Final Product Hardening (`1635e89` .. `224978e` + integration patch)

- **`m8/benchmark-and-research` (`1635e89` -> merged `4d286eb`)**
  - Created `backend/run_m8_benchmark.py` and `docs/product/m8_benchmark_results.json` (5 seeds × 20 noisy listeners, independent non-linear holdout relevance, 95% CIs, Brier/ECE calibration, `ILD_A`/`ILD_G` root causes, `m8_v3_candidate` comparison).
- **`m8/real-listener-validation` (`5724c3a` -> merged `9a3362d`)**
  - Created `backend/listener_validation.py` (`/validation/enroll`, `/validation/rate-slate`, `/validation/summary` with explicit consent, PII stripping, SHA-256 anonymization, blinded `A`/`B`/`C` codes, atomic JSONL, zero fabricated rows) and `backend/test_m8_listener_validation.py` (`6 passed`).
- **`m8/catalog-truth-and-audio` (`9552a06` -> merged `43e76f4`)**
  - Created `backend/audit_catalog_truth.py`, `backend/catalog_pipeline.py`, `backend/audit_audio_intelligence.py`, `backend/test_m8_catalog_and_audio.py`, `docs/product/m8_catalog_truth_audit.json`, and `docs/product/m8_audio_validation.json` (exposing silent dummy MP3s, CC0/license quarantine pipeline, 24-WAV DSP bounds, 3/12 clean vs 9/12 confounded contrast pairs).
- **`m8/defects-and-hardening` (`1e362ef` -> merged `224978e`)**
  - Fixed `identity_narratives._reading_to_out` Pydantic v2 serialization, `CompatibilityNarrativeEngine.build` on `None` snapshots, and `leaderboards.LeaderboardService.recalculate` on fresh SQLite (savepoints + dialect-aware upsert + sanitized audit logs); added `backend/test_m8_security_and_defects.py` (`15` tests).
- **M8 Integration Patch (`backend/main.py`, `backend/test_m8_security_and_defects.py`):**
  - Mounted `listener_validation.router` at `/validation/...`, added `Field(..., ge=0.0, le=1.0)` on `ProfileCorrectPayload.corrected_value` (`from pydantic import BaseModel, Field`), and removed the 2 strict `xfail` marks (`179 passed, 0 failed, 0 xfailed`).
