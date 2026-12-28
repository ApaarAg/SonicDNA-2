# M12 PostgreSQL 16 Readiness & Alembic Migrations

**Modules:** `backend/app_database.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/`

---

## 1. PostgreSQL 16 Connection & Reliability Hardening
- **Timeouts & Pooling (`backend/app_database.py::_init_resilient_engine`):**
  - `pool_size=10`, `max_overflow=20`, `pool_recycle=300`, `pool_pre_ping=True`, `pool_timeout=15`, and `connect_args={"connect_timeout": 10}` for PostgreSQL.
  - Prevents multi-minute TCP hangs during container/Render startup when an upstream PostgreSQL instance is waking or unreachable.
- **Production SQLite Guard:** `SONICDNA_REQUIRE_POSTGRES=1` (and `SONICDNA_ENV=production` without `SONICDNA_ALLOW_SQLITE_PERSISTENCE=1`) fails fast on startup if `DATABASE_URL` is missing or points to SQLite.
- **Live Connectivity Check (`check_database_health()`):** Runs `SELECT 1` with `time.perf_counter()` latency tracking and credential-redacted error reporting (`_sanitize_db_error()`).

---

## 2. Alembic Migration Chain
- **`backend/alembic.ini` & `backend/alembic/env.py`:**
  - Registers all modular ORM tables via `app_database._safe_import_module_tables()` before loading `Base.metadata`.
  - Uses `fileConfig(config.config_file_name, disable_existing_loggers=False)` so running Alembic programmatically never disables `sonicdna.http` or application loggers.
- **Revision `0001_m12_baseline_schema`:** Creates/syncs all `Base.metadata` tables (`checkfirst=True`) and applies missing pre-M12 column additions safely with reversible `downgrade()`.
- **Revision `0002_m12_hot_path_indexes`:** Adds idempotent query indexes (`ix_genome_snapshots_user_created`, `ix_feedback_events_user_created`, `ix_assessment_sessions_user_status`, `ix_generated_playlists_user_updated`, `ix_profile_versions_user_active`, `ix_taste_drift_user_recorded`) and drops them cleanly in `downgrade()`.

---

## 3. Verified Database Tests (`test_m12_postgres_and_migrations.py`, `6/6` Passed)
- Clean database `alembic upgrade head` -> `downgrade -1` -> re-`upgrade head`.
- Pre-M12 existing database (`users` created prior to `alembic_version`) stamped/upgraded cleanly without data loss.
- `check_database_health()` live `SELECT 1` timing and failure isolation.
- Concurrent user registrations (`ThreadPoolExecutor`), concurrent playlist modifications, SQLAlchemy transaction rollback, and database disconnection/reconnection recovery.
- Remote CI job `postgres16-schema-check` validates `alembic upgrade head`, table/index presence, and backup/restore round-trip against live `postgres:16-alpine`.
