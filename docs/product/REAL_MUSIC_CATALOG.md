# SonicDNA-2 — Real Music Catalog (`real_music_catalog.json`)

**Branch:** `recovery/integration` (`dd32756`)  
**Policy:** `internet_archive_cc0_pdm_ccby_only_no_nc_no_nd_no_spotify`  
**Audit Date:** 2026-12-26 / 2026-12-27

---

## 1. Architectural Separation (Real vs. Illustrative Assets)

M8 audited all 260 legacy tracks in `backend/independent_catalog.py` (`INDEPENDENT_CATALOG`) and discovered they were curated illustrative metadata records referencing 16 byte-identical silent dummy MP3 fixtures (`SHA-256: cd0f7e9949f84e1f`).

M9 establishes a strict separation:

1. **Verified Real Music Tier (`backend/real_catalog.py` & `backend/data/real_music_catalog.json`):**
   - **24 verified playable recordings** sourced exclusively from open-licensed Internet Archive collections (`musopen-chopin`, `CalmPills`, `Incompetech`, `bonus-beat-blast-2011`, `tokyo-music-walker-moonbeams`, `NicolasFalcon-NicolasFalconaaahh011`).
   - Normalized 15.0s mono 22050 Hz 16-bit PCM WAV previews hosted locally under `/real-audio/real_cat_01.wav` .. `/real-audio/real_cat_24.wav` (`backend/data/real_catalog_previews/`) with SHA-256 digests, RMS normalized to `-16.0 dBFS`, peak limited `<= -1.024 dBFS`, **0 silent**, **0 clipped**, **24 unique SHA-256 hashes**.
   - **12 verified playable real-music assessment excerpts** hosted under `/real-assessment-audio/real_a01.wav` .. `/real-assessment-audio/real_a12.wav` (`backend/data/real_assessment_catalog.json`), making **36 verified real recordings** total across the repository (`audit_m9_assets.py`).

2. **Illustrative Metadata Tier (`backend/independent_catalog.py`, 260 records):**
   - Preserved strictly for M5–M8 compatibility and fallback discovery, explicitly tagged with:
     - `asset_class = "illustrative_metadata"`
     - `availability_state = "metadata_only"`
     - `playable_real_audio = False`
     - `playback_url = None`, `preview_url = None`
   - Never presented as playable audio in `/recommendations/generate` or the frontend UI.

---

## 2. Verified Real Catalog Composition (24 Tracks)

- **Availability Breakdown:** `verified_playable: 24` (`verified_preview_only: 0`, `metadata_only: 0`, `temporarily_unavailable: 0`, `rights_unverified: 0`, `quarantined: 0`)
- **License Breakdown:**
  - `CC-BY-3.0`: `12` tracks
  - `CC-BY-4.0`: `8` tracks
  - `CC0-1.0`: `4` tracks
  - `-NC` / `-ND` / `Spotify`: `0` tracks (strictly blocked)
- **Genre Coverage (11 genres):**
  - `electronic` (6), `classical` (3), `ambient` (3), `indie` (3), `jazz` (3), `lo-fi` (1), `chiptune` (1), `folk` (1), `world` (1), `latin` (1), `rock` (1)
- **Regional Provenance Honesty:**
  - All 24 catalog tracks and 12 assessment clips set `region = "unspecified"` and `region_provenance = "not_specified_by_source"` rather than stereotyping artist geography from genre or title names.
- **Feature Provenance:**
  - All 24 tracks use `feature_provenance = "dsp_measured_from_real_audio"` (`audio_feature_extractor.py`). Non-inferable dimensions (`lyrical_importance`, `familiarity_preference`, `cultural_openness`, `language_preference`) are held neutral at `0.5` with `feature_confidence = 0.0`.

---

## 3. Pipeline & CLI Commands

Run incremental/reproducible catalog verification via:

```bash
python backend/ingest_catalog.py --sources json --seed-json backend/data/real_music_catalog.json --verify-audio --dry-run
python backend/ingest_catalog.py --sources ia,jamendo,fma --limit 10 --dry-run --verify-audio
python backend/audit_m9_assets.py
```

- `ingest_catalog.py --sources json --seed-json data/real_music_catalog.json --verify-audio --dry-run`: **24 fetched, 24 accepted, 0 quarantined** (`verified_playable: 24`).
- `audit_m9_assets.py`: **336 total assets classified** (`36 verified_real_recording`, `24 original_synthesized_assessment_audio`, `260 illustrative_metadata`, `16 silent_or_invalid_placeholder`, `0 unverified_licensing`, `0 unavailable_recording`).
