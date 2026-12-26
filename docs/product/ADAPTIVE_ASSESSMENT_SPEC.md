# SonicDNA-2 M6 — Adaptive Listening Assessment Specification

**Schema / Engine Version:** `2.0` (`backend/adaptive_assessment.py`, `backend/assessment_audio.py`)  
**Branch:** `recovery/integration` (`57c9c67`)

---

## 1. Architecture Overview

The static single-clip rating + 5-question flow has been replaced by an **active-learning pairwise A/B listening assessment** backed by Bayesian Beta conjugate posteriors and Bradley-Terry pairwise preference updates. Every step maximizes expected information gain (EIG) over unresolved musical dimensions rather than stepping through a fixed list or sampling randomly.

- **Audio Source:** 24 original polyphonic synthesized WAV stems (`backend/data/assessment_audio/clip_a01.wav` .. `clip_a24.wav`), `10.0s`, `22050 Hz` 16-bit PCM mono, RMS loudness normalized to **`-16.0 dBFS`**, peak-limited `<= -1.013 dBFS`, verified non-silent with SHA-256 checksums (`provenance: "sonicdna_original_synth_v1"`, `usage_rights: "CC0-1.0 / SonicDNA Original"`). **Zero Spotify previews or external audio URLs.**
- **Catalog Metadata:** `backend/data/assessment_catalog.json` (`12` matched *ceteris paribus* contrast groups across `66 BPM` – `154 BPM`).

---

## 2. Pairwise Comparison & Bayesian / Bradley-Terry Update Model

For each of the 16 canonical dimensions, the engine maintains a `Beta(alpha, beta)` posterior (`alpha=1.5, beta=1.5` prior):
- `value` = `alpha / (alpha + beta)`
- `uncertainty` = `sqrt((alpha * beta) / (((alpha + beta)^2) * (alpha + beta + 1)))`
- `confidence` = `clamp(1 - (uncertainty / 0.25)^2, 0, 1)` (derived strictly from posterior variance and evidence count)

Pairwise preference likelihood follows Bradley-Terry:
`p(A > B) = sigmoid(scale * sum_d((mu_d - 0.5) * (f_A[d] - f_B[d])))`

### Supported Responses (`POST /assessment/compare`)
| Response | Posterior Effect | Counts / Idempotency |
|---|---|---|
| `prefer_a` / `prefer_b` | Salience-weighted Beta evidence favoring chosen clip's distinctive traits | Increments `comparisons_completed` |
| `like_both` | Positive evidence toward shared high traits | Increments `comparisons_completed` |
| `dislike_both` | Negative evidence away from shared high traits | Increments `comparisons_completed` |
| `cannot_decide` | Mean-invariant; tempers concentration slightly and flags ambiguous dimensions | Increments `comparisons_completed` |
| `skip` | **Zero posterior shift, zero dislike penalty** | Increments `skipped_count` only |
| `is_replay=true` | **Strictly idempotent** (logs event without mutating beliefs) | Does not increment `comparisons_completed` |

---

## 3. Dynamic Pair Selection & Adaptive Question Bank

### Pair Selection (`select_next_pair`)
- Scores candidate pairs `(clip_a, clip_b)` using:
  - Beta uncertainty weights on unresolved target dimensions
  - Bradley-Terry Fisher entropy `4 * p * (1 - p)`
  - *Ceteris paribus* L2 penalty (`0.65 * other_l2`) on unrelated dimensions so comparisons isolate 1–3 dimensions cleanly
  - Repetition penalty so clips aren't over-reused
- Returns `selection_reason` and `target_dimensions` rendered directly in `#pair-why-banner`.

### Adaptive Question Bank (`VALIDATED_QUESTION_BANK` — 32 Structured Questions)
- Conditional branching rules (no repeated `question_id`):
  - Instrumental listeners (`vocal_vs_instrumental < 0.42`) route into `inst_*` branches (acoustic vs electronic, atmospheric vs rhythmic, sparse vs complex) and avoid `vocal_*` branches.
  - Vocal listeners (`vocal_vs_instrumental > 0.58`) route into `vocal_*` branches (texture, lyrical depth, language openness, vocal density).
- Contradiction resolution probes (`probe_contra_*`) trigger whenever stated preferences diverge from observed audio choices or trait tensions emerge (e.g., `contra_stated_acoustic_vs_electronic`, `contra_energy_tempo`, `contra_instrumentation_density`).
- Context-splitting options (`context_tag`) on `context_probe` and `contradiction_probe` questions route into `context_evidence` (`focus_study`, `exercise_high_energy`, `late_night_unwind`, `commute_social`) rather than diluting global dimensions.
- `POST /assessment/back` uses a state snapshot stack (`history_stack`) restoring both `processed_interaction_ids` and `preserved_answer`.

---

## 4. Confidence-Based Stopping (`AssessmentConfig`)

| Parameter | Default | Role |
|---|---|---|
| `min_comparisons` | `8` | Floor before automatic early stop |
| `normal_min` / `normal_max` | `12` / `20` | Expected adaptive range displayed honestly in UI |
| `max_comparisons` | `30` | Hard cap preventing fatigue |
| `confidence_threshold` | `0.70` | Mean confidence target for early stop |
| `max_uncertainty` | `0.145` | Max per-dimension uncertainty target |

Stops with explicit `stop_reason`: `early_confidence_reached`, `max_comparisons_reached`, `user_finished` (`force_complete=true`), `continue_uncertain_dimensions`, or `continue_resolve_contradiction`.
