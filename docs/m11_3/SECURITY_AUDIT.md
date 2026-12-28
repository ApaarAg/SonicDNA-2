# M11.3 Security & Performance Audit

---

## 1. Security Controls Audited & Verified

1. **Credentials & Secret Hygiene:**
   - `JAMENDO_CLIENT_ID` is read server-side from `os.getenv` (`music_providers.py`) and passed in CI exclusively via `${{ secrets.JAMENDO_CLIENT_ID }}`.
   - `ProviderHealthTracker.record_failure` and `_sanitize_provider_health` (`main.py`) strip/redact any secret-like query parameters (`client_id`, `api_key`, `token`, `secret`) from error strings and health snapshots.
   - Tracked workspace files contain zero committed secrets (verified by CI secret-hygiene check).
2. **Authentication & User Isolation:**
   - `POST /recommendations/feedback` enforces `_require_authenticated_user` (`401` on missing/invalid session, `403` on cross-user `user_id` mismatch).
   - `record_user_feedback_signal` / `get_user_feedback_adjustments` isolate state strictly per `user_id`.
   - `AdaptiveQueryRouter` TTL cache stores only public catalog search results â€” zero per-user data enters the shared cache.
3. **SSRF & Open-Redirect / Embed Injection Guards:**
   - `POST /providers/playback/select` validates URLs via `_is_ssrf_unsafe_host` / `_validate_playback_url` (blocking `localhost`, `127.0.0.1`, `169.254.169.254`, private RFC1918 ranges, `file://`, `javascript:`).
   - YouTube embed URLs are strictly domain-pinned to `^https://www\.(?:youtube-nocookie|youtube)\.com/embed/[A-Za-z0-9_-]{6,32}` in `playback_service.py`, `recommendations.py`, `main.py`, and `frontend/index.html`.
4. **Spotify & License Compliance:**
   - Zero Spotify content enters recommendation scoring or Gemini prompts.
   - Unlicensed Jamendo URLs are rejected (`unavailable`) in `select_playback_route`.
   - Zero unauthorized YouTube audio extraction (`yt-dlp` absent) and zero `AGPL-3.0` code copied.

---

## 2. Performance & Concurrency Controls

- Parallel provider execution via `ThreadPoolExecutor` with bounded `timeout_sec` per provider.
- Circuit breakers prevent cascading latency spikes when an upstream provider errors or times out.
- Public search TTL cache reduces repeated upstream calls under concurrent identical queries.
