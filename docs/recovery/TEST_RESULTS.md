# SonicDNA-2 — M8 Verification & Test Results

**Branch:** `recovery/integration` (`224978e` + `main.py` validation/bounds patch)  
**Python Environment:** `C:\Users\apaar\.gemini\antigravity\brain\e29ba54d-4513-4a5a-8bac-c881c4c208d9\scratch\audit_venv\Scripts\python.exe` (Python `3.14.10`, `pytest 8.4.2`)  
**Live Server:** `uvicorn main:app --host 127.0.0.1 --port 8000` (`DISABLE_EMAIL_SCHEDULER=1`)

---

## 1. Automated Backend, Security, Catalog, Audio & Listener Validation Suites

- **`pytest -q --ignore=test_live_e2e_suite.py`:** **179 passed, 0 failed, 0 xfailed** (54 warnings) in **38.42s** (exit code `0`)
  - Includes `test_m8_listener_validation.py` (`6`), `test_m8_catalog_and_audio.py` (`8`), `test_m8_security_and_defects.py` (`15`, all `xfail`s resolved by `ProfileCorrectPayload` bounds fix), plus all 150 M0–M7 tests.
- **`pytest -v test_live_e2e_suite.py` (`http://127.0.0.1:8000`):** **4 passed, 0 failed** in **1.15s**.
- **Live Endpoint Check:** `GET http://127.0.0.1:8000/validation/summary` -> HTTP **`200`**, `status: "awaiting_real_participants"`, `participant_count: 0`.
- **Route Uniqueness:** `DUPS: {}`.
- **Inline JS Syntax (`node --check`):** `PASS frontend/login.html (2 scripts)`, `PASS frontend/index.html (22 scripts)`.
- **Compose Config:** `docker compose config --quiet` -> exit code **`0`**.

## 2. Reproducible Audits & Benchmarks

- **`run_m8_benchmark.py` (5 seeds × 20 noisy listeners, `K=10`):**
  - `baseline_popularity`: P@10 `0.0970±0.010`, NDCG@10 `0.0513±0.004`, Brier `0.8607`, ECE `0.8776`
  - `m6_v1`: P@10 `0.3640±0.014`, NDCG@10 `0.2291±0.007`, Brier `0.5580`, ECE `0.5794`
  - `m7_v2`: P@10 `0.3900±0.025`, NDCG@10 `0.2494±0.027`, Brier `0.5313`, ECE `0.5513`
  - `m8_v3_candidate`: P@10 `0.4330±0.021`, NDCG@10 `0.2705±0.012`, Brier `0.2631`, ECE `0.1396`
- **`audit_catalog_truth.py`:** `260` audited, `0` duplicates, `0` schema errors, `0` verified real playable recordings (`260` illustrative curated metadata entries referencing 16 identical silent dummy MP3s `cd0f7e9949f84e1f`).
- **`audit_audio_intelligence.py`:** `24/24` WAV stems pass DSP bounds (`10.0±0.05s`, `-16.0 dBFS`, `24/24` unique SHA-256); `3/12` clean contrast isolation, `9/12` multi-dim confounding.

## 3. External / Environment-Gated Checks

- **Live Gemini API:** `GEMINI_API_KEY=UNSET` (mocked tests pass; live API unverified).
- **Docker Build:** Docker Desktop daemon offline locally (`docker compose config` passed).
- **Live Chrome DevTools Re-Check:** Timed out awaiting Chrome's `"Allow remote debugging?"` prompt (`context deadline exceeded`).
