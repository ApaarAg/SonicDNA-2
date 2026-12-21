# SonicDNA-2 Launch Checklist

Every item is a binary pass/fail gate. Complete all before promoting to production.

---

## Environment Configuration

- [ ] `SONICDNA_ENV=production` is set
- [ ] `DATABASE_URL` points to a reachable production PostgreSQL instance (and `SONICDNA_REQUIRE_POSTGRES=1` is set)
- [ ] `SESSION_TOKEN_SECRET` is a cryptographically random string ≥48 characters
- [ ] `SPOTIFY_TOKEN_ENCRYPTION_KEY` is set to a valid Fernet key (not the dev fallback)
- [ ] `SONICDNA_ADMIN_TOKEN` is set to a strong random token
- [ ] `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` are production Spotify app credentials
- [ ] `SPOTIFY_REDIRECT_URI` is a public HTTPS URL matching the Spotify Developer Dashboard exactly
- [ ] `GROQ_API_KEY`, `GEMINI_API_KEY`, and `OPENROUTER_API_KEY` are set and quotas verified
- [ ] `CORS_ALLOW_ORIGINS` lists only the production origin(s) (no `*`)
- [ ] `FRONTEND_URL` (and/or `SONICDNA_FRONTEND_URL`) points to the production HTTPS URL
- [ ] `SMTP_SERVER`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SENDER_EMAIL` are configured (or `DISABLE_EMAIL_SCHEDULER=1` if intentionally disabled)
- [ ] `SONICDNA_MONITOR=1` is set for operational monitoring
- [ ] No real secrets appear in git history, `.env.example`, `backend/.env.production.example`, screenshots, or chat logs

## DNS & HTTPS

- [ ] Domain name is registered and DNS is configured
- [ ] Application is served over HTTPS (valid TLS certificate)
- [ ] `HSTS` header is active on responses
- [ ] Spotify dashboard callback URL matches the production `SPOTIFY_REDIRECT_URI`

## Frontend & Static Assets

- [ ] `frontend/index.html` and `frontend/login.html` inline scripts pass `node --check`
- [ ] `GET /` and `GET /app` serve `frontend/index.html` cleanly
- [ ] `GET /login` serves `frontend/login.html` cleanly
- [ ] Static assets under `/frontend/*` and `/images/*` load without 404s

## Backend & Container Deployment

- [ ] All env vars from `backend/.env.production.example` are set in the hosting secret manager
- [ ] `Dockerfile` builds cleanly (`docker build -t sonicdna-2 .`) and runs `uvicorn main:app --host 0.0.0.0 --port 8000` with `WORKDIR /app/backend`
- [ ] CI checks pass (`py_compile`, `pytest`, route uniqueness, `node --check`, `docker build`)
- [ ] Previous release image/build is preserved for rollback

## Health Verification

- [ ] `GET /ready` returns HTTP 200 with `"status": "ready"`
- [ ] `GET /health` returns HTTP 200 with service booleans only (no secrets)
- [ ] `GET /admin/health` is accessible when `SONICDNA_MONITOR=1`
- [ ] No secret values appear in any health endpoint response

## Functional Smoke Tests

- [ ] `POST /user/session` creates a valid session token
- [ ] Spotify connect → callback → status flow completes end-to-end
- [ ] Spotify disconnect flow works
- [ ] Adaptive quiz flow: `POST /adaptive_question` → `POST /analyze_adaptive`
- [ ] `POST /user/save_snapshot` saves successfully
- [ ] `POST /playlist/session/{n}` returns real Spotify tracks
- [ ] `POST /share/create` and `GET /share/{code}` work
- [ ] `POST /feedback/events` records events without blocking user flow

## Security Headers

- [ ] `X-Content-Type-Options: nosniff` present
- [ ] `Referrer-Policy: strict-origin-when-cross-origin` present
- [ ] `X-Frame-Options: DENY` present
- [ ] `Permissions-Policy: camera=(), microphone=(), geolocation=()` present
- [ ] Production error responses return generic messages (no raw stack traces or `str(e)` leaks)

## Cross-Browser / Device Testing

- [ ] Desktop Chrome
- [ ] Desktop Safari
- [ ] Desktop Firefox
- [ ] iPhone Safari (physical device)
- [ ] Android Chrome (physical device)
- [ ] Keyboard navigation works
- [ ] Reduced motion is respected

## Rollback Readiness

- [ ] Previous container image / backend release available for immediate rollback
- [ ] Rollback procedure documented and tested
- [ ] Team knows how to trigger rollback
