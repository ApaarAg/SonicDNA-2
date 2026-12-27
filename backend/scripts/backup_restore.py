"""
SonicDNA M12 Backup, Restore & Integrity Verification CLI.

Supports:
  - Portable SQLAlchemy-level JSON snapshot backup/restore for SQLite & PostgreSQL
  - Native pg_dump / psql support for PostgreSQL when CLI tools are present
  - Schema-version (alembic_version) and per-table row-count integrity verification
  - Production safety guard: refuses destructive restore onto SONICDNA_ENV=production
    unless --force-production-restore is explicitly provided.
"""

from __future__ import annotations

import argparse
import base64
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import Date, DateTime, LargeBinary, create_engine, func, inspect, select, text

# Ensure backend/ is importable regardless of cwd
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import app_database  # noqa: E402

BACKUP_FORMAT_VERSION = "sonicdna-backup-v1"


def _is_production_env() -> bool:
    return (os.getenv("SONICDNA_ENV") or "").strip().lower() in {"production", "prod"}


def _create_target_engine(database_url: Optional[str] = None):
    url = database_url or app_database.resolve_database_url()
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False}, pool_pre_ping=True), url
    return (
        create_engine(
            url,
            pool_pre_ping=True,
            pool_timeout=15,
            connect_args={"connect_timeout": 10},
        ),
        url,
    )


def _serialize_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, date):
        return val.isoformat()
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, (bytes, bytearray)):
        return {"__bytes_b64__": base64.b64encode(bytes(val)).decode("ascii")}
    return val


def _deserialize_value(val: Any, col_type: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, dict) and "__bytes_b64__" in val:
        return base64.b64decode(val["__bytes_b64__"])
    if isinstance(col_type, LargeBinary) and isinstance(val, str):
        return val.encode("utf-8")
    if isinstance(col_type, DateTime) and isinstance(val, str):
        return datetime.fromisoformat(val)
    if isinstance(col_type, Date) and not isinstance(col_type, DateTime) and isinstance(val, str):
        return date.fromisoformat(val)
    return val


def _get_alembic_version(conn) -> Optional[str]:
    inspector = inspect(conn)
    if not inspector.has_table("alembic_version"):
        return None
    row = conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).fetchone()
    return str(row[0]) if row and row[0] is not None else None


def _set_alembic_version(conn, version_num: Optional[str]) -> None:
    if not version_num:
        return
    inspector = inspect(conn)
    if not inspector.has_table("alembic_version"):
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(64) NOT NULL PRIMARY KEY)"))
    conn.execute(text("DELETE FROM alembic_version"))
    conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": version_num})


