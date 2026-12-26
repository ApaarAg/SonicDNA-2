# SonicDNA-2 — Remaining Work & External Blockers (Post-M7)

## 1. External Environment / Approval Blockers
- **Live Chrome Remote Debugging Prompt:** Click **"Allow"** on Chrome's `"Allow remote debugging?"` dialog to execute the live M7 browser screenshot check on the `390px` `.dim-adjust-slider` + `Adjust` layout and 5-mode UI flow.
- **Docker Daemon Offline Locally:** Start Docker Desktop to run local `docker build -t sonicdna-2:ci .` / `docker compose up` (validated statically via `docker compose config --quiet` exit `0`).
- **Live Gemini API (`GEMINI_API_KEY`):** Configure via deployment secret manager and smoke-test live calls across all 5 adapter capabilities.
- **Spotify Business Tier / KYB & Credentials:** Public multi-user OAuth/export requires Spotify Business Tier KYB verification, `SPOTIFY_CLIENT_ID`/`SECRET`, and updating legacy export routes to Feb 2026 endpoints (`/v1/me/library`, `/v1/me/playlists`, `/v1/playlists/{id}/items`).
- **Production PostgreSQL 16 + Backups + SMTP:** Provision managed Postgres (`DATABASE_URL`, `SONICDNA_REQUIRE_POSTGRES=1`), rotate legacy M0 credentials (`SD2-001`), configure SMTP/Resend, and enable automated daily backups.

## 2. Pre-Existing Non-Blocking Bugs Noted During M7 Audit
- **`identity_narratives._reading_to_out`:** Pydantic v2 validation error (`scores`, `archetype`, `shadow_archetype` missing) when serializing a persisted `IdentityReading` row after auth succeeds.
- **`identity_narratives.CompatibilityNarrativeEngine.build`:** Raises `500` when a user has no `GenomeSnapshot` yet.
- **`leaderboards.LeaderboardService.recalculate`:** Hits an internal error on fresh SQLite (now safely returns sanitized HTTP `500` without leaking `str(exc)`).
- **Alembic & Deprecations:** Consider migrating from ad-hoc `migrate_database()` to versioned Alembic migrations, replacing runtime `cdn.tailwindcss.com` with a build-time CSS bundle, and migrating remaining `datetime.utcnow()` calls to timezone-aware `datetime.now(datetime.UTC)`.
- **Human Listener Evaluation:** Run real opt-in listener A/B studies before making external recommendation-quality superiority claims.
