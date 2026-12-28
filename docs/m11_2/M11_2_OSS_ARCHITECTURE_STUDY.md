# M11.2 Open-Source Streaming Architecture & Licensing Study

**Source Directory Reviewed:** `chayotic/Open-Source-Music-Streaming-Apps`  
**Mandatory Candidates Evaluated:**
1. **Nuclear** (`nukeop/nuclear`)
2. **Muffon** (`staniel359/muffon`)
3. **Spotube** (`team-spotube/spotube`)

---

## 1. Licensing Audit & Copyleft Boundary

| Project | License | Code Copied into SonicDNA-2? | Rationale |
|---|---|---|---|
| **Nuclear** | `AGPL-3.0` | **0 lines** | Desktop Electron app; AGPL-3.0 copyleft is incompatible with direct code reuse in SonicDNA-2. |
| **Muffon** | `AGPL-3.0` | **0 lines** | Desktop Vue/Electron app; AGPL-3.0 copyleft prevents embedding code directly. |
| **Spotube** | `AGPL-3.0-or-later` | **0 lines** | Flutter client using plugin-based audio sources; AGPL-3.0-or-later prevents copying code. |
| **`ytmusicapi`** | `MIT` | Installed via PyPI (`ytmusicapi>=1.8.0,<2.0.0`) | Permissive MIT license; unofficial YouTube Music web-client emulation used strictly for discovery/metadata. |

All SonicDNA-2 provider abstractions (`backend/music_providers.py`, `backend/playback_service.py`, `backend/recommendations.py`, `backend/nl_discovery.py`) were written cleanly from scratch.

---

## 2. Reusable Architectural Patterns Adopted

1. **Strict Discovery vs. Playback Separation (Spotube & Muffon):**
   - Spotube cleanly separates *Metadata/Discovery Plugins* from *Audio Source Plugins*.
   - Muffon aggregates multiple *Metadata/Discography* and *Audio/Video* sources with deterministic **automatch / deduplication** across `(artist, title)` and provider IDs.
   - **SonicDNA-2 adoption:** `ProviderRegistry` in `backend/music_providers.py` requires every adapter to declare `ProviderCapabilities` (`search`, `track_metadata`, `embedded_playback`, `direct_playback`, `requires_auth`). Discovery adapters (`ytmusic_discovery`) can never claim `direct_playback=True`.

2. **Modular Provider Registry & Graceful Fallback (Nuclear):**
   - Nuclear's plugin architecture isolates provider-specific transport, rate-limit/timeout handling, and metadata normalization behind a common interface so individual sources can fail or be toggled off without breaking core playback or UI.
   - **SonicDNA-2 adoption:** `LocalCatalogProvider`, `YTMusicDiscoveryProvider`, `YouTubeEmbedPlaybackAdapter`, and `JamendoProvider` normalize into `NormalizedProviderTrack`, feed into `_deduplicate_provider_tracks` and the deterministic Sonic DNA ranking engine, and degrade gracefully to the 614-track `local_catalog` whenever external providers are disabled, offline, or unconfigured.

3. **Zero Unofficial Stream Extraction / DRM Compliance:**
   - Unlike desktop clients that scrape or pipe unofficial audio streams, SonicDNA-2 restricts YouTube Music playback strictly to the **official YouTube privacy-enhanced iframe embed** (`https://www.youtube-nocookie.com/embed/{videoId}`) and explicit **YouTube Music external handoff** (`https://music.youtube.com/watch?v={videoId}`).
