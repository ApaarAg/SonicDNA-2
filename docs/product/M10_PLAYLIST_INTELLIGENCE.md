# SonicDNA-2 — M10 Playlist Intelligence & Ownership Persistence

**Modules:** [backend/playlist_generator.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/playlist_generator.py), [backend/app_database.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/app_database.py), [backend/main.py](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/backend/main.py)

---

## 1. Playlist Intelligence Pipeline (`generate_intelligent_playlist`)

Supports generation from 16D Sonic DNA, mood, activity (`workout`, `studying`, `sleep`, `commute`, `relaxation`, `deep_focus`), target energy, explicit genres, language, listening context, familiarity/novelty mode (`familiar`, `unfamiliar`, `balanced`), real duration budget (`target_minutes`), saved-track seeds (`seed_tracks` / `find_similar_tracks`), and natural-language requests (`POST /playlists/generate-from-prompt`):

1. **Eligibility & License Guard (`_m10_is_eligible_track`):** Rejects `quarantined`, `rights_unverified`, `temporarily_unavailable`, zero-byte/silent files, `/audio/*` silent placeholders, `-NC`/`-ND`/unverified licenses (via shared `catalog_pipeline` detectors), `spotify`/`scdn.co` references across metadata/URLs, and unsafe URLs.
2. **Confidence-Weighted Scoring & Strict Word-Boundary Filtering (`_m10_matches_strict_filters`):** Uses word/tag boundary matching on `genre`/`subgenre` (preventing e.g. `classical` from matching `neoclassical`) and returns empty/fewer results honestly (`shortfall: true`) instead of padding with fake tracks.
3. **Budgeting & Diversity:** Enforces per-artist caps (`artist_cap=2`), duplicate elimination, and honest duration summing using real `duration_sec` / `preview_clip_durations` vs `full_track_durations` (zero fabricated `3:30` durations; sets `shortfall=true` when 15s preview clips cannot reach long `target_minutes`).
4. **Sequence Optimization & Smooth Transitions:** Orders tracks deterministically for `gradual_build` (monotonic ascending energy), `cooldown` (descending energy), `peak_wave` (~65% climax curve), or `steady` transition minimization, emitting per-step `transition_scores` and `flow_summary`.

---

## 2. Full Playlist Management & Persistence APIs (`GeneratedPlaylist`)

`GeneratedPlaylist` (`backend/app_database.py`) was extended via idempotent SQLite & PostgreSQL migrations (`migrate_database()` using regex-validated `_ensure_column`) with `updated_at`, `source_type`, `energy_curve`, `mood`, `activity`, `duration_minutes`, `is_custom_edited`, and `prompt_summary`. Legacy `/playlist/session/{cluster_id}`, `/playlist/seasonal`, and `/playlist/discovery` also draw from verified real tracks when Spotify tracks are unavailable.

| Endpoint | Responsibility | Security & Ownership Controls |
| :--- | :--- | :--- |
| `POST /playlists/generate-from-prompt` | NL / parameter playlist creation & optional save | `_require_authenticated_user` (`401`), stripped prompt injection, real-catalog only |
| `POST /playlists` | Create/save custom playlist | `_require_authenticated_user` (`401`), validates/sanitizes all tracks |
| `GET /playlists` | List user's saved playlists | Scoped strictly to `GeneratedPlaylist.user_id == user_id` |
| `GET /playlists/{playlist_id}` | Load single playlist & track ordering | `404` missing, `403` non-owner IDOR block |
| `PATCH /playlists/{playlist_id}` | Rename & edit description/metadata | `403` cross-user blocked, `400` blank name |
| `POST /playlists/{playlist_id}/tracks` | Append recommendation or similar track | Duplicate guard (`409`), `_m10_is_eligible_track` + URL sanitization |
| `DELETE /playlists/{playlist_id}/tracks/{item_ref}` | Remove by `track_id` or 1-based position | Re-indexes `position` deterministically; `403` non-owner |
| `PUT /playlists/{playlist_id}/reorder` | Reorder tracks by `ordered_track_ids` | Strict duplicate-free permutation check (`400` mismatch), persists order |
| `POST /playlists/{playlist_id}/duplicate` | Duplicate playlist cleanly | Deep copies sanitized tracks under owner `user_id` |
| `DELETE /playlists/{playlist_id}` | Delete saved playlist | `404` missing, `403` non-owner blocked |
| `POST /playlists/{playlist_id}/regenerate` | Re-run selection/flow & save update | Preserves ownership; supports custom edit guard |

**Persistence Sanitization (`sanitize_playlist_for_persistence`):** Preserves verified playback/attribution/duration/16D metadata across logout/login reloads while stripping tokens (`access_token`, `session_token`, `api_key`, etc.), stripping query-string secrets, blocking `/audio/` placeholders, and nullifying `javascript:`, `data:`, `file:`, and loopback/private/link-local SSRF URLs.
