# SonicDNA-2 — Remaining Work & External Environment Dependencies

**Branch:** `recovery/integration` (`c0c4715`)  
**Scope:** Items intentionally excluded from automated M5 completion due to missing external credentials, infrastructure/release approvals, or non-blocking future enhancements.

---

## 1. Environment-Gated External Integrations (Require Real Credentials)

| Item | Current Supported Behavior | Required Action to Enable Live Mode |
|---|---|---|
| **Live Spotify OAuth & Account Export** | Explicitly disabled in UI via `GET /spotify/capabilities` (`oauth_configured: false`) while full **Demo Mode** (`nocturnal_ambient`, `high_voltage`, `indie_acoustic`, `global_rhythm`) & `.M3U` exports work end to end. | Configure valid `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and registered `SPOTIFY_REDIRECT_URI`, then verify live OAuth callback + `/spotify/save_track` / `/recommendations/playlist` against a real Spotify developer account. |
| **Live Gemini / Groq / OpenRouter AI Enhancement** | Deterministic local audio/trait scoring, narrative synthesis, and `PlaylistGenerator` + catalog pools power analysis and recommendations reliably with zero external keys. | Supply `GEMINI_API_KEY`, `GROQ_API_KEY`, or `OPENROUTER_API_KEY` and test live generative ranker & narrative calls against provider quotas. |
| **Transactional Email Dispatch** | Password reset tokens persist in `password_reset_tokens` and development queue (`Email_service.py`) operates without external SMTP/Resend credentials (`dev_token` helper gated to non-production). | Configure production email provider credentials (`RESEND_API_KEY` / SMTP) and disable `dev_token` exposure via `SONICDNA_ENV=production`. |
| **Production PostgreSQL / Supabase Cutover** | Local development uses isolated SQLite (`sonic_dna_dev.db`), and production safety checks (`validate_deployment_environment`) fail fast if `DATABASE_URL` is unreachable without explicit opt-in. | Provision target Postgres `DATABASE_URL`, rotate any legacy credentials previously flagged in M0 (`SD2-001`), run schema sync/migrations, and verify readiness probe `/ready`. |

---

## 2. Release & Repository Operations (Hold Pending User Approval)

- **GitHub Push / Merge to `main`:** All M0–M5 work remains locally committed on `recovery/integration` (`c0c4715`), leaving `main` at `b334308`. Push/PR/merge awaits explicit user authorization.
- **Staging / Production Deployment:** Container build / Render / Vercel production rollout and DNS/CORS origin verification remain deferred until deployment approval.

---

## 3. Non-Blocking Future Hardening & Polish

- **Secondary Modular Router Auth Hardening (`SD2-002` remainder):** Primary `main.py`, `recommendations.py`, and `/playlist/my` enforce verified session tokens, whereas secondary modular routers (`genome_evolution.py`, `share_manager.py`, `leaderboards.py`, `identity_narratives.py`, `social_constellation.py`, `music_atlas.py`) still accept raw `user_id` path/query parameters without requiring `session_token`; enforce token ownership checks across these routers before public production launch.
- **Tailwind Production Build:** `frontend/index.html` currently loads `https://cdn.tailwindcss.com` (producing a standard browser console warning); compiling CSS at build time would remove that third-party runtime dependency.
- **Python `datetime.utcnow()` Deprecations:** Existing modules emit `DeprecationWarning` on Python `3.14.10`; migrating to timezone-aware `datetime.now(datetime.UTC)` can be done cleanly in a future hygiene pass.
