# SonicDNA-2 M6 — Musical Feature Schema (`v2.0`)

**Canonical Source:** `backend/preference_schema.py` (`SCHEMA_VERSION = "2.0"`)  
**Aligned Across:** `backend/assessment_audio.py`, `backend/data/assessment_catalog.json`, `backend/adaptive_assessment.py`, `backend/independent_catalog.py`, `backend/recommendations.py`, `backend/gemini_adapter.py`, `frontend/index.html`.

---

## 1. Canonical 16 Normalized Dimensions (`[0.0, 1.0]`)

| # | Key | Low Pole (`0.0`) | High Pole (`1.0`) | Assessment / Catalog Role |
|---|---|---|---|---|
| 1 | `energy` | Calm / Restorative | Intense / Kinetic | Dynamics, drive, arousal |
| 2 | `emotional_valence` | Dark / Melancholic | Bright / Euphoric | Harmonic/modal mood |
| 3 | `acoustic_vs_electronic` | Purely Acoustic | Purely Electronic / Synthetic | Timbral synthesis vs acoustic pluck/bow |
| 4 | `vocal_vs_instrumental` | Purely Instrumental | Vocal-Forward / Formant Lead | Branches `inst_*` vs `vocal_*` questions |
| 5 | `rhythmic_complexity` | Steady / Straight Pulse | Syncopated / Polyrhythmic | Groove intricacy |
| 6 | `melodic_complexity` | Minimal / Drone Motif | Intricate Harmonic Progression | Melodic contour density |
| 7 | `instrumentation` | Solo / Minimal Ensemble | Rich Multi-Instrument / Orchestral | Ensemble breadth |
| 8 | `timbre` | Warm / Dark / Muted | Bright / Crisp / Metallic | Spectral centroid brightness |
| 9 | `production_density` | Sparse / Spacious | Dense / Layered Wall-of-Sound | Layering & stereo fill |
| 10 | `tempo_preference` | Slow (`~60 BPM`) | Fast (`~165+ BPM`) | Pulse preference |
| 11 | `lyrical_importance` | Sound / Vibe First | Narrative / Poetry Central | Lyric salience |
| 12 | `familiarity_preference` | Unheralded / Obscure | Familiar / Canonical Hooks | Comfort vs novelty anchor |
| 13 | `cultural_openness` | Narrow Single-Scene | Cross-Cultural / Global Fusion | Cross-region exploration |
| 14 | `language_preference` | Native / Non-Lyrical Comfort | Multilingual / Non-Native Prosody | Language diversity |
| 15 | `novelty_tolerance` | Predictable / Classic | Experimental / Avant-Garde | Scales `experimental_discovery` |
| 16 | `atmospheric_preference` | Dry / Direct / Punchy | Spacious / Reverb / Immersive | Spatial tail & room depth |

---

## 2. Per-Dimension Estimate Structure (`DimensionEstimate`)

Each of the 16 entries stores:
- `value`: normalized preference estimate `[0.0, 1.0]`
- `confidence`: derived confidence `[0.0, 1.0]`
- `uncertainty`: Beta posterior standard deviation
- `evidence_count`: count of informative observations contributing to this dimension
- `alpha`, `beta`: Beta conjugate posterior parameters
- `last_updated`: ISO-8601 UTC timestamp

---

## 3. Legacy 7D Compatibility Projection (`profile_to_legacy_7d_genome`)

Existing M0–M5 helix, radar, and compatibility engines receive a deterministic projection into legacy `[-2.0, +2.0]` 7D space (`danceability`, `energy`, `valence`, `acousticness = 1 - acoustic_vs_electronic`, `instrumentalness = 1 - vocal_vs_instrumental`, `speechiness`, `tempo`).

---

## 4. Assessment Audio Asset Schema (`backend/data/assessment_catalog.json`)

Every clip records: `asset_id`, `file_path`, `audio_url` (`/assessment-audio/clip_aXX.wav`), `title`, `description`, `provenance` (`sonicdna_original_synth_v1`), `usage_rights` (`CC0-1.0 / SonicDNA Original`), `duration_sec` (`10.0`), `sample_rate` (`22050`), `channels` (`1`), `audio_quality` (`pcm_16bit_22050hz_lossless`), `loudness_normalized` (`true`), `integrated_dbfs` (`-16.0`), `peak_dbfs`, `sha256`, `tempo_bpm`, `features` (16D dict), `relevant_dimensions`, `assessment_purpose`, `contrast_group`.
