# M12 Observability, Secrets & Security Hardening

**Modules:** `backend/main.py`, `backend/.env.production.example`, `backend/test_m12_observability_and_security.py`

---

## 1. Observability & Correlation IDs
- **Request Correlation (`X-Request-ID`):** HTTP middleware extracts validated caller `X-Request-ID` values (or generates a sanitized 32-hex UUIDv4 when missing/malformed), stores `request.state.request_id`, attaches `X-Request-ID` on every response, and emits structured JSON logs (`sonicdna.http`, configurable via `LOG_LEVEL`) containing `event="http_request"`, `request_id`, `method`, `path`, `status_code`, `duration_ms`, and `error_category` (`client_error` / `server_error`).
- **Log Redaction (`_redact_for_log`):** Strips `Authorization: Bearer ...`, `X-Admin-Token`, query/JSON `session_token`, `password`, `api_key`, secrets, raw emails (`[redacted-email]`), and database URL credentials before writing logs.

---

## 2. Liveness vs Readiness Separation
- **`GET /health` & `GET /health/live`:** Fast `200` liveness probes reporting core booleans and dialect without leaking legacy unused provider flags (`groq_key_set`, `openrouter_key_set`, `openrouter_quiz_model`).
- **`GET /ready` & `GET /health/ready`:** Executes a real `SELECT 1` database check (`latency_ms` reported under `dependencies.database`). Returns `503` (`status: "degraded"`) in production if the database fails or production env validation has errors. Optional Gemini dependency status appears under `dependencies.gemini` (`fallback: "deterministic"`) and **never** forces `503` on Gemini outage.

---

## 3. Fail-Fast Production Secrets & Proxy Headers
- `validate_deployment_environment()` enforces in `SONICDNA_ENV=production`:
  - `SESSION_TOKEN_SECRET`: non-placeholder, >= 32 chars.
  - `SONICDNA_ADMIN_TOKEN`: non-placeholder, >= 24 chars.
  - `SPOTIFY_TOKEN_ENCRYPTION_KEY`: valid Fernet key (non-placeholder).
  - `SPOTIFY_REDIRECT_URI`: required public `https://` URL when `SPOTIFY_CLIENT_ID` is configured (Spotify remains optional when omitted).
  - `FRONTEND_URL` / `SONICDNA_FRONTEND_URL` & `CORS_ALLOW_ORIGINS`: public `https://` origins only (no `*`).
  - Reachable PostgreSQL `DATABASE_URL` when `SONICDNA_REQUIRE_POSTGRES=1` (or `SONICDNA_ALLOW_SQLITE_PERSISTENCE` unset).
- Reverse-proxy support: `_apply_safety_headers()` sets `Strict-Transport-Security` when `request.url.scheme == "https"` or `X-Forwarded-Proto: https` in production, alongside `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `X-Permitted-Cross-Domain-Policies: none`. `_client_ip_for_rate_limit()` respects `X-Forwarded-For` when `SONICDNA_TRUST_PROXY_HEADERS=1`.
