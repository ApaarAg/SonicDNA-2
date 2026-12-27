# SonicDNA-2 — Music Source & License Register

**Branch:** `recovery/integration` (`dd32756`)  
**Enforcement Module:** `backend/catalog_pipeline.py`, `backend/real_catalog.py`, `backend/playback_service.py`

---

## 1. Source Terms, Rate Limits & Integration Status

| Source | Access Method & Env Creds | License / Commercial Terms | Attribution Requirement | Rate Limits & Safeguards | Current Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Internet Archive (`internet_archive`)** | Keyless HTTP JSON APIs: `/advancedsearch.php`, `/metadata/{id}`, `/download/{id}/{file}` | Collection/item-specific `licenseurl`; filtered strictly to `CC0-1.0`, `PDM-1.0`, `CC-BY-3.0`, `CC-BY-4.0`. Cover songs & `-NC`/`-ND` excluded. | Mandatory per-track credit stored in `attribution`, `license_id`, `license_url`, `source_url`. | Bounded HTTP retries/backoff (`429`/`5xx`), no SSRF redirects, non-audio suffix exclusion. | **INTEGRATED & VERIFIED** (`24` catalog + `12` assessment recordings) |
| **Jamendo (`jamendo`)** | Official API v3 `https://api.jamendo.com/v3.0/tracks/` via `JAMENDO_CLIENT_ID` | Developer free tier is **strictly Non-Commercial (`NC`)**. Commercial usage requires Jamendo Pro agreement (`licensing@jamendo.com`). | Artist + track + Jamendo license URL required. | Pagination (`limit`/`offset`), Error Code `6`/`11` handling, `-NC`/`-ND` blocked unless explicit `allow_commercial_override=True`; `client_id` redacted from all errors/logs. | **ADAPTER READY** (`status: credentials_unconfigured` when `JAMENDO_CLIENT_ID` unset; zero fabrication) |
| **MusicBrainz (`musicbrainz_enrichment`)** | Keyless WS/2 API `https://musicbrainz.org/ws/2/recording` | Core database metadata is **CC0-1.0** only; carries **zero** audio recording or streaming rights. | N/A for audio (metadata enrichment only). | Mandatory descriptive `User-Agent`; strict `min_interval_sec = 1.1` (`<= 1 req/sec`). Output locked to `availability_state = "metadata_only"`. | **ADAPTER READY** (metadata enrichment only; cannot promote to playable) |
| **Free Music Archive (`fma`)** | Legacy API deprecated/unavailable after ownership transitions | Per-track mixed licenses (many `-NC` / `-ND` / custom). | Per-track CC attribution if pre-vetted local export supplied. | Makes zero network calls by default; rejects `-NC`/`-ND` if pre-vetted JSON supplied. | **DEPRECATED / BLOCKED** (`status: deprecated_api_unavailable`) |
| **Spotify (`spotify`)** | Optional OAuth (`/spotify/*`) with `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` | Developer Platform Policy: personal/dev tier non-commercial, multi-user KYB business approval required; Feb 2026 restricted endpoints & content isolation rules. | Spotify brand/link rules if exporting user-authorized URIs only. | Hard-blocked from entering `CatalogIngestionPipeline`, `PlaybackService`, `SonicDNAProfileV2`, `recommendations.py`, and `gemini_adapter.py`. | **ISOLATED / SEPARATE** (`UNSET` in local env) |

---

## 2. Permitted vs. Quarantined Licenses (`AVAILABILITY_STATES`)

All records passing through `CatalogIngestionPipeline`, `real_catalog.py`, and `PlaybackService` resolve deterministically to one of six explicit states:

1. `verified_playable`: Explicit allowlisted open license (`CC0-1.0`, `PDM-1.0`, `CC-BY-3.0`, `CC-BY-4.0`, or explicit `JAMENDO-COMMERCIAL`), non-silent audio verified on disk or over safe public HTTPS, valid attribution.
2. `verified_preview_only`: Same strict license/audio verification when source grants preview excerpt only (`is_preview_only=True`).
3. `metadata_only`: Descriptive/illustrative metadata without verified playable audio (MusicBrainz WS/2 metadata, legacy 260 `INDEPENDENT_CATALOG` records). Never renders Play controls.
4. `temporarily_unavailable`: Valid licensed recording whose remote probe failed, stream URL expired, or user reported transient playback error.
5. `rights_unverified`: Missing or unallowlisted license strings (`"All Rights Reserved"`, `"unknown"`, missing `license_id`, etc.) — fails closed, never playable.
6. `quarantined`: Explicitly prohibited `-NC` (`non-commercial`, spaced `CC BY NC`), `-ND` (`no-derivatives`, spaced `CC BY ND`), `spotify` URLs/fields (`*.spotify.com`, `*.scdn.co`, `spotify_uri`), cover/karaoke heuristics, zero-byte/silent placeholder files (`cd0f7e9949f84e1f`), or SSRF/path-traversal payloads.
