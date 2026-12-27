# SonicDNA-2 — M10 Spotify Integration & Compliance Status

**Modules:** [backend/spotify_oauth_service.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/spotify_oauth_service.py), [backend/main.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/main.py), [backend/gemini_adapter.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/gemini_adapter.py), [frontend/index.html](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/frontend/index.html)

---

## 1. Current Access Tier & Credential Status

- **`SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET`:** **`UNSET`** in the local environment.
- **Compliance & Access Tier Boundary:**
  - Personal/development Spotify Developer access is strictly non-commercial and user-limited (cannot serve unrestricted multi-user public traffic, even with a Spotify Premium subscription). Multi-user distribution requires Spotify Developer **Business Tier / KYB verification** and written approval.
  - Current Spotify Web API playlist/library policy changes (Feb 2026 endpoints `/v1/me/library`, `/v1/me/playlists`, `/v1/playlists/{id}/items`) must also be aligned before live multi-user export is enabled.

---

## 2. Architecture Isolation Guarantee

- **Zero Spotify Data in Musical Intelligence:**
  - `SonicDNAProfileV2`, `AdaptiveAssessmentEngine`, `recommendations.py`, `playlist_generator.py`, `nl_discovery.py`, `PlaybackService`, and `GeminiProviderAdapter` operate 100% independently of Spotify.
  - `CatalogIngestionPipeline`, `PlaybackService`, `PlaylistGenerator._m10_is_eligible_track`, and `gemini_adapter.assert_no_spotify_data` actively block any `spotify:*`, `*.spotify.com`, `*.scdn.co`, or `spotify_*` metadata fields.
- **Honest UI & Working Internal Playlists:**
  - `GET /spotify/capabilities` returns `live_oauth_available: false` and explicit `access_tier_note`; `frontend/index.html` (`syncSpotifyExportButton()`) honestly labels `#btn-pl-spotify` as pending when OAuth credentials/approvals are unavailable while keeping full internal SonicDNA playlist creation, saving, editing, reordering, regeneration, and playback fully functional.
- **Demo Mode Boundary:** Demo presets (`POST /spotify/demo/connect`) are clearly labeled `"DEMO MODE · SAMPLE LISTENING HISTORY (SIMULATED DATA)"` and blocked from live Spotify playlist write operations.
