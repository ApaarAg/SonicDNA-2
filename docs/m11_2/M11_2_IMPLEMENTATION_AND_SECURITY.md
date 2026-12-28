# M11.2 Implementation, Playback Separation & Security Summary

## 1. Backend Architecture Changes

- **`backend/requirements.txt`**: Added `ytmusicapi>=1.8.0,<2.0.0` (verified `1.12.5` live).
- **`backend/music_providers.py`** (New):
  - `ProviderCapabilities`, `NormalizedProviderTrack`, `ProviderSearchResult`, `ProviderRegistry`, `default_provider_registry`.
  - Adapters:
    - `LocalCatalogProvider` (`local_catalog`): wraps `real_catalog.py` (614 CC/PDM tracks, `direct_playback=True`).
    - `YTMusicDiscoveryProvider` (`ytmusic_discovery`): wraps `ytmusicapi.YTMusic` for `search`, `charts`, `moods`, and `watch_playlist` (`direct_playback=False`, `embedded_playback=False`). Never performs audio extraction or DRM circumvention.
    - `YouTubeEmbedPlaybackAdapter` (`youtube_embed`): builds official `https://www.youtube-nocookie.com/embed/{videoId}` URLs and `https://music.youtube.com/watch?v={videoId}` external handoff links, with optional `youtube.com/oembed` verification.
    - `JamendoProvider` (`jamendo`): optional adapter gated by `JAMENDO_CLIENT_ID`; remains disabled (`configured=False`) unless credentials are provided.
- **`backend/playback_service.py`**:
  - Extended playback resolution to support official `youtube_embed` references alongside local `verified_playable` audio streams while blocking `metadata_only` or invalid/non-embeddable entries from masquerading as direct audio streams.
- **`backend/recommendations.py` & `backend/nl_discovery.py`**:
  - Unified normalization, `(artist, title)` + ID deduplication, vocal/instrumental heuristic classification, and deterministic Sonic DNA preference scoring across local and optional external discovery candidates.
  - Preserved Spotify isolation (zero Spotify content enters recommendation scoring or Gemini prompts).
- **`backend/main.py`**:
  - Added `/providers/capabilities`, `/providers/search`, `/providers/youtube/charts`, `/providers/youtube/moods`, and `/providers/playback/resolve` endpoints with safe deduplication (`_deduplicate_provider_tracks`), rate/input validation, and zero secret exposure.
  - Integrated optional `include_external_discovery` flag into `/nl-discovery` while keeping local verified catalog as default.

## 2. Frontend Experience Changes (`frontend/index.html`)

- Added `#nl-include-external` checkbox toggle ("Include YouTube Music Discovery") and `#nl-provider-status` live ensemble capability indicator in Natural Language Discovery.
- Added `.rec-provider-badge` (`LOCAL AUDIO` vs `YT EMBED` / `EXTERNAL`) and `.rec-embed-play-btn` on recommendation cards.
- Added `#yt-embed-modal` official YouTube privacy-enhanced player (`youtube-nocookie.com/embed/...`) that loads the embed iframe on demand and clears `iframe.src` when closed to prevent background audio/resource leaks.
- Cleaned up stale `"Demo showcase"` copy so M11.1's real-product presentation remains consistent.

## 3. Security & Compliance Controls

1. **No Secret Leakage:** `JAMENDO_CLIENT_ID` is read server-side from environment only and never returned in `/providers/capabilities` or frontend HTML/JS.
2. **No Unauthorized Audio Extraction:** `ytmusicapi` is strictly isolated to metadata/discovery; zero `yt-dlp` or stream-ripping libraries are used.
3. **XSS & Iframe Safety:** `videoId` validation (`^[A-Za-z0-9_-]{6,20}$`), `youtube-nocookie.com` embed domain pinning, and HTML escaping (`escapeHtml`) on all rendered track/artist/provider metadata.
4. **No AGPL Contamination:** Zero code copied from Nuclear, Muffon, or Spotube.
