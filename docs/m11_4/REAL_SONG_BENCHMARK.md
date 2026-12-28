# M11.4 Real-Song Benchmark Report (150 Live Queries + 55-Track Inspection)

**Benchmark Script:** `scratch/m11_4_benchmark.py`
**Raw Results Artifact:** `scratch/m11_4_benchmark.json`
**Providers Exercised Live:** `ytmusic_discovery` (`filter="songs"`, `get_charts(country="IN" / "US")`) + `apply_default_ranking_policy` (`song_type_preference="vocal"`, `allow_beats_and_backing=False`) + `discover_classic_tracks`

---

## 1. Aggregate Live Results

| Metric | Measured Value |
|---|---:|
| Total queries executed | 150 |
| Succeeded queries | 150 (`100.0%` / `1.0`) |
| Total kept tracks (after default policy) | 1,482 |
| Unique tracks | 1,458 |
| Cross-query duplicate rate | 1.62% (`0.0162`) |
| **Real vocal song percentage** | **92.44%** (up from `5.84%` before song-filter/album classification fix) |
| Raw beat/backing/karaoke detections | 18 |
| **Beat/backing/karaoke contamination after policy** | **0** (`0.0%`) |
| Metadata completeness | 100.0% |
| Embeddable / playable candidate rate | 100.0% (`youtube_embed`) |
| Latency P50 / P95 | 560.24 ms / 794.89 ms |
| Live Trending (`IN` / `US`) tracks returned | 15 / 15 |
| Classics (`hindi` / `english`) returned | 6 / 6 |

---

## 2. Manual Inspection Summary (55 Sampled Tracks)

55 unique returned tracks from `inspected_55_sample` in `scratch/m11_4_benchmark.json` were inspected directly (including `"Yeh Ishq Hai"` / Arijit Singh, `"Kesariya (From \"Brahmastra\")"` / Arijit Singh, `"Hukum - Thalaivar Alappara"` / Anirudh Ravichander, `"Kaavaalaa"` / Shilpa Rao & Anirudh, `"Lover"` / Diljit Dosanjh, `"Tauba Tauba"` / Karan Aujla, `"Arz Kiya Hai"` / Anuv Jain). All 55 inspected items are real, recognizable songs with accurate artist/album metadata, `song_category="popular_vocal_song"`, and `playback_mode="youtube_embed"`, with zero generic beat or backing-track contamination.
