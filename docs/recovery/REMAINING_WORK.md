# SonicDNA-2 — Remaining Work & External Environment Dependencies

**Branch:** `recovery/integration` (`57c9c67`)

---

## 1. Environment-Gated External Integrations (Require Real Credentials)

| Item | Current Supported Behavior | Required Action to Enable Live Mode |
|---|---|---|
| **Live Gemini API** | `GeminiProviderAdapter` works with mocked retries/validation/logs and deterministic offline fallbacks when `GEMINI_API_KEY` is absent. | Configure `GEMINI_API_KEY` (and optional `GEMINI_MODEL`) in deployment secrets; smoke-test the 5 typed methods against live quota. |
| **Live Spotify OAuth & Export** | Strictly isolated from assessment/ML/recommendations/Gemini. Disabled gracefully via `GET /spotify/capabilities` (`oauth_configured: false`); Demo Mode & `.M3U` exports work end to end. | Obtain Spotify Developer Extended Quota / policy approval for public distribution, configure `SPOTIFY_CLIENT_ID`/`SPOTIFY_CLIENT_SECRET`/`SPOTIFY_REDIRECT_URI`, and verify authorized export-only writes. |
| **Transactional Email Dispatch** | Reset tokens persist in `password_reset_tokens` via DB/mock queue (`dev_token` gated to non-production). | Configure production SMTP/Resend credentials and set `SONICDNA_ENV=production`. |
| **Production PostgreSQL / Supabase Cutover** | Local SQLite dev/test DBs migrate cleanly with all M6 tables (`assessment_sessions`, `assessment_events`, `profile_versions`, `preference_feedback_events`). | Provision target `DATABASE_URL`, rotate legacy M0 credentials (`SD2-001`), run schema sync, verify `/ready`. |

---

## 2. Release & Repository Operations (Hold Pending User Approval)

- **GitHub Push / Merge to `main`:** All M0–M6 commits remain local on `recovery/integration` (`main` untouched at `b334308`).
- **Production Deployment / Hosting:** Render/Vercel/Docker deployment requires separate explicit approval.

---

## 3. Non-Blocking Hardening & UI Polish Items

- **Secondary Modular Router Auth Hardening (`SD2-002` remainder):** Primary `main.py`, `/assessment/*`, `/profile/*`, `/feedback/signal`, `/recommendations/generate`, and `/playlist/my` enforce verified session tokens; secondary routers (`genome_evolution.py`, `share_manager.py`, `leaderboards.py`, `identity_narratives.py`, `social_constellation.py`, `music_atlas.py`) still accept raw `user_id` parameters and should require token ownership before public production launch.
- **Narrow Mobile `390px` `#sonic-16d-panel` Slider Row:** Page overflow is `0px` (`scrollWidth === 390`) and header fits cleanly, though the `.dim-adjust-slider` + `Adjust` button row inside each 16D card wraps tightly at `390px`; stacking `Adjust` below the slider at `<= 480px` would improve touch spacing.
- **Tailwind Production Build & Python `datetime.utcnow()` Cleanup:** Replace `cdn.tailwindcss.com` runtime script at build time and migrate remaining legacy `datetime.utcnow()` calls to timezone-aware `datetime.now(datetime.UTC)`.
- **Independent Listening Study:** Conduct real human listener A/B trials comparing M6 recommendations against baseline playlists before claiming preference quality advantages publicly.
