# M11 Real Music Catalog & Audio Playback Audit

**Catalog Module:** `backend/real_catalog.py`, `backend/data/real_music_catalog.json`  
**Playback Module:** `backend/playback_service.py`  
**Audit Scope:** Full programmatic check across all 534 catalog records, license & attribution provenance, local WAV verification, and live HTTP Range (`206`) remote audio decode checks.

---

## 1. Complete Catalog Inventory & Schema Validation
Programmatic inspection of `load_real_catalog(include_invalid=False, include_extended=True)` confirmed:
- **Total Verified Playable Real Tracks:** `534` (`availability_state: "verified_playable"` = `534/534`, `0` quarantined/invalid leaked).
- **Identity Uniqueness:** `0` duplicate `track_id` entries; `0` duplicate playback URLs.
- **Duration Validity:** `0` invalid/zero-duration tracks across all 534 records.
- **Schema Completeness Note:** Catalog records use canonical fields `track_name`, `artist_name`, `source_id`, `provenance`, `license_id`, `license_url`, `playback_url`, and `audio_url` (alongside nested `dimensions` mapping all 16D taste axes cleanly, as used by `RecommendationService`, `PlaylistGenerator`, and `real_catalog.py`).
- **Placeholder Isolation:** Zero `/audio/*.mp3` legacy placeholders and zero Spotify/scdn.co track URLs appear in `real_music_catalog.json`.

### License Distribution Across 534 Tracks
| License Identifier | Track Count |
|---|---:|
| `CC0-1.0` | 228 |
| `CC-BY-3.0` | 187 |
| `CC-BY-4.0` | 110 |
| `PDM-1.0` | 9 |
| **Total** | **534** |

---

## 2. Audio Content & Remote Stream Sampling Verification
1. **Local Real-Catalog WAV Assets (`24/24`):** All 24 local `/real-audio/real_cat_*.wav` files exist on disk, decode cleanly, and are non-silent.
2. **Remote Internet Archive Stream Sampling (`12/12` sampled, 3 per license category):**
   - Initial 128 KB HTTP Range (`bytes=0-131071`, status `206 Partial Content`, `audio/mpeg`) decoded cleanly on **9/12** tracks (`3/3 CC0-1.0`, `3/3 CC-BY-3.0`, `3/3 PDM-1.0`), sample rate `44100 Hz`, 2 channels, non-silent RMS (`6.50`–`4859.09` int16).
   - For the **3/3 `CC-BY-4.0`** `bonus-beat-blast-2011` tracks, 128 KB fell short of large embedded ID3/cover-art headers; re-probing with a 1 MB Range header (`bytes=0-1048575`) returned HTTP `206` and decoded valid non-silent `audio/mpeg` frames for all **3/3** (RMS `2291`–`6394` int16).
   - **Combined Remote Sample Result:** **12/12 (`100%`)** accessible via HTTP `206` and decodable to non-silent audio.

---

## 3. Playback Architecture & M11 Defects Resolved
- `backend/playback_service.py` resolves track availability strictly from verified playable records without synthesizing URLs or exposing Spotify credentials.
- In browser verification, clicking `+ Add to Playlist` (`POST /playlists/{playlist_id}/tracks`) failed with `HTTP 400` because `RecommendationService` populated legacy compat field `spotify_uri` as `"sonicdna:track:<id>"` and `PlaylistGenerator._m10_is_eligible_track` rejected any truthy `"spotify_uri"` key.
- Updated `PlaylistGenerator._m10_is_eligible_track` so `"sonicdna:"`-prefixed legacy URIs pass the key check while preserving full blocking of `spotify:*`, `spotify_id`, `spotify_url`, `scdn.co`, SSRF targets, and disallowed licenses across all metadata fields (`test_nl_track_with_sonicdna_compat_uri_can_be_added_to_playlist` passing).

---

## 4. Known Catalog Limitations (Documented Honestly)
- Remote availability depends on external hosting (`archive.org`); tracks remain subject to upstream CDN latency or temporary downtime, handled via frontend `.rec-audio-error` recovery (`Retry recovery` / `/playback/recover`).
- Feature extraction on external files extracts audio DSP traits only and explicitly marks `cultural_openness`, `familiarity_preference`, `language_preference`, and `lyrical_importance` as non-inferable from raw waveforms alone.
