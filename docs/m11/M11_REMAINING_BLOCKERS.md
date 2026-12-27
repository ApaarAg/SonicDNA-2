# M11 Remaining Blockers & External Dependencies

**Branch:** `recovery/integration`  
**`main` Status:** Unmodified at `b33430857e997f6f4cea127074be8c856fa78808`.

---

## 1. External Dependencies & Environment Blockers
1. **Real Human Participant Study (`0` Human Participants Recruited Locally):**
   - `/validation/*` backend + frontend flows, consent rules, ratings, and withdrawal deletion are verified end-to-end.
   - Gathering empirical human listener metrics for the 10–20 participant cohort requires deploying or inviting external testers.
2. **Live Spotify OAuth Credentials (`SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`):**
   - Not set in this workspace (`GET /spotify/capabilities` returns `oauth_configured: false`).
   - Live Spotify playlist export remains gated on valid Developer credentials, configured redirect URIs, and Spotify Developer quota/extended-access approval. Demo mode showcases remain cleanly labeled as simulated preview data.
3. **Production Hosting Environment Variables (`GEMINI_API_KEY`, `SESSION_TOKEN_SECRET`, `SONICDNA_ADMIN_TOKEN`, `SPOTIFY_TOKEN_ENCRYPTION_KEY`, `DATABASE_URL`):**
   - Verified `GEMINI_API_KEY` inside GitHub Actions Secrets, which does **not** automatically populate external runtime hosts (Railway/Render/Cloud Run/VM). Production hosts must configure required secrets independently before switching `SONICDNA_ENV=production`.
4. **Local Docker Desktop Daemon Stopped on Developer Workstation:**
   - `docker compose -f docker-compose.yml config --quiet` passed locally (`exit 0`), while `dockerDesktopLinuxEngine` was not started on the local machine; full `docker-build` and `postgres16-schema-check` run cleanly on GitHub Actions Linux runners.

---

## 2. Non-Blocking Technical Debt / Follow-Up Improvements (P3)
- **Adaptive Real-Audio Excerpt Confounding:** Real-music comparison clips naturally vary across multiple acoustic dimensions simultaneously (e.g., brightness and tempo alongside acoustic/electronic instrumentation); controlled listening studies should evaluate perceptual calibration.
- **Full-Repo Style Formatting (`ruff check .` / `ruff format`):** Syntax/undefined-name checks (`E9,F63,F7,F82`) pass cleanly across the entire repository; sweeping legacy `4,198` style warnings was intentionally deferred to avoid massive noisy diffs during M11 recovery.
- **Upstream Archive.org Latency/Availability:** External Creative Commons MP3 playback relies on Internet Archive CDN availability; retry/recovery UI is active and should continue being monitored in production telemetry.
