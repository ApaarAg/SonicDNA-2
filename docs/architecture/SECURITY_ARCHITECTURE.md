# Security Architecture

## 1. Authentication & Session Sequence

```mermaid
sequenceDiagram
    participant U as User Browser
    participant FE as login.html / index.html
    participant API as FastAPI Backend
    participant TS as token_security.py
    participant DB as PostgreSQL / SQLite

    U->>FE: Submit credentials (email + password)
    FE->>API: POST /auth/login
    API->>DB: Lookup user & verify password hash
    DB-->>API: User record
    API->>TS: Sign session token (SESSION_TOKEN_SECRET)
    TS-->>API: Signed expiring token
    API-->>FE: { session_token, user }
    FE->>API: Authenticated request (Authorization: Bearer <token>)
    API->>TS: Verify signature, expiry, and revocation
    TS-->>API: Verified user identity
    API->>DB: Scope query strictly to authenticated user_id
    DB-->>API: User-scoped data
    API-->>FE: JSON response
```

## 2. Core Security Controls

| Control | Implementation |
| --- | --- |
| **Session Signing & Expiry** | Signed tokens via `SESSION_TOKEN_SECRET` (`token_security.py`), supporting expiry and revocation. Demo/Guest login removed in M11.1; Spotify OAuth login removed in M11.8. |
| **Authorization & User Isolation** | User-owned endpoints verify bearer token identity and scope reads, exports (`GET /auth/export`), mutations, and deletions (`DELETE /auth/me`) to the owning user. Compatibility compare blocks raw cross-user IDOR. |
| **Secret Management** | Zero hardcoded credentials. CI enforces `Verify zero committed secrets in workspace` (blocks tracked `.env` files and `AIza...` literals). `.originkit/` and `node_modules/` are gitignored. |
| **SSRF & Artwork Allowlist** | `backend/artwork_engine.py` enforces a strict HTTPS domain allowlist on external artwork URLs, failing closed to a neutral fallback. `POST /intelligence/audio/analyze` validates `allowed_roots` before `.exists()` to prevent existence oracles and path traversal. |
| **CORS** | Configured via `CORS_ALLOW_ORIGINS` and `FRONTEND_URL`; excludes wildcard `*` and `null` origins. |
| **Container Hardening** | Dockerfile runs as dedicated non-root user `sonicdna`. Docker Compose sets `security_opt: ["no-new-privileges:true"]`, CPU (`1.0`), and memory (`1g`) limits. |
| **XSS Protection** | Frontend escapes dynamic data (`escapeHtml`), encodes URL path parameters (`encodeURIComponent(shareCode)`), and uses `CSS.escape()` on dynamic selectors. |
| **External Provider Trust Boundaries** | `ytmusicapi` is used strictly for discovery/metadata (never DRM bypass or audio extraction). Official YouTube IFrame Player API handles eligible embeds. Gemini outputs undergo strict schema validation before use; invalid outputs trigger deterministic fallbacks. |

## 3. Threat Model Summary

- **Cross-user data access (IDOR)**: Mitigated via authenticated identity binding on profiles, playlists, quotes, exports, deletions, and compatibility snapshots.
- **Upstream AI/provider compromise or outage**: Mitigated by structured Pydantic schema validation, deterministic ranking control, bounded retries, and local fallbacks.
- **Secret leakage via logs/CI/frontend**: Mitigated by secret-free logging (no API keys, raw session tokens, or private listening history in logs), GitHub Actions secret scoping, and CI regex scanning.
- **Static code safety scan**: Zero occurrences of `shell=True`, `pickle.loads`, `eval(`, `exec(`, or unsafe `yaml.load(` across non-test backend Python modules.
