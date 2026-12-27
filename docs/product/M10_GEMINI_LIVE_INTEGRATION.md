# SonicDNA-2 — M10 Gemini Provider & Natural-Language Integration

**Modules:** [backend/gemini_adapter.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/gemini_adapter.py), [backend/gemini_service.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/gemini_service.py), [backend/nl_discovery.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/nl_discovery.py)

---

## 1. Provider Configuration & Hardening

- **Sole AI Provider:** Google Gemini (`google.genai` SDK), configured strictly via environment variables `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and `GEMINI_MODEL` (default `gemini-2.5-flash`), plus `GEMINI_TIMEOUT_SECONDS` and `GEMINI_MAX_RETRIES`. Groq/OpenRouter remain disabled legacy variables.
- **Health & Status (`GET /ai/gemini/status`):** Returns `{provider, configured, sdk_available, model, auth_status, last_error_code}` with `Cache-Control: no-store`. Never exposes API keys or prompts.
- **Error Handling & Retry Behavior (verified via [test_m10_gemini_and_nl.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/test_m10_gemini_and_nl.py)):**
  - **Missing Key:** `configured = false`, `auth_status = "unconfigured"`, deterministic fallback responses returned seamlessly (`test_unconfigured_adapter_reports_honest_status_and_fallbacks`).
  - **Invalid / Unauthorized Key (`401`, `403`, `API_KEY_INVALID`, `PERMISSION_DENIED`):** Fail-fast with **0** retry sleeps, `auth_status = "auth_error"`, sanitized `UsageLogEntry`, and zero secret substrings in logs or errors.
  - **Rate Limits (`429`) & Timeouts:** Retried with exponential backoff up to `max_retries`, enforced cleanly via `ThreadPoolExecutor` futures, then fall back deterministically (`"rate_limited"` / `"timeout"` telemetry recorded without raw user prompts).

---

## 2. Capabilities & Guardrails

In addition to M6–M9 capabilities (`explain_sonic_dna`, `rephrase_question`, `explain_recommendation`, `describe_characteristics`, `generate_discovery_narrative`), M10 implements:

1. **`parse_nl_music_request` (`NaturalLanguageMusicIntent`):** Converts natural-language requests into structured discovery constraints (`mood`, `activity`, `discovery_mode`, `energy_target`, `energy_progression`, `vocal_preference`, `familiarity_mode`, `genres`, `language`, `target_dimensions`, `duration_minutes`, `max_tracks`, `sanitized_focus`, `prompt_injection_detected`) with full deterministic keyword/texture fallback.
2. **`generate_playlist_metadata` (`PlaylistNarrativeResponse`):** Generates playlist `title`, `description`, `curator_note`, and `grounded_track_ids` validated strictly against input catalog track IDs (hallucinated track IDs are stripped).
3. **`explain_nl_recommendations`:** Concise narrative explaining how the selected verified tracks match the listener's query.
4. **Security Boundaries:**
   - **Spotify Isolation:** `assert_no_spotify_data` blocks any Spotify URIs/URLs/track histories, while allowing verified independent catalog provenances (`internet_archive_verified_cc`, `jamendo_licensed_cc`, `sonicdna_real_music_catalog_v1`, `sonicdna_real_music_catalog_extended_v2`, `sonicdna_original_catalog_v2`).
   - **Prompt Injection & Schema Defense:** Strips instruction-override attempts, XSS/script tags, URLs, and unknown dimension keys before/after model calls.

---

## 3. Live Connectivity Status (Honest Reporting)

- **Local Execution Environment:** `GEMINI_API_KEY` is **`UNSET`**.
- **Gated Live Test Result ([test_m10_gemini_live.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/test_m10_gemini_live.py)):** Executed via `pytest -rs`: **1 skipped** (`"GEMINI_API_KEY secret is not configured; live Gemini connectivity skipped honestly"`). Live Gemini connectivity was not exercised locally and is configured to run automatically in GitHub Actions once `secrets.GEMINI_API_KEY` is added.
