# SonicDNA-2 — M9 Verification & Test Results

**Branch:** `recovery/integration` (`dd32756`)  
**Python Environment:** `C:\Users\apaar\.gemini\antigravity\brain\e29ba54d-4513-4a5a-8bac-c881c4c208d9\scratch\audit_venv\Scripts\python.exe` (Python `3.14.10`, `pytest 8.4.2`)  
**Live Server:** `uvicorn main:app --host 127.0.0.1 --port 8000` (`DISABLE_EMAIL_SCHEDULER=1`)

---

## 1. Automated Backend, Catalog, Playback, Listener Validation & Integration Suites

- **Complete Backend Suite (`pytest --ignore=test_live_e2e_suite.py -q --tb=short`):**
  - Result: **211 passed, 0 failed, 73 warnings** in **95.88s** (`01:35`), exit code **`0`**.
  - Covers all M5–M8 tests (`179` baseline) plus new M9 suites:
    - `test_m8_listener_validation.py` (`11` tests incl. SQLite cascade, comparison/assessment persistence, JSON/CSV export, IDOR-hardened deletion)
    - `test_m9_catalog_pipeline.py` (`11` tests incl. Internet Archive, Jamendo, MusicBrainz, FMA adapters, SSRF/DNS/redirect blocking, secret redaction, path traversal, license edge cases, zero-byte rejection, 6-class asset audit)
    - `test_m9_audio_and_playback.py` (`7` tests incl. pure-NumPy DSP no-SciPy check, 24-bit WAV support, 12 real assessment WAVs, honest real/synthetic pair isolation audit, 24 catalog preview WAVs, `PlaybackService` 6-state resolution & security boundaries)
    - `test_m9_api_integration.py` (Wave 2 routes `/catalog/real`, `/playback/resolve`, `/playback/report-error`, `/playback/recover`, `/assessment/start` real/synthetic modes, `/recommendations/generate` across all 5 discovery modes, `/validation` `no-store` cache headers)
    - `test_m9_real_catalog_playback.py` (`2` QA tests: end-to-end real assessment -> logout/login persistence -> 5-mode real recommendations -> WAV byte streaming -> `/feedback/signal` suppression; frontend HTML/mobile guardrails)
- **Live Server E2E Suite (`pytest test_live_e2e_suite.py -v` against `http://127.0.0.1:8000`):**
  - Result: **4 passed, 0 failed, 1 warning** in **1.33s**, exit code **`0`**.
- **Live Chrome DevTools Verification (`http://127.0.0.1:8000/frontend/index.html`, `1280x800` & `390x844`):**
  - **Console / Network:** `0` uncaught console errors, `0` broken images (`brokenImgs: []`), `0` failed network requests across `76` requests (`200`, `206`, `302->200`, `304`).
  - **Real-Audio Adaptive Assessment:** Step 02 defaults to `real_music` (`Real Licensed Music — CC0/CC-BY`); A/B cards stream `/real-assessment-audio/*.wav` (`GET 206`, `readyState: 4`, `duration: 10`) with CC-BY/CC0 license & IA attribution; completion updates 16D panel (`#sonic-16d-panel`) with real-music pair evidence.
  - **Real Music Discovery & Playback:** Clicking Play resolves via `POST /playback/resolve [200]` and streams `/real-audio/real_cat_01.wav [206]`; `Explore Verified Real Catalog` calls `GET /catalog/real?limit=50 [200]` (`24 CATALOG TRACKS`, `24 VERIFIED PLAYABLE`, `0 METADATA ONLY`); all 5 `#rec-intent` discovery modes switch cleanly (`comfort`: 7/16 real, `adjacent_discovery`: 9/16 real, `cultural_exploration`: 10/16 real, `experimental_discovery`: 4/16 real, `mood_discovery`: 10/16 real) with `pageHasSoundhelix: false` and `pageAudioMp3Matches: []`.
  - **Listener Study (`#scene-listener-study`):** Displays `AWAITING REAL PARTICIPANTS`, `0` real participants, and live `/validation/info [200]` + `/validation/summary [200]` disclosure.
  - **Mobile (`390x844`):** `document.documentElement.scrollWidth == 390`, `#header-bar` `scrollWidth == 390`, `.rec-card` `scrollWidth == 341`, `#sonic-16d-panel` `scrollWidth == 250`, `.dim-adjust-slider` + `Adjust` `scrollWidth == 118` (all `overflow: false`).

---

## 2. Static, Syntax, CLI & Configuration Verification

- **Frontend Inline JS (`node --check` on `frontend/index.html`):** **22/22 inline `<script>` blocks passed** (`NODE_CHECK_OK scripts=22`, exit code `0`).
- **Python Bytecode Compilation (`python -m compileall -q backend`):** `COMPILEALL_EXIT=0`.
- **Docker Compose Validation (`docker compose config --quiet`):** `DOCKER_COMPOSE_CONFIG_EXIT=0`.
- **Catalog Ingestion Dry Run (`python backend/ingest_catalog.py --sources json --seed-json backend/data/real_music_catalog.json --verify-audio --dry-run`):** `24` fetched, **`24` accepted (`verified_playable: 24`, `internet_archive: 24`), `0` quarantined**, exit code `0`.
- **M9 6-Class Asset Audit (`python backend/audit_m9_assets.py`):** `336` classified (`36 verified_real_recording`, `24 original_synthesized_assessment_audio`, `260 illustrative_metadata`, `16 silent_or_invalid_placeholder`, `0 unverified_licensing`, `0 unavailable_recording`), exit code `0`.
- **Live IA/Jamendo/FMA Adapter Smoke Run (`--sources ia,jamendo,fma --limit 2 --dry-run --verify-audio`):** `internet_archive` returned `2 verified_playable` tracks; `jamendo` reported `credentials_unconfigured`; `fma` reported `deprecated_api_unavailable`.

---

## 3. Baseline M8 Benchmarks Preserved

- **`run_m8_benchmark.py` (5 seeds × 20 noisy listeners, `K=10`):**
  - `baseline_popularity`: P@10 `0.0970±0.010`, NDCG@10 `0.0513±0.004`, Brier `0.8607`, ECE `0.8776`
  - `m6_v1`: P@10 `0.3640±0.014`, NDCG@10 `0.2291±0.007`, Brier `0.5580`, ECE `0.5794`
  - `m7_v2`: P@10 `0.3900±0.025`, NDCG@10 `0.2494±0.027`, Brier `0.5313`, ECE `0.5513`
  - `m8_v3_candidate`: P@10 `0.4330±0.021`, NDCG@10 `0.2705±0.012`, Brier `0.2631`, ECE `0.1396`
- **Listener Validation Store:** `participant_count: 0`, `status: "awaiting_real_participants"` (`synthetic_participants_allowed: false`).

---

## 4. External / Environment-Gated Checks

- **Live Gemini API:** `GEMINI_API_KEY=UNSET` (mocked tests pass; live API unverified).
- **Live Jamendo Catalog Ingestion:** `JAMENDO_CLIENT_ID=UNSET` (mocked adapter tests pass; live tier requires commercial licensing review for production use).
- **Spotify OAuth & Playlist Export:** `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` `UNSET` (KYB multi-user approval + Feb 2026 endpoint migration pending).
- **Docker Container Build:** Compose schema validated (`exit 0`); live container image build / production Postgres 16 deployment unexecuted locally.
