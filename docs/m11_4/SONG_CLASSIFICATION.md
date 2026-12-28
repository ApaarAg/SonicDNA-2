# M11.4 Real-Song Classification System

**Module:** `backend/music_providers.py`
**Primary Symbols:** `VALID_SONG_CATEGORIES`, `classify_song_category(...)`, `ProviderTrack`

---

## 1. 12-Category Song Taxonomy

| Category | Description | Default `For You` Priority |
|---|---|---|
| `mainstream_vocal_song` | Official recognized vocal song from mainstream/charting catalog | Highest |
| `popular_vocal_song` | Popular recent or charting vocal release | High |
| `classic_vocal_song` | Established classic vocal recording | High |
| `independent_vocal_song` | Independent/CC vocal recording (e.g. Jamendo/indie) | High when compatible |
| `remix` | Recognized remix version (preserved separately) | Contextual |
| `cover` | Recognized cover version (preserved separately) | Contextual |
| `live_performance` | Live concert/unplugged recording (preserved separately) | Contextual |
| `unknown` | Unclassified song metadata | Lower priority & lower confidence |
| `instrumental_song` | Genuine instrumental composition (classical, jazz, ambient, OST) | Secondary by default; primary in `instrumentals` mode |
| `instrumental_beat` | Generic beat/type beat/trap beat/loop upload | **Excluded** by default |
| `backing_track` | Generic backing/accompaniment track | **Excluded** by default |
| `karaoke` | Karaoke track | **Excluded** by default |

---

## 2. Classification Invariants

1. **No False Instrumental Assumption:** Absent lyrics never force `instrumental_song`.
2. **No False Vocal Assumption:** An artist name in a title never forces a vocal category by itself.
3. **Evidence & Confidence:** Every classification returns `{"song_category", "category_confidence", "category_evidence"}`.
4. **Version Preservation:** `remix`, `cover`, and `live_performance` remain distinct recording versions.
