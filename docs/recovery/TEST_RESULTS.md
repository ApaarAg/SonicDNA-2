# SonicDNA-2 — M7 Verification & Test Results

**Code State:** `recovery/integration` (`0252eb9` + M7 QA test updates)  
**Python Environment:** `C:\Users\apaar\.gemini\antigravity\brain\e29ba54d-4513-4a5a-8bac-c881c4c208d9\scratch\audit_venv\Scripts\python.exe` (Python `3.14.10`, `pytest 8.4.2`)  
**Live Server:** `uvicorn main:app --host 127.0.0.1 --port 8000` (`DISABLE_EMAIL_SCHEDULER=1`)

---

## 1. Automated Backend, Security, Catalog & Evaluation Suites

```powershell
Set-Location backend
& $py -m pytest -q --ignore=test_live_e2e_suite.py
```
- **Result:** **150 passed, 0 failed** (54 warnings) in **35.47s** (exit code `0`)
  - Includes all 144 M0–M6 tests + 6 new tests in `backend/test_m7_security_and_catalog.py` (secondary router auth/IDOR, `POST /feedback/events` raw-token non-leak, `token_security.py` Groq decoupling, `SONICDNA_REQUIRE_POSTGRES=1` guard, 260-track catalog integrity, continuous personalization dedup/context/skip neutrality).

## 2. Live HTTP E2E Suite (`http://127.0.0.1:8000`)

```powershell
& $py -m pytest -v test_live_e2e_suite.py
```
- **Result:** **4 passed, 0 failed** (1 warning) in **1.36s**.

## 3. Reproducible M7 Evaluation Benchmark (`run_m7_benchmark.py --k 10`)

- **Command:** `python run_m7_benchmark.py --k 10 --output ..\docs\product\m7_benchmark_results.json`
- **`baseline_popularity`:** P@10 `0.0950`, R@10 `0.0380`, NDCG@10 `0.0603`, ILD_G `0.191`, Cov `0.3192`, NegV% `0.31%`, CtxRel `0.8271`
- **`m6_v1`:** P@10 `0.5300`, R@10 `0.2120`, NDCG@10 `0.3646`, ILD_G `0.353`, Cov `0.5885`, NegV% `0.00%`, CtxRel `0.8765`
- **`m7_v2`:** P@10 **`0.5450`**, R@10 **`0.2180`**, NDCG@10 **`0.3882`**, ILD_G **`0.353`**, Cov `0.5692`, Dup% **`0.00%`**, NegV% **`0.00%`**, Gini **`0.000`**, CtxRel **`0.8937`**

## 4. Static, Syntax & Docker Config Checks

- **`node --check`:** `PASS frontend/login.html (2 scripts)`, `PASS frontend/index.html (22 scripts)`
- **FastAPI Route Uniqueness:** `DUPS: {}`
- **`docker compose config --quiet`:** exit code **`0`**
- **`docker info`:** exit code `1` (Docker Desktop daemon `dockerDesktopLinuxEngine` not running locally; live `docker build` deferred to CI/host with running daemon).

## 5. Live Chrome Browser Verification Status

- Chrome DevTools MCP (`list_pages`) timed out waiting for the **"Allow remote debugging?"** confirmation dialog in Chrome (`context deadline exceeded`). Browser visual re-verification of the M7 `390px` `#sonic-16d-panel` slider fix is pending user approval of that dialog (prior M6 Chrome E2E verification passed cleanly with 0 console/HTTP errors).
