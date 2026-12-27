# SonicDNA-2 — Audio Feature Extraction & 16D Schema Mapping

**Branch:** `recovery/integration` (`dd32756`)  
**Module:** `backend/audio_feature_extractor.py`  
**Provenance Tag:** `"dsp_measured_from_real_audio"`

---

## 1. Pure-NumPy DSP Pipeline (Zero SciPy Runtime Requirement)

`audio_feature_extractor.py` analyzes mono/stereo `8-bit`, `16-bit`, `24-bit` (`int24` unpack), and `32-bit` PCM WAVs using stdlib `wave` + `numpy` STFT/autocorrelation (and optional `miniaudio` for decoding MP3/OGG/FLAC into normalized WAV segments):

- **Loudness & Dynamics:** `duration_sec`, `sample_rate`, `rms_dbfs`, `peak_dbfs`, `crest_factor_db`, `dynamic_range_db`, `is_silent` (`rms_dbfs < -55.0`), `is_clipped` (`peak_dbfs >= -0.05`).
- **Tempo & Rhythm:** Half-wave rectified spectral flux onset envelope, autocorrelation `tempo_bpm`, `beat_strength`, `onset_density` (onsets/sec), `rhythmic_complexity` (IOI entropy + beat syncopation balance).
- **Spectral & Timbral Content:** Hann-windowed FFT `spectral_centroid_hz`, `spectral_bandwidth_hz`, `spectral_rolloff_hz`, `spectral_flatness`, `zero_crossing_rate`, `acoustic_electronic_index`.
- **Harmonic / Percussive & Pitch:** Windowed STFT HPSS-inspired continuity ratio (`harmonic_ratio`, `percussive_ratio`), 12-bin `chroma_entropy` and `chroma_flux`, formant-band energy proxy (`vocal_presence_score`), and `sha256` file integrity digest.
- **Loudness Normalization (`normalize_wav_loudness`):** Standardizes excerpts to `-16.0 dBFS` RMS with peak ceiling `<= -1.0 dBFS` to eliminate loudness bias in A/B listening.

---

## 3. Mapping & Confidence Calibration to 16 Canonical Dimensions

| Dimension | DSP Grounding | `feature_confidence` Range | Mapping Integrity Note |
| :--- | :--- | :---: | :--- |
| `energy` | RMS/dynamic flux, onset rate, percussive energy | `0.86` | High DSP reliability |
| `timbre` | Spectral centroid, flatness, ZCR brightness | `0.84` | High DSP reliability |
| `rhythmic_complexity` | Onset density, IOI variance, beat clarity | `0.79` | High DSP reliability |
| `production_density` | Spectral bandwidth, flatness, HPSS density | `0.78` | High DSP reliability |
| `acoustic_vs_electronic` | Flatness, ZCR stability, synthetic overtone profile | `0.74` | High DSP reliability |
| `atmospheric_preference` | Harmonic sustain vs transient percussion, inverse onset rate | `0.71` | Moderate-High DSP reliability |
| `melodic_complexity` | 12-bin chroma entropy & frame-to-frame chroma flux | `0.68` | Moderate-High DSP reliability |
| `tempo_preference` | Autocorrelation tempo curve (`60..180 BPM` scaled by beat strength) | `~0.65` | Reliable for steady beat tracks |
| `instrumentation` | Harmonic/percussive balance & spectral spread | `0.62` | Moderate DSP proxy |
| `novelty_tolerance` | Chroma/spectral irregularity proxy | `0.24` | Weak proxy (cultural familiarity excluded) |
| `vocal_vs_instrumental` | Mid-band (`300-3400 Hz`) formant energy ratio | `0.22` | Weak proxy without dedicated vocal stem separator |
| `emotional_valence` | Brightness/tempo/major-chroma heuristic | `0.20` | Low confidence (emotion is contextual) |
| **`lyrical_importance`** | **None (Non-inferable)** | **`0.0`** | Held at neutral `0.5`; **never invented from DSP** |
| **`familiarity_preference`** | **None (Non-inferable)** | **`0.0`** | Held at neutral `0.5`; depends on listener history |
| **`cultural_openness`** | **None (Non-inferable)** | **`0.0`** | Held at neutral `0.5`; **zero cultural stereotyping** |
| **`language_preference`** | **None (Non-inferable)** | **`0.0`** | Held at neutral `0.5`; requires verified metadata |
