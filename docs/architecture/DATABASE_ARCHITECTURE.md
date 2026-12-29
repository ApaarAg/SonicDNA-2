# Database Architecture

## 1. Engine & Environment Support

- **Production Database**: PostgreSQL 16 (`postgres:16-alpine` in Docker Compose; managed PostgreSQL/Supabase in hosted deployments).
- **Development / Test Fallback**: SQLite when `SONICDNA_ALLOW_SQLITE_PERSISTENCE=1`. Production enforces PostgreSQL when `SONICDNA_REQUIRE_POSTGRES=1`.
- **ORM & Migrations**: SQLAlchemy (`backend/app_database.py` `Base.metadata`, with 29 tables declared across `app_database.py` and feature router modules) and Alembic versioned migrations (`backend/alembic/versions/`):
  - `0001_m12_baseline_schema.py` — baseline schema across all application tables.
  - `0002_m12_hot_path_indexes.py` — performance indexes on hot query paths.

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ genome_snapshots : owns
    users ||--o{ profile_versions : versions
    users ||--o{ assessment_sessions : takes
    assessment_sessions ||--o{ assessment_events : records
    users ||--o{ generated_playlists : creates
    users ||--o{ preference_feedback_events : submits
    users ||--o{ taste_drift_snapshots : tracks
    users ||--o{ share_links : shares
    users ||--o{ share_links_manager : manages
    users ||--o{ password_reset_tokens : requests
    users ||--o{ email_queue : receives
    users ||--o{ identity_readings : generates
    users ||--o{ user_locations : locates
    users ||--o{ leaderboard_entries : ranks
    users ||--o{ compatibility_invites : sends
    users ||--o{ compatibility_readings : reads
    users ||--o{ genome_comparisons : compares
    users ||--o{ user_similarities : links
    users ||--o{ spotify_connections : legacy_table
    atlas_country_nodes ||--o{ atlas_country_links : connects
    atlas_country_nodes ||--o{ atlas_discovery_paths : routes
```

## 3. Complete Table Inventory (29 Tables)

| Domain | Tables |
| --- | --- |
| Identity & Auth | `users`, `password_reset_tokens`, `email_queue`, `spotify_connections` *(legacy schema retained for migration compatibility)* |
| Taste & Assessment | `genome_snapshots`, `profile_versions`, `assessment_sessions`, `assessment_events`, `taste_drift_snapshots`, `identity_readings` |
| Discovery & Feedback | `generated_playlists`, `preference_feedback_events`, `recommendation_cache`, `spotify_tracks`, `spotify_search_cache` *(legacy cache names)* |
| Social & Sharing | `share_links`, `share_links_manager`, `compatibility_invites`, `compatibility_readings`, `genome_comparisons`, `user_similarities`, `social_clusters` |
| Atlas & Leaderboards | `atlas_country_nodes`, `atlas_country_links`, `atlas_discovery_paths`, `user_locations`, `leaderboard_entries`, `leaderboard_recalc_logs` |
| Config | `local_model_configs` |

## 4. Key Integrity & Isolation Guarantees

- **User Isolation**: User-owned reads, exports (`GET /auth/export`), mutations, and deletions (`DELETE /auth/me`) scope queries to the authenticated user identity.
- **Profile Version Serialization**: `_profile_version_to_dict` in `app_database.py` preserves `SonicDNAProfileV2` `DimensionEstimate` structures and only flattens when `row.source == "evolving_taste"`.
- **Transaction Boundaries**: SQLAlchemy sessions are scoped per operation/request with explicit commit/rollback handling.
- **PostgreSQL 16 Verification**: CI runs `postgres16-schema-check` on every push — running Alembic migrations against real PostgreSQL 16, verifying tables and indexes, and executing a backup/restore round-trip check.
- **Retention**: Account deletion removes user-owned data; quote history in `quote_engine.py` is bounded in-memory per user ID to prevent unbounded growth.
