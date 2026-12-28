# M11.4 Baseline Audit

**Repository:** `https://github.com/ApaarAg/SonicDNA-2`
**Branch:** `recovery/integration`
**Baseline Commit:** `b481ac7721a97dfbaca6c28a43bde7eb9a31af82`
**Protected Branch (`main`):** `b33430857e997f6f4cea127074be8c856fa78808` (untouched)

---

## 1. Root Causes of Instrumental-Heavy Default Recommendations

1. **Local Catalog Composition (`real_catalog.py`):**
   - Inspected `614` local tracks: `460` (`74.9%`) are `instrumental`, `116` (`18.9%`) are `vocal`, and `38` (`6.2%`) are `unknown`.
   - Because `include_external_discovery` defaulted to `False` in `nl_discovery.py` and `#nl-include-external` in `frontend/index.html` was unchecked by default, ordinary discovery drew primarily from the `75%` instrumental local pool.
2. **Missing 12-Class Real-Song Classification:**
   - Current classification (`classify_vocal_status`) only separates 5 vocal states (`vocal`, `instrumental`, `minimal_vocal`, `mixed`, `unknown`) and does not distinguish complete compositions from generic `instrumental_beat`, `backing_track`, `karaoke`, `mainstream_vocal_song`, `popular_vocal_song`, `classic_vocal_song`, or `independent_vocal_song`.
3. **Missing Dedicated Trending & Classics Pipelines:**
   - `YTMusicDiscoveryProvider.get_charts` exists in `music_providers.py`, but there is no dedicated `/music/trending` pipeline combining regional YouTube Music charts (`IN` default) with release/popularity signals, and no `/music/classics` discovery pipeline.
4. **Official YouTube Data API v3 Not Yet Separated as Provider:**
   - `YouTubeDataV3Provider` (`https://www.googleapis.com/youtube/v3/search` with `order=viewCount` / `date` / `relevance`, `videoCategoryId=10`, `publishedAfter`, `videoEmbeddable=true`) is not yet implemented as a separate provider from `ytmusicapi`.
   - **Secret Status:** `GEMINI_API_KEY` and `JAMENDO_CLIENT_ID` exist in GitHub Actions repository secrets; `YOUTUBE_API_KEY` / `YOUTUBE_DATA_API_KEY` is not yet configured (`LOCAL_YT_DATA_KEY=False`).
5. **Default Ranking Policy & UI Feed Modes:**
   - Need distinct `For You` (real vocal songs first), `Trending`, `Classics`, `Discover Similar`, `Instrumentals`, and `Independent Music` candidate pipelines and UI tabs.

---

## 2. Baseline Verification

- `pytest test_m11_3_router_and_dedup.py test_m11_3_recs_and_playback.py test_m11_3_frontend_and_api.py -q`: **45 passed** in `3.03s`.
