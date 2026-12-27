# M11 Recommendation Intelligence & Evaluation Report

**Modules Audited:** `backend/recommendations.py`, `backend/playlist_generator.py`, `backend/evaluation.py`, `backend/run_m8_benchmark.py`

---

## 1. Distinction Between Evidence Categories
SonicDNA-2 explicitly separates three evaluation layers without overclaiming commercial parity:
1. **Synthetic Multi-Seed Benchmark (`run_m8_benchmark`):** Algorithmic diagnostic over `5` random seeds (`[42, 101, 202, 303, 404]`) × `20` synthetic listener profiles (`100` profile evaluations per strategy) on the local 260-track catalog, with independent non-linear RBF utility and LogNormal dimension salience weights.
2. **Real-Catalog Functional Validation (`534` Verified Playable Tracks):** Empirical checks across all 5 discovery modes (`comfort`, `adjacent_discovery`, `cultural_exploration`, `experimental_discovery`, `mood_discovery`), dislike exclusion (`_is_disliked`), duplicate avoidance, and strict real-only catalog enforcement (`strict_real_only=True`).
3. **Human Listener Validation (`/validation/`):** Infrastructure ready; real human ratings remain pending until participant recruitment (`0` human subjects fabricated).

---

## 2. Multi-Seed Synthetic Benchmark Results (`m8_v1`, K=10, 5 Seeds)

| Strategy | Precision@10 (Mean ± SD) | 95% CI | Recall@10 | NDCG@10 | Context Relevance | Brier Score (Cal.) | Neg Pref Viol Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline_popularity` | `0.0970 ± 0.0115` | `±0.0101` | `0.0388` | `0.0513` | `0.8271` | `0.8607` | `0.0031` |
| `m6_v1` | `0.1590 ± 0.0160` | `±0.0140` | `0.0636` | `0.0631` | `0.8594` | `0.7576` | `0.0000` |
| `m7_v2` | `0.1580 ± 0.0110` | `±0.0096` | `0.0632` | `0.0680` | `0.8834` | `0.7516` | `0.0000` |
| `m8_v3_candidate` | **`0.4230 ± 0.0192`** | `±0.0169` | **`0.1692`** | **`0.2631`** | **`0.9101`** | **`0.2650`** | `0.0000` |

### Key Benchmark Audit Observations Preserved Honestly
- `m8_v3_candidate` removes circularity present in earlier M7 checks and shows improved offline calibration (`Brier: 0.2650`, `ECE 10-bin: 0.1496`) and lower non-catalog candidate bleed (`0.0906` vs `0.6981` in `m6_v1` and `0.7056` in `m7_v2`).
- Earlier M7 diagnostics flagged that `16/20` M7 profiles had `MAE < 0.02` between observed and ground-truth 16D preferences and that `_CANONICAL_CONTEXT_PRIORS` matched `_EVAL_CONTEXT_TARGETS`; `m8_v1` decouples observation noise (`sigma in [0.10, 0.22]`) and perturbs context evaluation targets.
- `ILD_A = 1.000` and `Artist Gini = 0.000` across `m6_v1` and `m7_v2` are mechanically guaranteed whenever `max_per_artist=1` operates on a 1-track-per-artist catalog (`260` tracks / `260` unique artists).

---

## 3. Five-Mode Divergence & Dislike Enforcement on 534 Verified Real Tracks
Querying `RecommendationService.generate(..., strict_real_only=True, limit=12)` across all 5 discovery modes on the 534-track real catalog returned `12` verified playable tracks per mode with distinct slates:
- `comfort` vs `adjacent_discovery`: Jaccard `0.000`
- `comfort` vs `cultural_exploration`: Jaccard `0.200`
- `adjacent_discovery` vs `cultural_exploration`: Jaccard `0.412`
- `cultural_exploration` vs `experimental_discovery`: Jaccard `0.043`
- `mood_discovery` vs all other modes above: Jaccard `0.000`
- **Negative Preference Enforcement:** Explicitly disliked tracks (`disliked_tracks`) and artists (`disliked_artists`) are filtered out prior to ranking, and explicit neutral `skip` signals do not register as dislikes.
- **M11 Integration Bug Fixed:** Fixed `PlaylistGenerator._m10_is_eligible_track` rejecting recommendation dicts that carry legacy `"spotify_uri": "sonicdna:track:<id>"`, unblocking `+ Add to Playlist` (`POST /playlists/{id}/tracks`) across NL discovery and all 5 recommendation modes.
