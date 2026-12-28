# M11.1 Spotify OAuth Login Implementation & Configuration Guide

**Primary Files:** `backend/spotify_oauth_service.py`, `backend/main.py`, `backend/app_database.py`, `frontend/login.html`, `frontend/index.html`

---

## 1. Implementation Summary
1. **Authorization Flow & PKCE S256:**
   - `/auth/login` (`/spotify/login` alias) validates server configuration (`SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI`), builds an HMAC-SHA256 signed state payload containing `nonce`, `exp` (600s TTL), `return_to` (validated via `_safe_return_to`), and a 64-byte random PKCE `code_verifier`, and redirects to Spotify `/authorize` with `code_challenge_method=S256`.
   - Minimum scopes enforced: `user-top-read user-read-recently-played user-library-modify playlist-modify-private`.
2. **Callback Handling, Token Encryption & Account Linking:**
   - `/auth/callback` (`/spotify/callback`, `/callback` aliases) rejects tampered/expired state (`400`), safely handles OAuth cancellations (`error=access_denied` -> `spotify=error&spotify_error=access_denied`), enforces valid PKCE state on code exchange, fetches the Spotify profile (`/v1/me`), encrypts access & refresh tokens via `token_security.encrypt_token()` (`Fernet`), and issues a signed `sd1.` SonicDNA session token without ever exposing Spotify client secrets or raw tokens to frontend JavaScript.
   - **Duplicate Identity Protection:** `SpotifyAccountConflictError` in `app_database.py` prevents silently linking an already-linked `spotify_user_id` onto a different SonicDNA account (`spotify_error=already_linked` redirect or `409` on JSON responses).
3. **Token Refresh & Disconnection:**
   - `SpotifyOAuthService.token_expired()` and `refresh_access_token()` refresh expired access tokens transparently and persist rotated tokens via `update_spotify_tokens()`.
   - `/spotify/disconnect` deletes stored Spotify connection rows and encrypted tokens completely.
4. **Configuration Diagnostics (`/spotify/capabilities`):**
   - Exposes `oauth_configured`, `redirect_uri_configured`, `redirect_uri_valid`, `redirect_uri_status`, and `missing_env_vars` (variable names only — zero secret values).

---

## 2. Spotify Developer Setup & External Dependencies
Set these environment variables on your host (never commit to Git):
- `SPOTIFY_CLIENT_ID`
- `SPOTIFY_CLIENT_SECRET`
- `SPOTIFY_REDIRECT_URI` (must match the Spotify Developer Dashboard Redirect URI **character-for-character**, e.g. `http://127.0.0.1:8000/auth/callback` locally or `https://<domain>/auth/callback` in production)
- `SPOTIFY_TOKEN_ENCRYPTION_KEY` (valid Fernet key)

**Honest Status:** Full PKCE OAuth, encrypted storage, account linking conflict blocking, refresh, cancellation, and disconnect are verified via **mocked HTTP tests (`test_m11_1_spotify_and_auth.py`, `6/6` passed)**. **Live Spotify authorization could NOT run** because `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` and Spotify Developer app quota/redirect approval are external prerequisites unset in this workspace.
