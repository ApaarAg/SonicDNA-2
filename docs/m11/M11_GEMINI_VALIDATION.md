# M11 Gemini Live Integration & Safety Validation

**Provider Adapter:** `backend/gemini_adapter.py` (`google.genai`)  
**Service Layer:** `backend/gemini_service.py`  
**Natural-Language Orchestration:** `backend/nl_discovery.py`  
**Configured CI Model:** `gemini-3.5-flash-lite` (via `${{ secrets.GEMINI_API_KEY }}`)

---

## 1. Pre-Flight Live Verification Results (GitHub Actions)
Two separate live GitHub Actions workflow runs against `GEMINI_API_KEY` executed `backend/test_m10_gemini_live.py` cleanly before M11 execution began:
- **Run 1 (`push`):** Workflow run `52116896393` — `gemini-live-integration`: **PASSED (`3 passed, 0 skipped`)**.
- **Run 2 (`workflow_dispatch`):** Workflow run `52117280388` — `gemini-live-integration`: **PASSED (`3 passed, 0 skipped`)**.
- **Model Resolution Verified:** Initial configured model `gemini-2.5-flash` returned HTTP `404 Not Found` from the upstream Google endpoint; the adapter's dynamic `client.models.list()` fallback resolved to **`gemini-3.5-flash-lite`** and completed live authenticated calls.
- **No-Key Fallback Offline Verification:** Without `GEMINI_API_KEY` set locally or in standard PR/push jobs (`backend-and-frontend`), `gemini-live-integration` skips cleanly without blocking CI, while deterministic NL discovery, prompt playlist generation, and ranking continue working via local rule/profile fallbacks.

---

## 2. Guardrails Verified in Code & Tests (`test_m10_gemini_and_nl.py`, `test_m10_nl_and_playlists_api.py`)
1. **Strict Spotify & Private-Data Exclusion:** `gemini_adapter.py` rejects any payload containing Spotify keys (`spotify_*`, `spotify_history`, etc.) before API transmission (`RuntimeError`), keeping Spotify data and Gemini isolated.
2. **Schema-Validated Structured Intent:** Untrusted natural-language prompts pass through `parse_nl_music_request()` -> validated `MusicIntentModel` (Pydantic canonical genres/moods/dimensions) with prompt-injection flagging (`prompt_injection_detected`) and untrusted instruction stripping.
3. **Deterministic Ranking Control:** Final tracks are scored, filtered, negative-preference pruned, and ranked deterministically by `RecommendationService` and `PlaylistGenerator` over the 534-track real catalog. Gemini explains only the returned verified tracks; it can never inject track IDs, artists, URLs, or numeric match scores.
4. **Error, Timeout & Secret Protection:** Retries/timeouts fail over cleanly to deterministic explanations; usage logs record sanitized token metrics only without API keys or raw PII/Spotify payloads.
5. **Runtime Deployment Configuration Note:** GitHub Actions repository secrets (`GEMINI_API_KEY`) do not automatically configure external hosting runtimes; deployment hosts must set `GEMINI_API_KEY` and `GEMINI_MODEL` independently via `.env` / platform secret manager (see `backend/.env.production.example`).
