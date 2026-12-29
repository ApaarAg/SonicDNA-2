# Frontend Architecture

## 1. Structure & Hybrid Build

SonicDNA-2 uses a **static-first frontend** served directly by FastAPI, paired with a **minimal Vite + React + TypeScript bundle** solely to compile and mount the unmodified Originkit `photo-card-globe` component in Scene VIII (`#scene-8`).

| Path | Role |
| --- | --- |
| `frontend/index.html` | Primary single-page experience (hero, adaptive calibration, Sonic Genome 16D, recommendations, natural-language discovery, playlists, personalized Gemini quote, Scene VIII Atlas, mini-player, queue drawer, account lifecycle modal) |
| `frontend/login.html` | Authentication page (registration, login, password reset) — Demo/Guest and Spotify OAuth UI removed |
| `components/originkit/ui/photo-card-globe.tsx` | **Unmodified** Originkit WebGL globe component generated via `npx originkit@latest add photo-card-globe --prompt` |
| `src/atlas-globe-entry.tsx` | Minimal React 19 mount entrypoint for `#originkit-photo-card-globe-root` |
| `frontend/assets/photo-card-globe.js` | Production ES module bundle compiled by Vite (`npm run build`) and loaded by `frontend/index.html` |
| `package.json`, `vite.config.ts`, `tsconfig.json` | Minimal TypeScript/Vite build config (`npm run typecheck`, `npm run build`) |

## 2. Frontend Component Architecture Diagram

```mermaid
flowchart TB
    Browser["Browser Runtime"]
    Login["frontend/login.html (Auth & Password Reset)"]
    Index["frontend/index.html (Tailwind CDN + Inline JS Modules)"]

    subgraph Sections["Key UI Subsystems in index.html"]
        Header["Responsive Header & Mobile Nav Drawer"]
        Assess["Adaptive Calibration & Audio Comparison"]
        Genome["Sonic Genome 16D Panel & Archetypes"]
        Quote["Personalized Gemini Quote Engine ('Compose Another')"]
        Discover["NL Discovery, 6 Modes, Language Filter & Track Cards"]
        Player["Persistent #sonic-mini-player & #sonic-queue-drawer"]
        Atlas["Scene VIII (#scene-8) Atlas Container"]
        Account["Account Modal (Export / Delete)"]
    end

    subgraph ReactIsland["Isolated React 19 Island"]
        Entry["src/atlas-globe-entry.tsx"]
        Globe["components/originkit/ui/photo-card-globe.tsx (Verbatim)"]
    end

    YT["Official YouTube IFrame Player API"]
    API["FastAPI Backend (JSON REST API)"]

    Browser --> Login
    Browser --> Index
    Index --> Header
    Index --> Assess
    Index --> Genome
    Index --> Quote
    Index --> Discover
    Index --> Player
    Index --> Atlas
    Index --> Account
    Atlas --> Entry
    Entry --> Globe
    Player --> YT
    Index --> API
    Login --> API
```

## 3. State Management & API Communication

- **API Origin Resolution**: `window.SONIC_API_BASE` / `API_URL` resolves against the current origin so the frontend works cleanly whether served on `localhost:8000`, `127.0.0.1:8000`, or behind a reverse proxy.
- **Auth State**: Session token stored client-side and sent via `Authorization: Bearer <token>` (and `session_token` payload field where required by playback recovery).
- **Concurrency Guards**: Quote generation uses `isComposingQuote` to prevent overlapping requests; playback recovery uses `ytRecoveryInFlight` to deduplicate concurrent recovery calls.
- **Safe Rendering**: Dynamic values pass through HTML escaping (`escapeHtml`) and `CSS.escape()` to prevent DOM XSS.

## 4. Playback Lifecycle

1. Idle pre-warming (`requestIdleCallback`) loads the official YouTube IFrame Player API early without blocking initial paint.
2. When a user selects a playable track, the frontend checks whether `window.YT.Player` is already ready (avoiding double-loads), records start time for `window.__lastPlaybackLatencyMs`, and starts playback inside `#sonic-mini-player`.
3. Queue artwork for upcoming tracks is prefetched via `prefetchNextQueueArtwork()`.
4. On playback errors, `handleYouTubePlayerError` classifies the failure, formats actionable messages via `formatRecoveryFetchError`, calls `POST /playback/recover` (bounded retry, guarded by `ytRecoveryInFlight`), and never silently swallows network or HTTP errors.
5. Non-embeddable or region-restricted tracks display an honest unavailable state with an optional external YouTube Music link.

## 5. Originkit Atlas Integration Boundary

- `components/originkit/ui/photo-card-globe.tsx` is kept **byte-for-byte identical** to the CLI output.
- [atlas-globe-entry.tsx](../../src/atlas-globe-entry.tsx) passes `count={152}`, `scale={103}`, `text="ATLAS"`, `background="#00000000"`, and `style={{ width: "100%", height: "100%", minWidth: 0, minHeight: 0 }}` as props to fit `#originkit-photo-card-globe-root` responsively (`h-[420px] sm:h-[520px] lg:h-[620px]`).
- The old `#worldmap` SVG map, `#atlas-legend`, and fabricated `147 COUNTRIES · LIVE` label were completely removed so only the Originkit globe renders.
- Verified with Playwright Chrome WebGL at desktop (`1440×900`), tablet (`768×1024`), and mobile (`375×812`) with zero console errors, zero page errors, and zero horizontal overflow.
