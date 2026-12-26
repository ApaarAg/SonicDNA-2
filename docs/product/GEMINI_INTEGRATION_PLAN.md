# SonicDNA-2 M6 — Gemini Integration Plan & Provider Architecture

**Implementation:** `backend/gemini_adapter.py`, `backend/gemini_service.py`  
**Verification:** `test_gemini_adapter_validation_retries_logging_compliance_and_fallback` (`backend/test_m6_adaptive_listeners.py`)

---

## 1. Provider Abstraction (`GeminiProviderAdapter`)

Gemini (`google.genai`) is the sole intended AI provider for M6 — **Groq is not used as a replacement provider**.

| Setting / Capability | Implementation |
|---|---|
| `GEMINI_API_KEY` (fallback `GOOGLE_API_KEY`) | Environment-configured; never logged or committed; app runs deterministically when unset |
| `GEMINI_MODEL` | Default `"gemini-2.5-flash"` |
| `GEMINI_TIMEOUT_SECONDS` | Default `12.0` (`HttpOptions` + `ThreadPoolExecutor` timeout) |
| `GEMINI_MAX_RETRIES` | Default `2` with exponential backoff on HTTP `429`, `5xx`, timeouts, and connection errors |
| Structured Output Validation | Pydantic `model_validate` on every typed response schema |
| Privacy-Safe Usage Logging | `UsageLogEntry` (`timestamp`, `task`, `model`, `prompt_tokens`, `output_tokens`, `latency_ms`, `status`) — strictly omits prompts, user reflections, and API keys |
| Spotify Boundary Guard | `assert_no_spotify_data` & `sanitize_ai_payload` reject any Spotify URIs/URLs/keys/profiles before any call |

---

## 2. Five Approved M6 Gemini Capabilities (Zero Mathematical Scoring)

1. **`explain_sonic_dna(profile_v2_summary)`** -> `SonicDnaExplanationResponse` (`dimension_highlights`, `grounded_traits`)
2. **`rephrase_question(base_question, target_dimensions, listener_context)`** -> `RephrasedQuestionResponse` (strictly validated against `APPROVED_DIMENSIONS` and `APPROVED_REPHRASE_TEMPLATES`; rejects hallucinated dimensions)
3. **`explain_recommendation(track_meta, profile_summary, rank_factors)`** -> `RecommendationExplanationResponse` (grounded in actual candidate features and ranking factors)
4. **`describe_characteristics(characteristics_dict)`** -> `CharacteristicsDescriptionResponse`
5. **`generate_discovery_narrative(profile_summary, mode, region)`** -> `DiscoveryNarrativeResponse`

Deterministic offline fallbacks execute cleanly whenever `GEMINI_API_KEY` is absent or an API call fails. All scoring, Bayesian updates, stopping criteria, contradiction detection, and recommendation ranking remain 100% deterministic in Python/NumPy.

---

## 3. Activation Checklist (When Owner Configures Key)

1. Set `GEMINI_API_KEY` (and optional `GEMINI_MODEL`) in deployment environment secrets — never paste keys into chat or commit `.env`.
2. Smoke-test all 5 typed methods against live Gemini quota and confirm `UsageLogEntry` records contain zero PII/prompts.
3. Monitor rate-limit (`429`) and latency telemetry to tune `GEMINI_TIMEOUT_SECONDS` and `GEMINI_MAX_RETRIES`.
