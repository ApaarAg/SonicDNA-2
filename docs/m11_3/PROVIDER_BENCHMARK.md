# M11.3 Live 150-Query Multi-Provider Benchmark Report

**Benchmark Script:** `scratch/m11_3_benchmark.py`
**Raw Results Artifact:** `scratch/m11_3_benchmark.json`
**Execution Engine:** `music_providers.get_default_router()` (`AdaptiveQueryRouter` running live `local_catalog` + `ytmusic_discovery`, with `youtube_embed` official oEmbed verification)
**Jamendo Note:** `JAMENDO_CLIENT_ID` is configured in GitHub Actions repository secrets and verified live in the CI `jamendo-live-integration` job (`backend/test_m11_3_jamendo_live.py`), not stored in the local workstation environment.

---

## 1. Aggregate Live Results (150 Queries Ã— 12 Categories)

| Metric | Measured Value |
|---|---:|
| Total queries executed | 150 |
| Succeeded queries | 150 (`100.0%` / `1.0`) |
| Total items returned | 2,228 |
| Unique tracks | 2,139 |
| Cross-query duplicates | 89 (`4.0%`) |
| Metadata completeness rate | 100.0% (`1.0`) |
| Embed or playable candidate rate | 98.52% (`0.9852`) |
| Official YouTube `oEmbed` sample verified | 25 / 25 (`100.0%`) |
| Router P50 latency | 701.84 ms |
| Router P95 latency | 1,492.33 ms |

### Vocal & Instrumental Classification Distribution (5-Class Model)
- `vocal`: `131`
- `instrumental`: `174`
- `minimal_vocal`: `2`
- `mixed`: `1`
- `unknown`: `1,920` (confirming `unknown` tracks are never misclassified as `instrumental`)

### Provider Health Snapshot Post-Benchmark
- `local_catalog`: `150` successes, `0` failures, `circuit_state: closed`, `avg_latency_ms: 35.19 ms`
- `ytmusic_discovery`: `150` successes, `0` failures, `circuit_state: closed`, `avg_latency_ms: 835.81 ms`

---

## 2. Per-Category Breakdown

| Category | Queries | Succeeded | Items Returned | Unique Tracks | P50 Latency (ms) |
|---|---:|---:|---:|---:|---:|
| `mainstream_international` | 13 | 13 | 189 | 189 | 794.06 |
| `indian_artists` | 13 | 13 | 192 | 191 | 799.75 |
| `hindi_music` | 13 | 13 | 194 | 183 | 858.58 |
| `regional_indian` | 13 | 13 | 195 | 192 | 638.17 |
| `classical` | 13 | 13 | 193 | 181 | 692.94 |
| `instrumental` | 13 | 13 | 194 | 192 | 665.00 |
| `electronic` | 12 | 12 | 178 | 169 | 621.70 |
| `independent` | 12 | 12 | 179 | 179 | 738.47 |
| `live_performances` | 12 | 12 | 178 | 176 | 835.03 |
| `remixes` | 12 | 12 | 179 | 177 | 734.44 |
| `similar_tracks` | 12 | 12 | 178 | 178 | 643.62 |
| `mood_discovery` | 12 | 12 | 179 | 178 | 968.62 |
