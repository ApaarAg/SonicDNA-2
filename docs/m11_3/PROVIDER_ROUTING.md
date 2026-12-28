# M11.3 Adaptive Provider Routing & Cross-Provider Normalization

**Module:** `backend/music_providers.py`
**Primary Symbols:** `AdaptiveQueryRouter`, `get_default_router()`, `ProviderHealthTracker`, `detect_recording_version()`, `normalize_recording_identity()`, `classify_vocal_status()`

---

## 1. Adaptive Query Router (`AdaptiveQueryRouter`)

1. **Intent Classification (`classify_query_intent`):**
   - Classifies incoming queries into 8 intents: `mainstream_artist`, `independent`, `instrumental`, `regional_indian`, `exact_track`, `similar_track`, `mood`, and `general`.
2. **Provider Selection by Intent:**
   - Queries are routed selectively to `ytmusic_discovery` (primary), `jamendo` (when configured, especially for `independent`, `instrumental`, `mood`, `exact_track`, `regional_indian`, `general`), and `local_catalog` (verified playable local recordings) rather than blindly fanning out every request to every provider.
3. **Bounded Query Expansion (`expand_query`):**
   - Expands `regional_indian`, `mood`, and `instrumental` queries with bounded domain-relevant variants while capping total expansions to protect external rate limits.
4. **Resilience & Isolation:**
   - **Parallel Execution (`ThreadPoolExecutor`):** Providers execute concurrently with independent per-provider timeouts (`timeout_sec`), so a slow or failing provider never blocks others.
   - **Circuit Breakers (`ProviderHealthTracker`):** Tracks `closed` / `open` / `half_open` states, consecutive failures, average latency, and redacted `last_error` strings.
   - **Bounded Public TTL Cache:** Caches public catalog search responses by `(query, filters, limit, offset)` â€” never caches per-user private data.
   - **Bounded Retries & HTTP 429 Backoff:** Handles transient failures and Jamendo rate limits without aggressive retry loops against unofficial endpoints.

---

## 2. Version-Aware Cross-Provider Identity & Deduplication

- **`detect_recording_version(title, album, tags)`** classifies tracks into: `original`, `remaster`, `remix`, `live`, `acoustic`, `instrumental`, or `cover`.
- **`normalize_recording_identity(artist, title, version, duration_sec)`** ensures:
  - Identical recordings discovered across multiple providers (e.g., `local_catalog`, `jamendo`, `ytmusic_discovery`) deduplicate cleanly, preferring higher-playability local/licensed sources.
  - Distinct versions of the same composition (e.g., *Original* vs *Live* vs *Acoustic* vs *Remix*) are **never** merged together.

---

## 3. 5-Class Vocal & Instrumental Intelligence

- **`classify_vocal_status(...)`** returns `{"vocal_status", "vocal_confidence", "evidence"}` across:
  - `vocal`
  - `instrumental`
  - `minimal_vocal`
  - `mixed`
  - `unknown`
- **Invariant:** `unknown` tracks are **never** defaulted to `instrumental`.
