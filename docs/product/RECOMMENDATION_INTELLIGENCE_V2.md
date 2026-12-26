# SonicDNA-2 M7 — Recommendation Intelligence V2

**Implementation:** `backend/recommendations.py` (`ranking_strategy="m7_v2"`)  
**Evaluation Laboratory:** `backend/evaluation.py`, `backend/run_m7_benchmark.py` (`docs/product/m7_benchmark_results.json`)

---

## 1. Eight-Stage Deterministic Ranking Pipeline

Every recommendation request runs through 8 separated, deterministic, unit-testable stages — **zero LLM numerical scoring and zero Spotify inputs**:

1. **`retrieve_candidates`**: Queries the 260-track `independent_catalog` + non-Spotify `PlaylistGenerator` regional pools + zero-seed `GeminiService.generate_candidates(..., [])`.
2. **`filter_eligibility`**: Separates `playable` vs `metadata_only` availability, applies region rules, and excludes already-served IDs.
3. **`score_preferences`**: Computes 16-dimensional Sonic DNA similarity weighted by **per-dimension posterior confidence**, blending **long-term Beta posteriors (`0.76`)** and **short-term EMA preferences (`0.24`)**.
4. **`adjust_context`**: Applies situation-specific overrides (`focus_study`, `exercise_high_energy`, `late_night_unwind`, `commute_social`) and unified mood targets (`calm`, `energetic`, `melancholic`, `happy`, `focused`, `romantic`, `dark`, `upbeat`) **after** feedback replay so context isn't wiped out.
5. **`adjust_novelty_and_uncertainty`**: Balances familiarity vs novelty per discovery mode and adds bounded **uncertainty-guided exploration** for dimensions with lower posterior confidence.
6. **`rerank_for_diversity`**: Enforces track deduplication, artist repetition caps, subgenre spread, and regional balance.
7. **`filter_negative_preferences`**: Strictly filters explicit `dislike` / `less_like_this` tracks and artists **even under exploration modes** (never penalizing `skip` or `replay`).
8. **`generate_explanations`**: Emits deterministic explanations grounded in matched 16D dimensions, BPM, genre, region, and mode (optionally phrased via `GeminiProviderAdapter.explain_recommendation`).

---

## 2. Discovery Modes

- **`comfort`**: High confidence-weighted alignment + familiarity stability.
- **`adjacent_discovery`**: Moderate novelty expanding neighboring genres/subgenres near dominant traits.
- **`cultural_exploration`**: Cross-region/language discovery weighted by `cultural_openness` and region override.
- **`experimental_discovery`**: Lifts legacy `0.20` exploration ceiling; targets high novelty & complexity scaled by `novelty_tolerance`.
- **`mood_discovery`**: Aligns tightly to unified mood targets.
