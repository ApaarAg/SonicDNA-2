# M11 Security & Privacy Audit Report

**Repository:** `https://github.com/ApaarAg/SonicDNA-2`  
**Branch:** `recovery/integration` (Baseline: `aaa3844`)  
**Audit Scope:** Full authentication, session lifecycle, GDPR/privacy rights, secondary routers, rate limiting, prompt injection & Spotify boundary isolation, and media URL safety.

---

## 1. Confirmed Defects Found & Remediated

### P0-01 — Passwordless Account Takeover & Identity Merge
- **Affected Endpoints:** `POST /user/login`, `POST /user/session`, `POST /user/update_email` (`backend/main.py`).
- **Root Cause:** `POST /user/login` and `POST /user/session` authenticated users by matching an `email` string without requiring `password`, and `POST /user/update_email` allowed silent identity merging across accounts by email.
- **Remediation:**
  - `POST /user/login` is permanently disabled (`403 Forbidden`), while `POST /auth/login` enforces a valid password matching the stored hash (`401` on invalid credentials or passwordless accounts).
  - `POST /user/session` always issues a fresh anonymous session rather than looking up or attaching to existing accounts by email (returning `409 Conflict` when an email is supplied so existing accounts cannot be silently hijacked).
  - `POST /user/update_email` rejects attempts to claim another user's registered email (`409 Conflict`) instead of switching ownership.

### P0-02 — Missing Account Deletion, Data Export, and Cascade Integrity
- **Affected Modules:** `backend/main.py`, `backend/app_database.py`.
- **Root Cause:** Users lacked a self-service GDPR-style data export (`GET /auth/export`) and permanent deletion (`DELETE /auth/me`), SQLite connections lacked `PRAGMA foreign_keys=ON`, and several secondary tables lacked explicit cleanup paths upon account deletion.
- **Remediation:**
  - Enabled `PRAGMA foreign_keys=ON` in SQLite connection hooks inside `backend/app_database.py`.
  - Implemented `delete_user_account()` transactional cascading deletion across user records, snapshots, feedback, sessions, assessments, playlists, share links, email queue items, and secondary router tables.
  - Added `GET /auth/export` (and `/user/export` alias) returning sanitized user data with `Cache-Control: no-store`.
  - Added `DELETE /auth/me` (and `/user/me` alias) requiring `confirm_password` when `has_password` is true, and fixed the frontend `#account-modal` delete caller (`frontend/index.html`) to transmit `{ confirm_password: password }`.

### P1-01 — Non-Expiring Session Tokens & No-Op Logout
- **Affected Modules:** `backend/app_database.py`, `backend/main.py`.
- **Root Cause:** Legacy HMAC tokens carried no expiration timestamp and `token_version`, making server-side revocation on `/auth/logout` or password changes ineffective.
- **Remediation:**
  - Migrated `users` schema (`token_version INTEGER DEFAULT 1`) and switched newly minted tokens to signed `sd1.` JSON payloads embedding `uid`, `exp` (7-day default TTL, `SESSION_TOKEN_TTL_SECONDS = 7 * 24 * 3600`), and `ver` (`token_version`).
  - `/auth/logout` and password reset increment `users.token_version`, immediately invalidating prior tokens while keeping explicit backward compatibility for legacy non-revoked tokens during migration windows.

### P1-02 — Unauthenticated `/validation/*` Reads/Writes in Production & Forged Ownership
- **Affected Modules:** `backend/listener_validation.py`, `backend/router_auth.py`.
- **Root Cause:** `/validation/participants`, `/validation/rate-comparison`, and `/validation/assessment-complete` could be read or modified without admin credentials or matching `participant_seed` verification in production (`SONICDNA_ENV=production`).
- **Remediation:**
  - Enforced `_authorize_validation_write()` in `backend/listener_validation.py` on `/validation/rate-comparison` and `/validation/assessment-complete` (requiring matching `participant_seed` or `X-Admin-Token` in production), plus `router_auth.require_admin_request()` on `/validation/participants` in production, while `/validation/enroll` and `/validation/rate-slate` derive anonymous participant identities solely from caller-supplied `participant_seed`.

