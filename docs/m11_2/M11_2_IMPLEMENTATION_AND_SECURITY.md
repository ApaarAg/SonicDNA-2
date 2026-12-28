# M11.2 Implementation, Playback Separation & Security Summary

## 1. Backend Architecture Changes

- **`backend/requirements.txt`**: Added `ytmusicapi>=1.8.0,<2.0.0` (verified `1.12.5` live).
- **`backend/music_providers.py`** (New):
  - `ProviderCapabilities`, `ProviderTrack`, `BaseMusicProvider`, `ProviderRegistry`, `get_default_registry`.
  - Adapters:
    - `LocalCatalogProvider` (`local_catalog`): wraps `real_catalog.py` (614 CC/PDM tracks, `direct_playback=True`).
    - `YTMusicDiscoveryProvider` (`ytmusic_discovery`): wraps `ytmusicapi.YTMusic` for `search`, `get_artist`, `get_similar_tracks`, `get_charts`, and `get_mood_categories` (`is_official_api=False`, `direct_playback=False`, `embedded_playback=False`). Never performs audio extraction or DRM circumvention (`ProviderTrack.__post_init__` clears `direct_audio_url` to `None`).
    - `YouTubeEmbedPlaybackAdapter` (`youtube_embed`): builds official `https://www.youtube-nocookie.com/embed/{videoId}` URLs and `https://music.youtube.com/watch?v={videoId}` external handoff links, with optional `youtube.com/oembed` verification.
    - `JamendoProvider` (`jamendo`): optional adapter gated by `JAMENDO_CLIENT_ID`; remains disabled (`configured=False`) unless credentials are provided.
- **`backend/playback_service.py`**:
  - Extended playback resolution to support official `youtube_embed` references alongside local `verified_playable` audio streams while blocking `metadata_only` or invalid/non-embeddable entries from masquerading as direct audio streams.
- **`backend/recommendations.py` & `backend/nl_discovery.py`**:
  - Unified normalization (`ProviderTrack` `provider_id`/`external_id` and dict support), `(artist, title)` + ID deduplication, vocal/instrumental heuristic classification, strict YouTube embed URL domain pinning, and deterministic Sonic DNA preference scoring across local and optional external discovery candidates.
  - Preserved Spotify isolation (`_is_spotify_contaminated_provider_track` and `_deduplicate_provider_tracks` strip Spotify-tainted entries).
- **`backend/main.py`**:
  - Added `/providers/capabilities`, `/providers/search`, `/providers/charts`, `/providers/moods`, `/providers/ytmusic/similar/{video_id}`, and `/providers/ytmusic/artist/{browse_id}` endpoints wired via `get_default_registry()` and `search_all()`, with safe deduplication (`_deduplicate_provider_tracks`) and zero secret exposure.
  - Integrated optional `include_external_discovery` flag into `/recommendations/nl` while keeping the local verified catalog as default.

## 2. Frontend Experience Changes (`frontend/index.html`)

- Added `#nl-include-external` checkbox toggle ("Include YouTube Music Discovery") and `#nl-provider-status` live ensemble capability indicator (`refreshProviderCapabilities()` reading `caps.providers` for `provider_id === 'ytmusic_discovery' && p.configured`).
- Added `.rec-provider-badge` (`LOCAL AUDIO`, `YOUTUBE EMBED`, `YOUTUBE MUSIC ↗`) and `.rec-embed-play-btn` on recommendation cards.
- Added `#yt-embed-modal` official YouTube privacy-enhanced player (`youtube-nocookie.com/embed/{videoId}`) that validates the embed URL against `^https://www\.(?:youtube-nocookie|youtube)\.com/embed/[A-Za-z0-9_-]{6,32}`, loads the embed iframe on demand, and clears `iframe.src = ''` when closed.
- Cleaned up stale `"Demo showcase"` copy and removed stray `embedPlayBtn` references in `updateMiniPlayerTransportUI` / `updateRecPlayUI`.

## 3. Security & Compliance Controls

1. **No Secret Leakage:** `JAMENDO_CLIENT_ID` is read server-side from environment only and never returned in `/providers/capabilities` or frontend HTML/JS.
2. **No Unauthorized Audio Extraction:** `ytmusicapi` is strictly isolated to metadata/discovery; zero `yt-dlp` or stream-ripping libraries are used.
3. **XSS & Iframe Domain Pinning:** Strict `^https://www\.(?:youtube-nocookie|youtube)\.com/embed/[A-Za-z0-9_-]{6,32}` validation in both `backend/recommendations.py` and `frontend/index.html` (`buildTrackCardHtml` and `openYoutubeEmbedModal`), plus HTML escaping (`esc`) on all rendered track/artist metadata.
4. **No AGPL Contamination:** Zero code copied from Nuclear, Muffon, or Spotube.
