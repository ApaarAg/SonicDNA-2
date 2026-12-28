# M11.3 Source-Independent Recommendation Architecture & Feedback Learning

**Modules:** `backend/recommendations.py`, `backend/nl_discovery.py`

---

## 1. Six-Stage Source-Independent Pipeline

Recommendations are cleanly separated into six independently testable stages:

1. **`discover_candidates`** â€” Gathers eligible candidates from `local_catalog` and optional external discovery (`AdaptiveQueryRouter` / `ProviderRegistry`).
2. **`normalize_candidates`** â€” Maps local, Jamendo, and YouTube Music tracks into unified 16D Sonic DNA vectors, normalized metadata, recording version, and 5-class vocal classification. Strips any Spotify-contaminated entries.
3. **`score_musical_relevance`** â€” Computes musical similarity **strictly independent of `provider_id`** (using 16D Sonic DNA similarity, mood/genre/tempo/energy/instrumentation compatibility, vocal preference alignment, novelty, and confidence). A YouTube Music track never receives an artificial relevance boost over Jamendo or Local Catalog.
4. **`select_diverse_candidates`** â€” Enforces artist diversity and deduplication while preserving distinct recording versions.
5. **`filter_playback_eligibility`** â€” Applies playback route/availability rules and explicit vocal/instrumental filters without distorting underlying musical similarity.
6. **`deliver_recommendations`** â€” Emits final ranked results with explainability metadata and playback route details.

---

## 2. Confidence-Weighted Multi-Signal Feedback

- **Supported Signals (`record_user_feedback_signal`):** `like`, `dislike`, `skip`, `replay`, `completed_listen`, `playlist_add`, `manual_search`, and explicit `vocal_preference`.
- **Key Safeguards:**
  - **Strict User Isolation:** Feedback state is keyed per authenticated `user_id`; one user's signals never leak to another user.
  - **Single-Skip Protection:** A single `skip` applies only a small, temporary negative weight and **never** permanently buries a track (requires repeated negative signals or explicit `dislike`).
  - **Confidence Weighting & Exponential Decay:** Explicit actions (`like`, `dislike`, `playlist_add`) carry higher confidence than passive signals (`skip`), and older signals decay smoothly over time.
  - **Same-Artist Multi-Modal Support:** The same artist can surface both `vocal` and `instrumental` tracks according to the listener's active preference.
