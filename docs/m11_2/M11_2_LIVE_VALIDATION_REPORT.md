# M11.2 Live Validation Report (100-Query Benchmark, oEmbed & Jamendo Probe)

**Execution Script:** `scratch/m11_2_live_eval.py`  
**Raw Results Artifact:** `scratch/m11_2_live_eval.json`  
**Library Tested:** `ytmusicapi 1.12.5` (live unauthenticated API calls against YouTube Music web client + official `https://www.youtube.com/oembed` + Jamendo API v3)  
**Policy:** 100% live network measurements; zero fabricated metrics.

---

## 1. 100-Query `ytmusicapi` Discovery Benchmark

| Metric | Measured Value |
|---|---:|
| Total queries executed | 100 |
| Successful queries | 100 |
| Search success rate | 100.0% (`1.0`) |
| Failed queries | 0 (`[]`) |
| Total items returned | 2,325 |
| Unique `videoId`s | 2,183 |
| Duplicate items across queries | 142 (`6.11%` / `0.0611`) |
| Metadata completeness rate | 98.71% (`0.9871`) |
| Latency P50 | 547.64 ms |
| Latency P95 | 894.69 ms |
| Latency Mean | 615.19 ms |
| Vocal heuristic share | 82.62% (`0.8262`) |
| Instrumental heuristic share | 17.38% (`0.1738`) |

### Per-Category Breakdown (10 queries each)

| Category | Queries | Succeeded | Items Returned | Unique `videoId`s |
|---|---:|---:|---:|---:|
| `mainstream_international` | 10 | 10 | 200 | 200 |
| `indian_artists` | 10 | 10 | 200 | 198 |
| `hindi_music` | 10 | 10 | 268 | 228 |
| `regional_indian` | 10 | 10 | 259 | 257 |
| `instrumental` | 10 | 10 | 233 | 231 |
| `classical` | 10 | 10 | 220 | 219 |
| `electronic` | 10 | 10 | 228 | 223 |
| `independent` | 10 | 10 | 272 | 266 |
| `remixes_and_live` | 10 | 10 | 226 | 223 |
| `similar_tracks` | 10 | 10 | 219 | 218 |

### Additional `ytmusicapi` Endpoints Verified Live
- `get_charts(country="IN")`: `ok: true` (`261.27 ms`)
- `get_mood_categories()`: `ok: true` (`156.64 ms`)
- `get_watch_playlist(videoId=...)`: `ok: true` (`702.39 ms`, keys: `tracks`, `playlistId`, `lyrics`, `related`)

---

## 2. Official YouTube `oEmbed` Verification (`youtube-nocookie.com` Embed Eligibility)

- **Endpoint:** `https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={videoId}&format=json`
- **Sampled `videoId`s from live search results:** 25
- **HTTP 200 Embeddable:** 25 / 25 (`100.0%` / `1.0`)
- **Failed:** 0

---

## 3. Jamendo API v3 Live Probe

- **Probed queries (`client_id=709fa152`):** `ambient`, `indie folk`, `electronic`, `piano`, `vocal`
- **Results:**
  - `ambient`: HTTP `200`, `count: 0`, `1041.82 ms`
  - `indie folk`: HTTP `200`, `count: 0`, `737.40 ms`
  - `electronic`: HTTP `200`, `count: 0`, `835.26 ms`
  - `piano`: HTTP `200`, `count: 0`, `689.95 ms`
  - `vocal`: HTTP `200`, `count: 0`, `624.50 ms`
- **Conclusion:** Jamendo requires an application-specific `JAMENDO_CLIENT_ID` and imposes a 35,000 requests/month non-commercial quota. The `JamendoProvider` adapter is implemented cleanly and gated behind `JAMENDO_CLIENT_ID` environment configuration so it stays disabled unless explicitly configured by the operator.
