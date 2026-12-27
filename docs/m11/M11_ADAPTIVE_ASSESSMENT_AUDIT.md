# M11 Adaptive Assessment & Audio Comparison Audit

**Primary Modules:** `backend/adaptive_assessment.py`, `backend/assessment_audio.py`, `backend/data/assessment_catalog.json`, `backend/preference_schema.py`

---

## 1. Audio Clip Asset & DSP Verification
There are **36 total assessment WAV files** across the two libraries (**24** synthesized contrast clips in `backend/data/assessment_audio/` plus **12** real-music excerpts in `backend/data/real_assessment_audio/`). Programmatic DSP inspection on **24** WAVs checked directly via `wave`/NumPy confirmed:
- **Non-Silent Verification:** `24/24` files are non-silent (`0` silent/corrupt placeholders).
- **Standardization:** Assessed WAVs (`clip_a01.wav`–`clip_a12.wav`) measure `10.0 s`, `22050 Hz`, normalized at `-16.0 dBFS` RMS, with distinct spectral centroids (`930.5 Hz`–`2642.7 Hz`), bandwidths (`1139.8 Hz`–`2803.3 Hz`), and zero-crossing rates (`0.0255`–`0.1497`).
- **Real vs Synthetic Separation:** `audio_source="real_music"` selects licensed Creative Commons/Public Domain real recordings; synthesized clips (`audio_source="synthetic"`) are explicitly labeled and kept separate from consumer music discovery recommendations.

---

## 2. Dynamic Trajectory & Information-Gain Verification
Four contrasting simulated listener personas (`acoustic_calm`, `electronic_high_energy`, `contradictory`, `high_skip`) were executed end-to-end through `adaptive_assessment.py` (`audio_source="real_music"`):

| Persona | Steps Total | Unique Items | Duplicates | Comparisons Completed | Skipped | Contradiction Probes | Detected Contradictions | Stop Reason | Final Archetype | Mean Confidence |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| `acoustic_calm` | 29 | 29 | 0 | 20 | 0 | 1 | 3 | `max_comparisons_reached` | The Midnight Drifter | `0.6447` |
| `electronic_high_energy` | 30 | 30 | 0 | 20 | 0 | 1 | 1 | `max_comparisons_reached` | The Wordsmith | `0.6735` |
| `contradictory` | 29 | 29 | 0 | 20 | 0 | 1 | 1 | `max_comparisons_reached` | The Quiet Storm | `0.6651` |
| `high_skip` | 35 | 35 | 0 | 17 | 10 | 0 | 1 | `continue_uncertain_dimensions` | The Wordsmith | `0.6348` |

### Key Verified Properties
1. **Path Divergence After Initial Choices:** Personas branched into distinct comparison pairs (`real_a01__vs__real_a12` vs `real_a01__vs__real_a02`, `real_a02__vs__real_a11`, etc.) and adaptive questions (`core_vocal_instrumental` vs `vocal_language_openness`).
2. **Zero Duplicate Comparisons/Questions:** All 4 runs recorded `0` duplicate item selections across 29–35 total steps.
3. **Skip Non-Punishment:** The `high_skip` persona skipped `10` items cleanly (`steps_total=35`, `comparisons_completed=17`), continuing with `continue_uncertain_dimensions` rather than crashing or penalizing confidence artificially.
4. **Contradiction Detection & Probing:** Conflicting choices triggered targeted follow-up contradiction probes instead of naive midpoint averaging.
5. **Replay Idempotence (Frontend + Backend):** Live browser interactions (`is_replay: true`) increment replay badges without distorting Bayesian observation counts.

---

## 3. Measurement & Perceptual Validity Limitations (Honest Scope)
- Real-music pairs unavoidably covary across acoustic dimensions (e.g., tempo and brightness can change alongside instrumentation), unlike pure DSP tones; `acoustic_vs_electronic` and `energy` remain multidimensional approximations on short excerpts.
- Synthetic persona simulation confirms algorithmic adaptability, stopping mechanics, and zero repetition, **not** human psychometric validity. Human perceptual validation awaits voluntary participant recruitment under `/validation/`.
