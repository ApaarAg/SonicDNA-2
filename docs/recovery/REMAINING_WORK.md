# SonicDNA-2 — Remaining Work & External Blockers (Post-M8)

## 1. External Data, Credentials & Approvals
- **Real Playable Music Audio:** Replace the 16 silent dummy legacy MP3 files (`cd0f7e9949f84e1f`) in `backend/data/clips/` with verified, commercially licensed or CC0/CC-BY real recordings ingested through `catalog_pipeline.py` (`require_real_audio=True`).
- **Real Human Listener Recruitment:** Recruit opt-in participants to populate `/validation/enroll` and `/validation/rate-slate` (currently `0` participants, `"awaiting_real_participants"`).
- **Live Gemini API:** Set `GEMINI_API_KEY` in deployment secrets and validate live responses across all 5 adapter capabilities.
- **Spotify Business Tier / KYB & Export Migration:** Complete KYB verification for multi-user public launch, supply OAuth credentials, and migrate export calls to Feb 2026 endpoints (`/v1/me/library`, `/v1/me/playlists`, `/v1/playlists/{id}/items`).
- **Production Postgres 16 + Backups + Docker Daemon:** Start Docker Desktop for local `docker build`; provision managed Postgres (`DATABASE_URL`, `SONICDNA_REQUIRE_POSTGRES=1`), rotate legacy M0 credentials (`SD2-001`), configure SMTP and automated backups.
- **Chrome Remote Debugging:** Click **"Allow"** on Chrome's remote debugging dialog for live M8 visual verification.

## 2. Optional Future Research & Hygiene
- **Promote `m8_v3_candidate` Scoring Calibration:** Evaluated in `run_m8_benchmark.py` (ECE `0.5513 -> 0.1396`, P@10 `0.3900 -> 0.4330`); consider promoting calibrated probability scoring into `recommendations.py` once real listener data confirms cross-slate ranking calibration.
- **Studio Single-Dimension Contrast Stems:** Tighten the 9/12 multi-dimension confounded audio pairs identified in `m8_audio_validation.json`.
- **Alembic & Modernization:** Adopt Alembic migrations, build-time Tailwind CSS, and timezone-aware `datetime.now(datetime.UTC)` cleanup.
