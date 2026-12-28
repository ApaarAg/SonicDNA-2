# M11.2 Provider Capability Matrix & Ensemble Decision

**Milestone:** M11.2 Addendum — YouTube Music & Open-Source Music Provider Ensemble  
**Branch:** `recovery/integration`  
**Core Principle:** Strict separation of **Discovery / Metadata** vs **Playback** (`music_providers.py`). A search result never automatically becomes a directly streamable audio file.

---

## 1. Provider Capability Matrix

| Provider | Discovery | Metadata | Playback | Authentication | Restrictions & Terms | Final Decision |
|---|---|---|---|---|---|---|
| **YouTube Music via `ytmusicapi`** (`ytmusic_discovery`) | Yes (`search`, `get_charts`, `get_mood_categories`, `get_watch_playlist`, artist/album browse) | Yes (title, artist, album, duration, `videoId`, thumbnails, `music.youtube.com` URL; 98.71% completeness across 100 live queries) | **Separate implementation** (`youtube_embed` or external handoff; NEVER direct stream extraction) | Optional for personal library (cookie/OAuth); unauthenticated works for public catalog discovery | **Unofficial** YouTube Music web-client emulation (`MIT` library); not an official Google API; no DRM bypass or audio extraction; regional/rate-limit subject to YouTube Music | **PRODUCTION ADAPTER (Discovery/Metadata Only)** |
| **YouTube Official Embedded Player** (`youtube_embed`) | No (playback/validation layer paired with `videoId`s) | Minimal (`oEmbed` title/author/embeddable check: `25/25` HTTP 200 in sample) | **Yes — Embedded Playback** (`https://www.youtube-nocookie.com/embed/{videoId}`) + external link (`music.youtube.com/watch?v={videoId}`) | None required for public embeddable videos | Official YouTube iframe/oEmbed embed (`youtube-nocookie.com`); non-embeddable videos fall back to external link or `unavailable`; no raw audio file access | **PRODUCTION ADAPTER (Embedded Playback + External Handoff)** |
| **Jamendo API v3** (`jamendo`) | Yes (API v3 `/tracks` with tag/search/fuzzy filters) | Yes (title, artist, duration, Creative Commons `license_ccurl`) | Direct CC-licensed MP3/stream URLs when API returns playable results | Requires `JAMENDO_CLIENT_ID` | Free tier capped at 35,000 requests/month for **non-commercial** use; commercial use requires Jamendo licensing. Test client probe (`client_id=709fa152`) returned HTTP `200` with `count: 0` across 5 queries | **OPTIONAL KEY-GATED ADAPTER** (Disabled by default until `JAMENDO_CLIENT_ID` is configured) |
| **Existing Local Catalog** (`local_catalog`) | Yes (`real_catalog.py`: 614 verified local/archived CC & Public Domain tracks) | Yes (full 16D Sonic DNA vector, vocal/instrumental classification, region/language, license, attribution) | **Yes — Direct Playback** (`/audio/stream/{track_id}`, local `/data/real_catalog_audio/` verified WAV/MP3) | Existing SonicDNA session auth | Local assets with verified CC / Public Domain provenance; zero external runtime dependency | **PRODUCTION CORE ADAPTER (Default Primary)** |
| **Nuclear** (`nukeop/nuclear`) | Research only | Research only | Research only | N/A | **AGPL-3.0** desktop Electron client; cannot incorporate code without AGPL copyleft obligations | **REJECTED FOR CODE INCLUSION (Architecture Reference Only)** |
| **Muffon** (`staniel359/muffon`) | Research only | Research only | Research only | N/A | **AGPL-3.0** desktop Vue/Electron client; cannot incorporate code without AGPL copyleft obligations | **REJECTED FOR CODE INCLUSION (Architecture Reference Only)** |
| **Spotube** (`team-spotube/spotube`) | Research only | Research only | Research only | N/A | **AGPL-3.0-or-later** Flutter client; relies on third-party audio source plugins | **REJECTED FOR CODE INCLUSION (Architecture Reference Only)** |

---

## 2. Capability Flags Enforced in Code (`backend/music_providers.py`)

Every registered provider declares explicit boolean capabilities via `ProviderCapabilities`:
- `search`
- `artist_metadata`
- `album_metadata`
- `track_metadata`
- `playback_reference`
- `embedded_playback`
- `direct_playback`
- `playlist_support`
- `requires_auth`

Invariant:
- `ytmusic_discovery` has `direct_playback=False` and `embedded_playback=False`; its results are enriched with `youtube_embed` (`embedded_playback=True`, `direct_playback=False`) only with an official `https://www.youtube-nocookie.com/embed/{videoId}` URL and external handoff link, and `availability_state` set appropriately (`verified_embeddable` or `metadata_only` when no `videoId`/embed is present).
- `local_catalog` remains the sole default `direct_playback=True` source (`verified_playable`).
