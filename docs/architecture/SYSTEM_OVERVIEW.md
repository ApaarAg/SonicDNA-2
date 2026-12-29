# SonicDNA-2 System Overview

## 1. Product Architecture

SonicDNA-2 is a personalized music discovery and taste-genome platform. It combines:

- **Adaptive 16D Musical Calibration**: Dynamic pairwise audio comparisons and adaptive questioning that infer a listener's musical preference profile and archetype.
- **YouTube Music-First Discovery**: Primary song discovery via `ytmusicapi`, complemented by the official YouTube Data API v3, Jamendo API v3, and a curated local catalog.
- **Unified Music Intelligence Engine**: Multi-mode ranking combining 16D SonicDNA similarity, language accuracy guards (17 languages), trending/classics/hidden-gem retrieval, and evolving listener feedback.
- **Gemini AI Integration**: Structured natural-language intent extraction and personalized reflection quote generation with bounded retries, configurable fallback models, and deterministic fallbacks.
- **In-App Playback & Artwork**: Official YouTube IFrame Player API playback with persistent mini-player, queue drawer, real album artwork resolution (strict HTTPS allowlist + caching), and bounded playback recovery.
- **Interactive Global Atlas**: Unmodified Originkit `photo-card-globe` WebGL component mounted inside Scene VIII (`#scene-8`) via a minimal Vite + React + TypeScript bundle.

## 2. Technology Stack

| Layer | Technology | Role |
| --- | --- | --- |
| Backend API | FastAPI (Python 3.12), Uvicorn | REST API (116 HTTP routes across core app + 9 routers), static file serving |
| Persistence | PostgreSQL 16 (prod), SQLAlchemy, Alembic | 29 tables, 2 Alembic migrations (`0001_m12_baseline_schema`, `0002_m12_hot_path_indexes`); SQLite dev fallback |
| Primary Frontend | Self-contained HTML/JS (`frontend/index.html`, `frontend/login.html`), Tailwind CDN | Cinematic UI, assessment, discovery, playback, account lifecycle |
| Atlas Globe Bundle | Vite 6, React 19, TypeScript 5.7 | Compiles unmodified `components/originkit/ui/photo-card-globe.tsx` to `frontend/assets/photo-card-globe.js` |
| Music Discovery | `ytmusicapi` (primary), YouTube Data API v3, Jamendo API v3, local catalog | Multi-provider search, charts, metadata, playable independent previews |
| AI Integration | Google Gemini via `backend/gemini_adapter.py` | NL discovery intent extraction, personalized quote engine |
| Playback | Official YouTube IFrame Player API + HTML5 audio for Jamendo/local | In-app playback without audio extraction or DRM bypass |
| Infrastructure | Docker (`python:3.12-slim`), Docker Compose (`postgres:16-alpine` + `api`), GitHub Actions | CI/CD, PostgreSQL verification, container smoke test |

## 3. System Context Diagram

```mermaid
flowchart TB
    User["Listener (Desktop / Tablet / Mobile Browser)"]
    subgraph SonicDNA["SonicDNA-2 Application (FastAPI + Static Frontend)"]
        UI["Static Frontend (index.html, login.html) + Originkit Globe Bundle"]
        API["FastAPI Backend (backend/main.py + 9 Routers)"]
        Engine["Unified Intelligence, Assessment, Quote & Playback Services"]
        DB[("PostgreSQL 16 / SQLite Dev Fallback (29 Tables)")]
    end

    YTM["YouTube Music (via ytmusicapi)"]
    YTAPI["YouTube Data API v3"]
    YTEmbed["YouTube IFrame Player API"]
    Jamendo["Jamendo API v3"]
    Gemini["Google Gemini API"]
    SMTP["SMTP Server (Optional)"]

    User --> UI
    UI -->|"HTTPS / JSON + Bearer Token"| API
    UI -->|"Official Embed"| YTEmbed
    API --> Engine
    Engine --> DB
    Engine -->|"Discovery & Metadata"| YTM
    Engine -->|"Charts / Popularity / Metadata"| YTAPI
    Engine -->|"Licensed Independent Tracks"| Jamendo
    Engine -->|"Structured NL Intent & Quotes"| Gemini
    Engine -->|"Password Reset / Reminders"| SMTP
```

## 4. Major Subsystems & Responsibilities

- **Auth & Account Lifecycle** (`backend/router_auth.py`, `backend/token_security.py`, `backend/main.py`): Registration, login, logout, signed session tokens, password reset tokens, account export (`GET /auth/export`), account deletion (`DELETE /auth/me`). Spotify OAuth login routes were removed in M11.8.
- **Adaptive Assessment** (`backend/adaptive_assessment.py`, `backend/adaptive_questions.py`, `backend/assessment_audio.py`, `backend/real_assessment_audio.py`): Dynamic question selection, pairwise audio comparisons, stopping rules, 16D preference vector estimation.
- **Music Discovery & Language Intelligence** (`backend/music_providers.py`, `backend/language_intelligence.py`, `backend/nl_discovery.py`): YouTube Music-first query routing, 17-language detection/filtering, multi-facet NL intent extraction.
- **Recommendations & Playlists** (`backend/recommendations.py`, `backend/playlist_generator.py`, `backend/playlist_flow_engine.py`, `backend/explanation_engine.py`, `backend/exploration_engine.py`): 6 discovery modes, diversity/repetition controls, explainable ranking, persistent playlists.
- **Gemini & Quote Engine** (`backend/gemini_adapter.py`, `backend/gemini_service.py`, `backend/quote_engine.py`): Bounded retry with jitter & `Retry-After`, configurable fallback models (`GEMINI_FALLBACK_MODELS`), per-user quote deduplication, deterministic fallbacks.
- **Artwork & Playback Service** (`backend/artwork_engine.py`, `backend/playback_service.py`): HTTPS domain allowlist for album artwork, LRU+TTL cache, track-to-video identity verification, YouTube error classification, bounded `/playback/recover`.
- **Social, Evolution & Atlas Routers** (`backend/social_constellation.py`, `backend/genome_evolution.py`, `backend/share_manager.py`, `backend/music_atlas.py`, `backend/leaderboards.py`, `backend/identity_narratives.py`, `backend/listener_validation.py`): Modular FastAPI routers registered in `backend/main.py`.

## 5. External Provider Integration Diagram

```mermaid
flowchart LR
    Router["AdaptiveQueryRouter (music_providers.py)"]
    Lang["LanguageIntelligence (17 Languages)"]
    Art["ArtworkEngine (HTTPS Allowlist + LRU/TTL Cache)"]
    PB["PlaybackService (Verify + Error Classify + Recover)"]

    YTM["YTMusicDiscoveryProvider (Primary)"]
    YTV3["YouTubeDataV3Provider"]
    JAM["JamendoProvider (Licensed Audio)"]
    LOC["LocalCatalogProvider"]
    GEM["GeminiProviderAdapter (M11.11 Retries + Fallback)"]

    Router -->|"Primary Search/Charts/Similar"| YTM
    Router -->|"View Counts / Recent / Trending"| YTV3
    Router -->|"Fallback / Playable Indie"| JAM
    Router -->|"Curated Local Playback"| LOC
    Router --> Lang
    Router --> Art
    Router --> PB
    GEM -->|"NL Intent & Quotes"| Router
```
