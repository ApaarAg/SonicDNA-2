# Architecture Decision Records (ADR)

## ADR-001: Static-First Frontend + Isolated React/Vite Island for Originkit Globe
- **Decision**: Keep `frontend/index.html` and `frontend/login.html` served directly by FastAPI, and add a minimal Vite 6 + React 19 + TypeScript 5.7 build strictly to compile the unmodified `components/originkit/ui/photo-card-globe.tsx` component into `frontend/assets/photo-card-globe.js`.
- **Alternatives considered**: Full rewrite of `index.html` into React/Next.js (rejected: high regression risk, violates preservation principle); homemade SVG/WebGL substitute (rejected: explicitly prohibited, must preserve original Originkit source).
- **Trade-offs**: Dual-mode frontend (static HTML + one compiled React ES module), zero rewrite risk, fast Vite build (~1.4s), Dockerfile stays Python-only with no multi-stage Node overhead.

## ADR-002: YouTube Music-First Discovery Separate from Official Embed Playback
- **Decision**: Use `ytmusicapi` as the primary discovery/metadata adapter, YouTube Data API v3 for view-count/recent popularity signals, Jamendo API v3 for licensed playable indie audio, and the official YouTube IFrame Player API for in-app playback.
- **Alternatives considered**: Audio stream extraction (rejected: violates terms/DRM rules); Jamendo-only catalog (rejected: insufficient mainstream & Indian-language coverage); Spotify OAuth login (removed in M11.8).
- **Trade-offs**: Non-embeddable or region-restricted YouTube tracks cannot play inline and honestly display an unavailable state with an external YouTube Music link.

## ADR-003: Gemini Reliability with Bounded Retries, Configurable Fallback Models & Deterministic Fallback
- **Decision**: Cap retries at 2 (max 3 attempts/model) with exponential backoff + jitter and clamped `Retry-After`, never retry/switch on permanent `400/401/403`, support explicit `GEMINI_FALLBACK_MODELS` routing, and fall back to deterministic local NL intent extraction / grounded quote templates on exhaustion.
- **Trade-offs**: Slightly higher tail latency during upstream 503 blips, in exchange for zero single-point-of-failure outages for discovery or quotes.

## ADR-004: PostgreSQL 16 Production Target with SQLite Dev Fallback
- **Decision**: Support PostgreSQL 16 as the production database verified by Alembic and CI backup/restore checks, while keeping SQLite opt-in (`SONICDNA_ALLOW_SQLITE_PERSISTENCE=1`) for fast local development/tests.
- **Known limitation**: Running SQLite locally does not exercise PostgreSQL-specific concurrency/locking; CI's `postgres16-schema-check` mitigates this on every push.

## ADR-005: Strict 17-Language Guards & Fail-Closed Artwork Allowlist
- **Decision**: Enforce language classification and mismatch penalization across the full pipeline (`language_intelligence.py`) and validate artwork URLs against an explicit HTTPS domain allowlist (`artwork_engine.py`), failing closed to neutral fallbacks.
- **Known limitation**: Tracks with sparse or contradictory upstream metadata cannot guarantee 100% language certainty and are treated conservatively.

## ADR-006: Preserve Legacy Schema Tables & Non-Fatal Startup Shims
- **Decision**: Retain legacy tables (`spotify_connections`, `spotify_tracks`, `spotify_search_cache`) for safe Alembic migration continuity even though `/spotify/*` OAuth routes were removed in M11.8.
- **Known limitation**: Startup emits non-fatal warnings when `SPOTIFY_CLIENT_ID`/`GROQ_API_KEY` are unset; cleanup is tracked as low-risk P2/P3 debt.
