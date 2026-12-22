# SonicDNA-2 — M5 User Journey Acceptance Record

**Branch:** `recovery/integration` (`c0c4715`)  
**Live Server Verified:** `http://127.0.0.1:8000` (`uvicorn main:app --host 127.0.0.1 --port 8000`, `DISABLE_EMAIL_SCHEDULER=1`)  
**Verification Modalities:**  
1. Automated FastAPI + SQLAlchemy `TestClient` workflows (`backend/test_m5_product_workflows.py`, `backend/test_recommendation_evaluation.py`)  
2. Live HTTP suite against running server (`backend/test_live_e2e_suite.py`)  
3. Live Chrome DevTools end-to-end execution across Desktop (`1280x960`) and Mobile (`390x844`) viewports

---

## Journey-by-Journey Acceptance Matrix

| Workflow | Scenario Traced | Key Automated Checks | Live Chrome Observed Result | Persistence & Auth Verified | Verdict |
|---|---|---|---|---|---|
| **Workflow 1: Registration, Login, Onboarding & Portal** | New user opens `/login.html`, switches to Create Account, elevates/creates account, enters onboarding (`index.html`), resets password, logs out/in | `test_workflow_1_register_login_reset_logout_and_auth_guards` (`401` wrong pw, `200` right pw, `400` invalid email, single-use reset token, `409` passwordless takeover guard) | Registered `m5live_20261222_0712@example.com` via `POST /auth/register` (`200`), redirected to `/index.html`, `#header-account-pill` rendered `"Live Tester"` + `"SIGN OUT"`. | Account & password hash persisted in DB; session stored cleanly; reload & re-login preserve state. | **PASS** |
| **Workflow 2: Music Profile -> Analysis -> Sonic DNA -> Saved Snapshot** | Connected user selects Demo Mode + cultural region (`Japan`), completes 2 clip calibration rounds + adaptive text quiz (including `#quiz-prev` back nav), generates Sonic DNA | `test_workflow_2_and_6_demo_mode_analysis_and_sonic_dna_persistence` (`region="japanese"`, `archetype_id == 0` preservation, `GET /evolution/history/{user_id}`) | `[data-region="japan"]` showed `SELECTED Japan`; `POST /analyze_adaptive` returned `200`; `The Cartographer` / shadow `Architect of Silence`, `Resonance 87`, and 7D strands (`DANC 41 .. TEMP 39`) rendered cleanly. | `GenomeSnapshot` saved with `region` and persisted across reload and re-login. | **PASS** |
| **Workflow 3: Personalized Recommendations -> Explanations -> Dislikes -> Audio Previews** | Saved profile drives `#rec-grid`, plays `/audio/...` previews, adjusts mood/intent controls, dislikes track | `test_workflow_3_4_5_recommendations_playlists_and_returning_user` + `test_recommendation_evaluation.py` (6 quantitative checks) | Rendered 16 personalized recs (`Aimyon`, `Hikaru Utada`, `Vaundy`, `Aimer`, etc.) with match %, BPM, and trait-grounded explanations; `/audio/...mp3` played with HTTP `206`; mood/intent refresh returned `200`; `.rec-dislike-btn` filtered disliked card cleanly. | Disliked tracks/artists passed to `POST /recommendations/generate`, updating `context_key` cleanly. | **PASS** |
| **Workflow 4: Playlist Generation -> Preview -> Save to Profile -> Card Export** | Generate cluster discovery playlist, preview track, save/retrieve via `/playlist/my`, export PNG & create share link | `POST /playlist/session/{cluster_id}`, `POST /playlist/discovery`, `GET /playlist/my`, `genome_snapshot_id` assertion, demo Spotify guardrails | `#gen-playlist` (`POST /playlist/session/4` `200`) produced `J-Pop Discovery Mix` (8 tracks, 30 min); `.pl-play-btn` played HTTP `206`; `#btn-pl-save` populated `#saved-playlists-list` (`J-Pop Discovery Mix · 8 TRACKS · 30 MIN · Dec 22`); `#btn-card-download`, `#btn-card-share` (`200`), and `[data-share="download"]` worked with zero errors. | `generated_playlists` row persisted in DB linked to `genome_snapshot_id`. | **PASS** |
| **Workflow 5: Returning User -> Reload / Sign Out / Re-Login -> Post-Signout Guest** | Page reload; Sign Out -> `/login.html` Sign In; Mobile `390x844`; Post-signout guest recalibration | Returning fresh `TestClient` `POST /auth/login` -> `GET /auth/me`, `GET /recommendations/{user_id}`, `GET /playlist/my`; `401`/`403` cross-user isolation | Reload & Sign-Out -> Re-Login restored `Live Tester`, `The Cartographer`, `J-Pop Discovery Mix`, and recs automatically. Post-polish check on `c0c4715` verified `390x844` mobile header unclipped (`scrollWidth === 390`) and Sign-Out -> guest mode with **0 `401` errors** and **0 console errors**. | Full cross-session DB persistence + post-signout `ensureSessionToken()` hydration verified. | **PASS** |
| **Workflow 6: User Without Spotify Credentials -> Supported Demo Experience** | Visit `/login.html` & Step 01 with unconfigured Spotify OAuth env vars; try sample listening profile presets | `GET /spotify/capabilities` (`oauth_configured: false, demo_available: true`), `POST /spotify/demo/connect` (`connection_mode: "demo"`), write guardrails (`400` / `demo_mode: true`) | `/login.html` showed disabled Spotify button (`"Spotify OAuth not configured on server — use Demo Mode or Account"`). Step 01 Demo UI displayed explicit `"DEMO MODE · SAMPLE LISTENING HISTORY"` banner + disclaimer + 6 `top_tracks` (`Melt!`, `Blurred`, `Silhouettes`, `Roygbiv`, etc.). | Explicitly separated `"demo"` state from `"live"` state in UI, API payloads, and background `taste_evolution` exclusions. | **PASS** |

