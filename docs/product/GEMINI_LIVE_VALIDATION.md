# SonicDNA-2 M8 — Gemini Live vs Mocked Validation

**Environment Check:** `GEMINI_API_KEY = UNSET` in local environment during M8 execution.

| Validation Mode | Status | Evidence |
|---|---|---|
| **Mocked Provider Verification** | **PASS** | `test_gemini_adapter_validation_retries_logging_compliance_and_fallback` verifies Pydantic `model_validate`, HTTP `429` exponential backoff retry, timeout handling, privacy-safe `UsageLogEntry` (no prompt/secret text), Spotify payload blocking (`ValueError`), and deterministic offline fallback. |
| **Graceful Fallback Without Key** | **PASS** | All `179` pytest tests, `4` live E2E tests, and live `/assessment/complete` + `/recommendations/generate` operate cleanly with `GEMINI_API_KEY=UNSET`. |
| **Live Gemini API Verification** | **BLOCKED (Env-Gated)** | `GEMINI_API_KEY` is not set in the local environment; live connectivity, real quota rate-limit behavior, and real token usage remain unverified until configured in deployment secrets. |
