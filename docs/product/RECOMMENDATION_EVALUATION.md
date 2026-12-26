# SonicDNA-2 M6 — Recommendation Architecture & Evaluation

**Implementations:** `backend/independent_catalog.py`, `backend/recommendations.py`, `backend/playlist_generator.py`, `backend/evaluation.py`  
**Verification Suites:** `backend/test_recommendation_evaluation.py` (9 tests), `backend/hybrid_recommendation_test.py` (3 tests), `backend/test_m6_adaptive_listeners.py` (13 tests)

---

## 1. Non-Spotify Hybrid Architecture

- **Candidate Sources:**
  - `independent_catalog.py`: **104** curated tracks (`ind_001`..`ind_104`, 8 per region) across all **13 cultural regions**, complete with all 16 canonical dimensions, `tempo_bpm`, `popularity`, `novelty_score`, `language`, `mood_tags`, `provenance: "sonicdna_independent_catalog_v1"`, and verified local `/audio/...` previews.
  - Non-Spotify regional & offline pools from `PlaylistGenerator` (`_curated_familiar_seed_tracks`, `_internal_discovery_tracks`) and zero-seed `GeminiService.generate_candidates(..., [])`.
- **Zero Spotify Coupling:** `get_user_spotify_tracks`, `SpotifySearchCache`, `SpotifyService._search_tracks_page`, and OpenRouter Spotify prompt forwarding were removed from `RecommendationService`. Returned tracks emit `spotify_uri: "sonicdna:track:<id>"` and `spotify_url: null`.

---

## 2. Five Discovery Modes (`RecRequest.mode`)

| Mode | Behavior |
|---|---|
| `comfort` | High 16D profile fit + familiarity preference stability |
| `adjacent_discovery` | Moderate novelty expanding neighboring styles near dominant DNA traits |
| `cultural_exploration` | Cross-region discovery weighted by `cultural_openness` (supports `region` override) |
| `experimental_discovery` | Lifts old `0.20` exploration cap (up to `0.85` in `PlaylistGenerator`); targets high novelty & complexity scaled by `novelty_tolerance` |
| `mood_discovery` | Aligns tightly with unified mood targets (`calm`, `energetic`, `melancholic`, `happy`, `focused`, `romantic`, `dark`, `upbeat`) |

---

## 3. Ranking, Explainability & Evaluation Metrics (`backend/evaluation.py`)

Every slate enforces zero duplicate tracks, artist diversity caps (`<= 1` pass 1, `<= 2` pass 2), negative-preference exclusion, post-feedback `context_tag` conditioning (`focus_study`, `exercise_high_energy`, etc.), compact 16D `track_features` on every `TrackRecommendation`, and grounded natural-language explanations referencing actual matched dimensions & BPM/genre/region.

New deterministic IR & quality metrics added in `backend/evaluation.py`:
- `compute_precision_at_k(recommended, relevant_ids, k=10)`
- `compute_recall_at_k(recommended, relevant_ids, k=10)`
- `compute_ndcg_at_k(recommended, graded_relevance, k=10)`
- `compute_duplicate_rate(recommended)` (verified `0.0`)
- `compute_negative_preference_violation_rate(recommended, disliked_tracks, disliked_artists)` (verified `0.0`)
- Fixed `intra_list_diversity` to read scalar `track["genre"]` when list `genres`/`artist_genres` are absent
- `evaluate_recommendation_slate(...)`

No claims of superiority over Spotify are made without independent controlled user-study evidence and policy approval.
