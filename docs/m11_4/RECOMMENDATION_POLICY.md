# M11.4 Default Ranking Policy & Discovery Feed Modes

**Modules:** `backend/recommendations.py`, `backend/nl_discovery.py`, `frontend/index.html`
**Primary Symbols:** `DefaultRankingPolicy`, `apply_default_ranking_policy`, `FEED_MODES`, `generate_discovery_feed`

---

## 1. Real-Song-First Ranking Policy (`apply_default_ranking_policy`)

1. **Vocal-First Default:** Strongly prefers `mainstream_vocal_song`, `popular_vocal_song`, `classic_vocal_song`, and `independent_vocal_song`.
2. **Unknown Handling:** Deprioritizes `unknown` tracks without hiding them completely when compatible.
3. **Instrumental Handling:** Keeps `instrumental_song` secondary in ordinary discovery, and elevates it to primary when `song_type_preference="instrumental"` or in the dedicated `instrumentals` feed mode.
4. **Beat / Backing / Karaoke Exclusion:** Excludes `instrumental_beat`, `backing_track`, and `karaoke` from ordinary recommendations unless `allow_beats_and_backing=True`.
5. **Instrument vs. Vocal Distinction:** Distinguishes *"user likes guitar music"* (compatible vocal rock/indie songs) from *"user wants guitar instrumental music"* (`song_type_preference="instrumental"`).

---

## 2. Six Distinct Feed Mode Pipelines (`GET /music/feed?mode=...`)

| Mode | UI Tab | Candidate Generation Pipeline |
|---|---|---|
| `for_you` | **For You** | Personalized vocal-first SonicDNA feed combining real vocal songs across providers |
| `trending` | **Trending** | Live regional/global charts (`get_trending_tracks`) personalized by SonicDNA |
| `classics` | **Classics** | Dedicated classic-song discovery (`discover_classic_tracks`) personalized by SonicDNA |
| `similar` | **Similar Artists** | Artist & style affinity expansion |
| `instrumentals` | **Instrumentals** | Explicit `song_type_preference="instrumental"` discovery |
| `independent` | **Independent** | Independent catalog & Jamendo/local indie discovery |
