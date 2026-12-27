# SonicDNA-2 — Remaining Work & External Blockers (Post-M9)

## 1. External Data, Credentials & Approvals
- **Human Listener Validation Recruitment:** Enroll real opt-in participants via `#scene-listener-study` / `POST /validation/enroll` and collect `POST /validation/rate-comparison` + `POST /validation/rate-slate` ratings (currently `0` participants, `"awaiting_real_participants"`, `human_perceptual_validation_status = "pending_real_listener_study"`).
- **Catalog Expansion Beyond 24 Real Tracks:** Expand `backend/data/real_music_catalog.json` via verified CC0/CC-BY Internet Archive ingestion and licensed commercial catalogs; configure `JAMENDO_CLIENT_ID` + Jamendo Pro commercial agreement (`licensing@jamendo.com`) if non-NC Jamendo streaming is desired.
- **Perceptual Studio Stems:** 5/6 real recording pairs and 12/12 controlled synthetic pairs show secondary DSP co-variation (`confounding_delta >= 0.12`) when enforcing zero-confounder isolation; design/curate cleaner single-factor stems if stricter acoustic isolation is desired.
- **Live Gemini API:** Set `GEMINI_API_KEY` (and optional `GEMINI_MODEL`) in deployment secrets and validate live responses across all 5 adapter capabilities.
- **Spotify Business Tier / KYB & Export Migration:** Complete Spotify KYB business verification for multi-user launch, supply OAuth credentials (`SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`), and migrate playlist write endpoints to Feb 2026 APIs (`/v1/me/library`, `/v1/me/playlists`, `/v1/playlists/{id}/items`).
- **Production Postgres 16 + Backups + Docker Image Build:** Run `docker build`, provision managed Postgres 16 (`DATABASE_URL`, `SONICDNA_REQUIRE_POSTGRES=1`), rotate legacy M0 credentials (`SD2-001`), configure SMTP and automated backups.

## 2. Optional Future Research & Code Hygiene
- **Promote `m8_v3_candidate` Scoring Calibration:** Evaluated in `run_m8_benchmark.py` (ECE `0.5513 -> 0.1396`, P@10 `0.3900 -> 0.4330`); promote once opt-in human study data validates calibration improvements.
- **Mobile `#scene-3` Vertical Flex Wrapping at `390px`:** No page overflow (`scrollWidth: 390 <= 390`), though stacking `#scene-3` vertically on `<640px` would give `#sonic-16d-panel` full column width instead of a 250px right column.
- **Deprecation Warning Cleanup:** Migrate remaining `datetime.utcnow()` calls (`backend/main.py`, `backend/genome_verification.py`, `backend/spotify_oauth_service.py`, `backend/email_scheduler.py`, `backend/Email_service.py`) to `datetime.now(datetime.UTC)` and adopt Alembic migrations.
