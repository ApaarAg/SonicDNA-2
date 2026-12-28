# M11.1 Demo & Guest Experience Removal Audit

**Files Modified:** `frontend/login.html`, `frontend/index.html`, `backend/main.py`, `backend/test_live_e2e_suite.py`, `backend/test_m11_1_frontend_contracts.py`

---

## 1. Public-Facing Removals Verified
1. **`frontend/login.html`:**
   - Removed `#demo-btn` ("Try Demo Profile"), `#guest-btn` ("Enter as Guest"), `#guest-elevate-note`, `?demo=true` / `?guest=true` navigation handlers, and `"use Demo Mode or Account"` wording.
   - Login now offers strictly: **Sign In**, **Create Account**, **Reset Password**, and **Continue with Spotify** (`#auth-btn`) with honest server-configuration messaging (`"Spotify sign-in is unavailable until server OAuth keys are configured. Sign in or create a SonicDNA account above."`).
2. **`frontend/index.html`:**
   - Removed `DEMO_PRESETS`, `#btn-demo-connect`, `demoMode` / `demoPreset`, `?demo=true` & `?guest=true` bootstrap logic, and simulated demo showcase copy inside `#scene-quiz` Step 1.
   - Removed silent anonymous `createFreshSession()` auto-minting on unauthenticated page load (`boot()`), updated `#header-user-name` default from `Guest` to `Not Signed In`, and updated `#account-modal` to direct unauthenticated visitors to `login.html`.
   - Retained `#btn-spotify-bypass` ("Continue without Spotify") purely for independent listening calibration once signed in.
3. **`backend/main.py` & API Security:**
   - `/spotify/demo/connect` returns `HTTP 403` when `SONICDNA_ENV=production` (`_demo_endpoints_allowed()`), and `/spotify/capabilities` returns `demo_available: false` and `presets: []` in production.
   - Internal automated test fixtures (e.g., `test_m5_product_workflows.py`, `test_live_e2e_suite.py` under `SONICDNA_ENV=development`) remain preserved for regression testing.

---

## 2. Verification Evidence
- `test_m11_1_frontend_contracts.py::test_demo_and_guest_removed_from_login_and_index`: **PASSED**.
- `test_m11_1_spotify_and_auth.py::test_production_blocks_demo_connect_and_capabilities_reports_setup_without_secrets`: **PASSED**.
- Live Chrome QA (`m11_1_browser_qa.py`): Confirmed `#demo-btn: 0`, `#guest-btn: 0`, `#guest-elevate-note: 0`, `#btn-demo-connect: 0`, and zero `"Demo Mode"` mentions on `login.html`.
