# SonicDNA-2 M6 — Spotify Integration & Compliance Boundaries

**Branch:** `recovery/integration` (`57c9c67`)

---

## 1. Architectural Separation Enforced in M6

Spotify is strictly isolated as an **optional, user-authorized integration target** — never an input to assessment audio, musical preference modeling, recommendations, or AI prompts:

| Boundary | Previous State (M0–M5) | M6 Enforced State |
|---|---|---|
| **Assessment Audio** | Legacy `dynamic_clips.py` / `import_spotify_clips.py` referenced Spotify previews | M6 assessment uses **24 original synthesized WAV assets** (`sonicdna_original_synth_v1`, `CC0-1.0 / SonicDNA Original`); zero Spotify URLs/APIs |
| **Sonic DNA & `GenomeSnapshot`** | `_blend_spotify_taste_into_result()` blended Spotify heuristic tracks (`0.88/0.12`) into snapshots | **Removed completely** from `/analyze_adaptive`, `/clips/submit`, and `/user/save_snapshot` |
| **Background Taste Evolution** | `taste_evolution.py` pulled `me/top/tracks` & `recently-played` into `background_spotify` drift rows | **Removed completely**; `taste_evolution.py` compares persisted non-Spotify `ProfileVersion`/`GenomeSnapshot` rows only |
| **Recommendations** | `recommendations.py` used `get_user_spotify_tracks`, `SpotifySearchCache`, and live `_search_tracks_page` | **Removed completely**; uses `independent_catalog.py` (104 tracks) + non-Spotify regional pools |
| **AI / Gemini Prompts** | `seed_tracks` from Spotify forwarded to Gemini/OpenRouter prompts | **Blocked structurally** by `gemini_adapter.assert_no_spotify_data` & `sanitize_ai_payload` raising `ValueError` |
| **Frontend UI & Export** | Card click / `#btn-pl-spotify` assumed Spotify URIs | Step 01 explicitly frames Spotify/Demo as showcase/export only; `#btn-pl-spotify` filters non-Spotify IDs (`sonicdna:track:`, `ind_`, `pool_`, `demo_`, `mock_`, `fallback_`) and directs independent tracks to `.M3U` export |

---

## 2. Unresolved External Platform Restrictions (Pre-Public Launch)

- **Development Mode vs Extended Quota:** A personal Spotify Developer app/Premium subscription does **not** grant unrestricted public distribution or multi-user production access. Public rollout requires formal Spotify Extended Quota / policy review.
- **Audio Features / Preview Deprecations:** Deprecated Spotify audio-features / algorithmic recommendation endpoints must never be depended on.
- **Independent Export Mapping:** Any live playlist export (`POST /recommendations/playlist`, `POST /spotify/save_track`) requires explicit user OAuth authorization, real server-configured `SPOTIFY_CLIENT_ID`/`SPOTIFY_CLIENT_SECRET`, and independently selected track identifiers (never scraped Spotify recommendation feeds).
- **Demo Mode Distinction:** `GET /spotify/capabilities` disables unconfigured live OAuth cleanly (`oauth_configured: false`); Demo Mode remains explicitly labeled `"DEMO MODE · SAMPLE LISTENING HISTORY"` with writes blocked (`400` / `demo_mode: true`).
