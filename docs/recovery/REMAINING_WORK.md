# SonicDNA-2 — Remaining Work & External Blockers (Post-M10)

## 1. External Secrets, Approvals & Infrastructure Blockers
- **Configure `GEMINI_API_KEY` for Live Execution:**
  - **GitHub Actions CI:** Add `GEMINI_API_KEY` in GitHub Repository → Settings → Secrets and variables → Actions (`gemini-live-integration` runs `test_m10_gemini_live.py` on trusted pushes/PRs without fork exposure).
  - **Hosting Runtime:** Inject `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-2.5-flash` directly into the deployed backend host environment (Render/Railway/Fly.io/Docker runtime); GitHub Actions secrets do not configure runtime hosts automatically.
- **Interactive M10 Chrome Browser Visual Walkthrough:** Re-run browser QA after clicking **"Allow"** on Chrome's `"Allow remote debugging?"` dialog to visually verify `#nl-discovery-panel`, `#pl-workspace`, `#pl-editor-panel`, and `#sonic-mini-player` at `1280x800` and `390x844` (M10 automated JS/DOM/HTTP E2E passed, while DevTools attachment timed out).
- **Spotify Multi-User Approval & Export:** Supply `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET`, complete Spotify Developer KYB Business Tier approval, and migrate playlist write calls to Feb 2026 Web API endpoints before enabling live Spotify export.
- **Jamendo Commercial Licensing:** Configure `JAMENDO_CLIENT_ID` with a Jamendo Pro commercial agreement (`licensing@jamendo.com`) if non-NC Jamendo catalog ingestion is desired.
- **Human Listener Validation Recruitment:** Enroll opt-in human participants in `/validation/enroll` (currently `0` real participants, `"awaiting_real_participants"`).
- **Production Postgres 16 & Hosting Target:** Provision cloud Postgres (`DATABASE_URL`, `SONICDNA_REQUIRE_POSTGRES=1`), execute `docker build` / deployment, rotate legacy credentials, and configure automated backups + SMTP.

## 2. Optional Future Research & Code Hygiene
- **Real-Catalog Holdout Benchmark:** Extend `run_m8_benchmark.py` with independent multi-genre listener holdout labels over the 534 verified real catalog tracks in addition to legacy `INDEPENDENT_CATALOG` holdout labels.
- **Deprecation Warning Cleanup:** Migrate remaining `datetime.utcnow()` calls to `datetime.now(datetime.UTC)` and adopt Alembic migrations.
