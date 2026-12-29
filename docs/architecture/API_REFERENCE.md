# API Reference

SonicDNA-2 exposes **116 unique HTTP `(method, path)` routes** verified in CI (`Check FastAPI route uniqueness`). Interactive OpenAPI documentation is served at `/docs` and `/redoc` (schema at `/openapi.json`).

## 1. Frontend & Health Endpoints

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/`, `/index.html` | Public | Serves `frontend/index.html` |
| `GET` | `/login.html`, `/reset-password` | Public | Serves `frontend/login.html` |
| `GET` | `/health`, `/health/live`, `/health/ready`, `/ready` | Public | Liveness, readiness, and database connectivity probes |
| `GET` | `/admin/health` | Admin token (`SONICDNA_MONITOR=1`) | Internal monitoring diagnostics |

## 2. Authentication & Account Lifecycle

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/auth/register` | Public | Register a new account |
| `POST` | `/auth/login`, `/user/login` | Public | Sign in and obtain signed session token |
| `POST` | `/auth/logout` | Bearer | Revoke/end current session |
| `GET` | `/auth/me` | Bearer | Retrieve authenticated user profile |
| `GET` | `/auth/export`, `/user/export` | Bearer | Export authenticated user's data |
| `DELETE` | `/auth/me`, `/user/me` | Bearer | Delete authenticated user account and owned data |
| `POST` | `/auth/reset-request`, `/auth/reset` | Public | Password reset request and token consumption |
| `POST` | `/user/session` | Public | Create signed session token |
| `POST` | `/user/save_snapshot`, `/user/update_email`, `/user/drift`, `/user/timeline` | Bearer / User | Snapshot persistence, email update, taste drift & timeline |

> **Note:** All 7 `/spotify/*` OAuth login/callback routes were removed in M11.8.

## 3. Adaptive Assessment & Sonic DNA

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/archetypes`, `/regions`, `/clips/round1`, `/assessment/audio-catalog` | Reference catalogs and audio clip sets |
| `POST` | `/assessment/start`, `/assessment/answer`, `/assessment/back`, `/assessment/compare`, `/assessment/complete` | Stateful adaptive assessment lifecycle |
| `GET` | `/assessment/state/{assessment_id}` | Current session state |
| `POST` | `/adaptive_question`, `/analyze`, `/analyze_adaptive`, `/analyze_open`, `/clips/adaptive`, `/clips/submit` | Legacy/direct adaptive calibration endpoints |
| `GET` | `/profile/{user_id}`, `/profile/versions` | Profile and version history |
| `POST` | `/profile/correct`, `/profile/reset` | User-initiated taste correction or reset |

## 4. Music Discovery, Intelligence & AI

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/music/trending`, `/music/classics`, `/music/feed`, `/catalog/real` | Real-song trending, classics, feed, and curated catalog |
| `GET` | `/providers/capabilities`, `/providers/health`, `/providers/charts`, `/providers/moods`, `/providers/search` | Multi-provider registry inspection and discovery |
| `GET` | `/providers/ytmusic/artist/{browse_id}`, `/providers/ytmusic/similar/{video_id}` | YouTube Music artist & similarity metadata |
| `POST` | `/intelligence/recommend`, `/intelligence/audio/analyze` | Unified intelligence recommendations & authorized audio analysis |
| `GET` | `/intelligence/profile` | Authenticated evolving taste profile |
| `POST` | `/recommendations/nl`, `/recommendations/feedback`, `/recommendations/playlist` | NL discovery, feedback ingestion, playlist generation |
| `GET` | `/recommendations/similar/{track_id}`, `/recommendations/{user_id}`, `/recommendations/{cluster_id}/{region_key}` | Similarity & mode-based recommendations |
| `POST` | `/message/personalized` | Personalized Gemini reflection quote (with deterministic fallback) |
| `GET` | `/ai/gemini/status` | Safe Gemini configuration/status summary (no secrets) |

## 5. Playback & Playlists

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/playback/resolve` | Verify track-to-video playability and artwork |
| `POST` | `/playback/recover` | Delegates to `playback_service.recover_playback_track` with bounded retry & dedup |
| `POST` | `/playback/report-error` | Structured playback error telemetry |
| `POST` | `/providers/playback/select` | Select playable adapter for a candidate |
| `GET`, `POST`, `PATCH`, `DELETE`, `PUT` | `/playlists`, `/playlists/{playlist_id}`, `/playlists/generate-from-prompt`, `/playlists/{playlist_id}/duplicate`, `/playlists/{playlist_id}/regenerate`, `/playlists/{playlist_id}/tracks`, `/playlists/{playlist_id}/tracks/{item_ref}`, `/playlists/{playlist_id}/reorder` | Full persistent playlist CRUD |

## 6. Social, Atlas, Leaderboards & Sharing

- **Compatibility & Sharing**: `POST /compatibility/compare`, `GET /compatibility/{user_a_id}/{user_b_id}`, `POST /share/create`, `POST /share/my`, `GET /share/{share_code}`, `POST /share/{share_code}/complete`, `GET /share/analytics/*`, plus `/share-manager/*` and `/compatibility/*` sub-routers.
- **Atlas & Leaderboards**: `/atlas/*` (flows, countries, trending routes), `GET /leaderboard/cities`, `GET /leaderboard/compare/{city_a}/{city_b}`, `GET /leaderboard/archetype/{archetype_id}/strongholds`, `POST /leaderboard/user/location`.
- **Feedback, Evolution & Validation**: `POST /feedback/events`, `POST /feedback/signal`, `GET /api/evolution/{user_id}`, `/evolution/*`, `/social/*`, `/identity/*`, `/validation/*`.

## 7. Error Handling Conventions

- Validation errors return HTTP `422` (FastAPI/Pydantic).
- Authentication/ownership failures return HTTP `401` / `403`.
- Missing resources return HTTP `404`.
- External provider outages degrade gracefully via deterministic fallbacks (e.g., `nl_discovery.extract_multi_facet_nl_intent`, `quote_engine` deterministic reflection) or structured `unavailable` playback statuses rather than crashing the API or leaking stack traces.
