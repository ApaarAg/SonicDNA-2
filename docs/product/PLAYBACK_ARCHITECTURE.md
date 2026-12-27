# SonicDNA-2 — Provider-Independent Playback Architecture

**Branch:** `recovery/integration` (`dd32756`)  
**Modules:** `backend/playback_service.py`, `backend/main.py`, `frontend/index.html`

---

## 1. Architecture Overview

`PlaybackService` (`backend/playback_service.py`) provides a thread-safe (`threading.RLock`), provider-independent abstraction decoupling recommendation metadata from verified audio stream delivery:

```text
Catalog Track / Request
        │
        ▼
  POST /playback/resolve ──▶ PlaybackService.resolve_by_id / resolve_track
                                 ├─ 1. Spotify contamination block (*.spotify.com, *.scdn.co, spotify_uri)
                                 ├─ 2. Blocked license block (-NC, -ND, CC BY NC, All Rights Reserved)
                                 ├─ 3. Explicit open-license allowlist check (CC0/PDM/CC-BY/JAMENDO-COMMERCIAL)
                                 ├─ 4. URI scheme / SSRF guard (no javascript:/data:/file:/127.0.0.1/169.254.x.x)
                                 ├─ 5. Path traversal confinement (.resolve().is_relative_to(allowed_roots))
                                 ├─ 6. Silent placeholder rejection (SHA-256 cd0f7e9949f84e1f, < -55 dBFS, 0-byte)
                                 └─ 7. Availability & per-user transient error resolution
                                        │
        ┌───────────────────────────────┴───────────────────────────────┐
        ▼                                                               ▼
  verified_playable / verified_preview_only                      Non-playable states:
  (serves /real-audio/*.wav or /real-assessment-audio/*.wav)     metadata_only / rights_unverified /
                                                                 temporarily_unavailable / quarantined
```

---

## 2. Security & Multi-User Reliability Controls

1. **No Global DoS from Single-User Playback Errors:**
   - `POST /playback/report-error` requires an authenticated session (`_require_authenticated_user`) and isolates transient error reports to `_user_error_registry[(user_id, track_id)]`. One listener experiencing a network hiccup receives `temporarily_unavailable` on their view without poisoning the global track catalog for other users unless server disk verification actually finds the file missing or an authenticated admin reports a global outage.
2. **Admin-Gated Catalog URL / State Recovery:**
   - `POST /playback/recover` allows normal authenticated users to clear their per-user transient error and re-verify the server's existing track asset (`new_playback_url=None`), while `new_playback_url` or custom state overrides strictly require `_require_admin_token` (`X-Admin-Token`) + URL SSRF/Spotify re-validation (`403`/`401` on unauthorized, `400` on unsafe URLs).
3. **XSS & SSRF Sanitization on Frontend (`frontend/index.html`):**
   - `safeExternalUrl` and `normalizeLocalAudioUrl` enforce `/real-audio/`, `/real-assessment-audio/`, `/assessment-audio/`, or public `http(s)://`, rejecting `/audio/` silent placeholders, `javascript:`, `data:`, `file:`, and loopback/metadata hosts.
   - `isPlayableTrack` gates audio controls so `metadata_only` and `illustrative_metadata` cards **never** display Play/Seek buttons or fake SoundHelix audio.
   - Static WAV endpoints `/real-audio` and `/real-assessment-audio` serve `audio/wav` with `Cache-Control: public, max-age=86400`; dynamic `/playback/*` and `/catalog/*` enforce `Cache-Control: no-store`.
