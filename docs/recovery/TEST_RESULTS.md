# SonicDNA-2 — M6 Verification & Test Results

**Verified Commit:** `57c9c67` (`recovery/integration`)  
**Python Environment:** `C:\Users\apaar\.gemini\antigravity\brain\e29ba54d-4513-4a5a-8bac-c881c4c208d9\scratch\audit_venv\Scripts\python.exe` (Python `3.14.10`, `pytest 8.4.2`)  
**Live Server:** `uvicorn main:app --host 127.0.0.1 --port 8000` (`DISABLE_EMAIL_SCHEDULER=1`)

---

## 1. Automated Backend, Adaptive Listeners & Evaluation Suite

Executed in `C:\Users\apaar\.gemini\antigravity\scratch\SonicDNA-2\backend` on `57c9c67`:
```powershell
& $py -m pytest -v --ignore=test_live_e2e_suite.py
```
- **Result:** **144 passed, 0 failed** (53 warnings) in **37.43s** (exit code `0`)
- **M6 Suite Highlights:**
  - `test_m6_adaptive_listeners.py` (**13 passed**): all 10 Phase 11 synthetic listener personas (`consistent`, `contradictory`, `genre_restricted`, `exploratory`, `instrumental_only`, `multilingual`, `frequent_skipper`, `answer_altering_back`, `early_exit_incomplete`, `returning_user_versions_feedback_reset`), `/assessment/compare` & `/assessment/answer` replay idempotency, 24-WAV `RIFF` streaming (`verify_assessment_audio_catalog()` `ok: true`), and mocked `GeminiProviderAdapter` retry/timeout/Pydantic/privacy/Spotify-block checks.
  - `test_recommendation_evaluation.py` (**9 passed**): Precision@K, Recall@K, NDCG@K, `duplicate_rate == 0.0`, `negative_preference_violation_rate == 0.0`, scalar `genre` ILD, all 5 discovery modes, `experimental_discovery` exceeding old `0.20` cap, and `focus_study` vs `exercise_high_energy` context conditioning.
  - `hybrid_recommendation_test.py` (**3 passed**): non-Spotify `independent_catalog` provenance, zero `spotify.com` / `spotify:track:` leakage, DB cache hits/clear.
  - All existing M0–M5 regression, OAuth, calibration, contracts, diagnostics, flow, and workflow suites: **119 passed**.

---

## 2. Live HTTP E2E Suite & Static Checks

- **`pytest -v test_live_e2e_suite.py` (`http://127.0.0.1:8000`):** **4 passed, 0 failed** (1 warning) in **1.13s**
- **`node --check` on inline `<script>` blocks:**
  - `PASS frontend/login.html` (`2` scripts)
  - `PASS frontend/index.html` (`22` scripts)
- **Route uniqueness:** `DUPS: {}` across `main.app.routes`

---

## 3. Live Chrome Browser Verification (M6)

Verified end to end at `http://127.0.0.1:8000/` (`m6live_1798093000@example.com`, desktop `1280x960` & mobile `390x844`):
- **Step 01 Boundary & Start:** Spotify/Demo explicitly framed as showcase/export only; `Japan` selected; `POST /assessment/start` returned `200`.
- **A/B Audio Comparison:** `#clip-a-card` vs `#clip-b-card`, `#pair-why-banner`, adaptive range `8–30` telemetry, 6 response buttons, `/assessment-audio/clip_a07.wav` streamed HTTP `206` (`audio/wav`), Replay fired `is_replay: true` (`200`) without advancing, `Skip` kept count/confidence neutral, live 16D drawer updated.
- **Adaptive Question & Back:** `#adaptive-question-text`, `#question-why-pill`, `.adaptive-opt-btn`, `#quiz-prev` (`POST /assessment/back` `200`) restored previous comparison cleanly, 2 adaptive questions submitted via `POST /assessment/answer` (`200`).
- **16D Sonic DNA, Blend & Versioning:** `POST /assessment/complete` (`200`) rendered 16D panel with confidence/uncertainty/explanations, softmax archetype blend (`50%/20%/12%...`), `VERSIONS: 1 -> 2` on `.dim-adjust-save` (`POST /profile/correct` `200`).
- **5 Discovery Modes & Feedback:** `#rec-intent` contained all 5 modes; `experimental_discovery` refresh returned `200`; clicking card opened no `sonicdna:track:` URL; `like`, `skip` (`is_explicit: false`, neutral), and `dislike` (`is_explicit: true`, `version_number: 4`, filtered track) all returned `200`.
- **Reload Persistence & Mobile `390x844`:** Reload restored `profile_v2` (`VERSIONS: 4`, 16 sliders) via `GET /auth/me`; mobile `390x844` had `scrollWidth: 390`, `overflowPx: 0`, header unclipped.
- **Console Errors:** **0** (`1` standard Tailwind CDN warning)
- **HTTP `>=400` Failures:** **0**
