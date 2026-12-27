# SonicDNA-2 — M10 Real Music Discovery & Catalog Architecture

**Repository:** `https://github.com/ApaarAg/SonicDNA-2`  
**Branch:** `recovery/integration` (`ce10077`, base M9 tag `m9-baseline-82b007a`)

---

## 1. Verified Playable Catalog Expansion (24 → 534 Tracks)

M10 expanded SonicDNA-2 from `24` local WAV tracks to **534 verified playable real recordings** (`+12` verified real assessment clips = **546 verified real recordings** across the repository) without fabricating a single track, artist, URL, or license:

- **Core Offline Catalog ([backend/data/real_music_catalog.json](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/data/real_music_catalog.json)):**
  - `24` verified playable `15.0s`, `22050 Hz` mono 16-bit PCM WAV previews (`/real-audio/real_cat_01.wav`–`real_cat_24.wav`), RMS normalized `-16.0 dBFS`, peak `<= -1.024 dBFS`, all verified `dsp_measured_from_real_audio`. Preserved untouched for deterministic offline CI/E2E audio byte streaming.
- **Extended Verified Catalog ([backend/data/real_music_catalog_extended.json](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/data/real_music_catalog_extended.json)):**
  - `510` additional verified playable `.mp3` recordings ingested from Internet Archive open collections via [backend/expand_catalog_m10.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/expand_catalog_m10.py).
  - Every extended track passed live SSRF-safe HTTP Range probing (`bytes=0-393215`, with ID3v2 skip-ahead and mid-track fade-in checks), in-memory `miniaudio` decoding, pure-NumPy DSP analysis (`feature_provenance: "dsp_measured_range_sample"`, `0` probe failures), `file_size_bytes > 10000`, duplicate elimination, cover/karaoke exclusion, and `CatalogIngestionPipeline(require_real_audio=True)` validation.
- **Merged Catalog Statistics (`backend/real_catalog.py` & `audit_m9_assets.py`):**
  - Total repository assets audited: **`846`** (`546 verified_real_recording`, `24 original_synthesized_assessment_audio`, `260 illustrative_metadata`, `16 silent_or_invalid_placeholder`, `0 unverified_licensing`, `0 unavailable_recording`).
  - Merged 534 playable catalog tracks:
    - Core licenses (`24`): `CC-BY-3.0` (`12`), `CC-BY-4.0` (`8`), `CC0-1.0` (`4`).
    - Extended licenses (`510`): `CC0-1.0` (`224`), `CC-BY-3.0` (`175`), `CC-BY-4.0` (`102`), `PDM-1.0` (`9`).
    - Combined total by license (`534`): `CC0-1.0` (`228`), `CC-BY-3.0` (`187`), `CC-BY-4.0` (`110`), `PDM-1.0` (`9`). Zero `-NC`, `-ND`, or Spotify content.
    - All records mark `region = "unspecified"`, `region_provenance = "not_specified_by_source"`, `verified_at_utc`, full `attribution`, and `feature_confidence = 0.0` for non-inferable dimensions (`lyrical_importance`, `familiarity_preference`, `cultural_openness`, `language_preference`).

---

## 2. Deterministic Recommendation & Natural-Language Discovery Engine

- **Coordinator ([backend/nl_discovery.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/nl_discovery.py)):**
  - `POST /recommendations/nl` authenticates the listener, calls `gemini_service.parse_nl_music_request` (with prompt-injection stripping and deterministic fallback), maps constraints (`mood`, `discovery_mode`, `genres`, `language`, `vocal_preference`, `energy_target`, `target_dimensions`, `familiarity_mode`) into the **deterministic** `RecommendationService.generate(..., strict_real_only=True)` pipeline across all 534 verified real tracks, and uses Gemini only to generate grounded narrative explanations over the actual selected tracks.
- **Similarity & Mode Support ([backend/recommendations.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/recommendations.py)):**
  - All five discovery modes (`comfort`, `adjacent_discovery`, `cultural_exploration`, `experimental_discovery`, `mood_discovery`) and `GET /recommendations/similar/{track_id}` prioritize `verified_real_recording` / `verified_playable` tracks cleanly without padding fake tracks when filters match fewer (`shortfall: true`).
  - `_infer_audio_mime_type` supports `.wav`, `.mp3`, `.ogg`/`.oga`, `.flac`, and `.m4a`.
- **Recommendation Quality & Evaluation Results:**
  - `pytest test_recommendation_evaluation.py -v`: **`9/9` passed** (profile contrast sensitivity, mood/intent conditioning, negative preference & cache invalidation, artist diversity & zero duplicates, region conditioning, Precision@K/Recall@K/NDCG@K/ILD, distinct 5-mode slates, focus vs. exercise context conditioning).
  - Multi-seed benchmark (`run_m8_benchmark.py`, 5 seeds × 20 noisy listeners, `K=10` evaluated against synthetic `INDEPENDENT_CATALOG` holdout labels): `m7_v2` reaches `Cov=0.7469`, `Dup%=0.00%`, `NegV%=0.00%`, `CtxRel=0.8834` while naturally surfacing the new 534 real Internet Archive tracks (`NonCat%=70.6%`) ahead of legacy illustrative metadata; calibrated `m8_v3_candidate` achieves `P@10=0.4230±0.017`, `NDCG@10=0.2631±0.012`, `ECE=0.1496`, `CtxRel=0.9101`, `NegV%=0.00%`.
