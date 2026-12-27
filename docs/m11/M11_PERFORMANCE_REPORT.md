# M11 Performance & Reliability Report

**Runtime Environment:** Windows Local Server (`http://127.0.0.1:8000`, FastAPI + Uvicorn + SQLite WAL/FKs)

---

## 1. Benchmark Summary (Post-M11 Stat-Keyed Cache Patch)
Measured via `m11_post_perf.py` (`8` sequential requests per endpoint + `10`-user concurrent thread pool + `tracemalloc` peak memory profiling):

| Endpoint | Min (ms) | P50 (ms) | P95 (ms) | Max (ms) | Status Codes |
|---|---:|---:|---:|---:|---|
| `GET /health` | 8.35 | **8.93** | 11.99 | 11.99 | `200` (8/8) |
| `GET /catalog/real` | 87.93 | **94.08** | 751.12 | 751.12 | `200` (8/8) |
| `POST /playback/resolve` | 16.57 | **25.10** | 35.16 | 35.16 | `200` (8/8) |
| `POST /recommendations/nl` (fallback mode) | 426.81 | **554.83** | 714.96 | 714.96 | `200` (8/8) |
| `POST /playlists/generate-from-prompt` | 588.40 | **929.88** | 1126.90 | 1126.90 | `200` (8/8) |
| `GET /auth/export` | 23.26 | **27.06** | 50.01 | 50.01 | `200` (8/8) |

---

## 2. Primary Performance Optimization Delivered in M11
- **Problem:** `backend/real_catalog.py` re-read, JSON-parsed, and re-validated all 534 catalog records from disk on every `/catalog/real`, recommendation, and playlist call (`~196.4 ms` per `load_real_catalog` call; `GET /catalog/real` P50 `665.25 ms`).
- **Fix:** Added a process-safe stat-keyed cache (`(resolved_path, st_mtime_ns, st_size)`) with `deepcopy` isolation and explicit cache invalidation on `save_real_catalog()`.
- **Measured Impact:**
  - Direct `load_real_catalog()` call dropped from **`196.4 ms` -> `27.0 ms`**.
  - `GET /catalog/real` P50 latency improved from **`665.25 ms` -> `94.08 ms`** (~7.1× speedup), with cold cache warm-up visible in P95 (`751.12 ms`).
  - Regression test `test_p1_real_catalog_stat_cache_and_invalidation` proves cache hit behavior, mutation isolation, and invalidation on save.

---

## 3. Concurrency, Memory & Rate-Limiting Reliability
- **10-User Concurrent Stress Run:** `10/10` parallel end-to-end user flows succeeded cleanly (`concurrent_wall_ms: 23329.75 ms`).
- **Python Heap Allocation (`tracemalloc`):** Current `10.66 MB`, peak **`40.05 MB`**.
- **Resource Protection:**
  - Added per-user cooldown (`429` + `Retry-After`) on expensive `GET /social/neighbors/{user_id}?recompute=true`.
  - Added per-IP sliding-window rate limits (`SONICDNA_AUTH_RATE_LIMIT_RPM`, `SONICDNA_NL_RATE_LIMIT_RPM`) on `/auth/*`, `/auth/reset-request`, and `/recommendations/nl`.
  - Graceful fallback verified when `GEMINI_API_KEY` or `SPOTIFY_CLIENT_ID` are absent (deterministic ranking and playlist generation remain fully operational).
