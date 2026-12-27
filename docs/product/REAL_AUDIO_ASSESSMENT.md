# SonicDNA-2 — Real-Audio Adaptive Listening & Pair Isolation Audit

**Branch:** `recovery/integration` (`dd32756`)  
**Modules:** `backend/real_assessment_audio.py`, `backend/adaptive_assessment.py`, `backend/data/real_assessment_catalog.json`

---

## 1. Dual Assessment Tiers (`audio_source`)

`POST /assessment/start` now accepts `audio_source` (`"real_music"` default, `"synthetic_controlled"` opt-in), preserved across `/assessment/compare`, `/assessment/answer`, `/assessment/back`, `/assessment/state/{id}`, and `/assessment/complete`:

1. **`real_music` (`experiment_tier = "real_recording_comparison"`):**
   - **12 real licensed music clips (`real_a01` .. `real_a12`)** sliced from non-silent musical excerpts of Internet Archive `CC0-1.0` / `CC-BY-3.0` / `CC-BY-4.0` recordings (`musopen-chopin`, `Incompetech`, `NicolasFalcon-NicolasFalconaaahh011`, `tokyo-music-walker-moonbeams`, `bonus-beat-blast-2011`).
   - Exact format: `10.0s`, `22050 Hz` mono 16-bit PCM WAV, `-16.0 dBFS` RMS normalized, peak `<= -1.025 dBFS`, 12 unique SHA-256 hashes, zero silence/clipping.
   - A/B cards surface explicit artist, license badge/link, attribution, and source repository link.
2. **`synthetic_controlled` (`experiment_tier = "controlled_synthetic_experiment"`):**
   - Preserves the **24 original synthesized WAV stems (`clip_a01` .. `clip_a24`)** (`backend/assessment_audio.py`, `assessment_catalog.json`) for controlled technical ablation tests without ever misrepresenting synthesized stems as real recordings.
3. **Fail-Closed Catalog Loading:**
   - `load_assessment_catalog(audio_source="real_music")` raises `ValueError` if `real_assessment_catalog.json` is missing unless `allow_synthetic_fallback=True` explicitly marks sessions as `"synthetic_controlled_fallback"`.

---

## 2. Pair Isolation Re-Audit (`audit_m9_pair_isolation`)

To enforce scientific honesty ("do not claim a comparison isolates one dimension unless DSP evidence supports it"), `clean_isolation` now requires **ALL** of:
- `intended_dimension_delta >= 0.12`
- `polarity_matches == True` (`a < b` matches `expected_direction`)
- `confounding_count == 0` (no secondary DSP dimension shifts by `>= 0.12`)

### Tier 1: Real Recording Comparisons (`real_recording_comparison`, 6 pairs)

| Pair (`contrast_group`) | Intended Dimension | Intended Delta | Polarity Matches | Loudness Diff (dB) | Tempo Diff (BPM) | Centroid Diff (Hz) | Onset Diff | Confounders (`>=0.12`) | Audit Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `real_acoustic_vs_electronic` | `acoustic_vs_electronic` | `0.6431` | `True` | `0.0` | `7.67` | `2054.92` | `3.8` | `8` | `multi_dimension_confounding` |
| `real_sparse_vs_dense_production` | `production_density` | `0.2885` | `True` | `0.0` | `35.96` | `2310.56` | `2.5` | `8` | `multi_dimension_confounding` |
| `real_vocal_vs_instrumental` | `vocal_vs_instrumental` | `0.3537` | `True` | `0.0` | `32.48` | `1064.99` | `0.1` | `2` | `multi_dimension_confounding` |
| `real_low_vs_high_energy` | `energy` | `0.1307` | `True` | `0.0` | `20.11` | `31.06` | `0.4` | `0` | **`clean_isolation`** |
| `real_organic_piano_vs_8bit_timbre` | `timbre` | `0.4808` | `True` | `0.0` | `8.89` | `1868.44` | `0.9` | `6` | `multi_dimension_confounding` |
| `real_simple_steady_vs_complex_rhythm` | `rhythmic_complexity` | `0.2514` | `True` | `0.0` | `32.68` | `1050.35` | `3.0` | `7` | `multi_dimension_confounding` |

- **Summary:** `6/6` match expected DSP polarity (`intended_dimension_delta >= 0.13`) and maintain `0.0 dB` loudness parity (`-16.0 dBFS`). `1/6` (`real_low_vs_high_energy`) achieves strict `0`-confounder `clean_isolation`, while `5/6` naturally exhibit multi-dimension coupling in real music (e.g., 8-bit chiptune vs solo acoustic piano shifts brightness/centroid alongside timbre).

### Tier 2: Re-Audited Controlled Synthetic Pairs (`controlled_synthetic_experiment`, 12 pairs)

Under the strict `0`-confounder + matching-polarity standard, re-auditing `assessment_catalog.json` yields:
- **`0/12` `clean_isolation`**
- **`9/12` `multi_dimension_confounding`** (`confounding_count` ranges `1..7`)
- **`3/12` `polarity_mismatch_or_confounded`**:
  - `vocal_vs_instrumental_intimate` (`delta = 0.4364`, `polarity_matches = False`)
  - `tempo_slow_vs_fast_electronic` (`delta = 0.2559`, `polarity_matches = False`, `confounders = 5`)
  - `global_scales_vs_western_pop` (`cultural_openness`, `delta = 0.0`, `polarity_matches = False` — non-inferable from audio)

### Human Perceptual Validation Status

**`human_perceptual_validation_status = "pending_real_listener_study"`** — DSP isolation measurements are NOT treated as proof of human perception. Real perceptual clarity ratings are collected only via opt-in `POST /validation/rate-comparison`.
