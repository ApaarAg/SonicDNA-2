# M11.4 Classic & Famous Song Discovery

**Module:** `backend/recommendations.py`
**Primary Symbol:** `discover_classic_tracks(region=..., language=..., genre=..., artist=..., era=..., profile_dims=..., limit=...)`
**API Endpoint:** `GET /music/classics`

---

## 1. Coverage & Filtering

`discover_classic_tracks` supports discovery across:
- Famous international classics (pop, rock, soul, electronic/alternative)
- Hindi film & evergreen classics
- Regional Indian classics (Tamil, Punjabi, etc.)
- Era filtering (`1970s`, `1980s`, `1990s`, `2000s`, `all`), `language`, `genre`, and `artist` filters.

---

## 2. SonicDNA Personalization

Candidates are scored against the listener's 16D SonicDNA compatibility vector alongside classic prominence (`classic_vocal_song` / `popularity_tier="classic"`), ensuring older tracks are matched to the user's actual taste rather than static lists, with zero fabricated audio/embed URLs.
