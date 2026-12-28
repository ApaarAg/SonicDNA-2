# SonicDNA-2 — Personal Manual Acceptance Testing Guide

**Branch:** `recovery/integration`  
**Local Application URL:** http://127.0.0.1:8000 (Login/Register UI: http://127.0.0.1:8000/login.html)

---

## 1. Environment Configuration Summary (Safe Dev-Only Setup)
Local untracked environment files (`.env` and `backend/.env`, both excluded by `.gitignore`) are configured with unique, randomly generated development-only values for `SESSION_TOKEN_SECRET`, `SONICDNA_ADMIN_TOKEN`, and `SPOTIFY_TOKEN_ENCRYPTION_KEY`:
- **Database (Local Direct Mode):** `sqlite:///./sonic_dna_dev.db` (`SONICDNA_ALLOW_SQLITE_PERSISTENCE=1`), migrated to Alembic head `0002_m12_hot_path_indexes`.
- **Database (Docker Compose Mode):** `postgres:16-alpine` on port `5432` (configured in `docker-compose.yml` + root `.env`).
- **Spotify OAuth:** Optional — left unconfigured by default; Demo Showcase presets (`SIMULATED DATA`) remain available without affecting your Sonic DNA profile.
- **Google Gemini:** Optional locally — set `GEMINI_API_KEY` in `backend/.env` (or export `$env:GEMINI_API_KEY` before starting the server) to exercise live Gemini explanations; without it, deterministic NL discovery & explanations work out of the box.

---

## 2. Exact Startup Commands

### Option A: Direct Python Backend (Fastest, Currently Configured & Verified)
```powershell
cd C:\Users\apaar\.gemini\antigravity\scratch\SonicDNA-2\backend
& "C:\Users\apaar\.gemini\antigravity\brain\e29ba54d-4513-4a5a-8bac-c881c4c208d9\scratch\audit_venv\Scripts\python.exe" -m alembic upgrade head
& "C:\Users\apaar\.gemini\antigravity\brain\e29ba54d-4513-4a5a-8bac-c881c4c208d9\scratch\audit_venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### Option B: Docker Compose with PostgreSQL 16 (Requires Docker Desktop Running)
1. Start **Docker Desktop** and confirm `docker ps` succeeds.
2. Run from repository root:
```powershell
cd C:\Users\apaar\.gemini\antigravity\scratch\SonicDNA-2
docker compose up --build
```
3. In a second terminal, apply Alembic migrations inside the running API container (if starting from an empty Postgres volume):
```powershell
docker compose exec api python -m alembic upgrade head
```
4. Open **http://127.0.0.1:8000** (or **http://localhost:8000**).

---

## 3. Test Account Creation Instructions
1. Open **http://127.0.0.1:8000/login.html**.
2. Click **Create Account** (`#tab-register`).
3. Enter a display name (e.g., `Personal Test Listener`), a disposable email (e.g., `owner.test@example.com`), and a password (`>= 8` characters).
4. Submit to register — you are automatically redirected to `http://127.0.0.1:8000/index.html` with your display name shown in the top-right account pill.
5. To verify login persistence: click **ACCOUNT** → **Sign Out**, return to `/login.html`, and sign back in with the same email and password.

---

## 4. Development-Only Database Reset Instructions
> **Warning:** Only run these commands on your local development database — never on production data.

### Reset Local SQLite (`backend/sonic_dna_dev.db`)
1. Stop the running `uvicorn` process.
2. Remove the local SQLite database and re-run Alembic migrations:
```powershell
cd C:\Users\apaar\.gemini\antigravity\scratch\SonicDNA-2\backend
Remove-Item -Force .\sonic_dna_dev.db -ErrorAction SilentlyContinue
& "C:\Users\apaar\.gemini\antigravity\brain\e29ba54d-4513-4a5a-8bac-c881c4c208d9\scratch\audit_venv\Scripts\python.exe" -m alembic upgrade head
```

### Reset Local Docker Compose PostgreSQL 16
```powershell
cd C:\Users\apaar\.gemini\antigravity\scratch\SonicDNA-2
docker compose down -v
docker compose up -d --build
```

---

## 5. Manual Acceptance Testing Checklist

- [ ] **Landing & Health:** `http://127.0.0.1:8000/` loads cleanly with 0 console errors; `GET /health` and `GET /ready` return HTTP `200`.
- [ ] **Registration & Login:** Register a test account on `/login.html`, sign out via **ACCOUNT → Sign Out**, sign back in, and reload (`F5`) to confirm session persistence.
- [ ] **Adaptive Assessment & Sonic DNA:** Scroll to `#scene-quiz`, click **Continue without Music Profile** (or select a Demo preset), pick a region, rate >= 3 audio pairs/questions, verify live confidence telemetry updates, and click **Finish Calibration** to inspect your generated Sonic DNA archetype & 16D dimensions.
- [ ] **Discovery Modes & NL Search:** Test **Comfort**, **Adjacent Discovery**, **Cultural Exploration**, **Experimental Discovery**, and **Mood Discovery**; submit a natural-language query in `#nl-discovery-panel` (e.g., `"warm atmospheric acoustic and ambient focus"`).
- [ ] **Audio Playback & Mini-Player:** Click Play on a recommended real-catalog card, confirm `#sonic-mini-player` opens with attribution & Creative Commons license badge, and navigate across header sections (`#scene-*`) to verify playback persists.
- [ ] **Playlist Creation & Persistence:** Click **`+ Add to Playlist`** on a track card and generate a prompt playlist via `#pl-builder-form`; reload the browser (`F5`) and verify saved playlists remain intact.
- [ ] **Feedback & Personalization:** Submit track feedback (**Like**, **Dislike**, **Skip**) and confirm disliked artists/tracks are excluded on subsequent generations.
- [ ] **Account Export & Disposable Deletion:** Open **ACCOUNT**, click **Download My Data (JSON)** (`200`), then test **Delete My Account** using your disposable test account password and verify the header resets to `Guest / SIGN IN`.

---

## 6. Troubleshooting & Known Limitations
- **Docker Desktop Offline on Windows:** If `docker compose up` reports `open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`, launch Docker Desktop and wait for the engine to initialize, or use **Option A (Direct Python)** above.
- **Live Gemini vs Fallback:** Without `GEMINI_API_KEY` set in `backend/.env`, `/recommendations/nl` and `/playlists/generate-from-prompt` automatically use the deterministic profile/intent fallback cleanly; add your key locally in `backend/.env` (never commit) to test live Gemini wording.
- **Live Spotify OAuth:** Disabled unless `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REDIRECT_URI` are configured in `backend/.env`.
- **External Archive.org Playback:** Real-catalog MP3 streams load from `archive.org`; transient CDN latency/errors surface the **Retry recovery** button rather than silent failures.
