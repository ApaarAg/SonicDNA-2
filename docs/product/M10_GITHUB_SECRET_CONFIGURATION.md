# SonicDNA-2 — M10 GitHub Actions & Runtime Secret Configuration

**Files:** [.github/workflows/ci.yml](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/.github/workflows/ci.yml), [.gitignore](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/.gitignore), [.dockerignore](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/.dockerignore), [.env.example](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/.env.example), [backend/.env.production.example](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/.env.production.example)

---

## 1. GitHub Repository Secret Setup (Gemini)

Because development and CI run natively through GitHub without committing local `.env` files:

1. Open GitHub Repository → **Settings** → **Secrets and variables** → **Actions**.
2. Create Repository Secret: **`GEMINI_API_KEY`** (paste your Google AI Studio / Gemini API key there — **never** in source code, issues, PRs, or chat).
3. Optional Repository Variable: **`GEMINI_MODEL`** (defaults in workflow to `gemini-2.5-flash`).

---

## 2. GitHub Actions CI & Security Boundaries (`.github/workflows/ci.yml`)

- **`backend-and-frontend` job:** Runs on pushes and pull requests with zero Gemini secrets attached:
  - Runs `py_compile backend/*.py` and unique FastAPI route verification.
  - Runs `Verify zero committed secrets in workspace` (fails build if any tracked file is named `.env` or matches `AIza[0-9A-Za-z_-]{35}`).
  - Runs offline unit/integration suites (`pytest --ignore=test_live_e2e_suite.py` and `pytest -v test_m10_gemini_and_nl.py`) using deterministic mocks cleanly.
  - Runs `node --check` on every inline script block in `frontend/*.html`.
- **`gemini-live-integration` job (`needs: backend-and-frontend`):**
  - **Fork PR Isolation:** Guarded by `if: github.event_name == 'push' || (github.event_name == 'pull_request' && github.event.pull_request.head.repo.full_name == github.repository)` and triggered only on `push` / `pull_request` (never `pull_request_target`). External fork PRs cannot receive `secrets.GEMINI_API_KEY`.
  - **Step-Scoped Secret Forwarding:** Injects `GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}` and `GEMINI_MODEL: ${{ vars.GEMINI_MODEL || 'gemini-2.5-flash' }}` solely into the `pytest -v -rs test_m10_gemini_live.py` step.
  - **Honest Gating:** If `secrets.GEMINI_API_KEY` is unconfigured, `test_m10_gemini_live.py` explicitly calls `pytest.skip(...)` rather than returning a false pass.
- **`postgres16-schema-check` & `docker-build` jobs:** Validate PostgreSQL 16 schema migrations (`app_database.migrate_database()`) and container builds without passing API secrets into Docker image layers.
- **Ignore Hygiene:** `.gitignore` and `.dockerignore` both exclude `.env`, `.env.*`, `.ENV`, `.ENV.*`, `backend/.env*`, `backend/.ENV*`, and credential files while retaining `.env.example` and `backend/.env.production.example`.

---

## 3. Hosting / Deployment Runtime Contract

GitHub Actions Secrets do **not** configure your deployed backend host automatically:
- No live cloud deployment target (e.g., Render/Railway/Fly.io manifest) exists in this repository yet (containerized via [Dockerfile](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/Dockerfile) + [docker-compose.yml](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/docker-compose.yml)).
- When deploying the container, set `GEMINI_API_KEY`, `GEMINI_MODEL`, `DATABASE_URL`, `SONICDNA_REQUIRE_POSTGRES=1`, `SESSION_TOKEN_SECRET`, `SONICDNA_ADMIN_TOKEN`, `CORS_ALLOW_ORIGINS`, and `SPOTIFY_TOKEN_ENCRYPTION_KEY` in the hosting platform's secret manager (Render Environment Groups, Railway Variables, Fly Secrets, Cloud Run Secret Manager) as documented in `backend/.env.production.example`.