---

## Live Browser Evidence Artifacts

Captured during live Chrome verification in `http://127.0.0.1:8000`:
- Login Portal (`m5_01_login`): `C:\Users\apaar\.gemini\antigravity\brain\5af584d7-fc6a-4a0a-8eed-80d294cb11ae\.system_generated\steps\26\media_0.png`
- Explicit Demo Mode Step 01 (`m5_02_demo_connected`): `C:\Users\apaar\.gemini\antigravity\brain\5af584d7-fc6a-4a0a-8eed-80d294cb11ae\.system_generated\steps\70\media_0.png`
- Sonic DNA Archetype & Identity Card (`m5_03_sonic_dna`): `C:\Users\apaar\.gemini\antigravity\brain\5af584d7-fc6a-4a0a-8eed-80d294cb11ae\.system_generated\steps\113\media_0.png`
- Recommendations, Previews & Mood/Intent/Dislike Controls (`m5_04_recommendations`): `C:\Users\apaar\.gemini\antigravity\brain\5af584d7-fc6a-4a0a-8eed-80d294cb11ae\.system_generated\steps\130\media_0.png`
- Playlist Generation & Saved Profile Persistence (`m5_05_playlist_saved`): `C:\Users\apaar\.gemini\antigravity\brain\5af584d7-fc6a-4a0a-8eed-80d294cb11ae\.system_generated\steps\149\media_0.png`
- Returning User Sign-In Persistence (`m5_06_returning_user`): `C:\Users\apaar\.gemini\antigravity\brain\5af584d7-fc6a-4a0a-8eed-80d294cb11ae\.system_generated\steps\188\media_0.png`
- Mobile Responsive `390x844` Post-Polish (`c0c4715`): `C:\Users\apaar\.gemini\antigravity\brain\5af584d7-fc6a-4a0a-8eed-80d294cb11ae\.system_generated\steps\241\media_0.png`
- Browser Session Recordings: `recording.mp4`, `recording_2.mp4` under browser subagent artifact directory
