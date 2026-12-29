# Backend Architecture

## 1. Application Layers

SonicDNA-2's backend (`backend/`) is a single FastAPI service organized into logical layers:

1. **HTTP / Router Layer**: `backend/main.py` creates the FastAPI app, configures CORS/security headers, serves static assets (`/frontend`, `/images`, `/assessment-audio`, `/real-audio`, `/real-assessment-audio`, `/audio`, `/static`), and mounts 9 feature routers alongside core endpoints (116 unique HTTP `(method, path)` routes verified by CI).
2. **Domain Service Layer**: Stateless and cached engines handling assessment, recommendations, language accuracy, Gemini orchestration, quote generation, artwork resolution, playback verification/recovery, playlist generation, compatibility, evolution, and listener validation.
3. **Provider Adapter Layer**: `music_providers.py` encapsulates `ytmusicapi`, YouTube Data API v3, Jamendo API v3, and local catalog access behind a unified registry. `gemini_adapter.py` wraps Google Gemini structured calls with retries and fallback models.
4. **Persistence Layer**: `app_database.py` configures the SQLAlchemy `Base`, connection pooling, session management, and schema verification, registering 29 tables across `app_database.py` and feature router modules. Alembic (`backend/alembic/versions/`) manages versioned migrations.

## 2. Backend Component Diagram

```mermaid
flowchart TD
    Client["HTTP Clients (Browser / Tests / CI)"]
    Main["backend/main.py (FastAPI App, Middleware, Static Mounts)"]

    subgraph Routers["Mounted Sub-Routers"]
        R1["/social/* (social_constellation.py)"]
        R2["/evolution/* (genome_evolution.py)"]
        R3["/share-manager/* (share_manager.py)"]
        R4["/compatibility/* (Compatibility.py)"]
        R5["/atlas/* (music_atlas.py)"]
        R6["/leaderboard/* (leaderboards.py)"]
        R7["/identity/* (identity_narratives.py)"]
        R8["/recommendations/* (recommendations.py)"]
        R9["/validation/* (listener_validation.py)"]
    end

    subgraph Services["Core Services"]
        Auth["router_auth.py & token_security.py"]
        Assess["adaptive_assessment.py & adaptive_questions.py"]
        NL["nl_discovery.py & language_intelligence.py"]
        Gem["gemini_adapter.py & quote_engine.py"]
        Prov["music_providers.py (YTMusic / YouTube v3 / Jamendo / Local)"]
        Play["playback_service.py & artwork_engine.py"]
        Rec["recommendations.py & playlist_generator.py"]
    end

    DB[("app_database.py (PostgreSQL 16 / SQLite)")]

    Client --> Main
    Main --> Routers
    Main --> Auth
    Main --> Assess
    Main --> NL
    Main --> Gem
    Main --> Prov
    Main --> Play
    Main --> Rec
    Routers --> DB
    Auth --> DB
    Assess --> DB
    Rec --> DB
```

## 3. Request Lifecycle

1. Request enters FastAPI via Uvicorn (`--workers 1 --timeout-graceful-shutdown 15` in Docker).
2. Security/CORS middleware validates allowed origins (`CORS_ALLOW_ORIGINS` / `FRONTEND_URL`).
3. Authenticated routes resolve bearer/session tokens through `token_security.py` and verify ownership before reading or mutating user-scoped resources.
4. Domain service executes (with bounded timeouts, retries, and deterministic fallbacks for external providers).
5. SQLAlchemy session commits or rolls back cleanly at request/service boundaries.
6. JSON response returns structured payloads without leaking secrets, stack traces, or cross-user records.

## 4. Key Service Modules

| Module | Responsibility |
| --- | --- |
| `main.py` | App factory, startup initialization, static mounts, core auth/assessment/playback/quote/intelligence routes |
| `app_database.py` | SQLAlchemy models (29 tables), engine/pool setup, PostgreSQL/SQLite support, `ProfileVersion` serialization |
| `token_security.py` | Signed session token generation, validation, revocation/expiration handling |
| `gemini_adapter.py` | Structured Gemini calls, retry loop (max 3 attempts/model), jitter, `Retry-After` clamping, `GEMINI_FALLBACK_MODELS` routing, request-ID logging |
| `quote_engine.py` | Personalized reflection generation using `GeminiProviderAdapter`, Jaccard near-duplicate filtering, per-user history isolation, deterministic fallback |
| `music_providers.py` | Unified provider registry (`ytmusicapi` primary, YouTube Data API v3, Jamendo API v3, local catalog) |
| `language_intelligence.py` | 17-language classification, script/transliteration awareness, strict mismatch rejection/penalization |
| `nl_discovery.py` | Deterministic multi-facet intent extraction and query construction |
| `playback_service.py` | Playability status model, YouTube IFrame error classification, track-to-video identity verification, bounded `recover_playback_track` |
| `artwork_engine.py` | Strict HTTPS domain allowlist, LRU+TTL cache, neutral fallback metadata |
| `recommendations.py` | Unified ranking across 6 discovery modes, diversity/cooldown controls, feedback integration |
| `playlist_generator.py` | Personalized playlist creation, regeneration, editing, and persistence |

## 5. Known Legacy Artifacts (Documented Debt)

- Startup logs non-fatal warnings for legacy `SpotifyService` (OAuth login routes were removed in M11.8) and unconfigured `groq_client` (replaced by Gemini in M11.11/M11.12). Both fail gracefully and do not block API operation or discovery.
- `backend/main.py` is large (monolithic entrypoint); further splitting into routers is a future maintainability improvement (P2/P3) rather than an immediate functional blocker.
