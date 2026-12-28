# M11.4 Trending Song Discovery & Official YouTube Data API v3

**Module:** `backend/music_providers.py`
**Primary Symbols:** `YouTubeDataV3Provider`, `YTMusicDiscoveryProvider.get_charts`, `get_trending_tracks`, `_compute_trending_score`
**API Endpoint:** `GET /music/trending?region=IN&limit=20`

---

## 1. Strict Separation of Official vs Unofficial Providers

- **`YTMusicDiscoveryProvider` (`ytmusic_discovery`):** Unofficial `ytmusicapi` web-client adapter (`is_official_api=False`, `direct_playback=False`), using `filter="songs"` for song-specific search and `get_charts(country=region)` (`region="IN"` default) for current regional chart songs.
- **`YouTubeDataV3Provider` (`youtube_data_v3`):** Separate official YouTube Data API v3 adapter (`is_official_api=True`, `direct_playback=False`) targeting `https://www.googleapis.com/youtube/v3/search` with `part="snippet"`, `type="video"`, `videoCategoryId="10"`, `order` in `{"relevance", "viewCount", "date"}`, `publishedAfter`, `videoEmbeddable="true"`, and `regionCode`.
  - Gated on `YOUTUBE_API_KEY` / `YOUTUBE_DATA_API_KEY` (`configured=bool(api_key)`).
  - Never confuses lifetime `viewCount` with current trending momentum.

---

## 2. Transparent Trending Score & Popularity Tiers

`_compute_trending_score` combines:
- Current chart position (`chart_position`)
- Chart movement only when historical snapshots exist (never fabricated when absent)
- Recent popularity signals and release recency
- Song classification confidence and regional relevance

Separates results into `currently_trending`, `recently_popular`, `established_popular`, `classic`, and `standard`.
