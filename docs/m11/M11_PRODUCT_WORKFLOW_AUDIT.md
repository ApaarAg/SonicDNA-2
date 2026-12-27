# M11 Product Workflow Audit Matrix

**Verification Basis:** Live Chrome Playwright E2E (`1440x900`, `390x844`), `test_live_e2e_suite.py`, `test_m11_security_and_lifecycle.py`, `test_m11_frontend_contracts.py`, and full offline `pytest` suite.

| User Workflow | Entry Point / Route | Status | Evidence Summary |
|---|---|---|---|
| Registration & Redirect | `frontend/login.html` -> `POST /auth/register` -> `index.html` | **VERIFIED** | Playwright registered fresh user (`200`), redirected, displayed name & `SIGN OUT`. |
| Login & Logout Revocation | `POST /auth/login`, `POST /auth/logout` | **VERIFIED** | Enforces password hash (`401` on invalid/passwordless `/user/login`); `/auth/logout` increments `token_version`. |
| Session Reload Persistence | `GET /auth/me` + `localStorage.sonic_session` | **VERIFIED** | Playwright reload preserved user pill, playlists, and active session (`200`). |
| Account Data Export | `#account-modal` -> `GET /auth/export` | **VERIFIED** | `200` sanitized JSON download (`Cache-Control: no-store`); verified live + pytest. |
| Account Deletion | `#account-modal` -> `DELETE /auth/me` | **FIXED & VERIFIED** | Fixed `{ confirm_password: password }` payload in `index.html`; `200`, cascades child tables, resets UI to Guest. |
| Spotify Connection vs Demo | `GET /spotify/capabilities`, `/auth/demo` | **VERIFIED (DEMO)** | Live Spotify OAuth disabled honestly when server client ID/secret unset; Demo presets labeled `SIMULATED DATA`. |
| Adaptive Listening Assessment | `#scene-quiz` -> `/assessment/start`, `/compare`, `/complete` | **VERIFIED** | Bypassed optional archive -> selected region -> ran 6 adaptive steps in Chrome; live telemetry & dynamic branching confirmed. |
| Sonic DNA Profile & Evolution | `GET /auth/me`, `/evolution/*`, `/profile/correction` | **VERIFIED** | 16D posterior unified across `normalizeGenome` / `normalizeGenomeFeatures`; profile persistence & corrections tested. |
| Natural-Language Discovery | `#nl-discover-btn` -> `POST /recommendations/nl` | **VERIFIED** | `200`, rendered 12 real verified catalog track cards with attribution & license badges. |
| Five Discovery Modes | `RecommendationService` (`comfort`, `adjacent`, `cultural`, `experimental`, `mood`) | **VERIFIED** | Distinct candidate rankings across all 5 modes (`0.0`–`0.412` Jaccard overlap) over 534 real tracks. |
| Similar Tracks & Dislike Isolation | `.rec-similar-btn`, `/feedback/signal` | **VERIFIED** | Disliked tracks & artists excluded; neutral skip does not penalize like an explicit dislike. |
| Prompt Playlist & Track Add | `/playlists/generate-from-prompt`, `POST /playlists/{id}/tracks` | **FIXED & VERIFIED** | Fixed `sonicdna:track:` compat filter; both `+ Add to Playlist` (`200`) and 10-track prompt playlist (`200`) persist cleanly. |
| Persistent Audio Mini-Player | `.rec-play-btn` -> `#sonic-mini-player` | **VERIFIED** | Opens mini-player with attribution & license badge; stays active while navigating across `#scene-*` links. |
| Multi-Account Isolation (IDOR) | Secondary routers + `/playlists/*` + `/compatibility/*` | **VERIFIED** | `test_m11_security_and_lifecycle.py` confirms 401/403 cross-user blocking across private resources. |
| Listener Validation Workflow | `#scene-listener-study` -> `/validation/*` | **FIXED & VERIFIED** | Fixed payload/key contracts & prod session guard; browser E2E enrolled (`200`), rated pair & slate (`200`), deleted (`200`). |
