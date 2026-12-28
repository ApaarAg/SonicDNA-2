# M11.3 Playback Availability & Fallback Strategy

**Module:** `backend/playback_service.py`
**Primary Symbol:** `select_playback_route(track, *, verify_embed=False)`
**API Endpoint:** `POST /providers/playback/select`

---

## 1. Deterministic Playback Priority Order

1. **`local_audio` (`local_catalog`):** Used when a verified local recording matches the requested track and recording version.
2. **`jamendo_stream` (`jamendo`):** Used when a Jamendo direct audio stream URL is present, passes public HTTP/HTTPS SSRF validation, **and** carries a verified Creative Commons license (`license_id` or `license_url`). Unlicensed Jamendo entries are marked `unavailable`.
3. **`youtube_embed` (`youtube_embed`):** Used when a valid YouTube `videoId` or embed URL is present, strictly domain-pinned to `https://www.youtube-nocookie.com/embed/{videoId}` (rewriting `youtube.com/embed/...` safely and rejecting any untrusted domain).
4. **`external_handoff`:** Used for discovery-only results (`https://music.youtube.com/watch?v={videoId}` or search handoff) when embedded or direct playback is unavailable.
5. **`unavailable`:** Returned when no supported, version-matched, and legally verified playback route exists.

---

## 2. Version-Safety & Honesty Guarantees

- **No Silent Version Substitution:** If a requested recording version (e.g., `live`, `remix`, `acoustic`) conflicts with the candidate's detected version, `select_playback_route` rejects the mismatch (`recording_version_mismatch`) rather than silently playing a different version.
- **No Fake Playable Status:** `ytmusic_discovery` remains discovery/metadata-only (`direct_playback=False`); frontend cards display distinct `LOCAL AUDIO`, `JAMENDO CC`, `YOUTUBE EMBED`, `YOUTUBE MUSIC â†—`, and `UNAVAILABLE` states.
- **Unified Queue Behavior:** Next/previous queue navigation plays `local_audio` and `jamendo_stream` tracks seamlessly in the audio player and hands off `youtube_embed` items to `#yt-embed-modal` without falsely claiming direct local playback.
