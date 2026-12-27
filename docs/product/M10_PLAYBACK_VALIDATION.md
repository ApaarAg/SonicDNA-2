# SonicDNA-2 — M10 Playback Architecture & Validation Evidence

**Branch:** `recovery/integration` (`ce10077`)  
**Modules:** [backend/playback_service.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/playback_service.py), [backend/main.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/main.py), [frontend/index.html](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/frontend/index.html)

---

## 1. Multi-Tier Verified Stream & Local WAV Resolution

`backend/main.py` registers **546 verified real recordings** into `playback_service` (`threading.RLock()`):
- **24 core offline preview WAVs** (`real_music_catalog.json`: `/real-audio/real_cat_01.wav`–`real_cat_24.wav`, `15.0s` PCM 16-bit WAV, `audio/wav`, `Cache-Control: public, max-age=86400`).
- **510 extended Internet Archive streams** (`real_music_catalog_extended.json`: `https://archive.org/download/{identifier}/{file}`, `.mp3`/`.ogg`, Range-verified & DSP-sampled).
- **12 real-music assessment clips** (`real_assessment_catalog.json`: `/real-assessment-audio/real_a01.wav`–`real_a12.wav`, `10.0s` PCM WAV).

All 534 catalog tracks resolve cleanly through `POST /playback/resolve` (`test_m10_nl_and_playlists_api.py::test_catalog_extended_534_and_all_playback_resolutions`), while `/audio/*.mp3` silent placeholders (`SHA-256: cd0f7e9949f84e1f`), `-NC`/`-ND`/unallowlisted licenses, `spotify`/`scdn.co` references, path traversal, and unsafe URL schemes (`javascript:`, `data:`, `file:`, SSRF targets) fail closed to `quarantined` or `rights_unverified`.

---

## 2. Persistent Mini-Player, Error Reporting & Recovery

- **Frontend Persistent Mini-Player (`#sonic-mini-player` in `frontend/index.html`):**
  - Removed all static fake `#nowPlaying` strings (`'Polaroid · Aeon Reverie'`, `'Glacial Letter · Imogen Heap'`) and removed `SoundHelix` fallbacks completely.
  - Synchronizes active queues across Recommendations, NL Discovery, Similar Tracks, Real Catalog Explorer (`#catalog-search-input`), and Saved Playlists (`#pl-editor-panel`), providing Play/Pause, Next, Previous, Replay, seek slider + `mm:ss / mm:ss` readout, clickable safe license/attribution links (`safeExternalUrl` + `esc()`), and `@media (max-width: 640px)` mobile layout rules.
  - Explicitly withheld play controls from all `metadata_only` and `illustrative_metadata` tracks.
- **Live Server Playback Validation (`http://127.0.0.1:8000`):**
  - `POST /playback/resolve` (`ia_ext_incompetech_ae6a38a106`): HTTP `200`, `playable=True`, `availability_state="verified_playable"`.
  - `GET /real-audio/real_cat_01.wav`: HTTP `200`, `audio/wav`, `RIFF` header verified (`> 100 KB`).
  - `POST /playback/report-error`: HTTP `200`, `availability_state="temporarily_unavailable"` (isolated per `(user_id, track_id)` so one user never DoS-poisons the catalog for others).
  - `POST /playback/recover`: HTTP `200`, `playable=True` after clearing per-user error; admin global URL/state overrides gated strictly behind `X-Admin-Token` (`_require_admin_token`, `401`/`403` otherwise).

---

## 3. Browser Automation Status Disclosure

- **M10 Live HTTP + JS Syntax & DOM Contract Checks:** `node --check` passed `22/22` scripts (`236` unique HTML IDs verified), `LIVE_HTML_M10_MARKERS: True` over `GET http://127.0.0.1:8000/frontend/index.html`, and live HTTP E2E passed across all M10 discovery/playlist/playback endpoints.
- **M10 Chrome DevTools Interactive Connection:** **`BLOCKED`** — `mcp_chrome_devtools_list_pages` timed out after 60s (`context deadline exceeded`) awaiting interactive click on Chrome's `"Allow remote debugging?"` approval prompt while unattended (prior M9 session `759d47e7` had completed `1280x800` & `390x844` visual verification across 7 screenshots before M10 edits). Interactive visual walkthrough of the new M10 UI elements in Chrome requires clicking **"Allow"** when `chrome_devtools` connects.