def backup_database(
    output_path: Path,
    database_url: Optional[str] = None,
    fmt: str = "json",
) -> Dict[str, Any]:
    """Create a backup at output_path using JSON snapshot or pg_dump."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    engine, url = _create_target_engine(database_url)

    try:
        if fmt == "pg_dump":
            if url.startswith("sqlite"):
                raise RuntimeError("pg_dump format is only supported for PostgreSQL URLs.")
            pg_dump_bin = shutil.which("pg_dump")
            if not pg_dump_bin:
                raise RuntimeError("pg_dump binary not found on PATH; use --format json instead.")
            pg_url = url.replace("postgresql+psycopg2://", "postgresql://", 1)
            subprocess.run(
                [pg_dump_bin, "--clean", "--if-exists", "--no-owner", "--file", str(output_path), pg_url],
                check=True,
            )
            return {"format": "pg_dump", "output": str(output_path)}

        app_database._safe_import_module_tables()
        sorted_tables = list(app_database.Base.metadata.sorted_tables)
        tables_data: Dict[str, List[Dict[str, Any]]] = {}
        row_counts: Dict[str, int] = {}
        table_order: List[str] = []

        with engine.connect() as conn:
            inspector = inspect(conn)
            alembic_ver = _get_alembic_version(conn)
            for table in sorted_tables:
                if not inspector.has_table(table.name):
                    continue
                table_order.append(table.name)
                rows = conn.execute(select(table)).mappings().all()
                serialized_rows = [
                    {k: _serialize_value(v) for k, v in dict(row).items()}
                    for row in rows
                ]
                tables_data[table.name] = serialized_rows
                row_counts[table.name] = len(serialized_rows)

        payload = {
            "format": BACKUP_FORMAT_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "dialect": engine.dialect.name,
            "alembic_version": alembic_ver,
            "table_order": table_order,
            "row_counts": row_counts,
            "tables": tables_data,
        }
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload
    finally:
        engine.dispose()


def restore_database(
    backup_path: Path,
    database_url: Optional[str] = None,
    force_production_restore: bool = False,
) -> Dict[str, Any]:
    """Restore a database from a JSON snapshot or pg_dump SQL file."""
    if _is_production_env() and not force_production_restore:
        raise PermissionError(
            "Refusing destructive restore while SONICDNA_ENV=production without --force-production-restore."
        )

    backup_path = Path(backup_path)
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    engine, url = _create_target_engine(database_url)
    try:
        if backup_path.suffix.lower() == ".sql":
            if url.startswith("sqlite"):
                raise RuntimeError("SQL pg_dump restore is only supported for PostgreSQL URLs.")
            psql_bin = shutil.which("psql")
            if not psql_bin:
                raise RuntimeError("psql binary not found on PATH.")
            pg_url = url.replace("postgresql+psycopg2://", "postgresql://", 1)
            subprocess.run([psql_bin, pg_url, "-v", "ON_ERROR_STOP=1", "-f", str(backup_path)], check=True)
            return {"format": "pg_dump", "restored_from": str(backup_path)}

        payload = json.loads(backup_path.read_text(encoding="utf-8"))
        if payload.get("format") != BACKUP_FORMAT_VERSION:
            raise ValueError(f"Unsupported backup format: {payload.get('format')}")

        app_database._safe_import_module_tables()
        app_database.Base.metadata.create_all(bind=engine, checkfirst=True)

        sorted_tables = list(app_database.Base.metadata.sorted_tables)
        tables_by_name = {t.name: t for t in sorted_tables}
        tables_data: Dict[str, List[Dict[str, Any]]] = payload.get("tables", {})

        with engine.begin() as conn:
            if engine.dialect.name == "sqlite":
                conn.execute(text("PRAGMA foreign_keys=OFF"))

            # Delete in reverse FK order
            for table in reversed(sorted_tables):
                if table.name in tables_data:
                    conn.execute(table.delete())

            # Insert in forward FK order
            restored_counts: Dict[str, int] = {}
            for table in sorted_tables:
                rows = tables_data.get(table.name)
                if not rows:
                    if table.name in tables_data:
                        restored_counts[table.name] = 0
                    continue
                col_types = {col.name: col.type for col in tables_by_name[table.name].columns}
                parsed_rows = [
                    {
                        k: _deserialize_value(v, col_types.get(k))
                        for k, v in row.items()
                        if k in col_types
                    }
                    for row in rows
                ]
                conn.execute(table.insert(), parsed_rows)
                restored_counts[table.name] = len(parsed_rows)

            _set_alembic_version(conn, payload.get("alembic_version"))

            if engine.dialect.name == "sqlite":
                conn.execute(text("PRAGMA foreign_keys=ON"))

        return {
            "format": BACKUP_FORMAT_VERSION,
            "alembic_version": payload.get("alembic_version"),
            "restored_counts": restored_counts,
        }
    finally:
        engine.dispose()


def verify_backup(
    backup_path: Path,
    database_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify live database schema version and per-table row counts against backup manifest."""
    backup_path = Path(backup_path)
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    payload = json.loads(backup_path.read_text(encoding="utf-8"))
    if payload.get("format") != BACKUP_FORMAT_VERSION:
        raise ValueError(f"Unsupported backup format: {payload.get('format')}")

    expected_counts: Dict[str, int] = payload.get("row_counts", {})
    expected_version = payload.get("alembic_version")

    engine, _ = _create_target_engine(database_url)
    mismatches: List[str] = []
    actual_counts: Dict[str, int] = {}
    actual_version: Optional[str] = None

    try:
        app_database._safe_import_module_tables()
        tables_by_name = {t.name: t for t in app_database.Base.metadata.sorted_tables}

        with engine.connect() as conn:
            inspector = inspect(conn)
            actual_version = _get_alembic_version(conn)
            if expected_version and actual_version != expected_version:
                mismatches.append(
                    f"alembic_version mismatch: expected={expected_version!r}, actual={actual_version!r}"
                )

            for table_name, expected_count in expected_counts.items():
                if not inspector.has_table(table_name):
                    mismatches.append(f"missing table: {table_name}")
                    continue
                table_obj = tables_by_name.get(table_name)
                if table_obj is not None:
                    actual = conn.execute(select(func.count()).select_from(table_obj)).scalar_one()
                else:
                    actual = conn.execute(text(f'SELECT COUNT(*) FROM "{table_name}"')).scalar_one()
                actual_counts[table_name] = int(actual)
                if int(actual) != int(expected_count):
                    mismatches.append(
                        f"row count mismatch for {table_name}: expected={expected_count}, actual={actual}"
                    )

        return {
            "ok": len(mismatches) == 0,
            "alembic_version": actual_version,
            "expected_alembic_version": expected_version,
            "checked_tables": len(expected_counts),
            "actual_counts": actual_counts,
            "mismatches": mismatches,
        }
    finally:
        engine.dispose()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SonicDNA Backup, Restore & Integrity Verification CLI")
    parser.add_argument("--backup", type=Path, help="Write backup snapshot to PATH")
    parser.add_argument("--restore", type=Path, help="Restore database from snapshot PATH")
    parser.add_argument(
        "--verify",
        nargs="?",
        const="__FROM_RESTORE_OR_BACKUP__",
        default=None,
        help="Verify live database integrity against backup PATH (or the --restore/--backup PATH)",
    )
    parser.add_argument(
        "--format",
        choices=["json", "pg_dump"],
        default="json",
        help="Backup format (default: json)",
    )
    parser.add_argument("--database-url", default=None, help="Override DATABASE_URL")
    parser.add_argument(
        "--force-production-restore",
        action="store_true",
        help="Explicitly allow destructive restore when SONICDNA_ENV=production",
    )

    args = parser.parse_args(argv)
    if not any([args.backup, args.restore, args.verify]):
        parser.error("Must specify at least one of --backup, --restore, or --verify")

    try:
        if args.backup:
            result = backup_database(args.backup, database_url=args.database_url, fmt=args.format)
            print(json.dumps({"action": "backup", "status": "ok", "tables": len(result.get("row_counts", {}))}))

        if args.restore:
            result = restore_database(
                args.restore,
                database_url=args.database_url,
                force_production_restore=args.force_production_restore,
            )
            print(json.dumps({"action": "restore", "status": "ok", "alembic_version": result.get("alembic_version")}))

        if args.verify is not None:
            verify_path = args.restore or args.backup if args.verify == "__FROM_RESTORE_OR_BACKUP__" else Path(args.verify)
            if verify_path is None:
                parser.error("--verify requires a backup PATH")
            report = verify_backup(verify_path, database_url=args.database_url)
            print(json.dumps({"action": "verify", **report}))
            if not report["ok"]:
                return 2
        return 0
    except PermissionError as exc:
        print(f"[backup_restore.blocked] {exc}", file=sys.stderr)
        return 3
    except Exception as exc:
        print(f"[backup_restore.error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
