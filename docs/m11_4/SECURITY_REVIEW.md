# M11.4 Security & Privacy Review

---

## 1. Credential & Provider Boundaries

- **`YOUTUBE_API_KEY` / `YOUTUBE_DATA_API_KEY`:** Read strictly server-side from environment variables (`YouTubeDataV3Provider`), never exposed in `/providers/capabilities`, `/providers/health`, or frontend code.
- **Official vs. Unofficial Separation:** `YouTubeDataV3Provider` (`is_official_api=True`) and `YTMusicDiscoveryProvider` (`is_official_api=False`) are separate classes with `direct_playback=False`.
- **Auth & Optional User Personalization:** `_resolve_optional_user_id` in `backend/main.py` validates optional session tokens via `_require_authenticated_user(session_token, request)` (enforcing HMAC, expiry, `token_version`, and revocation) without exposing cross-user data.
- **Input & Mode Validation:** `GET /music/feed` validates `mode` against `_VALID_DISCOVERY_FEED_MODES` (returning HTTP `400` on invalid modes); playback routes remain protected by `select_playback_route`, SSRF guards, and `youtube-nocookie.com/embed/{videoId}` domain pinning.
