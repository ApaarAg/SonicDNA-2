# SonicDNA-2 M7 — Recommendation Benchmark Report

**Reproducible Command:**
```powershell
Set-Location backend
python run_m7_benchmark.py --k 10 --output ..\docs\product\m7_benchmark_results.json
```
**Raw Versioned Results:** [m7_benchmark_results.json](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/docs/product/m7_benchmark_results.json)  
**Environment:** Isolated in-memory SQLite DB, **20 distinct synthetic listener profiles**, **260-track catalog**, **`K=10`**, `use_cache=False`.

---

## Measured A/B/C Results (`K = 10`)

| Strategy | P@10 | R@10 | NDCG@10 | ILD_A | ILD_G | Coverage | Novelty | Dup% | NegV% | Artist Gini | HHI | MaxSh | CtxRel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline_popularity` | `0.0950` | `0.0380` | `0.0603` | `0.919` | `0.191` | `0.3192` | `0.169` | `0.00%` | `0.31%` | `0.069` | `0.075` | `0.116` | `0.8271` |
| `m6_v1` | `0.5300` | `0.2120` | `0.3646` | `1.000` | `0.353` | `0.5885` | `0.419` | `0.00%` | `0.00%` | `0.000` | `0.062` | `0.062` | `0.8765` |
| **`m7_v2`** | **`0.5450`** | **`0.2180`** | **`0.3882`** | **`1.000`** | **`0.353`** | `0.5692` | `0.412` | **`0.00%`** | **`0.00%`** | **`0.000`** | **`0.062`** | **`0.062`** | **`0.8937`** |

### Delta Analysis
- **`m7_v2` vs `m6_v1`:** P@10 **`+0.0150`**, R@10 **`+0.0060`**, NDCG@10 **`+0.0236`**, Context Relevance **`+0.0172`**; zero duplicates (`0.00%`), zero negative preference violations (`0.00%`), zero artist concentration skew (`Gini=0.000`). Slight trade-off: catalog coverage `0.5692` vs `0.5885` (`-0.0193`) and novelty `0.412` vs `0.419` as confidence-aware scoring prioritizes stronger relevance.
- **`m7_v2` vs `baseline_popularity`:** P@10 **`+0.4500`**, R@10 **`+0.1800`**, NDCG@10 **`+0.3279`**, Genre Diversity ILD_G **`+0.162`**, Context Relevance **`+0.0666`**.

*Note: These are controlled synthetic-listener measurements on the 260-track catalog. No superiority claim is made over Spotify or other commercial services without independent controlled human-listener studies.*
