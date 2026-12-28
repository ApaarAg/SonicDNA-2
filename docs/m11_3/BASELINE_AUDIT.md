# M11.3 Baseline Audit

**Repository:** `https://github.com/ApaarAg/SonicDNA-2`
**Branch:** `recovery/integration`
**Baseline Commit:** `68ef9e9f688c13b46cd4113f0bde2fecd9e6e1fe`
**Protected Branch (`main`):** `b33430857e997f6f4cea127074be8c856fa78808` (untouched)

---

## 1. Baseline Provider Capabilities (`music_providers.py`)

Inspected via `music_providers.get_default_registry().list_capabilities()`:

| Provider ID | Configured (Local Dev) | Search | Direct Playback | Embedded Playback | Notes |
|---|---|---|---|---|---|
| `local_catalog` | `True` | `True` | `True` | `False` | 614 verified CC/Public Domain tracks |
| `ytmusic_discovery` | `True` | `True` | `False` | `False` | `ytmusicapi 1.12.5` discovery/metadata only |
| `youtube_embed` | `True` | `False` | `False` | `True` | `youtube-nocookie.com/embed/{videoId}` + oEmbed |
| `jamendo` | `False` (local) | `True` | `True` | `False` | Requires `JAMENDO_CLIENT_ID` |

---

## 2. Secrets & CI Configuration Audit

- **GitHub Actions Repository Secrets (`gh secret list`):**
  - `GEMINI_API_KEY`: present (`2026-12-27T14:20:09Z`), wired to `gemini-live-integration` job in `.github/workflows/ci.yml`.
  - `JAMENDO_CLIENT_ID`: present (`2026-12-28T06:06:06Z`), **not yet wired** into `.github/workflows/ci.yml` â€” M11.3 will add a `jamendo-live-integration` job receiving `JAMENDO_CLIENT_ID: ${{ secrets.JAMENDO_CLIENT_ID }}`.
- **Local Environment:** Neither `JAMENDO_CLIENT_ID` nor `GEMINI_API_KEY` is set in the local workstation environment (`LOCAL_JAMENDO_SET=False`, `LOCAL_GEMINI_SET=False`), so live Jamendo & Gemini tests run in GitHub Actions CI without exposing secrets locally or in git.

---

## 3. Baseline Test & CI Status

- M11.2 CI run [#52234922648](https://github.com/ApaarAg/SonicDNA-2/actions/runs/52234922648) on `68ef9e9`: `backend-and-frontend`, `postgres16-schema-check`, `docker-build`, and `gemini-live-integration` all passed (`conclusion: success`).
- Local M11.2 suite: `16 passed`; full offline suite: `320 passed, 3 skipped`; live E2E: `4 passed`.

---

## 4. Gaps Targeted by M11.3

1. **No Adaptive Query Router:** Searches do not route by query intent, expand regional/mood queries, run parallel bounded-timeout requests, or manage circuit breakers / provider health.
2. **Basic Deduplication:** Current `(artist, title)` matching does not distinguish `live`, `remix`, `acoustic`, `remaster`, `instrumental`, or `cover` recording versions.
3. **2-Class Vocal Heuristic:** Needs 5-class vocal/instrumental intelligence (`vocal`, `instrumental`, `minimal_vocal`, `mixed`, `unknown`) with explicit confidence and no `unknown -> instrumental` default.
4. **Source-Independent Scoring & Multi-Signal Feedback:** Needs explicit separation of musical relevance from provider availability, plus confidence-weighted feedback with single-skip protection.
5. **Live Jamendo CI Verification:** Needs `jamendo-live-integration` job in `.github/workflows/ci.yml` using `${{ secrets.JAMENDO_CLIENT_ID }}`.