### P1-03 — Secondary Router IDOR (`compatibility`, `share_links`)
- **Affected Modules:** `backend/main.py`, `backend/Share_link.py`, `backend/compatibility_invites.py`.
- **Root Cause:** `/compatibility/compare` accepted raw `user_b_id` and arbitrary `snapshot_b_id` inputs without share-consent or invite verification; `ShareLink` payloads leaked user email fields and failed to reject expired tokens consistently.
- **Remediation:**
  - Enforced invite/consent authorization checks on `/compatibility/compare`.
  - Stripped PII/email fields from `ShareLink` outputs and enforced strict `expires_at` checks on read.

### P1-04 — Fail-Open Admin Gate & Production Reset-Token Disclosure
- **Affected Modules:** `backend/main.py`, `backend/Email_service.py`.
- **Root Cause:** `_require_admin_token` could fail open when `SONICDNA_ADMIN_TOKEN` was unset, and `/auth/reset-request` returned `reset_token` in response bodies outside explicitly non-production environments; email HTML templates lacked escaping.
- **Remediation:**
  - Hardened `_require_admin_token` to fail closed (`503` when `SONICDNA_ADMIN_TOKEN` is unconfigured, `401` on invalid/missing token).
  - Restricted reset token exposure strictly to non-production dev/test flags and HTML-escaped interpolated email values.

### P2-01 — ShareLink Privacy, Social Recompute DoS, and Rate Limiting
- **Root Cause:** Unbounded `GET /social/neighbors/{user_id}?recompute=true` O(N) recomputations and lack of per-IP rate limiting on `/auth/*`, `/auth/reset-request`, and `/recommendations/nl`.
- **Remediation:**
  - Added per-user cooldown (`SONICDNA_SOCIAL_RECOMPUTE_COOLDOWN_SECONDS`, returning HTTP `429` + `Retry-After`) on expensive social neighbor recomputes.
  - Added in-memory per-IP token-bucket/sliding-window rate limiting (`SONICDNA_AUTH_RATE_LIMIT_RPM`, `SONICDNA_NL_RATE_LIMIT_RPM`) with `Retry-After` headers.

---

## 2. Boundary & Input Hardening Verified
- **Media URL / SSRF / Spotify Isolation:** `PlaylistGenerator._m10_is_eligible_track` blocks `/audio/` local placeholders, private/loopback/metadata IP URLs, non-HTTP schemes, blocked/unverified licenses, and real `spotify:` / `scdn.co` references. In M11 browser QA, an overly broad check rejecting the `"spotify_uri"` dict key even when populated with `"sonicdna:track:<id>"` was narrowed to reject `spotify_id`/`spotify_url` unconditionally and any `spotify_uri` not prefixed with `"sonicdna:"`, while keeping substring scanning (`"spotify"`, `"scdn.co"`) active across all metadata fields.
- **Prompt Injection & No-Secret Guarantees:** Gemini adapter (`backend/gemini_adapter.py`) refuses Spotify-sourced context (`RuntimeError` if Spotify keys appear), redacts secrets in usage logs, and bounds untrusted natural-language input via strict Pydantic schema validation (`MusicIntentModel`).
- **Secondary Router Auth Audit:** Regression suite `backend/test_m11_security_and_lifecycle.py` (15 tests passing) verifies cross-user isolation across `/playlists/*`, `/compatibility/*`, `/share-manager/*`, `/social/*`, `/auth/export`, and `/auth/me`.

---

## 3. Verification Evidence
- `pytest test_m11_security_and_lifecycle.py`: **15/15 passed**.
- Live Chrome Playwright QA: Verified registration (`200`), reload persistence, `GET /auth/export` (`200`), `DELETE /validation/participant/{id}` (`200`), and `DELETE /auth/me` (`200` + session invalidation) with `0` console/HTTP errors.
