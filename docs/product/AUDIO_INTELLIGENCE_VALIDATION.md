# SonicDNA-2 M8 — Audio Intelligence DSP Validation

**Validation Script:** `backend/audit_audio_intelligence.py`  
**Raw Report:** [m8_audio_validation.json](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/docs/product/m8_audio_validation.json)  
**Test Suite:** `backend/test_m8_catalog_and_audio.py`

---

## 1. Real DSP Validation of All 24 Original Assessment WAV Stems

| Metric | Measured Result |
|---|---|
| Stems passing all DSP bounds (`clip_a01.wav`..`clip_a24.wav`) | **`24 / 24`** |
| Duration | `10.0 ± 0.05s` (all 24) |
| RMS loudness range | **`[-16.0, -16.0]` dBFS** |
| Peak dBFS | `<= -1.0` dBFS (zero clipping, non-silent) |
| Spectral centroid range | `[180.99, 1819.4]` Hz |
| Onset / rhythmic density range | `[2.4, 6.0]` events/sec |
| Unique SHA-256 hashes | **`24 / 24`** (`all_spectra_distinct: true`) |
| Minimum normalized pairwise DSP distance | `0.6675` (`clip_a10` vs `clip_a21`) |

---

## 2. 12 Contrast Pair Isolation Audit (`>= 0.25` Metadata Delta Threshold)

- **Clean Isolation (`1–3` dims):** **`3 / 12` pairs**
  - Pair 01 (`clip_a01` vs `clip_a02`, `acoustic_vs_electronic_warm_mid`): `1` dim
  - Pair 02 (`clip_a03` vs `clip_a04`, `vocal_vs_instrumental_intimate`): `3` dims
  - Pair 07 (`clip_a13` vs `clip_a14`, `timbre_warm_dark_vs_bright`): `3` dims
- **Multi-Dimension Confounding (`>= 4` dims):** **`9 / 12` pairs**
  - Pair 03 (`tempo_slow_vs_fast_electronic`): `4` dims
  - Pairs 05, 08, 09 (`rhythmic`, `traditional_vs_experimental`, `atmospheric`): `6` dims
  - Pairs 04, 10 (`production_density`, `global_scales_vs_western_pop`): `7` dims
  - Pair 06 (`melodic_simple_vs_complex`): `8` dims
  - Pair 11 (`vocal_prosody_vs_wordless_global`): `10` dims
  - Pair 12 (`valence_dark_vs_euphoric`): `11` dims
- **Insufficient Contrast (`0` dims):** **`0 / 12`**

These 9 confounded pairs remain usable for broad adaptive separation (because the Bradley-Terry active learner accounts for all 16 dimensions simultaneously), and future studio-recorded single-dimension stems can cleanly tighten pair isolation.
