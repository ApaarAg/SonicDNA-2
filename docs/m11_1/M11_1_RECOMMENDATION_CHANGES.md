# M11.1 Recommendation & Natural-Language Vocal Awareness Report

**Modules Modified:** `backend/recommendations.py`, `backend/nl_discovery.py`, `backend/gemini_adapter.py`, `backend/main.py`, `frontend/index.html`

---

## 1. Recommendation Engine Upgrades
- **`vocal_status` Metadata Propagation:** `RecommendationService`, `nl_discovery.py`, and `_normalize_user_recommendation_track()` propagate `vocal_status` (`vocal`, `instrumental`, `mixed`, `spoken_word`, `unknown`) on all catalog and recommendation responses.
- **Explicit Vocal Preference Handling (`filter_constraints` & Scoring):**
  - `vocal_preference="vocal"`: Filters to verified `"vocal"` / `"mixed"` tracks (never forcing instrumental-only tracks when vocal tracks exist).
  - `vocal_preference="instrumental"`: Strictly prioritizes verified `"instrumental"` tracks (never forcing vocals).
  - `vocal_preference="minimal_vocal"`: Enforces `vocal_vs_instrumental <= 0.50` and rejects `"vocal"` tracks.
  - `vocal_preference="mixed"` / `"both"`: Balances `"vocal"`, `"mixed"`, and `"instrumental"` tracks.
  - **Default Unspecified Preference:** Enforces vocal/instrumental diversity balance when vocal tracks are eligible so default user slates are not flooded with all-instrumental tracks.
- **Track Card UI (`#rec-grid`):** Renders `.rec-vocal-badge` (`VOCAL`, `INSTRUMENTAL`, `MIXED`, `SPOKEN WORD`) cleanly on cards.

---

## 2. Natural-Language Intent Parsing (`gemini_adapter.py` + `nl_discovery.py`)
Verified across all five prompt archetypes (`test_nl_intent_and_discovery_five_vocal_prompts` passed + live Chrome NL discovery verified `12/12` `VOCAL` badges):
- `"Recommend emotional songs with beautiful vocals."` → `vocal_preference="vocal"`
- `"Find real singers with powerful voices."` → `vocal_preference="vocal"`
- `"Mix cinematic instrumentals with vocal songs."` → `vocal_preference="mixed"`
- `"Find Hindi indie songs with acoustic instrumentation."` → language/genre/acoustic awareness (honest matching without inventing non-catalog tracks)
- `"Recommend atmospheric music with both singing and instrumental sections."` → `vocal_preference="mixed"`
