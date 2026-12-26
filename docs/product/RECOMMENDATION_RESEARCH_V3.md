# SonicDNA-2 M8 — Recommendation Research & Multi-Seed Audit (`v3`)

**Audit Script:** `backend/run_m8_benchmark.py`  
**Raw Report:** [m8_benchmark_results.json](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/docs/product/m8_benchmark_results.json)

---

## 1. Independent Audit of M7 Claims

1. **Why `ILD_A = 1.000` (and `Artist Gini = 0.000`):** Mechanically forced by `max_per_artist=1` over a 1-track-per-artist catalog (260 tracks / 260 unique artists; `1/16 = 0.0625`). It does not reflect emergent ranking diversity.
2. **Why `ILD_G` stayed `0.353`:** `_resolve_track_genre()` collapses **79** raw catalog subgenres into **15** canonical buckets (`ratio = 0.1899`), evaluated over all 16 returned tracks rather than `K=10`, while `m7_v2` caps `subgenre <= 2` rather than canonical `genre`.
3. **M7 Leakage & Circularity:** 16/20 M7 profiles had `MAE < 0.02` between `observed_16d` and `true_16d`, and `_CANONICAL_CONTEXT_PRIORS` matched `_EVAL_CONTEXT_TARGETS` exactly.
4. **Overconfidence in Raw `match_score`:** Mapping linearly to `[64, 99]` produced `mean_pred = 0.9413` against a holdout relevance base rate of `0.3900` (`Brier = 0.5313`, `ECE = 0.5513`).

---

## 2. Multi-Seed Benchmark (`5` Seeds × `20` Noisy Listeners, `K = 10`)

Independent noisy `observed_16d` (`sigma ∈ [0.10, 0.22]`) + non-linear holdout relevance (LogNormal salience, Gaussian RBF affinity, pairwise interactions, perturbed context targets, `N(0, 0.045)` taste noise):

| Strategy | P@10 (±95% CI) | R@10 (±95% CI) | NDCG@10 (±95% CI) | ILD_A | ILD_G | ILD_16D | Cov | Nov | Brier | ECE | CtxRel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline_popularity` | `0.0970±0.010` | `0.0388±0.004` | `0.0513±0.004` | `0.919` | `0.191` | `0.1547` | `0.3192` | `0.169` | `0.8607` | `0.8776` | `0.8271` |
| `m6_v1` | `0.3640±0.014` | `0.1456±0.006` | `0.2291±0.007` | `1.000` | `0.350` | `0.1682` | `0.6008` | `0.418` | `0.5580` | `0.5794` | `0.8759` |
| `m7_v2` | `0.3900±0.025` | `0.1560±0.010` | `0.2494±0.027` | `1.000` | `0.352` | `0.1695` | `0.5731` | `0.411` | `0.5313` | `0.5513` | `0.8932` |
| `m8_v3_candidate` | `0.4330±0.021` | `0.1732±0.008` | `0.2705±0.012` | `1.000` | `0.385` | `0.1604` | `0.6277` | `0.436` | `0.2631` | `0.1396` | `0.9084` |

### Trade-offs & Honest Limits
- Under realistic noise, `m7_v2` P@10 drops from `0.5450` (M7 noiseless) to **`0.3900 ± 0.025`**.
- `m8_v3_candidate` improves P@10 (`+0.0430`), NDCG@10 (`+0.0211`), `ILD_G` (`+0.033`), Coverage (`+0.0546`), Brier (`-0.2682`), and ECE (`-0.4117`) vs `m7_v2`, at the cost of lower cross-slate Pearson `r` (`0.0890` vs `0.2435`) and slightly lower pairwise `ILD_16D` (`0.1604` vs `0.1695`).
- Zero superiority claim is made over Spotify or any commercial service.
