"""
M12 Workstream 1 Test Suite:
  - Alembic clean DB upgrade/downgrade/re-upgrade & pre-M12 upgrade
  - check_database_health() success, latency, and credential-safe error handling
  - PostgreSQL connect_timeout=10 & pool_timeout=15 configuration
  - Concurrent user registration, concurrent playlist modifications, transaction rollback,
    and simulated DB interruption/reconnection recovery
  - End-to-end backup -> wipe/corrupt -> restore -> verify via scripts/backup_restore.py
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

import app_database

_BACKEND_DIR = Path(__file__).resolve().parent
_ALEMBIC_INI = _BACKEND_DIR / "alembic.ini"
_BACKUP_SCRIPT = _BACKEND_DIR / "scripts" / "backup_restore.py"

_EXPECTED_HOT_INDEXES = {
    "genome_snapshots": "ix_genome_snapshots_user_created",
    "preference_feedback_events": "ix_feedback_events_user_created",
    "assessment_sessions": "ix_assessment_sessions_user_status",
    "generated_playlists": "ix_generated_playlists_user_updated",
    "profile_versions": "ix_profile_versions_user_active",
    "taste_drift_snapshots": "ix_taste_drift_user_recorded",
}


def _make_alembic_cfg(db_url: str) -> Config:
    cfg = Config(str(_ALEMBIC_INI))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


def test_alembic_upgrade_downgrade_reupgrade_clean_db(tmp_path, monkeypatch):
    db_path = tmp_path / "clean_alembic.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = _make_alembic_cfg(db_url)
    command.upgrade(cfg, "head")

    eng = create_engine(db_url)
    try:
        insp = inspect(eng)
        tables = set(insp.get_table_names())
        assert "users" in tables
        assert "generated_playlists" in tables
        assert "genome_snapshots" in tables
        assert "alembic_version" in tables

        for table_name, idx_name in _EXPECTED_HOT_INDEXES.items():
            idx_names = {i["name"] for i in insp.get_indexes(table_name)}
            assert idx_name in idx_names, f"Missing index {idx_name} on {table_name}"
    finally:
        eng.dispose()

    # Downgrade -1 removes hot-path indexes cleanly
    command.downgrade(cfg, "-1")
    eng = create_engine(db_url)
    try:
        insp = inspect(eng)
        for table_name, idx_name in _EXPECTED_HOT_INDEXES.items():
            idx_names = {i["name"] for i in insp.get_indexes(table_name)}
            assert idx_name not in idx_names, f"Index {idx_name} should have been dropped"
        assert "users" in set(insp.get_table_names())
    finally:
        eng.dispose()

    # Re-upgrade head restores hot-path indexes cleanly
    command.upgrade(cfg, "head")
    eng = create_engine(db_url)
    try:
        insp = inspect(eng)
        for table_name, idx_name in _EXPECTED_HOT_INDEXES.items():
            idx_names = {i["name"] for i in insp.get_indexes(table_name)}
            assert idx_name in idx_names
    finally:
        eng.dispose()


def test_alembic_upgrade_pre_m12_database(tmp_path, monkeypatch):
    """Simulate a pre-M12 DB that already has a legacy `users` table without password_hash/token_version."""
    db_path = tmp_path / "pre_m12.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    raw_conn = sqlite3.connect(str(db_path))
    try:
        raw_conn.execute(
            """
            CREATE TABLE users (
                id VARCHAR(36) PRIMARY KEY,
                display_name VARCHAR(255),
                email VARCHAR(255),
                archetype VARCHAR(80),
                shadow_archetype VARCHAR(80),
                created_at DATETIME,
                last_seen DATETIME
            )
            """
        )
        raw_conn.execute(
            "INSERT INTO users (id, display_name, email) VALUES (?, ?, ?)",
            ("legacy-user-1", "Legacy Listener", "legacy@example.com"),
        )
        raw_conn.commit()
    finally:
        raw_conn.close()

    monkeypatch.setenv("DATABASE_URL", db_url)
    cfg = _make_alembic_cfg(db_url)
    command.upgrade(cfg, "head")

    eng = create_engine(db_url)
    try:
        insp = inspect(eng)
        user_cols = {c["name"] for c in insp.get_columns("users")}
        assert "password_hash" in user_cols
        assert "token_version" in user_cols

        with eng.connect() as conn:
            row = conn.execute(
                text("SELECT display_name, token_version FROM users WHERE id = 'legacy-user-1'")
            ).fetchone()
            assert row is not None
            assert row[0] == "Legacy Listener"
            assert row[1] == 1

        # Verify migrate_database() remains idempotent after Alembic upgrade
        original_engine = app_database.engine
        try:
            app_database.engine = eng
            app_database.migrate_database()
        finally:
            app_database.engine = original_engine
    finally:
        eng.dispose()


def test_check_database_health_success_and_safe_failure(monkeypatch):
    health = app_database.check_database_health()
    assert health["status"] == "ok"
    assert health["connected"] is True
    assert health["dialect"] == app_database.engine.dialect.name
    assert isinstance(health["latency_ms"], float)
    assert health["latency_ms"] >= 0.0
    assert health["error"] is None

    class _FailingEngine:
        class dialect:
            name = "postgresql"

        def connect(self):
            raise RuntimeError(
                "could not connect to postgresql+psycopg2://admin:SuperSecretPass99@db.example.com:5432/prod"
            )

    monkeypatch.setattr(app_database, "engine", _FailingEngine())
    failed = app_database.check_database_health()
    assert failed["status"] == "error"
    assert failed["connected"] is False
    assert failed["error"] is not None
    assert "SuperSecretPass99" not in failed["error"]
    assert "db.example.com" not in failed["error"]
    assert "[REDACTED_DB_URL]" in failed["error"]


def test_postgres_engine_timeouts_configured(monkeypatch):
    captured_kwargs = {}

    class _DummyConn:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    class _DummyEngine:
        class dialect:
            name = "postgresql"

        def connect(self):
            return _DummyConn()

    def _fake_create_engine(url, **kwargs):
        captured_kwargs.update(kwargs)
        return _DummyEngine()

    monkeypatch.setattr(app_database, "create_engine", _fake_create_engine)
    eng, resolved = app_database._init_resilient_engine("postgresql+psycopg2://u:p@localhost:5432/sonicdna")
    assert eng is not None
    assert resolved.startswith("postgresql+psycopg2://")
    assert captured_kwargs["pool_size"] == 10
    assert captured_kwargs["max_overflow"] == 20
    assert captured_kwargs["pool_recycle"] == 300
    assert captured_kwargs["pool_timeout"] == 15
    assert captured_kwargs["pool_pre_ping"] is True
    assert captured_kwargs["connect_args"] == {"connect_timeout": 10}


def test_concurrency_rollback_and_reconnection_recovery(tmp_path):
    db_path = tmp_path / "concurrency.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    eng = create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30}, pool_pre_ping=True)
    app_database._enable_sqlite_foreign_keys(eng)
    app_database._safe_import_module_tables()
    app_database.Base.metadata.create_all(bind=eng, checkfirst=True)
    LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)

    try:
        # 1. Concurrent user registration
        def _register_user(idx: int) -> str:
            uid = f"conc-user-{idx}-{uuid.uuid4()}"
            with LocalSession() as db:
                db.add(
                    app_database.User(
                        id=uid,
                        display_name=f"User {idx}",
                        email=f"user{idx}_{uuid.uuid4().hex[:6]}@example.com",
                    )
                )
                db.commit()
            return uid

        with ThreadPoolExecutor(max_workers=6) as pool:
            user_ids = list(pool.map(_register_user, range(12)))
        assert len(set(user_ids)) == 12

        # 2. Concurrent playlist modifications
        owner_id = user_ids[0]
        playlist_ids = []
        with LocalSession() as db:
            for i in range(6):
                pid = str(uuid.uuid4())
                db.add(
                    app_database.GeneratedPlaylist(
                        id=pid,
                        user_id=owner_id,
                        playlist_name=f"Initial {i}",
                        tracks="[]",
                    )
                )
                playlist_ids.append(pid)
            db.commit()

        def _update_playlist(pid: str) -> None:
            with LocalSession() as db:
                pl = db.get(app_database.GeneratedPlaylist, pid)
                assert pl is not None
                pl.playlist_name = f"Updated-{pid[:8]}"
                pl.is_custom_edited = True
                db.commit()

        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(_update_playlist, playlist_ids))

        with LocalSession() as db:
            updated = (
                db.query(app_database.GeneratedPlaylist)
                .filter(app_database.GeneratedPlaylist.user_id == owner_id)
                .all()
            )
            assert len(updated) == 6
            assert all(p.is_custom_edited and p.playlist_name.startswith("Updated-") for p in updated)

        # 3. Transaction rollback leaves no partial state
        rolled_back_uid = str(uuid.uuid4())
        with LocalSession() as db:
            db.add(app_database.User(id=rolled_back_uid, display_name="Rollback", email="rb@example.com"))
            db.flush()
            db.rollback()
        with LocalSession() as db:
            assert db.get(app_database.User, rolled_back_uid) is None

        # 4. Simulated DB interruption / pool dispose -> reconnection recovery
        eng.dispose()
        with eng.connect() as conn:
            assert conn.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        eng.dispose()


def test_backup_restore_end_to_end_and_prod_guard(tmp_path):
    db_path = tmp_path / "dr_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    backup_file = tmp_path / "snapshot.json"

    cfg = _make_alembic_cfg(db_url)
    command.upgrade(cfg, "head")

    eng = create_engine(db_url, connect_args={"check_same_thread": False})
    app_database._enable_sqlite_foreign_keys(eng)
    LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    try:
        uid = str(uuid.uuid4())
        pid = str(uuid.uuid4())
        with LocalSession() as db:
            db.add(app_database.User(id=uid, display_name="DR User", email="dr@example.com"))
            db.flush()
            db.add(
                app_database.GeneratedPlaylist(
                    id=pid,
                    user_id=uid,
                    playlist_name="DR Playlist",
                    tracks='[{"id":"t1"}]',
                )
            )
            db.commit()
    finally:
        eng.dispose()

    env = os.environ.copy()
    env["SONICDNA_ENV"] = "development"
    env["DISABLE_EMAIL_SCHEDULER"] = "1"
    env["DATABASE_URL"] = db_url

    # 1. Backup
    res_backup = subprocess.run(
        [sys.executable, str(_BACKUP_SCRIPT), "--backup", str(backup_file), "--database-url", db_url],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    assert '"status": "ok"' in res_backup.stdout
    assert backup_file.exists()

    # 2. Verify before corruption
    res_verify_ok = subprocess.run(
        [sys.executable, str(_BACKUP_SCRIPT), "--verify", str(backup_file), "--database-url", db_url],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    assert json.loads(res_verify_ok.stdout)["ok"] is True

    # 3. Wipe / corrupt disposable DB
    eng = create_engine(db_url, connect_args={"check_same_thread": False})
    try:
        with eng.begin() as conn:
            conn.execute(text("DELETE FROM generated_playlists"))
            conn.execute(text("DELETE FROM users"))
    finally:
        eng.dispose()

    # Verify detects mismatch after wipe
    res_verify_fail = subprocess.run(
        [sys.executable, str(_BACKUP_SCRIPT), "--verify", str(backup_file), "--database-url", db_url],
        capture_output=True,
        text=True,
        env=env,
    )
    assert res_verify_fail.returncode != 0

    # 4. Production guard refuses destructive restore without --force-production-restore
    prod_env = env.copy()
    prod_env["SONICDNA_ENV"] = "production"
    prod_env["SONICDNA_ALLOW_SQLITE_PERSISTENCE"] = "1"
    res_prod_blocked = subprocess.run(
        [sys.executable, str(_BACKUP_SCRIPT), "--restore", str(backup_file), "--database-url", db_url],
        capture_output=True,
        text=True,
        env=prod_env,
    )
    assert res_prod_blocked.returncode != 0
    assert "force-production-restore" in res_prod_blocked.stderr

    # 5. Restore & verify in development
    res_restore = subprocess.run(
        [
            sys.executable,
            str(_BACKUP_SCRIPT),
            "--restore",
            str(backup_file),
            "--verify",
            "--database-url",
            db_url,
        ],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    lines = [json.loads(line) for line in res_restore.stdout.strip().splitlines() if line.strip()]
    assert any(item.get("action") == "restore" and item.get("status") == "ok" for item in lines)
    assert any(item.get("action") == "verify" and item.get("ok") is True for item in lines)
