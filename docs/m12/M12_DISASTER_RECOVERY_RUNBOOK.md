# M12 Disaster Recovery & Backup/Restore Runbook

**Tooling:** `backend/scripts/backup_restore.py`  
**Verification:** Executed end-to-end backup → wipe/corrupt → restore → integrity check (`test_backup_restore_end_to_end_and_prod_guard` + CI `postgres16-schema-check`).

---

## 1. Recovery Objectives & Honest Scope
- **Target RPO:** <= 24 hours with daily automated managed PostgreSQL snapshots (or <= 5 minutes with managed Point-in-Time Recovery / WAL archiving).
- **Target RTO:** <= 60 minutes for full container + PostgreSQL restore to staging/replacement instance.
- **Secret Dependency:** `SESSION_TOKEN_SECRET`, `SPOTIFY_TOKEN_ENCRYPTION_KEY`, and `SONICDNA_ADMIN_TOKEN` must be backed up in the platform secret manager. Losing `SPOTIFY_TOKEN_ENCRYPTION_KEY` renders stored encrypted Spotify OAuth tokens unreadable (users would need to re-authorize Spotify).

---

## 2. Backup & Restore CLI (`backend/scripts/backup_restore.py`)
Supports both portable SQLAlchemy JSON snapshots (row-order FK-safe export/import with table row-count manifests & Alembic revision metadata) and native `pg_dump` / `psql` when PostgreSQL client binaries are present:

```bash
# 1. Create verified backup snapshot
python backend/scripts/backup_restore.py --backup backups/sonicdna_backup.json

# 2. Verify backup readability and row manifest
python backend/scripts/backup_restore.py --verify backups/sonicdna_backup.json

# 3. Restore into a disposable / staging database (blocked in production unless --force-production-restore)
DATABASE_URL="postgresql://..." python backend/scripts/backup_restore.py --restore backups/sonicdna_backup.json
```

### Safety Guards Verified
- Attempting `--restore` when `SONICDNA_ENV=production` refuses execution unless `--force-production-restore` is explicitly passed.
- Local and CI tests verify full round-trip row-count and Alembic revision preservation after wiping a disposable database.

---

## 3. Incident Playbooks
- **Failed Migration Recovery:** Run `alembic downgrade -1` in `backend/` against staging first, inspect `alembic current` and logs, fix schema conflict, and restore pre-migration backup if data-destructive DDL occurred.
- **Secret Rotation:** Rotate `SESSION_TOKEN_SECRET` (invalidates active sessions safely, forcing clean re-login), `SONICDNA_ADMIN_TOKEN`, or `GEMINI_API_KEY` via hosting platform secret manager and trigger zero-downtime service restart.
- **External Service Outage:** Gemini outages automatically fall back to deterministic NL/explanation handling (`/ready` stays `200`, `dependencies.gemini.status="degraded"`). Spotify outages disable only optional OAuth/playlist export without interrupting assessment, Sonic DNA, or catalog playback.
