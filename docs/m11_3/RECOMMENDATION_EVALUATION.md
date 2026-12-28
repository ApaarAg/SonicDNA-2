# M11.3 Offline Recommendation Quality Evaluation

**Evaluation Script:** `backend/eval_m11_3_recs.py` (`run_m11_3_offline_evaluation`)
**Important Scope Notice:** `SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY` â€” All metrics below are computed over deterministic synthetic listener profiles (`4` profiles) and synthetic multi-provider candidate pools (`22` tracks), **not** real-user outcomes.

---

## 1. Controlled Comparison Results

| System | Precision@10 | NDCG@10 | Diversity | Novelty | Coverage | Duplicate Rate | Vocal/Inst Accuracy | Availability | Stability |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`m11_2_baseline`** | 0.9500 | 0.9618 | 0.8750 | 0.9500 | 0.6818 | 0.0500 | 0.7000 | 0.0000 | 1.0000 |
| **`ytmusic_only`** | 0.7222 | 0.9889 | 0.8889 | 1.0000 | 0.4091 | 0.0000 | 0.5278 | 0.7778 | 1.0000 |
| **`jamendo_only`** | 0.7500 | 0.9989 | 1.0000 | 0.9643 | 0.3182 | 0.0000 | 0.6071 | 1.0000 | 1.0000 |
| **`combined_discovery`** | 1.0000 | 0.9997 | 0.8625 | 0.9250 | 0.9091 | 0.0000 | 0.9000 | 0.9500 | 1.0000 |
| **`adaptive_routed_ensemble`** | **1.0000** | **1.0000** | 0.8802 | 0.9160 | **0.9091** | **0.0000** | **1.0000** | 0.9187 | **1.0000** |

---

## 2. Key Analytical Takeaways

1. **Single-Provider Limits:** `ytmusic_only` (`coverage: 0.4091`, `precision@10: 0.7222`) and `jamendo_only` (`coverage: 0.3182`, `precision@10: 0.7500`) each leave large blind spots in listener preference coverage.
2. **Ensemble Coverage & Deduplication:** Combining providers raises catalog coverage from `0.6818` (`m11_2_baseline`) to `0.9091`, while cross-provider identity matching eliminates the `0.0500` duplicate rate down to `0.0000`.
3. **5-Class Vocal/Instrumental Accuracy:** Adaptive routing + 5-class vocal intelligence lifts `vocal_instrumental_accuracy` from `0.7000` (`m11_2_baseline`) and `0.9000` (`combined_discovery`) to `1.0000` (`adaptive_routed_ensemble`).
4. **Source Independence:** Musical relevance scoring remains strictly provider-independent; availability differences (`1.0000` Jamendo direct stream vs `0.7778` YouTube embed) reflect honest playback eligibility rather than inflated relevance scores.
