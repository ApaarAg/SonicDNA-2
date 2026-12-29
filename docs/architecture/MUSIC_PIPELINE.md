# Music Pipeline Architecture

SonicDNA-2 separates **intent interpretation**, **song discovery**, **language/identity verification**, **artwork resolution**, **playback**, and **taste evolution** so no single external API becomes a point of failure.

## 1. Natural-Language Music Discovery Sequence

```mermaid
sequenceDiagram
    participant U as Listener
    participant FE as index.html
    participant API as FastAPI (/recommendations/nl)
    participant GEM as GeminiProviderAdapter
    participant NL as nl_discovery.py (Deterministic)
    participant PRV as AdaptiveQueryRouter (YTMusic / YT v3 / Jamendo / Local)
    participant LANG as language_intelligence.py
    participant REC as recommendations.py
    participant ART as artwork_engine.py

    U->>FE: Enter NL prompt + language preference
    FE->>API: POST /recommendations/nl
    API->>GEM: Extract structured multi-facet intent
    alt Gemini available & valid JSON
        GEM-->>API: Structured intent (mood, era, genre, language, energy)
    else Gemini unavailable / retry exhausted
        API->>NL: extract_multi_facet_nl_intent()
        NL-->>API: Deterministic intent
    end
    API->>PRV: Search YouTube Music (primary) + configured fallbacks
    PRV-->>API: Candidate tracks + metadata
    API->>LANG: Enforce 17-language accuracy & penalize mismatches
    LANG-->>API: Filtered/scored candidates
    API->>REC: Rank with 16D SonicDNA, diversity & real-song-first policy
    API->>ART: Resolve HTTPS-allowlisted album artwork (LRU+TTL cache)
    API-->>FE: Ranked, explained tracks + verified metadata
```

## 2. Gemini Retry & Fallback Sequence (M11.11)

```mermaid
sequenceDiagram
    participant Svc as Caller (NL / Quote Engine)
    participant Adp as GeminiProviderAdapter
    participant P as Primary Model (GEMINI_MODEL)
    participant F as Fallback Model (GEMINI_FALLBACK_MODELS)
    participant Det as Deterministic Fallback

    Svc->>Adp: _execute_structured(prompt, schema)
    loop Up to 3 attempts (max_retries capped at 2)
        Adp->>P: Structured request
        alt 200 OK & valid schema
            P-->>Adp: Structured output
            Adp-->>Svc: Result (source=gemini)
        else 400 / 401 / 403 (permanent)
            P-->>Adp: Permanent error (no retry / no model switch)
            Adp-->>Det: Fall back immediately
        else 429 / 500 / 502 / 503 / 504 / timeout
            P-->>Adp: Retryable error (+ optional Retry-After)
            Note over Adp: Bounded backoff + jitter
        end
    end
    opt GEMINI_FALLBACK_MODELS configured
        loop Bounded attempts on fallback model
            Adp->>F: Structured request
            F-->>Adp: Result or retryable failure
        end
    end
    Adp-->>Det: All Gemini attempts exhausted
    Det-->>Svc: Deterministic intent / grounded reflection
```

## 3. Music Playback & Recovery Sequence (M11.9 / M11.10 / M11.12)

```mermaid
sequenceDiagram
    participant U as Listener
    participant UI as #sonic-mini-player (index.html)
    participant YT as YouTube IFrame Player API
    participant API as FastAPI (/playback/recover)
    participant PS as playback_service.py
    participant PRV as Music Providers

    Note over UI,YT: Idle pre-warm via requestIdleCallback
    U->>UI: Select track
    UI->>UI: Record start for __lastPlaybackLatencyMs & prefetchNextQueueArtwork()
    UI->>YT: Load videoId (skips iframe reload if YT.Player already ready)
    alt Playback succeeds
        YT-->>UI: PLAYING state
    else Player error (embed disabled / unavailable / network)
        YT-->>UI: onError(code)
        UI->>UI: Guard duplicate requests (ytRecoveryInFlight)
        UI->>API: POST /playback/recover (session_token + track metadata)
        API->>PS: classify_youtube_error() & recover_playback_track()
        PS->>PRV: Bounded search for identity-matched alternative
        PS-->>API: Verified alternative or honest unavailable status
        API-->>UI: Structured recovery response
        UI->>UI: Switch to verified alternative OR show external YouTube Music link
    end
```

## 4. Feedback & Evolving Taste

- Listener interactions (likes, dislikes, skips, replays, saves) flow through `POST /feedback/events`, `POST /feedback/signal`, and `POST /recommendations/feedback`.
- Feedback updates the listener's evolving taste profile (`profile_versions` table) while preserving historical `SonicDNAProfileV2` snapshots.
- Subsequent recommendations combine the evolving profile, 16D assessment, and strict language preferences.
