# SonicDNA-2 M7 — Catalog Expansion & Provenance

**Implementation:** `backend/independent_catalog.py` (`CATALOG_VERSION = "2.0.0"`)  
**Integrity Verification:** `validate_catalog_integrity()` -> `valid: true`, `duplicates: 0`, `missing_assets: 0`

---

## 1. Catalog Growth & Regional Balance

| Version | Track IDs | Provenance Tag | Count | Per Region |
|---|---|---|---|---|
| `1.0.0` (M6) | `ind_001`..`ind_104` | `sonicdna_independent_catalog_v1` | 104 | 8 × 13 regions |
| `2.0.0` (M7 expansion) | `ind_105`..`ind_260` | `sonicdna_original_catalog_v2` | +156 | +12 × 13 regions |
| **Total** | **`ind_001`..`ind_260`** | **Independent Non-Spotify** | **260** | **20 × 13 regions** |

- **260 unique artists**, **33 languages**, **all 260 verified `availability: "playable"`** against local audio preview assets (`backend/data/clips/`).
- **Schema per entry:** `track_id`, `catalog_version`, `provenance`, `usage_rights`, `artist_name`, `track_name`, `album`, `region`, `genre`, `subgenre`, `language`, `mood_tags`, `duration_sec`, `popularity`, `novelty_score`, `tempo_bpm`, `availability`, `preview_url`, plus all **16 canonical `[0.0, 1.0]` dimensions**.
- **Polarity alignment fixed in `bbb41ac`:** `acoustic_vs_electronic` standardized to `0.0 = Acoustic & Organic .. 1.0 = Electronic & Synthetic` (`legacy acousticness = 1.0 - acoustic_vs_electronic`), with `timbre` & `instrumentation` coherently derived.

---

## 2. External Open-License Catalog Evaluation (Not Ingested Where Restrictive)

| Source | Licensing Summary | M7 Decision |
|---|---|---|
| **MusicBrainz Core Data** | Core DB is **CC0 (Public Domain)**; supplementary/live feeds are **CC BY-NC-SA** | Documented as safe candidate for future CC0 factual metadata imports (excluding NC-SA supplementary feeds) |
| **Free Music Archive (FMA)** | Mixed per-track CC licenses; large portion is **CC BY-NC / BY-NC-ND** | **Not ingested** indiscriminately to prevent commercial NC violations |
| **Jamendo / MTG-Jamendo** | Academic tagging splits rely heavily on **Non-Commercial (NC)** tracks | **Not ingested** without direct commercial licensing agreement |
| **Spotify Web API / Content** | Platform policy prohibits using Spotify content for ML/AI/recommendation inputs | **Strictly excluded** (`validate_catalog_integrity()` rejects any `"spotify"` reference) |
