# M11.1 Remaining Blockers & External Dependencies

1. **Spotify Developer Credentials & Dashboard Redirect URI Approval:**
   - `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REDIRECT_URI` are not configured in this local workspace.
   - All Spotify OAuth PKCE S256, state validation, encryption, linking conflict, refresh, cancellation, and disconnect flows were verified using mocked HTTP responses (`test_m11_1_spotify_and_auth.py`). An actual live OAuth round trip requires configuring approved Spotify Developer Dashboard credentials on the target host.
2. **Optional `GEMINI_API_KEY` on Local Workstation:**
   - `GEMINI_API_KEY` is configured in GitHub Actions Secrets (`gemini-live-integration` verified live in CI), not in the local untracked `.env`; local NL discovery runs cleanly via deterministic fallback unless `GEMINI_API_KEY` is added to `backend/.env`.
3. **Local Docker Desktop Daemon Offline on Windows Host:**
   - `docker compose config --quiet` passed (`exit 0`); live container build & PostgreSQL 16 service checks execute on GitHub Actions Linux runners.
