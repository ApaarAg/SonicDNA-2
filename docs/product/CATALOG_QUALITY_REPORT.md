# SonicDNA-2 — M9 Catalog Quality & Asset Classification Report

**Branch:** `recovery/integration` (`dd32756`)  
**Audited By:** `backend/audit_m9_assets.py` & Independent Catalog Pipeline  
**Total Classified Assets:** `336`

---

## 1. Complete 6-Class M9 Asset Inventory

Executed `python backend/audit_m9_assets.py`:

| Asset Class | Total Count | Breakdown by Source Bucket |
| :--- | :---: | :--- |
| **`verified_real_recording`** | **36** | `real_music_catalog`: `24` · `real_assessment_catalog`: `12` |
| **`original_synthesized_assessment_audio`** | **24** | `assessment_audio_wav` (`clip_a01.wav`..`clip_a24.wav`): `24` |
| **`illustrative_metadata`** | **260** | `legacy_independent_catalog` (`INDEPENDENT_CATALOG`): `260` |
| **`silent_or_invalid_placeholder`** | **16** | `legacy_clips_mp3` (`clips/**/*.mp3`, SHA-256 `cd0f7e9949f84e1f`): `16` |
| **`unverified_licensing`** | **0** | `0` |
| **`unavailable_recording`** | **0** | `0` |
| **Total** | **336** | `16` + `260` + `24` + `24` + `12` = `336` |

---

## 2. Audio Signal Integrity & Deduplication Verification

- **Real Assessment Audio (`real_a01.wav` .. `real_a12.wav`):**
  - Duration: exact `10.0s`, `22050 Hz` mono 16-bit PCM WAV.
  - Loudness: `-16.0 dBFS` RMS (zero variance across all 12 clips), peak `<= -1.025 dBFS`.
  - Unique SHA-256 hashes: `12/12` (`0` duplicates, `0` silent, `0` clipped).
- **Real Catalog Previews (`real_cat_01.wav` .. `real_cat_24.wav`):**
  - Duration: exact `15.0s`, `22050 Hz` mono 16-bit PCM WAV.
  - Loudness: `-16.0 dBFS` RMS, peak `<= -1.024 dBFS`.
  - Unique SHA-256 hashes: `24/24` (`0` duplicates, `0` silent, `0` clipped).
- **Legacy MP3 Isolation Guarantee:**
  - Zero `/audio/*.mp3` silent placeholder URLs are emitted as playable audio in `/recommendations/generate` (verified across all 5 discovery modes), `/catalog/real`, `/playback/resolve`, or `frontend/index.html`.

---

## 3. Pipeline Quarantine & Safety Gates (`backend/catalog_pipeline.py`)

Verified by `test_m9_catalog_pipeline.py`:
- Rejects `-NC` (`non-commercial`, `CC BY NC`), `-ND` (`no-derivatives`, `CC BY ND`), `spotify` (`*.spotify.com`, `*.scdn.co`, `spotify_uri`), cover/karaoke heuristics, zero-byte files (`file_size_bytes <= 0`), SSRF targets (`127.0.0.1`, `169.254.169.254`, private CIDRs, unsafe redirects), and path traversals (`..`, outside allowed roots).
- Redacts `JAMENDO_CLIENT_ID` / query secrets across HTTP error strings, checkpoints, and CLI stdout.
- Deduplicates cross-provider records on `track_id`, normalized `(artist_name, track_name)`, `mbid`, and `isrc` while preserving `secondary_sources` provenance.
