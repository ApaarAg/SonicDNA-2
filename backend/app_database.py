"""
app_database.py
===============
SonicDNA — Unified SQLAlchemy 2.0 Persistence Layer for Supabase (PostgreSQL).

Consolidates all database access, models, connections, and domain operations.
Eliminates legacy MS SQL / pyodbc and provides robust pooling and native UUID support.
"""

from __future__ import annotations

import ipaddress
import json
import math
import os
import re
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Mapping, Optional, Sequence
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    create_engine,
    desc,
    event,
    func,
    inspect,
    or_,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker, validates
from sqlalchemy.types import TypeDecorator


class GUID(TypeDecorator):
    """Platform-independent GUID/UUID type.
    Uses PostgreSQL native UUID type in PostgreSQL.
    Uses String(36) in SQLite and other dialects.
    Allows arbitrary test IDs without strict UUID hex validation failure.
    """
    impl = String(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=False))
        return dialect.type_descriptor(String(36))

    def process_bind_param(self, value, dialect):
        return str(value) if value is not None else None

    def process_result_value(self, value, dialect):
        return str(value) if value is not None else None

from persistence_sanitizer import (
    sanitize_playlist_for_persistence as _base_sanitize_playlist_for_persistence,
    sanitize_snapshot_payload,
)
from token_security import decrypt_token, encrypt_token

def _utcnow() -> datetime:
    """Return current UTC time as a naive datetime without deprecation warnings."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ── Environment & Connection String ──────────────────────────────────────────
_BACKEND_DIR = Path(__file__).parent
ENV_PATH = _BACKEND_DIR / ".env" if (_BACKEND_DIR / ".env").exists() else _BACKEND_DIR / ".ENV"
for _env_name in (".env", ".ENV"):
    _candidate = _BACKEND_DIR / _env_name
    if _candidate.exists():
        load_dotenv(dotenv_path=_candidate, override=False)


def _require_postgres_enabled() -> bool:
    return os.getenv("SONICDNA_REQUIRE_POSTGRES", "").strip().lower() in {"1", "true", "yes"}


def _is_production_sqlite_disallowed() -> bool:
    if _require_postgres_enabled():
        return True
    is_prod = (os.getenv("SONICDNA_ENV") or "").strip().lower() in {"production", "prod"}
    allow_sqlite = os.getenv("SONICDNA_ALLOW_SQLITE_PERSISTENCE", "").strip().lower() in {"1", "true", "yes"}
    return is_prod and not allow_sqlite


def resolve_database_url() -> str:
    raw = os.getenv("DATABASE_URL") or os.getenv("SUPABASE_DATABASE_URL") or ""
    raw = raw.strip().strip('"').strip("'")
    if not raw:
        if _is_production_sqlite_disallowed():
            if _require_postgres_enabled():
                raise RuntimeError(
                    "SONICDNA_REQUIRE_POSTGRES=1 requires a PostgreSQL DATABASE_URL (SQLite fallback is disabled)."
                )
            raise RuntimeError(
                "Production environment requires a PostgreSQL DATABASE_URL (or explicit SONICDNA_ALLOW_SQLITE_PERSISTENCE=1)."
            )
        dev_db = Path(__file__).parent / "sonic_dna_dev.db"
        return f"sqlite:///{dev_db.as_posix()}"

    if raw.startswith("sqlite") and _is_production_sqlite_disallowed():
        if _require_postgres_enabled():
            raise RuntimeError(
                "SONICDNA_REQUIRE_POSTGRES=1 requires a PostgreSQL DATABASE_URL (SQLite URLs are disallowed)."
            )
        raise RuntimeError(
            "Production environment requires a PostgreSQL DATABASE_URL (or explicit SONICDNA_ALLOW_SQLITE_PERSISTENCE=1)."
        )

    if raw.startswith("postgres://"):
        raw = raw.replace("postgres://", "postgresql+psycopg2://", 1)
    elif raw.startswith("postgresql://") and not raw.startswith("postgresql+"):
        raw = raw.replace("postgresql://", "postgresql+psycopg2://", 1)

    return raw


DATABASE_IS_FALLBACK: bool = False
DATABASE_FALLBACK_REASON: Optional[str] = None
DATABASE_DIALECT: str = "unknown"
DATABASE_CONNECTED: bool = False


def get_database_status() -> dict:
    is_prod = (os.getenv("SONICDNA_ENV") or "").lower() in {"production", "prod"}
    persistent = (not DATABASE_IS_FALLBACK) or bool(os.getenv("SONICDNA_ALLOW_SQLITE_PERSISTENCE"))
    return {
        "connected": DATABASE_CONNECTED,
        "dialect": DATABASE_DIALECT,
        "fallback_active": DATABASE_IS_FALLBACK,
        "fallback_reason": DATABASE_FALLBACK_REASON,
        "persistent_storage": persistent,
        "environment": "production" if is_prod else "development",
    }


def _sanitize_db_error(exc: Exception) -> str:
    """Return a safe error summary without leaking database URLs or credentials."""
    msg = str(exc)
    msg = re.sub(r"[a-zA-Z0-9_+.-]+://[^\s'\"]+", "[REDACTED_DB_URL]", msg)
    msg = re.sub(r"(?i)(password|passwd|pwd|secret|token)\s*=\s*[^\s,;'\"]+", r"\1=[REDACTED]", msg)
    if len(msg) > 200:
        msg = msg[:200] + "..."
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__


def check_database_health() -> dict:
    """Execute a live SELECT 1 probe and return connectivity, dialect, latency_ms, and safe error info."""
    start = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "status": "ok",
            "connected": True,
            "dialect": engine.dialect.name,
            "fallback_active": DATABASE_IS_FALLBACK,
            "latency_ms": latency_ms,
            "error": None,
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "status": "error",
            "connected": False,
            "dialect": getattr(getattr(engine, "dialect", None), "name", DATABASE_DIALECT),
            "fallback_active": DATABASE_IS_FALLBACK,
            "latency_ms": latency_ms,
            "error": _sanitize_db_error(exc),
        }


DATABASE_URL = resolve_database_url()

def _enable_sqlite_foreign_keys(target_engine: Any) -> None:
    """Ensure SQLite connections enforce foreign key constraints & cascades."""
    if getattr(getattr(target_engine, "dialect", None), "name", None) != "sqlite":
        return

    @event.listens_for(target_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    @event.listens_for(target_engine, "begin")
    def _defer_sqlite_fks(conn: Any) -> None:
        # Defer FK checks until COMMIT so multi-model SQLAlchemy flushes without explicit
        # ORM relationships (e.g. User + GenomeSnapshot) succeed while still rejecting
        # dangling foreign keys and enforcing ON DELETE CASCADE at commit time.
        conn.exec_driver_sql("PRAGMA defer_foreign_keys=ON")


# ── SQLAlchemy Engine & Session Configuration ────────────────────────────────
def _init_resilient_engine(url: str) -> tuple[Any, str]:
    global DATABASE_IS_FALLBACK, DATABASE_FALLBACK_REASON, DATABASE_DIALECT, DATABASE_CONNECTED
    kwargs: Dict[str, Any] = {
        "echo": False,
        "pool_pre_ping": True,
    }
    fallback_path = Path(__file__).parent / "sonic_dna_dev.db"
    fallback_url = f"sqlite:///{fallback_path.as_posix()}"

    if not url.startswith("sqlite"):
        kwargs.update({
            "pool_size": 10,
            "max_overflow": 20,
            "pool_recycle": 300,
            "pool_timeout": 15,
            "connect_args": {"connect_timeout": 10},
        })
        try:
            test_engine = create_engine(url, **kwargs)
            with test_engine.connect():
                pass
            DATABASE_CONNECTED = True
            DATABASE_DIALECT = test_engine.dialect.name
            DATABASE_IS_FALLBACK = False
            return test_engine, url
        except Exception as exc:
            DATABASE_CONNECTED = False
            DATABASE_IS_FALLBACK = True
            DATABASE_FALLBACK_REASON = str(exc)
            DATABASE_DIALECT = "sqlite"
            if _is_production_sqlite_disallowed():
                if _require_postgres_enabled():
                    raise RuntimeError(
                        f"SONICDNA_REQUIRE_POSTGRES=1: PostgreSQL database unreachable (SQLite fallback disabled): {exc}"
                    ) from exc
                raise RuntimeError(f"Production database unreachable: {exc}") from exc
            print(f"[database.warn] Database connection failed: {exc}. Using SQLite ({fallback_url})")

            fb_engine = create_engine(
                fallback_url,
                connect_args={"check_same_thread": False},
                pool_pre_ping=True,
            )
            _enable_sqlite_foreign_keys(fb_engine)
            return fb_engine, fallback_url
    else:
        if _is_production_sqlite_disallowed():
            if _require_postgres_enabled():
                raise RuntimeError(
                    "SONICDNA_REQUIRE_POSTGRES=1 requires a PostgreSQL DATABASE_URL (SQLite fallback is disabled)."
                )
            raise RuntimeError(
                "Production environment requires a PostgreSQL DATABASE_URL (or explicit SONICDNA_ALLOW_SQLITE_PERSISTENCE=1)."
            )
        DATABASE_CONNECTED = True
        DATABASE_DIALECT = "sqlite"
        DATABASE_IS_FALLBACK = False
        sq_engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )
        _enable_sqlite_foreign_keys(sq_engine)
        return sq_engine, url

engine, DATABASE_URL = _init_resilient_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


# ── Dependency & Raw Connection ──────────────────────────────────────────────
def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: yields a SQLAlchemy Session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_conn():
    """Compatibility context manager providing a raw DB connection with commit/rollback."""
    connection = engine.raw_connection()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# ── ORM Models ───────────────────────────────────────────────────────────────

class User(Base):  # type: ignore[misc]
    """User ORM model with native UUID support and backward-compatible properties."""
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "email IS NULL OR email LIKE '%_@__%.__%'",
            name="valid_user_email"
        ),
        {"extend_existing": True},
    )

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    display_name = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True, index=True)
    password_hash = Column(String(255), nullable=True)
    token_version = Column(Integer, nullable=False, default=1)
    archetype = Column(String(80), nullable=True)
    shadow_archetype = Column(String(80), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    last_seen = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    @validates('email')
    def validate_email(self, key, address):
        if address and ("@" not in address or "." not in address.split("@")[-1]):
            raise ValueError("Invalid email address format")
        return address

    @property
    def username(self) -> Optional[str]:
        return self.display_name

    @username.setter
    def username(self, val: Optional[str]) -> None:
        self.display_name = val

    @property
    def genome_vector(self) -> list[float]:
        from sqlalchemy.orm import object_session
        session = object_session(self)
        if session:
            snap = (
                session.query(GenomeSnapshot)
                .filter(GenomeSnapshot.user_id == self.id)
                .order_by(GenomeSnapshot.taken_at.desc())
                .first()
            )
            if snap:
                try:
                    g = json.loads(snap.genome or "{}") if isinstance(snap.genome, str) else (snap.genome or {})
                    feats = ["danceability", "energy", "valence", "acousticness", "instrumentalness", "speechiness", "tempo"]
                    vec = []
                    for f in feats:
                        val = g.get(f, 0.0)
                        if val is None:
                            val = 0.0
                        val = float(val)
                        if f == "tempo" and val > 10:
                            val = (val - 120.0) / 35.0
                        vec.append(val)
                    return vec
                except Exception:
                    pass
        return [0.0] * 7


class SpotifyConnection(Base):
    __tablename__ = "spotify_connections"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    spotify_user_id = Column(String(255), nullable=False)
    access_token = Column(Text, nullable=False)
    refresh_token = Column(Text, nullable=False)
    token_expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class SpotifyTrack(Base):
    __tablename__ = "spotify_tracks"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    spotify_track_id = Column(String(255), nullable=False)
    track_name = Column(String(255), nullable=False)
    artist_name = Column(String(255), nullable=False)
    album_name = Column(String(255), nullable=True)
    genres = Column(Text, nullable=True)
    danceability = Column(Float, nullable=True)
    energy = Column(Float, nullable=True)
    valence = Column(Float, nullable=True)
    acousticness = Column(Float, nullable=True)
    instrumentalness = Column(Float, nullable=True)
    speechiness = Column(Float, nullable=True)
    tempo = Column(Float, nullable=True)
    loudness = Column(Float, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    popularity = Column(Integer, nullable=True)
    is_top_track = Column(Boolean, default=True)
    time_range = Column(String(50), default="medium_term")
    imported_at = Column(DateTime, default=_utcnow)


class GeneratedPlaylist(Base):
    __tablename__ = "generated_playlists"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    playlist_name = Column(String(255), nullable=False)
    playlist_type = Column(String(100), default="genome_based")
    description = Column(Text, nullable=True)
    tracks = Column(Text, nullable=True)
    genome_snapshot_id = Column(GUID(), nullable=True)
    spotify_playlist_id = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)
    source_type = Column(String(64), default="adaptive_dna")
    energy_curve = Column(String(64), default="steady")
    mood = Column(String(64), nullable=True)
    activity = Column(String(64), nullable=True)
    duration_minutes = Column(Float, nullable=True)
    is_custom_edited = Column(Boolean, default=False)
    prompt_summary = Column(Text, nullable=True)


class GenomeComparison(Base):
    __tablename__ = "genome_comparisons"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_a_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_b_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_a_id = Column(GUID(), nullable=True)
    snapshot_b_id = Column(GUID(), nullable=True)
    overall_similarity = Column(Float, nullable=True)
    genome_similarity = Column(Float, nullable=True)
    archetype_match = Column(Boolean, nullable=True)
    shared_genres = Column(Text, nullable=True)
    unique_to_a = Column(Text, nullable=True)
    unique_to_b = Column(Text, nullable=True)
    comparison_data = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)


class GenomeSnapshot(Base):
    __tablename__ = "genome_snapshots"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    archetype_id = Column(Integer, nullable=True)
    archetype_name = Column(String(255), nullable=True)
    primary_pct = Column(Float, nullable=True)
    secondary_name = Column(String(255), nullable=True)
    secondary_pct = Column(Float, nullable=True)
    genome = Column(Text, nullable=True)
    region = Column(String(100), default="global_english")
    taken_at = Column(DateTime, default=_utcnow)
    created_at = Column(DateTime, default=_utcnow)

    @property
    def timestamp(self):
        return self.taken_at

    @timestamp.setter
    def timestamp(self, val):
        self.taken_at = val

    @property
    def archetype(self):
        return self.archetype_name

    @archetype.setter
    def archetype(self, val):
        self.archetype_name = val

    @property
    def shadow_archetype(self):
        return self.secondary_name

    @shadow_archetype.setter
    def shadow_archetype(self, val):
        self.secondary_name = val

    @property
    def genome_data(self):
        return self.genome

    @genome_data.setter
    def genome_data(self, val):
        self.genome = val

    @property
    def genome_json(self):
        if not hasattr(self, "_parsed_genome"):
            if self.genome:
                try:
                    self._parsed_genome = json.loads(self.genome)
                except Exception:
                    self._parsed_genome = {}
            else:
                self._parsed_genome = {}
        return self._parsed_genome

    def _set_feature(self, key, value):
        js = self.genome_json
        js[key] = value
        self.genome = json.dumps(js)

    @property
    def danceability(self):
        return self.genome_json.get("danceability")

    @danceability.setter
    def danceability(self, value):
        self._set_feature("danceability", value)

    @property
    def energy(self):
        return self.genome_json.get("energy")

    @energy.setter
    def energy(self, value):
        self._set_feature("energy", value)

    @property
    def valence(self):
        return self.genome_json.get("valence")

    @valence.setter
    def valence(self, value):
        self._set_feature("valence", value)

    @property
    def acousticness(self):
        return self.genome_json.get("acousticness")

    @acousticness.setter
    def acousticness(self, value):
        self._set_feature("acousticness", value)

    @property
    def instrumentalness(self):
        return self.genome_json.get("instrumentalness")

    @instrumentalness.setter
    def instrumentalness(self, value):
        self._set_feature("instrumentalness", value)

    @property
    def speechiness(self):
        return self.genome_json.get("speechiness")

    @speechiness.setter
    def speechiness(self, value):
        self._set_feature("speechiness", value)

    @property
    def tempo(self):
        return self.genome_json.get("tempo")

    @tempo.setter
    def tempo(self, value):
        self._set_feature("tempo", value)


class UserLocation(Base):
    __tablename__ = "user_locations"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    city = Column(String(100), nullable=True, index=True)
    country = Column(String(100), nullable=True, index=True)
    region = Column(String(100), nullable=True)
    ip_address = Column(String(50), nullable=True)
    detected_at = Column(DateTime, default=_utcnow)


class ShareLink(Base):
    __tablename__ = "share_links"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    share_code = Column(String(32), unique=True, nullable=False, index=True)
    inviter_user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    inviter_snapshot_id = Column(GUID(), nullable=True)
    invitee_user_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    invitee_snapshot_id = Column(GUID(), nullable=True)
    status = Column(String(20), default="pending")
    times_accessed = Column(Integer, default=0)
    created_at = Column(DateTime, default=_utcnow)
    completed_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)


class EmailQueue(Base):
    __tablename__ = "email_queue"
    __table_args__ = (
        CheckConstraint(
            "recipient_email LIKE '%_@__%.__%'",
            name="valid_queue_email"
        ),
        {"extend_existing": True},
    )

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_email = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body_html = Column(Text, nullable=False)
    email_type = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=_utcnow, index=True)
    sent_at = Column(DateTime, nullable=True)
    failed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    status = Column(String(50), default="pending", index=True)
    retry_count = Column(Integer, default=0)

    @validates('recipient_email')
    def validate_recipient_email(self, key, address):
        if not address or "@" not in address or "." not in address.split("@")[-1]:
            raise ValueError("Invalid email address format")
        return address


# ── TasteDriftSnapshot ───────────────────────────────────────────────────────

class TasteDriftSnapshot(Base):  # type: ignore[misc]
    """
    Lightweight, flat-column snapshot used exclusively by the Longitudinal
    Taste Drift engine (taste_evolution.py).

    Design rationale
    ----------------
    * Uses explicit float columns (not a JSON blob) so SQLite / PostgreSQL can
      compute averages and deltas in pure SQL — no Python post-processing.
    * A new row is appended every time `track_taste_drift()` runs; rows are
      NEVER updated — they are an immutable historical ledger.
    * `source` distinguishes automated background pulls ("background_spotify")
      from quiz-triggered snapshots ("quiz") for filtering.
    """
    __tablename__ = "taste_drift_snapshots"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(
        GUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recorded_at = Column(
        DateTime,
        default=_utcnow,
        nullable=False,
        index=True,
    )

    # Core audio-feature floats — queryable directly in SQL
    energy        = Column(Float, nullable=True)
    valence       = Column(Float, nullable=True)
    danceability  = Column(Float, nullable=True)
    acousticness  = Column(Float, nullable=True)

    # Archetype label at the time of this snapshot
    active_archetype = Column(String(120), nullable=True)

    # Where did this snapshot come from?
    # e.g. "background_spotify", "quiz", "adaptive", "manual"
    source = Column(String(50), nullable=True, default="background_spotify")


class PasswordResetToken(Base):  # type: ignore[misc]
    """Single-use password reset token linked to a User."""
    __tablename__ = "password_reset_tokens"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    token = Column(String(255), nullable=False, unique=True, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class AssessmentSession(Base):  # type: ignore[misc]
    """Persisted adaptive assessment session holding serialized AssessmentState."""
    __tablename__ = "assessment_sessions"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="active")
    region = Column(String(100), nullable=False, default="global_english")
    mode = Column(String(50), nullable=False, default="standard")
    state_json = Column(Text, nullable=False)
    total_comparisons = Column(Integer, nullable=False, default=0)
    total_questions = Column(Integer, nullable=False, default=0)
    skipped_count = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime, nullable=False, default=_utcnow)
    completed_at = Column(DateTime, nullable=True)


class AssessmentEvent(Base):  # type: ignore[misc]
    """Immutable audit log of assessment interactions (comparisons, questions, replays, step-backs)."""
    __tablename__ = "assessment_events"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    assessment_id = Column(GUID(), ForeignKey("assessment_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_kind = Column(String(50), nullable=False)
    item_id = Column(String(255), nullable=False)
    pair_a_id = Column(String(255), nullable=True)
    pair_b_id = Column(String(255), nullable=True)
    response_value = Column(String(255), nullable=False, default="")
    is_replay = Column(Boolean, nullable=False, default=False)
    payload_json = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class ProfileVersion(Base):  # type: ignore[misc]
    """Versioned immutable SonicDNA v2.0 profile history for a user."""
    __tablename__ = "profile_versions"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assessment_id = Column(GUID(), nullable=True)
    version_number = Column(Integer, nullable=False, default=1)
    schema_version = Column(String(20), nullable=False, default="2.0")
    archetype_id = Column(Integer, nullable=False, default=0)
    archetype_name = Column(String(255), nullable=False, default="")
    secondary_archetype = Column(String(255), nullable=False, default="")
    region = Column(String(100), nullable=False, default="global_english")
    dimensions_json = Column(Text, nullable=False)
    profile_json = Column(Text, nullable=False)
    source = Column(String(50), nullable=False, default="adaptive_assessment")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class PreferenceFeedbackEvent(Base):  # type: ignore[misc]
    """Explicit & implicit track preference feedback events separated from Spotify history."""
    __tablename__ = "preference_feedback_events"
    __table_args__ = {"extend_existing": True}

    id = Column(GUID(), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    track_id = Column(String(255), nullable=False)
    track_name = Column(String(255), nullable=False)
    artist_name = Column(String(255), nullable=False)
    signal_kind = Column(String(50), nullable=False)
    is_explicit = Column(Boolean, nullable=False, default=True)
    context_tag = Column(String(100), nullable=True)
    track_features_json = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


# ── Table Migration & Schema Creation ─────────────────────────────────────────

def init_db() -> None:
    """Create all registered ORM tables cleanly without dropping or breaking existing data."""
    create_new_module_tables()


_SQL_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _ensure_column(inspector: Any, table_name: str, column_name: str, ddl_type: str) -> None:
    if not _SQL_IDENT_RE.match(table_name) or not _SQL_IDENT_RE.match(column_name):
        raise ValueError(f"Invalid SQL identifier: {table_name}.{column_name}")
    if not inspector.has_table(table_name):
        return
    cols = {c["name"] for c in inspector.get_columns(table_name)}
    if column_name not in cols:
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl_type}"))
        print(f"[startup.ok] Added {column_name} column to {table_name} table.")


def migrate_database() -> None:
    """Create and verify all database tables via SQLAlchemy metadata and run safe column migrations."""
    init_db()
    try:
        inspector = inspect(engine)
        _ensure_column(inspector, "users", "password_hash", "VARCHAR(255)")
        _ensure_column(inspector, "users", "token_version", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(inspector, "assessment_sessions", "skipped_count", "INTEGER DEFAULT 0")
        _ensure_column(inspector, "assessment_sessions", "completed_at", "TIMESTAMP")
        _ensure_column(inspector, "assessment_events", "is_replay", "BOOLEAN DEFAULT FALSE")
        _ensure_column(inspector, "profile_versions", "region", "VARCHAR(100) DEFAULT 'global_english'")
        _ensure_column(inspector, "profile_versions", "is_active", "BOOLEAN DEFAULT TRUE")
        _ensure_column(inspector, "preference_feedback_events", "context_tag", "VARCHAR(100)")
        _ensure_column(inspector, "preference_feedback_events", "track_features_json", "TEXT")
        _ensure_column(inspector, "generated_playlists", "updated_at", "TIMESTAMP")
        _ensure_column(inspector, "generated_playlists", "source_type", "VARCHAR(64) DEFAULT 'adaptive_dna'")
        _ensure_column(inspector, "generated_playlists", "energy_curve", "VARCHAR(64) DEFAULT 'steady'")
        _ensure_column(inspector, "generated_playlists", "mood", "VARCHAR(64)")
        _ensure_column(inspector, "generated_playlists", "activity", "VARCHAR(64)")
        _ensure_column(inspector, "generated_playlists", "duration_minutes", "FLOAT")
        _ensure_column(inspector, "generated_playlists", "is_custom_edited", "BOOLEAN DEFAULT FALSE")
        _ensure_column(inspector, "generated_playlists", "prompt_summary", "TEXT")
    except Exception as exc:
        print(f"[startup.warn] Column migration check failed: {exc}")


def create_new_module_tables() -> None:
    """Import all feature modules to register ORM models, then create all tables."""
    _safe_import_module_tables()
    try:
        Base.metadata.create_all(bind=engine, checkfirst=True)
        print("[startup.ok] Supabase/PostgreSQL schema verified and tables synchronized.")
    except Exception as exc:
        print(f"[startup.warn] Table creation failed: {exc}")


def _safe_import_module_tables() -> None:
    modules = [
        "social_constellation",
        "genome_evolution",
        "share_manager",
        "music_atlas",
        "leaderboards",
        "identity_narratives",
        "recommendations",
    ]
    for module_name in modules:
        try:
            __import__(module_name)
        except Exception as exc:
            print(f"[startup.warn] Could not import {module_name} for table creation: {exc}")


# ── Taste Drift Persistence Helpers ───────────────────────────────────────────

def save_taste_drift_snapshot(
    user_id: str,
    energy: Optional[float] = None,
    valence: Optional[float] = None,
    danceability: Optional[float] = None,
    acousticness: Optional[float] = None,
    active_archetype: Optional[str] = None,
    source: str = "background_spotify",
    recorded_at: Optional[datetime] = None,
) -> str:
    """
    Append a new immutable TasteDriftSnapshot row and return its UUID.

    Called by ``taste_evolution.track_taste_drift()`` after each background
    Spotify pull.  Caller provides pre-computed average feature values.
    """
    snap_id = str(uuid.uuid4())
    with SessionLocal() as db:
        snap = TasteDriftSnapshot(
            id=snap_id,
            user_id=user_id,
            recorded_at=recorded_at or _utcnow(),
            energy=energy,
            valence=valence,
            danceability=danceability,
            acousticness=acousticness,
            active_archetype=active_archetype,
            source=source,
        )
        db.add(snap)
        db.commit()
    return snap_id


def get_taste_drift_history(
    user_id: str,
    limit: int = 90,
    source: Optional[str] = None,
) -> List[dict]:
    """
    Return the most recent ``limit`` TasteDriftSnapshot rows for a user,
    ordered oldest-first (ascending ``recorded_at``) so callers receive a
    chronological series suitable for trend plotting.

    Args:
        user_id: UUID string of the target user.
        limit:   Maximum number of rows to fetch (default 90 ≈ 3 months weekly).
        source:  Optional filter by snapshot source (e.g. "background_spotify").

    Returns:
        List of dicts with keys: id, user_id, recorded_at (ISO str),
        energy, valence, danceability, acousticness, active_archetype, source.
    """
    with SessionLocal() as db:
        q = (
            db.query(TasteDriftSnapshot)
            .filter(TasteDriftSnapshot.user_id == user_id)
        )
        if source:
            q = q.filter(TasteDriftSnapshot.source == source)
        rows = (
            q.order_by(desc(TasteDriftSnapshot.recorded_at))
            .limit(limit)
            .all()
        )
        # Reverse so oldest is first in the returned list
        rows = list(reversed(rows))
        
        if not rows:
            # Fallback to current genome_snapshot
            current_snap = (
                db.query(GenomeSnapshot)
                .filter(GenomeSnapshot.user_id == user_id)
                .order_by(desc(GenomeSnapshot.taken_at))
                .first()
            )
            if current_snap and current_snap.genome_json:
                g = current_snap.genome_json
                return [{
                    "id": str(current_snap.id),
                    "user_id": str(current_snap.user_id),
                    "recorded_at": current_snap.taken_at.isoformat() if current_snap.taken_at else None,
                    "energy": g.get("energy", 0.5),
                    "valence": g.get("valence", 0.5),
                    "danceability": g.get("danceability", 0.5),
                    "acousticness": g.get("acousticness", 0.5),
                    "active_archetype": current_snap.archetype_name or current_snap.archetype,
                    "source": "quiz"
                }]
        return [
            {
                "id": str(r.id),
                "user_id": str(r.user_id),
                "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
                "energy": r.energy,
                "valence": r.valence,
                "danceability": r.danceability,
                "acousticness": r.acousticness,
                "active_archetype": r.active_archetype,
                "source": r.source,
            }
            for r in rows
        ]


# ── Domain Persistence Functions ──────────────────────────────────────────────

def _decrypt_persisted_spotify_token(value: Optional[str]) -> str:
    if not value:
        return ""
    try:
        return decrypt_token(value)
    except ValueError as exc:
        print(f"[spotify.token.decrypt_failed] {exc}")
        return ""


def get_or_create_user(email: str, display_name: Optional[str] = None) -> dict:
    """Find a user by email or create them if they do not exist."""
    normalized_email = (email or "").strip().lower()
    with SessionLocal() as db:
        user = db.query(User).filter(func.lower(User.email) == normalized_email).first()
        if user:
            user.last_seen = _utcnow()
            db.commit()
            return {
                "id": str(user.id),
                "email": user.email,
                "display_name": user.display_name,
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "is_new": False,
            }

        new_id = str(uuid.uuid4())
        name = display_name or normalized_email.split("@")[0]
        user = User(
            id=new_id,
            email=normalized_email,
            display_name=name,
            created_at=_utcnow(),
            last_seen=_utcnow(),
        )
        db.add(user)
        db.commit()
        return {
            "id": new_id,
            "email": normalized_email,
            "display_name": name,
            "created_at": user.created_at.isoformat(),
            "is_new": True,
        }


def create_session_user(display_name: Optional[str] = None) -> dict:
    """Create an anonymous browser/session-scoped user."""
    new_id = str(uuid.uuid4())
    name = display_name or "Anonymous Listener"
    with SessionLocal() as db:
        user = User(
            id=new_id,
            email=f"anonymous+{new_id}@sonicdna.local",
            display_name=name,
            created_at=_utcnow(),
            last_seen=_utcnow(),
        )
        db.add(user)
        db.commit()

    return {
        "id": new_id,
        "email": None,
        "display_name": name,
        "created_at": _utcnow().isoformat(),
        "is_new": True,
        "is_anonymous": True,
    }


def get_or_create_session_user(user_id: Optional[str] = None, display_name: Optional[str] = None) -> dict:
    """Reuse a known session user when valid, otherwise create a new one."""
    if user_id:
        existing = get_user_by_id(user_id)
        if existing:
            with SessionLocal() as db:
                user = db.query(User).filter(User.id == user_id).first()
                if user:
                    if display_name and display_name.strip() and user.display_name != display_name.strip():
                        user.display_name = display_name.strip()
                        existing["display_name"] = display_name.strip()
                    user.last_seen = _utcnow()
                    db.commit()
            existing["is_new"] = False
            existing["is_anonymous"] = not existing.get("email") or str(existing.get("email")).endswith("@sonicdna.local")
            return existing

    return create_session_user(display_name)


def attach_email_to_session_user(user_id: str, email: str, display_name: Optional[str] = None) -> dict:
    """Attach or update email on an existing session user. Never merges into another account."""
    normalized_email = (email or "").strip().lower()
    if not user_id or not normalized_email:
        raise ValueError("user_id and email are required")

    with SessionLocal() as db:
        existing_user = db.query(User).filter(
            func.lower(User.email) == normalized_email,
            User.id != user_id
        ).first()
        if existing_user:
            raise ValueError("email_already_registered")

        current_user = db.query(User).filter(User.id == user_id).first()
        if not current_user:
            raise ValueError("user_not_found")

        current_user.email = normalized_email
        if display_name and display_name.strip():
            current_user.display_name = display_name.strip()
        current_user.last_seen = _utcnow()
        db.commit()

        user_info = get_user_by_id(user_id)
        if user_info:
            user_info["is_new"] = False
            user_info["merged_from_session"] = False
            return user_info
        return {"id": user_id, "email": normalized_email, "is_new": False, "merged_from_session": False}


def bump_user_token_version(user_id: str) -> Optional[int]:
    """Increment a user's token_version so all previously issued session tokens are revoked."""
    if not user_id:
        return None
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return None
        next_version = int(user.token_version or 1) + 1
        user.token_version = next_version
        user.last_seen = _utcnow()
        db.commit()
        return next_version


def delete_user_account(user_id: str) -> bool:
    """Delete a user and all associated core & secondary records in a single transaction."""
    target_id = str(user_id or "").strip()
    if not target_id:
        return False

    with SessionLocal() as db:
        user = db.query(User).filter(User.id == target_id).first()
        if not user:
            return False

        db_inspector = inspect(db.get_bind())
        params = {"uid": target_id}

        # Delete secondary/child tables that may reference genome_snapshots.id or
        # user_playlists.id (without ON DELETE CASCADE in PostgreSQL) BEFORE deleting
        # GenomeSnapshot or User rows.
        if db_inspector.has_table("playlist_items") and db_inspector.has_table("user_playlists"):
            db.execute(
                text(
                    "DELETE FROM playlist_items WHERE playlist_id IN "
                    "(SELECT id FROM user_playlists WHERE user_id = :uid)"
                ),
                params,
            )
        optional_single_col_tables = (
            ("recommendation_cache", "user_id"),
            ("user_playlists", "user_id"),
            ("user_nodes", "user_id"),
            ("share_links_manager", "user_id"),
            ("share_link_records", "user_id"),
            ("leaderboard_entries", "user_id"),
            ("identity_readings", "user_id"),
            ("identity_narratives", "user_id"),
            ("atlas_discovery_paths", "user_id"),
            ("discovery_paths", "user_id"),
            ("social_clusters", "user_id"),
        )
        for table_name, col_name in optional_single_col_tables:
            if not _SQL_IDENT_RE.match(table_name) or not _SQL_IDENT_RE.match(col_name):
                continue
            if db_inspector.has_table(table_name):
                col_names = {c["name"] for c in db_inspector.get_columns(table_name)}
                if col_name in col_names:
                    db.execute(text(f"DELETE FROM {table_name} WHERE {col_name} = :uid"), params)

        optional_pair_tables = (
            ("user_similarities", "user_a_id", "user_b_id"),
            ("compatibility_readings", "user_a_id", "user_b_id"),
        )
        for table_name, col_a, col_b in optional_pair_tables:
            if db_inspector.has_table(table_name):
                db.execute(
                    text(f"DELETE FROM {table_name} WHERE {col_a} = :uid OR {col_b} = :uid"),
                    params,
                )

        if db_inspector.has_table("compatibility_invites"):
            db.execute(text("DELETE FROM compatibility_invites WHERE sender_id = :uid"), params)
            db.execute(
                text("UPDATE compatibility_invites SET receiver_id = NULL WHERE receiver_id = :uid"),
                params,
            )

        if db_inspector.has_table("leaderboard_recalc_logs"):
            db.execute(
                text("UPDATE leaderboard_recalc_logs SET triggered_by = NULL WHERE triggered_by = :uid"),
                params,
            )

        if db_inspector.has_table(GenomeComparison.__tablename__):
            db.query(GenomeComparison).filter(
                or_(GenomeComparison.user_a_id == target_id, GenomeComparison.user_b_id == target_id)
            ).delete(synchronize_session=False)

        if db_inspector.has_table(ShareLink.__tablename__):
            db.query(ShareLink).filter(ShareLink.inviter_user_id == target_id).delete(synchronize_session=False)
            db.query(ShareLink).filter(ShareLink.invitee_user_id == target_id).update(
                {"invitee_user_id": None, "invitee_snapshot_id": None},
                synchronize_session=False,
            )

        # Core tables ordered child-before-parent (GenomeSnapshot last before User)
        core_single_col_models = (
            (AssessmentEvent, AssessmentEvent.user_id),
            (AssessmentSession, AssessmentSession.user_id),
            (PreferenceFeedbackEvent, PreferenceFeedbackEvent.user_id),
            (ProfileVersion, ProfileVersion.user_id),
            (SpotifyTrack, SpotifyTrack.user_id),
            (SpotifyConnection, SpotifyConnection.user_id),
            (GeneratedPlaylist, GeneratedPlaylist.user_id),
            (UserLocation, UserLocation.user_id),
            (EmailQueue, EmailQueue.user_id),
            (TasteDriftSnapshot, TasteDriftSnapshot.user_id),
            (PasswordResetToken, PasswordResetToken.user_id),
            (GenomeSnapshot, GenomeSnapshot.user_id),
        )
        for model_cls, col in core_single_col_models:
            if db_inspector.has_table(model_cls.__tablename__):
                db.query(model_cls).filter(col == target_id).delete(synchronize_session=False)

        db.delete(user)
        db.commit()
        return True


def get_user_by_id(user_id: str) -> Optional[dict]:
    """Fetch a user by their UUID."""
    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return None
        return {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "archetype": user.archetype,
            "shadow_archetype": user.shadow_archetype,
            "token_version": int(user.token_version or 1),
            "last_seen": user.last_seen.isoformat() if user.last_seen else None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        }


def find_user_by_display_name(display_name: str) -> Optional[dict]:
    """Find the most recently active user with a matching display name."""
    name = (display_name or "").strip()
    if not name:
        return None
    with SessionLocal() as db:
        user = (
            db.query(User)
            .filter(func.lower(func.trim(User.display_name)) == name.lower())
            .order_by(desc(func.coalesce(User.last_seen, User.created_at)))
            .first()
        )
        if not user:
            return None
        return {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        }


class SpotifyAccountConflictError(ValueError):
    """Raised when a Spotify account ID is already linked to a different SonicDNA user."""


def get_user_by_spotify_id(spotify_user_id: str) -> Optional[dict]:
    """Fetch user dict by their connected Spotify User ID."""
    if not spotify_user_id:
        return None
    with SessionLocal() as db:
        conn = db.query(SpotifyConnection).filter(SpotifyConnection.spotify_user_id == spotify_user_id).first()
        if conn:
            user = db.query(User).filter(User.id == conn.user_id).first()
            if user:
                return {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                    "archetype": user.archetype,
                    "shadow_archetype": user.shadow_archetype,
                    "created_at": user.created_at.isoformat() if user.created_at else None,
                }
    return None


def get_or_create_user_from_spotify(
    spotify_user_id: str,
    display_name: Optional[str] = None,
    email: Optional[str] = None,
) -> dict:
    """
    Find existing user by Spotify ID or email, or provision a new User record via SQLAlchemy.
    Never duplicates user accounts or silently overwrites a different Spotify link.
    """
    clean_spotify_id = (spotify_user_id or "").strip()
    if not clean_spotify_id:
        raise ValueError("spotify_user_id is required.")

    existing_by_spotify = get_user_by_spotify_id(clean_spotify_id)
    if existing_by_spotify:
        with SessionLocal() as db:
            user = db.query(User).filter(User.id == existing_by_spotify["id"]).first()
            if user:
                if display_name and display_name.strip() and not user.display_name:
                    user.display_name = display_name.strip()
                if email and not user.email:
                    user.email = email.strip().lower()
                user.last_seen = _utcnow()
                db.commit()
        existing_by_spotify["is_new"] = False
        return existing_by_spotify

    normalized_email = (email or "").strip().lower()
    if normalized_email and not normalized_email.endswith("@sonicdna.local"):
        with SessionLocal() as db:
            existing_user = db.query(User).filter(func.lower(User.email) == normalized_email).first()
            if existing_user:
                existing_conn = db.query(SpotifyConnection).filter(SpotifyConnection.user_id == existing_user.id).first()
                if (
                    existing_conn
                    and existing_conn.spotify_user_id
                    and not str(existing_conn.spotify_user_id).startswith("demo:")
                    and existing_conn.spotify_user_id != clean_spotify_id
                ):
                    raise SpotifyAccountConflictError(
                        "This SonicDNA account is already linked to a different Spotify account."
                    )
                existing_user.last_seen = _utcnow()
                if display_name and not existing_user.display_name:
                    existing_user.display_name = display_name.strip()
                db.commit()
                return {
                    "id": str(existing_user.id),
                    "email": existing_user.email,
                    "display_name": existing_user.display_name,
                    "archetype": existing_user.archetype,
                    "shadow_archetype": existing_user.shadow_archetype,
                    "created_at": existing_user.created_at.isoformat() if existing_user.created_at else None,
                    "is_new": False,
                }

    new_id = str(uuid.uuid4())
    name = (display_name or "").strip() or f"Spotify User {clean_spotify_id[:6]}"
    with SessionLocal() as db:
        user = User(
            id=new_id,
            email=normalized_email or f"spotify+{clean_spotify_id}@sonicdna.local",
            display_name=name,
            created_at=_utcnow(),
            last_seen=_utcnow(),
        )
        db.add(user)
        db.commit()
        return {
            "id": new_id,
            "email": user.email,
            "display_name": name,
            "archetype": None,
            "shadow_archetype": None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "is_new": True,
        }


def update_user_genome_profile(user_id: str, result: dict, region: str = "global_english") -> dict:
    """
    Perform an UPDATE on the existing User profile record (archetype, shadow_archetype, last_seen)
    and append a clean GenomeSnapshot. Ensures zero row duplication for the user.
    """
    sanitized = sanitize_snapshot_payload(result)
    raw_arch = sanitized.get("archetype")
    arch_dict = {"name": raw_arch} if isinstance(raw_arch, str) else (raw_arch if isinstance(raw_arch, dict) else {})

    dual_id = sanitized.get("dual_identity") if isinstance(sanitized.get("dual_identity"), dict) else {}
    sec_arch = dual_id.get("secondary_archetype")
    sec_dict = {"name": sec_arch} if isinstance(sec_arch, str) else (sec_arch if isinstance(sec_arch, dict) else {})

    primary_name = arch_dict.get("name") or sanitized.get("archetype_name")
    secondary_name = (
        sec_dict.get("name")
        or sanitized.get("secondary_name")
        or sanitized.get("shadow_archetype")
        or arch_dict.get("secondary_name")
    )

    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise ValueError(f"User {user_id} does not exist for profile update.")
        user.archetype = primary_name
        user.shadow_archetype = secondary_name
        user.last_seen = _utcnow()
        db.commit()

    snapshot_id = save_genome_snapshot(user_id, sanitized, region)
    return {
        "user_id": user_id,
        "archetype": primary_name,
        "shadow_archetype": secondary_name,
        "snapshot_id": snapshot_id,
        "updated": True,
    }


def latest_snapshot_id_for_user(user_id: str) -> Optional[str]:
    """Return the newest snapshot ID for a user."""
    with SessionLocal() as db:
        snap = (
            db.query(GenomeSnapshot.id)
            .filter(GenomeSnapshot.user_id == user_id)
            .order_by(desc(GenomeSnapshot.taken_at))
            .first()
        )
        return str(snap[0]) if snap else None


def save_spotify_connection(
    user_id: str,
    spotify_user_id: str,
    access_token: str,
    refresh_token: str,
    expires_in: int,
) -> str:
    """Save or update Spotify OAuth connection for a user."""
    expires_datetime = _utcnow() + timedelta(seconds=int(expires_in or 3600))
    encrypted_access = encrypt_token(access_token)

    with SessionLocal() as db:
        if not str(spotify_user_id).startswith("demo:"):
            conflict = (
                db.query(SpotifyConnection)
                .filter(
                    SpotifyConnection.spotify_user_id == spotify_user_id,
                    SpotifyConnection.user_id != user_id,
                )
                .first()
            )
            if conflict:
                raise SpotifyAccountConflictError(
                    "This Spotify account is already linked to another SonicDNA user."
                )

        existing = db.query(SpotifyConnection).filter(SpotifyConnection.user_id == user_id).first()
        if existing:
            persisted_refresh = _decrypt_persisted_spotify_token(existing.refresh_token)
            resolved_refresh = refresh_token or persisted_refresh
            existing.spotify_user_id = spotify_user_id
            existing.access_token = encrypted_access
            existing.refresh_token = encrypt_token(resolved_refresh)
            existing.token_expires_at = expires_datetime
            existing.updated_at = _utcnow()
            conn_id = str(existing.id)
        else:
            conn_id = str(uuid.uuid4())
            new_conn = SpotifyConnection(
                id=conn_id,
                user_id=user_id,
                spotify_user_id=spotify_user_id,
                access_token=encrypted_access,
                refresh_token=encrypt_token(refresh_token),
                token_expires_at=expires_datetime,
                created_at=_utcnow(),
                updated_at=_utcnow(),
            )
            db.add(new_conn)
        db.commit()
        return conn_id


def delete_spotify_connection(user_id: str, clear_tracks: bool = True) -> bool:
    """Disconnect Spotify for a user and optionally clear cached tracks."""
    with SessionLocal() as db:
        if clear_tracks:
            db.query(SpotifyTrack).filter(SpotifyTrack.user_id == user_id).delete()
        count = db.query(SpotifyConnection).filter(SpotifyConnection.user_id == user_id).delete()
        db.commit()
        return bool(count)


def update_spotify_tokens(
    user_id: str,
    access_token: str,
    expires_in: int,
    refresh_token: Optional[str] = None,
) -> None:
    """Refresh stored Spotify tokens."""
    expires_datetime = _utcnow() + timedelta(seconds=int(expires_in or 3600))
    encrypted_access = encrypt_token(access_token)

    with SessionLocal() as db:
        conn = db.query(SpotifyConnection).filter(SpotifyConnection.user_id == user_id).first()
        if conn:
            conn.access_token = encrypted_access
            conn.token_expires_at = expires_datetime
            conn.updated_at = _utcnow()
            if refresh_token:
                conn.refresh_token = encrypt_token(refresh_token)
            db.commit()


def get_spotify_connection(user_id: str) -> Optional[dict]:
    """Get Spotify connection details for a user."""
    with SessionLocal() as db:
        conn = db.query(SpotifyConnection).filter(SpotifyConnection.user_id == user_id).first()
        if not conn:
            return None
        return {
            "id": str(conn.id),
            "spotify_user_id": conn.spotify_user_id,
            "access_token": _decrypt_persisted_spotify_token(conn.access_token),
            "refresh_token": _decrypt_persisted_spotify_token(conn.refresh_token),
            "token_expires_at": conn.token_expires_at.isoformat() if conn.token_expires_at else None,
            "created_at": conn.created_at.isoformat() if conn.created_at else None,
            "updated_at": conn.updated_at.isoformat() if conn.updated_at else None,
        }


def count_duplicate_spotify_connections() -> int:
    """Return duplicate Spotify connection count if any."""
    with SessionLocal() as db:
        subq = (
            db.query(SpotifyConnection.user_id, func.count(SpotifyConnection.id).label("cnt"))
            .group_by(SpotifyConnection.user_id)
            .having(func.count(SpotifyConnection.id) > 1)
            .subquery()
        )
        result = db.query(func.coalesce(func.sum(subq.c.cnt - 1), 0)).scalar()
        return int(result or 0)


def save_spotify_tracks(user_id: str, tracks: List[dict], time_range: str = "medium_term") -> None:
    """Save imported Spotify tracks with audio features."""
    with SessionLocal() as db:
        db.query(SpotifyTrack).filter(
            SpotifyTrack.user_id == user_id,
            SpotifyTrack.time_range == time_range,
        ).delete()

        for track in tracks:
            genres = track.get("genres") or track.get("artist_genres") or []
            if not isinstance(genres, str):
                genres = json.dumps(genres)
            st = SpotifyTrack(
                id=str(uuid.uuid4()),
                user_id=user_id,
                spotify_track_id=track.get("id") or "",
                track_name=track.get("name") or "Unknown Track",
                artist_name=track.get("artist") or "Unknown Artist",
                album_name=track.get("album"),
                genres=genres,
                danceability=track.get("danceability"),
                energy=track.get("energy"),
                valence=track.get("valence"),
                acousticness=track.get("acousticness"),
                instrumentalness=track.get("instrumentalness"),
                speechiness=track.get("speechiness"),
                tempo=track.get("tempo"),
                loudness=track.get("loudness"),
                duration_ms=track.get("duration_ms"),
                popularity=track.get("popularity"),
                is_top_track=track.get("is_top_track", True),
                time_range=time_range,
                imported_at=_utcnow(),
            )
            db.add(st)
        db.commit()


def get_user_spotify_tracks(user_id: str, time_range: str = "medium_term") -> List[dict]:
    """Get user's imported Spotify tracks."""
    with SessionLocal() as db:
        rows = (
            db.query(SpotifyTrack)
            .filter(SpotifyTrack.user_id == user_id, SpotifyTrack.time_range == time_range)
            .order_by(desc(SpotifyTrack.imported_at))
            .all()
        )
        tracks = []
        for r in rows:
            try:
                genres = json.loads(r.genres) if r.genres else []
            except Exception:
                genres = [g.strip() for g in str(r.genres or "").split(",") if g.strip()]
            tracks.append({
                "id": r.spotify_track_id,
                "name": r.track_name,
                "artist": r.artist_name,
                "album": r.album_name,
                "genres": genres,
                "artist_genres": genres,
                "danceability": r.danceability,
                "energy": r.energy,
                "valence": r.valence,
                "acousticness": r.acousticness,
                "instrumentalness": r.instrumentalness,
                "speechiness": r.speechiness,
                "tempo": r.tempo,
                "loudness": r.loudness,
                "duration_ms": r.duration_ms,
                "popularity": r.popularity,
                "is_top_track": r.is_top_track,
                "imported_at": r.imported_at.isoformat() if r.imported_at else None,
            })
        return tracks


_SENSITIVE_PERSISTENCE_KEYS = frozenset({
    "access_token",
    "refresh_token",
    "spotify_token",
    "spotify_access_token",
    "spotify_refresh_token",
    "session_token",
    "token",
    "auth_token",
    "authorization",
    "password",
    "password_hash",
    "api_key",
    "secret",
    "client_secret",
    "private_key",
    "token_expires_at",
})
_SENSITIVE_PERSISTENCE_SUBSTRINGS = (
    "access_token",
    "refresh_token",
    "session_token",
    "password",
    "api_key",
    "secret",
    "private_key",
)


_URL_FIELD_NAMES = frozenset({
    "playback_url",
    "preview_url",
    "audio_url",
    "local_audio_url",
    "source_audio_url",
    "license_url",
    "source_url",
    "external_url",
    "image_url",
    "album_image",
    "album_art",
    "spotify_url",
})
_URI_FIELD_NAMES = frozenset({"uri", "spotify_uri"})
_SAFE_RELATIVE_AUDIO_PREFIXES = (
    "/real-audio/",
    "/real-assessment-audio/",
    "/assessment-audio/",
)
_SECRET_QUERY_PARAM_NAMES = frozenset({
    "access_token",
    "refresh_token",
    "token",
    "auth_token",
    "session_token",
    "client_secret",
    "client_id",
    "api_key",
    "apikey",
    "password",
    "secret",
    "private_key",
    "auth",
})


def _is_disallowed_ip_address(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    return bool(
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    )


def _strip_secret_query_params(parsed: Any) -> str:
    if not parsed.query and not parsed.fragment:
        return urlunsplit(parsed)
    filtered_q = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.strip().lower() not in _SECRET_QUERY_PARAM_NAMES
    ]
    clean_query = urlencode(filtered_q, doseq=True)
    frag = parsed.fragment or ""
    if frag and any(tok in frag.lower() for tok in ("access_token=", "refresh_token=", "token=", "secret=", "password=", "api_key=")):
        frag = ""
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, clean_query, frag))


def _sanitize_url_value(value: Any, *, allow_urn: bool = False) -> Optional[str]:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if "\x00" in raw or "\\" in raw:
        return None

    low = raw.lower()
    if allow_urn and low.startswith(("sonicdna:", "spotify:")):
        if any(s in low for s in ("javascript:", "data:", "file:", "vbscript:", "/audio/")):
            return None
        if "?" in raw:
            base, q = raw.split("?", 1)
            filtered_q = [
                (k, v)
                for k, v in parse_qsl(q, keep_blank_values=True)
                if k.strip().lower() not in _SECRET_QUERY_PARAM_NAMES
            ]
            return f"{base}?{urlencode(filtered_q, doseq=True)}" if filtered_q else base
        return raw

    # Relative local path handling
    if raw.startswith("/") and not raw.startswith("//"):
        try:
            parsed = urlsplit(raw)
        except ValueError:
            return None
        path_low = parsed.path.lower()
        if ".." in parsed.path.split("/"):
            return None
        if path_low.startswith("/audio/") or "/audio/" in path_low:
            return None
        if not path_low.startswith(_SAFE_RELATIVE_AUDIO_PREFIXES):
            return None
        return _strip_secret_query_params(parsed)

    # Remote URL handling: allow ONLY public http:/https:
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return None

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        return None

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return None
    if host in {"localhost", "localhost.localdomain", "metadata.google.internal"} or host.endswith(
        (".localhost", ".local", ".internal")
    ):
        return None

    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None

    if ip_obj is not None and _is_disallowed_ip_address(ip_obj):
        return None

    return _strip_secret_query_params(parsed)


def _strip_sensitive_keys(value: Any) -> Any:
    if isinstance(value, Mapping):
        clean: Dict[str, Any] = {}
        for k, v in value.items():
            k_str = str(k)
            k_norm = k_str.strip().lower()
            if k_norm in _SENSITIVE_PERSISTENCE_KEYS or any(sub in k_norm for sub in _SENSITIVE_PERSISTENCE_SUBSTRINGS):
                continue
            if k_norm in _URL_FIELD_NAMES or k_norm.endswith("_url"):
                clean[k_str] = _sanitize_url_value(v, allow_urn=False)
                continue
            if k_norm in _URI_FIELD_NAMES or k_norm.endswith("_uri"):
                clean[k_str] = _sanitize_url_value(v, allow_urn=True)
                continue
            clean[k_str] = _strip_sensitive_keys(v)
        return clean
    if isinstance(value, list):
        return [_strip_sensitive_keys(item) for item in value]
    if isinstance(value, tuple):
        return [_strip_sensitive_keys(item) for item in value]
    if isinstance(value, str):
        low = value.strip().lower()
        if low.startswith(("javascript:", "data:", "file:", "vbscript:")):
            return None
    return value


def _compact_track_dimensions(raw_dims: Any) -> Optional[Dict[str, float]]:
    if not isinstance(raw_dims, Mapping):
        return None
    compact: Dict[str, float] = {}
    for k, v in raw_dims.items():
        val = v.get("value") if isinstance(v, Mapping) else v
        if isinstance(val, bool):
            continue
        try:
            fval = float(val)
        except (TypeError, ValueError):
            continue
        if math.isfinite(fval):
            compact[str(k)] = round(fval, 4)
    return compact if compact else None


def _sanitize_single_track(track: Mapping[str, Any]) -> dict:
    clean = _base_sanitize_playlist_for_persistence(dict(track))
    if not isinstance(clean, dict):
        return {}
    clean = _strip_sensitive_keys(clean)
    dims = _compact_track_dimensions(clean.get("dimensions") or clean.get("dimensions_16d"))
    if dims is not None:
        clean["dimensions"] = dims
    return clean


def sanitize_playlist_for_persistence(playlist: Any) -> Any:
    """
    Sanitize a playlist dict or track list before persistence.

    Preserves verified M10 real-catalog metadata (`track_id`, `track_name`,
    `artist_name`, `album`, `genre`, `subgenre`, `bpm`, `duration_sec`,
    `duration_ms`, `playback_url`, `availability_state`, `asset_class`,
    `license_id`, `license_url`, `attribution`, `source_id`, `source_url`,
    `is_preview`, `reason`, `position`, compact `dimensions`) while stripping
    transient scoring/embedding fields and any Spotify/user secrets.
    """
    if isinstance(playlist, list):
        return [_sanitize_single_track(t) for t in playlist if isinstance(t, Mapping)]
    if isinstance(playlist, Mapping):
        clean = _strip_sensitive_keys(_base_sanitize_playlist_for_persistence(dict(playlist)))
        if isinstance(clean, dict) and isinstance(playlist.get("tracks"), list):
            clean["tracks"] = [
                _sanitize_single_track(t)
                for t in playlist["tracks"]
                if isinstance(t, Mapping)
            ]
        return clean
    return _base_sanitize_playlist_for_persistence(playlist)


def _playlist_track_identity(track: Mapping[str, Any]) -> str:
    tid = str(track.get("track_id") or track.get("id") or "").strip()
    if tid:
        return tid
    name = str(track.get("track_name") or track.get("name") or "").strip().lower()
    artist = str(track.get("artist_name") or track.get("artist") or "").strip().lower()
    return f"{name}|{artist}"


def _playlist_track_pair(track: Mapping[str, Any]) -> tuple[str, str]:
    name = str(track.get("track_name") or track.get("name") or "").strip().lower()
    artist = str(track.get("artist_name") or track.get("artist") or "").strip().lower()
    return (name, artist)


def _prepare_playlist_tracks(
    tracks: Sequence[Mapping[str, Any]],
    *,
    deduplicate: bool = False,
    reindex_positions: bool = True,
) -> List[dict]:
    sanitized = sanitize_playlist_for_persistence(list(tracks or []))
    prepared: List[dict] = []
    seen_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    for item in sanitized:
        if not isinstance(item, dict):
            continue
        if deduplicate:
            tid = str(item.get("track_id") or item.get("id") or "").strip().lower()
            pair = _playlist_track_pair(item)
            if (tid and tid in seen_ids) or (pair[0] and pair in seen_pairs):
                continue
            if tid:
                seen_ids.add(tid)
            if pair[0]:
                seen_pairs.add(pair)
        prepared.append(dict(item))

    if reindex_positions:
        for idx, item in enumerate(prepared, start=1):
            item["position"] = idx
    return prepared


def _playlist_to_dict(row: GeneratedPlaylist) -> dict:
    try:
        tracks = json.loads(row.tracks) if row.tracks else []
        if not isinstance(tracks, list):
            tracks = []
    except Exception:
        tracks = []

    return {
        "id": str(row.id),
        "user_id": str(row.user_id),
        "name": row.playlist_name,
        "playlist_name": row.playlist_name,
        "type": row.playlist_type,
        "description": row.description,
        "tracks": tracks,
        "track_count": len(tracks),
        "spotify_playlist_id": row.spotify_playlist_id,
        "genome_snapshot_id": str(row.genome_snapshot_id) if row.genome_snapshot_id else None,
        "source_type": getattr(row, "source_type", None) or "adaptive_dna",
        "energy_curve": getattr(row, "energy_curve", None) or "steady",
        "mood": getattr(row, "mood", None),
        "activity": getattr(row, "activity", None),
        "duration_minutes": getattr(row, "duration_minutes", None),
        "is_custom_edited": bool(getattr(row, "is_custom_edited", False) or False),
        "prompt_summary": getattr(row, "prompt_summary", None),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": (
            row.updated_at.isoformat()
            if getattr(row, "updated_at", None)
            else (row.created_at.isoformat() if row.created_at else None)
        ),
    }


def _get_owned_playlist_row(db: Session, playlist_id: str, user_id: str) -> GeneratedPlaylist:
    row = db.query(GeneratedPlaylist).filter(GeneratedPlaylist.id == str(playlist_id)).first()
    if not row:
        raise LookupError(f"Playlist {playlist_id} not found")
    if str(row.user_id) != str(user_id):
        raise PermissionError("User does not own this playlist")
    return row


def save_generated_playlist(
    user_id: str,
    playlist_name: str,
    tracks: List[dict],
    playlist_type: str = "genome_based",
    description: Optional[str] = None,
    genome_snapshot_id: Optional[str] = None,
    source_type: str = "adaptive_dna",
    energy_curve: str = "steady",
    mood: Optional[str] = None,
    activity: Optional[str] = None,
    duration_minutes: Optional[float] = None,
    prompt_summary: Optional[str] = None,
    is_custom_edited: bool = False,
) -> str:
    """Save a generated playlist with optional M10 metadata."""
    playlist_id = str(uuid.uuid4())
    persisted_tracks = _prepare_playlist_tracks(tracks, deduplicate=False, reindex_positions=True)
    now = _utcnow()
    with SessionLocal() as db:
        pl = GeneratedPlaylist(
            id=playlist_id,
            user_id=user_id,
            playlist_name=playlist_name,
            playlist_type=playlist_type,
            description=description,
            tracks=json.dumps(persisted_tracks),
            genome_snapshot_id=genome_snapshot_id,
            created_at=now,
            updated_at=now,
            source_type=source_type or "adaptive_dna",
            energy_curve=energy_curve or "steady",
            mood=mood,
            activity=activity,
            duration_minutes=float(duration_minutes) if duration_minutes is not None else None,
            is_custom_edited=bool(is_custom_edited),
            prompt_summary=prompt_summary,
        )
        db.add(pl)
        db.commit()
    return playlist_id


def get_user_playlists(user_id: str) -> List[dict]:
    """Get all generated playlists for a user."""
    with SessionLocal() as db:
        rows = (
            db.query(GeneratedPlaylist)
            .filter(GeneratedPlaylist.user_id == user_id)
            .order_by(desc(GeneratedPlaylist.created_at))
            .all()
        )
        return [_playlist_to_dict(r) for r in rows]


def get_user_playlist_by_id(playlist_id: str, user_id: str) -> Optional[dict]:
    """Return a playlist dict only if it exists and is owned by `user_id`, else None."""
    with SessionLocal() as db:
        row = (
            db.query(GeneratedPlaylist)
            .filter(
                GeneratedPlaylist.id == str(playlist_id),
                GeneratedPlaylist.user_id == str(user_id),
            )
            .first()
        )
        return _playlist_to_dict(row) if row else None


def get_playlist_for_owner(playlist_id: str, user_id: str) -> dict:
    """
    Fetch a playlist enforcing ownership.
    Raises LookupError if missing (404) or PermissionError if owned by another user (403).
    """
    with SessionLocal() as db:
        row = _get_owned_playlist_row(db, playlist_id, user_id)
        return _playlist_to_dict(row)


def rename_or_update_playlist(
    playlist_id: str,
    user_id: str,
    *,
    playlist_name: Optional[str] = None,
    description: Optional[str] = None,
    tracks: Optional[Sequence[Mapping[str, Any]]] = None,
    mood: Optional[str] = None,
    activity: Optional[str] = None,
    energy_curve: Optional[str] = None,
    source_type: Optional[str] = None,
    duration_minutes: Optional[float] = None,
    prompt_summary: Optional[str] = None,
    is_custom_edited: bool = True,
    deduplicate_tracks: bool = False,
) -> dict:
    """Update playlist metadata and/or track list with strict ownership checks."""
    with SessionLocal() as db:
        row = _get_owned_playlist_row(db, playlist_id, user_id)
        if playlist_name is not None:
            cleaned_name = str(playlist_name).strip()
            if not cleaned_name:
                raise ValueError("playlist_name cannot be empty")
            row.playlist_name = cleaned_name
        if description is not None:
            row.description = description
        if mood is not None:
            row.mood = mood
        if activity is not None:
            row.activity = activity
        if energy_curve is not None:
            row.energy_curve = energy_curve
        if source_type is not None:
            row.source_type = source_type
        if duration_minutes is not None:
            row.duration_minutes = float(duration_minutes)
        if prompt_summary is not None:
            row.prompt_summary = prompt_summary
        if tracks is not None:
            prepared = _prepare_playlist_tracks(
                tracks,
                deduplicate=deduplicate_tracks,
                reindex_positions=True,
            )
            row.tracks = json.dumps(prepared)
        row.is_custom_edited = bool(is_custom_edited)
        row.updated_at = _utcnow()
        db.commit()
        return _playlist_to_dict(row)


def add_track_to_playlist(
    playlist_id: str,
    user_id: str,
    track: Mapping[str, Any],
    *,
    allow_duplicate: bool = False,
) -> dict:
    """Append a sanitized track to an owned playlist, preventing duplicates by default."""
    if not isinstance(track, Mapping):
        raise ValueError("track must be a mapping")
    with SessionLocal() as db:
        row = _get_owned_playlist_row(db, playlist_id, user_id)
        try:
            existing = json.loads(row.tracks) if row.tracks else []
            if not isinstance(existing, list):
                existing = []
        except Exception:
            existing = []

        sanitized_new = _sanitize_single_track(track)
        if not sanitized_new:
            raise ValueError("Invalid track payload")

        new_id = str(sanitized_new.get("track_id") or sanitized_new.get("id") or "").strip().lower()
        new_pair = _playlist_track_pair(sanitized_new)
        if not allow_duplicate:
            for item in existing:
                if not isinstance(item, Mapping):
                    continue
                item_id = str(item.get("track_id") or item.get("id") or "").strip().lower()
                if new_id and item_id and new_id == item_id:
                    raise ValueError(f"Duplicate track_id in playlist: {new_id}")
                if new_pair[0] and _playlist_track_pair(item) == new_pair:
                    raise ValueError(f"Duplicate track in playlist: {new_pair[0]}")

        existing.append(sanitized_new)
        prepared = _prepare_playlist_tracks(existing, deduplicate=False, reindex_positions=True)
        row.tracks = json.dumps(prepared)
        row.is_custom_edited = True
        row.updated_at = _utcnow()
        db.commit()
        return _playlist_to_dict(row)


def remove_track_from_playlist(
    playlist_id: str,
    user_id: str,
    *,
    track_id: Optional[str] = None,
    position: Optional[int] = None,
) -> dict:
    """Remove a track from an owned playlist by track_id or position and re-index positions."""
    if track_id is None and position is None:
        raise ValueError("Either track_id or position must be provided")

    with SessionLocal() as db:
        row = _get_owned_playlist_row(db, playlist_id, user_id)
        try:
            existing = json.loads(row.tracks) if row.tracks else []
            if not isinstance(existing, list):
                existing = []
        except Exception:
            existing = []

        remove_idx: Optional[int] = None
        if track_id is not None:
            target_id = str(track_id).strip()
            for idx, item in enumerate(existing):
                if not isinstance(item, Mapping):
                    continue
                cand_id = str(item.get("track_id") or item.get("id") or "").strip()
                if cand_id and cand_id == target_id:
                    remove_idx = idx
                    break
        elif position is not None:
            pos_int = int(position)
            for idx, item in enumerate(existing):
                if isinstance(item, Mapping) and item.get("position") == pos_int:
                    remove_idx = idx
                    break
            if remove_idx is None and not any(isinstance(i, Mapping) and "position" in i for i in existing):
                if 1 <= pos_int <= len(existing):
                    remove_idx = pos_int - 1

        if remove_idx is None:
            raise LookupError("Track not found in playlist")

        updated_tracks = [item for idx, item in enumerate(existing) if idx != remove_idx]
        prepared = _prepare_playlist_tracks(updated_tracks, deduplicate=False, reindex_positions=True)
        row.tracks = json.dumps(prepared)
        row.is_custom_edited = True
        row.updated_at = _utcnow()
        db.commit()
        return _playlist_to_dict(row)


def reorder_playlist_tracks(
    playlist_id: str,
    user_id: str,
    ordered_track_ids: Sequence[str],
) -> dict:
    """Reorder tracks in an owned playlist after validating an exact permutation of track IDs."""
    with SessionLocal() as db:
        row = _get_owned_playlist_row(db, playlist_id, user_id)
        try:
            existing = json.loads(row.tracks) if row.tracks else []
            if not isinstance(existing, list):
                existing = []
        except Exception:
            existing = []

        requested_ids = [str(tid).strip() for tid in ordered_track_ids]
        if len(requested_ids) != len(set(requested_ids)):
            raise ValueError("ordered_track_ids contains duplicate IDs")

        by_id: Dict[str, dict] = {}
        existing_ids: List[str] = []
        for item in existing:
            if not isinstance(item, Mapping):
                continue
            tid = _playlist_track_identity(item)
            if tid in by_id:
                raise ValueError("Playlist contains duplicate track IDs; cannot reorder unambiguously")
            by_id[tid] = dict(item)
            existing_ids.append(tid)

        if len(requested_ids) != len(existing_ids) or set(requested_ids) != set(existing_ids):
            raise ValueError("ordered_track_ids must match the exact set of tracks in the playlist")

        reordered = [by_id[tid] for tid in requested_ids]
        prepared = _prepare_playlist_tracks(reordered, deduplicate=False, reindex_positions=True)
        row.tracks = json.dumps(prepared)
        row.is_custom_edited = True
        row.updated_at = _utcnow()
        db.commit()
        return _playlist_to_dict(row)


def duplicate_generated_playlist(
    playlist_id: str,
    user_id: str,
    *,
    new_name: Optional[str] = None,
) -> dict:
    """Clone an owned playlist into a new persisted GeneratedPlaylist row."""
    with SessionLocal() as db:
        src = _get_owned_playlist_row(db, playlist_id, user_id)
        try:
            src_tracks = json.loads(src.tracks) if src.tracks else []
            if not isinstance(src_tracks, list):
                src_tracks = []
        except Exception:
            src_tracks = []

        resolved_name = (
            str(new_name).strip()
            if new_name is not None and str(new_name).strip()
            else f"{src.playlist_name} (Copy)"
        )
        now = _utcnow()
        clone_id = str(uuid.uuid4())
        prepared = _prepare_playlist_tracks(src_tracks, deduplicate=False, reindex_positions=True)
        clone = GeneratedPlaylist(
            id=clone_id,
            user_id=src.user_id,
            playlist_name=resolved_name,
            playlist_type=src.playlist_type,
            description=src.description,
            tracks=json.dumps(prepared),
            genome_snapshot_id=src.genome_snapshot_id,
            spotify_playlist_id=None,
            created_at=now,
            updated_at=now,
            source_type=getattr(src, "source_type", None) or "adaptive_dna",
            energy_curve=getattr(src, "energy_curve", None) or "steady",
            mood=getattr(src, "mood", None),
            activity=getattr(src, "activity", None),
            duration_minutes=getattr(src, "duration_minutes", None),
            is_custom_edited=bool(getattr(src, "is_custom_edited", False) or False),
            prompt_summary=getattr(src, "prompt_summary", None),
        )
        db.add(clone)
        db.commit()
        return _playlist_to_dict(clone)


def delete_generated_playlist(playlist_id: str, user_id: str) -> bool:
    """
    Delete an owned playlist. Returns False if not found, raises PermissionError if
    owned by a different user, and returns True when deleted.
    """
    with SessionLocal() as db:
        row = db.query(GeneratedPlaylist).filter(GeneratedPlaylist.id == str(playlist_id)).first()
        if not row:
            return False
        if str(row.user_id) != str(user_id):
            raise PermissionError("User does not own this playlist")
        db.delete(row)
        db.commit()
        return True


def save_genome_comparison(
    user_a_id: str,
    user_b_id: str,
    snapshot_a_id: str,
    snapshot_b_id: str,
    comparison_result: dict,
) -> str:
    """Save a genome comparison between two users."""
    comparison_id = str(uuid.uuid4())
    with SessionLocal() as db:
        gc = GenomeComparison(
            id=comparison_id,
            user_a_id=user_a_id,
            user_b_id=user_b_id,
            snapshot_a_id=snapshot_a_id,
            snapshot_b_id=snapshot_b_id,
            overall_similarity=comparison_result.get("overall_similarity"),
            genome_similarity=comparison_result.get("genome_similarity"),
            archetype_match=bool(comparison_result.get("archetype_match")) if comparison_result.get("archetype_match") is not None else False,
            shared_genres=json.dumps(comparison_result.get("shared_genres", [])),
            unique_to_a=json.dumps(comparison_result.get("unique_to_a", [])),
            unique_to_b=json.dumps(comparison_result.get("unique_to_b", [])),
            comparison_data=json.dumps(comparison_result.get("detailed_comparison", {})),
            created_at=_utcnow(),
        )
        db.add(gc)
        db.commit()
    return comparison_id


def get_genome_comparisons(user_id: str) -> List[dict]:
    """Get all genome comparisons involving a user."""
    with SessionLocal() as db:
        rows = (
            db.query(GenomeComparison)
            .filter(or_(GenomeComparison.user_a_id == user_id, GenomeComparison.user_b_id == user_id))
            .order_by(desc(GenomeComparison.created_at))
            .all()
        )
        comparisons = []
        for r in rows:
            comparisons.append({
                "id": str(r.id),
                "user_a_id": str(r.user_a_id),
                "user_b_id": str(r.user_b_id),
                "snapshot_a_id": str(r.snapshot_a_id) if r.snapshot_a_id else None,
                "snapshot_b_id": str(r.snapshot_b_id) if r.snapshot_b_id else None,
                "overall_similarity": r.overall_similarity,
                "genome_similarity": r.genome_similarity,
                "archetype_match": r.archetype_match,
                "shared_genres": json.loads(r.shared_genres) if r.shared_genres else [],
                "unique_to_a": json.loads(r.unique_to_a) if r.unique_to_a else [],
                "unique_to_b": json.loads(r.unique_to_b) if r.unique_to_b else [],
                "comparison_data": json.loads(r.comparison_data) if r.comparison_data else {},
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })
        return comparisons


def save_genome_snapshot(user_id: str, result: dict, region: str = "global_english") -> str:
    """Save a genome analysis result as an immutable snapshot."""
    sanitized = sanitize_snapshot_payload(result)
    snapshot_id = str(uuid.uuid4())
    genome = result.get("genome_features") or result.get("genome") or {}
    raw_archetype = result.get("archetype")
    if isinstance(raw_archetype, str):
        archetype_dict = {"name": raw_archetype}
    elif isinstance(raw_archetype, dict):
        archetype_dict = raw_archetype
    else:
        archetype_dict = {}

    archetype_name = archetype_dict.get("name") or result.get("archetype_name")
    cluster_id = archetype_dict.get("cluster_id")
    if cluster_id is None:
        cluster_id = archetype_dict.get("id")
    if cluster_id is None:
        cluster_id = result.get("cluster_id")
    if cluster_id is None:
        cluster_id = 0

    dual_id = result.get("dual_identity") if isinstance(result.get("dual_identity"), dict) else {}
    sec_arch = dual_id.get("secondary_archetype")
    if isinstance(sec_arch, str):
        sec_arch_dict = {"name": sec_arch}
    elif isinstance(sec_arch, dict):
        sec_arch_dict = sec_arch
    else:
        sec_arch_dict = {}

    primary_pct = dual_id.get("primary_pct")
    if primary_pct is None:
        primary_pct = result.get("primary_pct")
    if primary_pct is None:
        primary_pct = archetype_dict.get("primary_pct")
    if primary_pct is None:
        primary_pct = 100.0

    secondary_name = (
        sec_arch_dict.get("name")
        or result.get("secondary_name")
        or archetype_dict.get("secondary_name")
        or result.get("shadow_archetype")
    )
    secondary_pct = dual_id.get("secondary_pct")
    if secondary_pct is None:
        secondary_pct = result.get("secondary_pct")
    if secondary_pct is None:
        secondary_pct = archetype_dict.get("secondary_pct")
    if secondary_pct is None:
        secondary_pct = 0.0

    with SessionLocal() as db:
        snap = GenomeSnapshot(
            id=snapshot_id,
            user_id=user_id,
            archetype_id=int(cluster_id) if cluster_id is not None else None,
            archetype_name=archetype_name,
            primary_pct=float(primary_pct) if primary_pct is not None else 100.0,
            secondary_name=secondary_name,
            secondary_pct=float(secondary_pct) if secondary_pct is not None else 0.0,
            genome=json.dumps(genome),
            region=region,
            taken_at=_utcnow(),
            created_at=_utcnow(),
        )
        db.add(snap)
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            if archetype_name:
                user.archetype = archetype_name
            if secondary_name:
                user.shadow_archetype = secondary_name
            user.last_seen = _utcnow()
        db.commit()
    return snapshot_id


def get_snapshot_by_id(snapshot_id: str) -> Optional[dict]:
    """Fetch a single genome snapshot by its ID."""
    with SessionLocal() as db:
        row = db.query(GenomeSnapshot).filter(GenomeSnapshot.id == snapshot_id).first()
        if not row:
            return None
        try:
            genome = json.loads(row.genome) if row.genome else {}
        except Exception:
            genome = {}
        return {
            "id": str(row.id),
            "user_id": str(row.user_id),
            "archetype_id": row.archetype_id,
            "archetype_name": row.archetype_name,
            "primary_pct": row.primary_pct,
            "secondary_name": row.secondary_name,
            "secondary_pct": row.secondary_pct,
            "genome": genome,
            "region": row.region,
            "taken_at": row.taken_at.isoformat() if row.taken_at else None,
        }


def get_user_timeline(user_id: str) -> List[dict]:
    """Get all genome snapshots for a user, newest first."""
    with SessionLocal() as db:
        rows = (
            db.query(GenomeSnapshot)
            .filter(GenomeSnapshot.user_id == user_id)
            .order_by(desc(GenomeSnapshot.taken_at))
            .all()
        )
        snapshots = []
        for r in rows:
            try:
                genome = json.loads(r.genome) if r.genome else {}
            except Exception:
                genome = {}
            snapshots.append({
                "id": str(r.id),
                "archetype_id": r.archetype_id,
                "archetype_name": r.archetype_name,
                "primary_pct": r.primary_pct,
                "secondary_name": r.secondary_name,
                "secondary_pct": r.secondary_pct,
                "genome": genome,
                "region": r.region,
                "taken_at": r.taken_at.isoformat() if r.taken_at else None,
            })
        return snapshots


def create_share_link(
    inviter_user_id: str,
    snapshot_id: Optional[str] = None,
    expiry_days: int = 30,
) -> dict:
    """Create a share link for genome comparison."""
    link_id = str(uuid.uuid4())
    share_code = uuid.uuid4().hex[:12].upper()
    expires_at = _utcnow() + timedelta(days=expiry_days)

    with SessionLocal() as db:
        link = ShareLink(
            id=link_id,
            share_code=share_code,
            inviter_user_id=inviter_user_id,
            inviter_snapshot_id=snapshot_id,
            expires_at=expires_at,
            created_at=_utcnow(),
        )
        db.add(link)
        db.commit()

    return {
        "share_code": share_code,
        "expires_at": expires_at.isoformat(),
        "link_id": link_id,
    }


def get_share_link(share_code: str) -> Optional[dict]:
    """Fetch share link details by code."""
    with SessionLocal() as db:
        row = db.query(ShareLink).filter(ShareLink.share_code == share_code).first()
        if not row:
            return None
        return {
            "id": str(row.id),
            "share_code": row.share_code,
            "inviter_user_id": str(row.inviter_user_id) if row.inviter_user_id else None,
            "inviter_snapshot_id": str(row.inviter_snapshot_id) if row.inviter_snapshot_id else None,
            "invitee_user_id": str(row.invitee_user_id) if row.invitee_user_id else None,
            "invitee_snapshot_id": str(row.invitee_snapshot_id) if row.invitee_snapshot_id else None,
            "expires_at": row.expires_at.isoformat() if row.expires_at else None,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }


def complete_share_link(
    share_code: str,
    invitee_user_id: str,
    invitee_snapshot_id: Optional[str] = None,
) -> bool:
    """Complete a share link by recording the invitee details."""
    with SessionLocal() as db:
        link = db.query(ShareLink).filter(ShareLink.share_code == share_code).first()
        if not link:
            return False
        link.invitee_user_id = invitee_user_id
        link.invitee_snapshot_id = invitee_snapshot_id
        link.status = "completed"
        link.completed_at = _utcnow()
        db.commit()
        return True


def get_user_share_links(user_id: str) -> List[dict]:
    """Get all share links created by a user."""
    with SessionLocal() as db:
        rows = (
            db.query(ShareLink)
            .filter(ShareLink.inviter_user_id == user_id)
            .order_by(desc(ShareLink.created_at))
            .all()
        )
        links = []
        for r in rows:
            links.append({
                "id": str(r.id),
                "share_code": r.share_code,
                "snapshot_id": str(r.inviter_snapshot_id) if r.inviter_snapshot_id else None,
                "has_invitee": bool(r.invitee_user_id),
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })
        return links


# ── M6 Adaptive Assessment, Profile Versioning & Feedback Helpers ─────────────

def _serialize_json_text(value: Any, default_str: str = "{}") -> str:
    if value is None:
        return default_str
    if isinstance(value, str):
        return value
    if hasattr(value, "model_dump"):
        return json.dumps(value.model_dump(mode="json"))
    return json.dumps(value, default=str)


def _assessment_session_to_dict(row: AssessmentSession) -> dict:
    return {
        "id": str(row.id),
        "user_id": str(row.user_id),
        "status": row.status,
        "region": row.region,
        "mode": row.mode,
        "state_json": row.state_json,
        "total_comparisons": int(row.total_comparisons or 0),
        "total_questions": int(row.total_questions or 0),
        "skipped_count": int(row.skipped_count or 0),
        "started_at": row.started_at.isoformat() if row.started_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
    }


def create_assessment_session(
    user_id: str,
    state_json: Any,
    region: str = "global_english",
    mode: str = "standard",
    assessment_id: Optional[str] = None,
) -> dict:
    """Create and persist a new AssessmentSession row."""
    session_id = str(assessment_id or uuid.uuid4())
    serialized_state = _serialize_json_text(state_json, "{}")
    now = _utcnow()
    with SessionLocal() as db:
        row = AssessmentSession(
            id=session_id,
            user_id=user_id,
            status="active",
            region=region or "global_english",
            mode=mode or "standard",
            state_json=serialized_state,
            total_comparisons=0,
            total_questions=0,
            skipped_count=0,
            started_at=now,
            completed_at=None,
        )
        db.add(row)
        db.commit()
        return _assessment_session_to_dict(row)


def get_assessment_session(assessment_id: str, user_id: Optional[str] = None) -> Optional[dict]:
    """Fetch an AssessmentSession by id (optionally scoped to user_id)."""
    with SessionLocal() as db:
        q = db.query(AssessmentSession).filter(AssessmentSession.id == assessment_id)
        if user_id is not None:
            q = q.filter(AssessmentSession.user_id == user_id)
        row = q.first()
        if not row:
            return None
        return _assessment_session_to_dict(row)


def save_assessment_session(
    assessment_id: str,
    state_json: Any,
    status: Optional[str] = None,
    total_comparisons: Optional[int] = None,
    total_questions: Optional[int] = None,
    skipped_count: Optional[int] = None,
    completed_at: Optional[datetime] = None,
) -> Optional[dict]:
    """Update persisted state and counters for an AssessmentSession."""
    serialized_state = _serialize_json_text(state_json, "{}")
    with SessionLocal() as db:
        row = db.query(AssessmentSession).filter(AssessmentSession.id == assessment_id).first()
        if not row:
            return None
        row.state_json = serialized_state
        if status is not None:
            row.status = status
            if status == "completed" and row.completed_at is None:
                row.completed_at = completed_at or _utcnow()
        elif completed_at is not None:
            row.completed_at = completed_at
        if total_comparisons is not None:
            row.total_comparisons = int(total_comparisons)
        if total_questions is not None:
            row.total_questions = int(total_questions)
        if skipped_count is not None:
            row.skipped_count = int(skipped_count)
        db.commit()
        return _assessment_session_to_dict(row)


def log_assessment_event(
    assessment_id: str,
    user_id: str,
    event_kind: str,
    item_id: str,
    response_value: str = "",
    pair_a_id: Optional[str] = None,
    pair_b_id: Optional[str] = None,
    is_replay: bool = False,
    payload: Optional[Any] = None,
) -> str:
    """Append an immutable AssessmentEvent row and return its ID."""
    event_id = str(uuid.uuid4())
    payload_str = _serialize_json_text(payload, "{}") if payload is not None else None
    with SessionLocal() as db:
        row = AssessmentEvent(
            id=event_id,
            assessment_id=assessment_id,
            user_id=user_id,
            event_kind=event_kind,
            item_id=str(item_id),
            pair_a_id=str(pair_a_id) if pair_a_id is not None else None,
            pair_b_id=str(pair_b_id) if pair_b_id is not None else None,
            response_value=str(response_value or ""),
            is_replay=bool(is_replay),
            payload_json=payload_str,
            created_at=_utcnow(),
        )
        db.add(row)
        db.commit()
    return event_id


def _sanitize_dimension_value(raw: Any, default: float = 0.5) -> float:
    """Coerce a dimension value to a finite float clamped within [0.0, 1.0]."""
    if isinstance(raw, bool) or raw is None:
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(val):
        return default
    return round(max(0.0, min(1.0, val)), 4)


def _sanitize_dimensions_dict(raw_dims: Any) -> Dict[str, float]:
    """Sanitize a dimensions mapping to finite [0.0, 1.0] floats."""
    if not isinstance(raw_dims, Mapping):
        return {}
    return {str(k): _sanitize_dimension_value(v) for k, v in raw_dims.items()}


def _sanitize_json_value(value: Any, *, default_nonfinite: float = 0.5) -> Any:
    """Recursively replace NaN/Inf floats so json.dumps(..., allow_nan=False) never fails."""
    if isinstance(value, bool) or value is None or isinstance(value, (str, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else default_nonfinite
    if isinstance(value, Mapping):
        return {str(k): _sanitize_json_value(v, default_nonfinite=default_nonfinite) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_json_value(v, default_nonfinite=default_nonfinite) for v in value]
    return value


def _profile_version_to_dict(row: ProfileVersion) -> dict:
    try:
        raw_dimensions = json.loads(row.dimensions_json) if row.dimensions_json else {}
    except Exception:
        raw_dimensions = {}
    is_evolving = str(row.source or "") == "evolving_taste"
    dimensions = _sanitize_dimensions_dict(raw_dimensions) if is_evolving else (
        raw_dimensions if isinstance(raw_dimensions, dict) else {}
    )
    try:
        profile = json.loads(row.profile_json) if row.profile_json else {}
    except Exception:
        profile = {}
    if not isinstance(profile, dict):
        profile = {}
    if is_evolving:
        if isinstance(profile.get("dimensions"), Mapping):
            profile["dimensions"] = _sanitize_dimensions_dict(profile["dimensions"])
        if isinstance(profile.get("baseline_dimensions"), Mapping):
            profile["baseline_dimensions"] = _sanitize_dimensions_dict(profile["baseline_dimensions"])
    return {
        "id": str(row.id),
        "user_id": str(row.user_id),
        "assessment_id": str(row.assessment_id) if row.assessment_id else None,
        "version_number": int(row.version_number),
        "schema_version": row.schema_version,
        "archetype_id": int(row.archetype_id) if row.archetype_id is not None else 0,
        "archetype_name": row.archetype_name,
        "secondary_archetype": row.secondary_archetype,
        "region": row.region,
        "dimensions": dimensions,
        "profile": profile,
        "source": row.source,
        "is_active": bool(row.is_active),
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def save_profile_version(
    user_id: str,
    profile: Any,
    source: str = "adaptive_assessment",
    region: str = "global_english",
    assessment_id: Optional[str] = None,
    schema_version: Optional[str] = None,
) -> dict:
    """Save an immutable ProfileVersion row and mark it as the user's active profile."""
    if hasattr(profile, "model_dump"):
        profile_dict = profile.model_dump(mode="json")
    elif isinstance(profile, dict):
        profile_dict = json.loads(json.dumps(profile, default=str))
    else:
        raise ValueError("profile must be a dict or Pydantic model")

    primary_arch = profile_dict.get("primary_archetype") or {}
    secondary_arch = profile_dict.get("secondary_archetype") or {}
    archetype_id = primary_arch.get("archetype_id")
    if archetype_id is None:
        archetype_id = profile_dict.get("archetype_id")
    if archetype_id is None:
        archetype_id = 0
    archetype_id = int(archetype_id)

    archetype_name = str(
        primary_arch.get("archetype_name")
        or primary_arch.get("name")
        or profile_dict.get("archetype_name")
        or ""
    )
    secondary_name = str(
        secondary_arch.get("archetype_name")
        or secondary_arch.get("name")
        or profile_dict.get("secondary_archetype_name")
        or ""
    )
    resolved_schema = str(schema_version or profile_dict.get("schema_version") or "2.0")
    dimensions_dict = profile_dict.get("dimensions") or {}
    version_id = str(uuid.uuid4())
    now = _utcnow()

    with SessionLocal() as db:
        max_ver = (
            db.query(func.max(ProfileVersion.version_number))
            .filter(ProfileVersion.user_id == user_id)
            .scalar()
        )
        next_ver = int(max_ver or 0) + 1

        db.query(ProfileVersion).filter(
            ProfileVersion.user_id == user_id,
            ProfileVersion.is_active == True,  # noqa: E712
        ).update({"is_active": False})

        row = ProfileVersion(
            id=version_id,
            user_id=user_id,
            assessment_id=assessment_id,
            version_number=next_ver,
            schema_version=resolved_schema,
            archetype_id=archetype_id,
            archetype_name=archetype_name,
            secondary_archetype=secondary_name,
            region=region or "global_english",
            dimensions_json=json.dumps(dimensions_dict),
            profile_json=json.dumps(profile_dict),
            source=source,
            is_active=True,
            created_at=now,
        )
        db.add(row)

        user = db.query(User).filter(User.id == user_id).first()
        if user:
            if archetype_name:
                user.archetype = archetype_name
            if secondary_name:
                user.shadow_archetype = secondary_name
            user.last_seen = now

        db.commit()
        return _profile_version_to_dict(row)


def get_active_profile_version(user_id: str) -> Optional[dict]:
    """Return the active ProfileVersion for a user, or None if none exists."""
    with SessionLocal() as db:
        row = (
            db.query(ProfileVersion)
            .filter(ProfileVersion.user_id == user_id, ProfileVersion.is_active == True)  # noqa: E712
            .order_by(desc(ProfileVersion.version_number), desc(ProfileVersion.created_at))
            .first()
        )
        if not row:
            return None
        return _profile_version_to_dict(row)


def get_profile_versions(user_id: str, limit: int = 50) -> List[dict]:
    """Return all ProfileVersion records for a user ordered newest-first."""
    with SessionLocal() as db:
        rows = (
            db.query(ProfileVersion)
            .filter(ProfileVersion.user_id == user_id)
            .order_by(desc(ProfileVersion.version_number), desc(ProfileVersion.created_at))
            .limit(limit)
            .all()
        )
        return [_profile_version_to_dict(r) for r in rows]


def record_preference_feedback(
    user_id: str,
    track_id: str,
    track_name: str,
    artist_name: str,
    signal_kind: str,
    is_explicit: bool = True,
    context_tag: Optional[str] = None,
    track_features: Optional[Any] = None,
) -> dict:
    """Persist a PreferenceFeedbackEvent row and return its serialized dict."""
    event_id = str(uuid.uuid4())
    now = _utcnow()
    features_str = _serialize_json_text(track_features, "{}") if track_features is not None else None
    with SessionLocal() as db:
        row = PreferenceFeedbackEvent(
            id=event_id,
            user_id=user_id,
            track_id=str(track_id),
            track_name=str(track_name or "Unknown Track"),
            artist_name=str(artist_name or "Unknown Artist"),
            signal_kind=str(signal_kind),
            is_explicit=bool(is_explicit),
            context_tag=context_tag,
            track_features_json=features_str,
            created_at=now,
        )
        db.add(row)
        db.commit()
        return {
            "id": event_id,
            "user_id": str(user_id),
            "track_id": row.track_id,
            "track_name": row.track_name,
            "artist_name": row.artist_name,
            "signal_kind": row.signal_kind,
            "is_explicit": bool(row.is_explicit),
            "context_tag": row.context_tag,
            "track_features": json.loads(features_str) if features_str else None,
            "created_at": now.isoformat(),
        }


def get_user_feedback_events(user_id: str, limit: int = 1000) -> List[dict]:
    """Return raw sanitized preference feedback events for a user (used by account export)."""
    with SessionLocal() as db:
        rows = (
            db.query(PreferenceFeedbackEvent)
            .filter(PreferenceFeedbackEvent.user_id == user_id)
            .order_by(desc(PreferenceFeedbackEvent.created_at))
            .limit(limit)
            .all()
        )
        return [
            {
                "id": str(r.id),
                "track_id": r.track_id,
                "track_name": r.track_name,
                "artist_name": r.artist_name,
                "signal_kind": r.signal_kind,
                "is_explicit": bool(r.is_explicit),
                "context_tag": r.context_tag,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]


def get_user_feedback_summary(user_id: str, recent_limit: int = 20) -> dict:
    """Aggregate preference feedback events for a user without treating skips as dislikes."""
    with SessionLocal() as db:
        rows = (
            db.query(PreferenceFeedbackEvent)
            .filter(PreferenceFeedbackEvent.user_id == user_id)
            .order_by(desc(PreferenceFeedbackEvent.created_at))
            .all()
        )
        counts_by_signal: Dict[str, int] = {}
        explicit_count = 0
        implicit_count = 0
        liked_track_ids: List[str] = []
        disliked_track_ids: List[str] = []
        saved_track_ids: List[str] = []
        skipped_track_ids: List[str] = []
        replayed_track_ids: List[str] = []

        for r in rows:
            sig = str(r.signal_kind)
            counts_by_signal[sig] = counts_by_signal.get(sig, 0) + 1
            if r.is_explicit:
                explicit_count += 1
            else:
                implicit_count += 1
            if sig in ("like", "more_like_this") and r.track_id not in liked_track_ids:
                liked_track_ids.append(r.track_id)
            elif sig in ("dislike", "less_like_this") and r.track_id not in disliked_track_ids:
                disliked_track_ids.append(r.track_id)
            elif sig == "save" and r.track_id not in saved_track_ids:
                saved_track_ids.append(r.track_id)
            elif sig == "skip" and r.track_id not in skipped_track_ids:
                skipped_track_ids.append(r.track_id)
            elif sig == "replay" and r.track_id not in replayed_track_ids:
                replayed_track_ids.append(r.track_id)

        recent_events = []
        for r in rows[:recent_limit]:
            recent_events.append({
                "id": str(r.id),
                "track_id": r.track_id,
                "track_name": r.track_name,
                "artist_name": r.artist_name,
                "signal_kind": r.signal_kind,
                "is_explicit": bool(r.is_explicit),
                "context_tag": r.context_tag,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })

        return {
            "total_events": len(rows),
            "explicit_count": explicit_count,
            "implicit_count": implicit_count,
            "counts_by_signal": counts_by_signal,
            "liked_track_ids": liked_track_ids,
            "disliked_track_ids": disliked_track_ids,
            "saved_track_ids": saved_track_ids,
            "skipped_track_ids": skipped_track_ids,
            "replayed_track_ids": replayed_track_ids,
            "recent_events": recent_events,
        }


def _commit_or_flush(session: Session, owns_session: bool) -> None:
    """Commit when we own the session or are not inside a nested savepoint."""
    if owns_session or not session.in_nested_transaction():
        session.commit()
    else:
        session.flush()


def ensure_user_exists(user_id: str, *, db: Optional[Session] = None) -> str:
    """Ensure a User row exists for `user_id` so FK-constrained tables persist safely."""
    uid = str(user_id)
    owns_session = db is None
    session = SessionLocal() if owns_session else db
    assert session is not None
    try:
        existing = session.query(User).filter(User.id == uid).first()
        if existing is None:
            now = _utcnow()
            session.add(
                User(
                    id=uid,
                    email=f"anonymous+{uid}@sonicdna.local",
                    display_name="SonicDNA Listener",
                    created_at=now,
                    last_seen=now,
                )
            )
            try:
                _commit_or_flush(session, owns_session)
            except IntegrityError:
                session.rollback()
                if session.query(User).filter(User.id == uid).first() is None:
                    raise
        return uid
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def has_recent_evolving_feedback_event(
    user_id: str,
    *,
    signal_kind: str,
    track_id: str = "unknown",
    event_id: Optional[str] = None,
    window_seconds: float = 5.0,
    db: Optional[Session] = None,
) -> bool:
    """Return True if an identical feedback event was already persisted for `user_id`."""
    uid = str(user_id)
    sig = str(signal_kind).strip().lower()
    tid = str(track_id or "unknown").strip()
    owns_session = db is None
    session = SessionLocal() if owns_session else db
    assert session is not None
    try:
        if event_id:
            evt = str(event_id).strip()
            tag = f"event_id:{evt}"[:100]
            existing_by_id = (
                session.query(PreferenceFeedbackEvent.id)
                .filter(
                    PreferenceFeedbackEvent.user_id == uid,
                    or_(
                        PreferenceFeedbackEvent.id == evt,
                        PreferenceFeedbackEvent.context_tag == tag,
                    ),
                )
                .first()
            )
            if existing_by_id is not None:
                return True

        if tid and tid != "unknown" and window_seconds > 0:
            cutoff = _utcnow() - timedelta(seconds=float(window_seconds))
            existing_recent = (
                session.query(PreferenceFeedbackEvent.id)
                .filter(
                    PreferenceFeedbackEvent.user_id == uid,
                    PreferenceFeedbackEvent.signal_kind == sig,
                    PreferenceFeedbackEvent.track_id == tid,
                    PreferenceFeedbackEvent.created_at >= cutoff,
                )
                .first()
            )
            if existing_recent is not None:
                return True
        return False
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def record_evolving_feedback_event(
    user_id: str,
    *,
    signal_kind: str,
    track_id: str = "unknown",
    track_name: str = "Unknown Track",
    artist_name: str = "Unknown Artist",
    is_explicit: bool = True,
    context_tag: Optional[str] = None,
    event_id: Optional[str] = None,
    track_features: Optional[Any] = None,
    db: Optional[Session] = None,
) -> dict:
    """Persist a PreferenceFeedbackEvent row using an optional caller-supplied Session."""
    uid = str(user_id)
    owns_session = db is None
    session = SessionLocal() if owns_session else db
    assert session is not None
    try:
        ensure_user_exists(uid, db=session)
        row_id = str(uuid.uuid4())
        now = _utcnow()
        effective_tag = context_tag
        if effective_tag is None and event_id:
            effective_tag = f"event_id:{str(event_id).strip()}"[:100]
        sanitized_features = _sanitize_json_value(track_features) if track_features is not None else None
        features_str = (
            json.dumps(sanitized_features, allow_nan=False, default=str)
            if sanitized_features is not None
            else None
        )
        row = PreferenceFeedbackEvent(
            id=row_id,
            user_id=uid,
            track_id=str(track_id or "unknown"),
            track_name=str(track_name or "Unknown Track"),
            artist_name=str(artist_name or "Unknown Artist"),
            signal_kind=str(signal_kind),
            is_explicit=bool(is_explicit),
            context_tag=effective_tag,
            track_features_json=features_str,
            created_at=now,
        )
        session.add(row)
        _commit_or_flush(session, owns_session)
        return {
            "id": row_id,
            "user_id": uid,
            "track_id": row.track_id,
            "track_name": row.track_name,
            "artist_name": row.artist_name,
            "signal_kind": row.signal_kind,
            "is_explicit": bool(row.is_explicit),
            "context_tag": row.context_tag,
            "track_features": json.loads(features_str) if features_str else None,
            "created_at": now.isoformat(),
        }
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def get_recent_preference_feedback(
    user_id: str,
    *,
    limit: int = 100,
    db: Optional[Session] = None,
) -> List[dict]:
    """Return recent PreferenceFeedbackEvent rows for `user_id` (strictly user-scoped)."""
    uid = str(user_id)
    owns_session = db is None
    session = SessionLocal() if owns_session else db
    assert session is not None
    try:
        rows = (
            session.query(PreferenceFeedbackEvent)
            .filter(PreferenceFeedbackEvent.user_id == uid)
            .order_by(desc(PreferenceFeedbackEvent.created_at))
            .limit(limit)
            .all()
        )
        out: List[dict] = []
        for r in rows:
            feats = None
            if r.track_features_json:
                try:
                    feats = json.loads(r.track_features_json)
                except Exception:
                    feats = None
            out.append({
                "id": str(r.id),
                "user_id": str(r.user_id),
                "track_id": r.track_id,
                "track_name": r.track_name,
                "artist_name": r.artist_name,
                "signal_kind": r.signal_kind,
                "is_explicit": bool(r.is_explicit),
                "context_tag": r.context_tag,
                "track_features": feats,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })
        return out
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def save_evolving_taste_state(
    user_id: str,
    state: dict,
    *,
    source: str = "evolving_taste",
    db: Optional[Session] = None,
) -> dict:
    """Persist evolving 16D taste state as an isolated ProfileVersion row (is_active=False) without overwriting SonicDNAProfileV2."""
    uid = str(user_id)
    owns_session = db is None
    session = SessionLocal() if owns_session else db
    assert session is not None
    try:
        ensure_user_exists(uid, db=session)
        now = _utcnow()
        max_ver = (
            session.query(func.max(ProfileVersion.version_number))
            .filter(ProfileVersion.user_id == uid)
            .scalar()
        )
        next_ver = int(max_ver or 0) + 1

        has_active_v2 = (
            session.query(ProfileVersion.id)
            .filter(
                ProfileVersion.user_id == uid,
                ProfileVersion.is_active == True,  # noqa: E712
                ProfileVersion.source != source,
            )
            .first()
            is not None
        )
        session.query(ProfileVersion).filter(
            ProfileVersion.user_id == uid,
            ProfileVersion.source == source,
            ProfileVersion.is_active == True,  # noqa: E712
        ).update({"is_active": False})

        dimensions = _sanitize_dimensions_dict(state.get("dimensions") or {})
        sanitized_state = _sanitize_json_value(dict(state))
        if isinstance(sanitized_state, dict):
            sanitized_state["dimensions"] = dimensions
            if isinstance(sanitized_state.get("baseline_dimensions"), Mapping):
                sanitized_state["baseline_dimensions"] = _sanitize_dimensions_dict(
                    sanitized_state["baseline_dimensions"]
                )

        archetype_name = str(sanitized_state.get("archetype_name") or "")
        version_id = str(uuid.uuid4())
        row = ProfileVersion(
            id=version_id,
            user_id=uid,
            assessment_id=None,
            version_number=next_ver,
            schema_version="2.0",
            archetype_id=int(sanitized_state.get("archetype_id") or 0),
            archetype_name=archetype_name,
            secondary_archetype=str(sanitized_state.get("secondary_archetype") or ""),
            region=str(sanitized_state.get("region") or "global_english"),
            dimensions_json=json.dumps(dimensions, allow_nan=False),
            profile_json=json.dumps(sanitized_state, allow_nan=False, default=str),
            source=source,
            is_active=not has_active_v2,
            created_at=now,
        )
        session.add(row)

        user = session.query(User).filter(User.id == uid).first()
        if user is not None:
            if archetype_name:
                user.archetype = archetype_name
            user.last_seen = now

        _commit_or_flush(session, owns_session)
        return _profile_version_to_dict(row)
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def load_evolving_taste_state(
    user_id: str,
    *,
    db: Optional[Session] = None,
) -> Optional[dict]:
    """Load the latest evolving_taste ProfileVersion (or active ProfileVersion / GenomeSnapshot fallback) for `user_id`."""
    uid = str(user_id)
    owns_session = db is None
    session = SessionLocal() if owns_session else db
    assert session is not None
    try:
        pv = (
            session.query(ProfileVersion)
            .filter(ProfileVersion.user_id == uid, ProfileVersion.source == "evolving_taste")
            .order_by(desc(ProfileVersion.version_number), desc(ProfileVersion.created_at))
            .first()
        )
        if pv is None:
            pv = (
                session.query(ProfileVersion)
                .filter(ProfileVersion.user_id == uid, ProfileVersion.is_active == True)  # noqa: E712
                .order_by(desc(ProfileVersion.version_number), desc(ProfileVersion.created_at))
                .first()
            )
        if pv is not None:
            return _profile_version_to_dict(pv)

        gs = (
            session.query(GenomeSnapshot)
            .filter(GenomeSnapshot.user_id == uid)
            .order_by(desc(GenomeSnapshot.taken_at))
            .first()
        )
        if gs is not None:
            try:
                raw_dims = json.loads(gs.genome) if gs.genome else {}
            except Exception:
                raw_dims = {}
            dims = _sanitize_dimensions_dict(raw_dims)
            return {
                "id": str(gs.id),
                "user_id": uid,
                "version_number": 0,
                "archetype_name": gs.archetype_name or "",
                "dimensions": dims,
                "profile": {"dimensions": dims, "archetype_name": gs.archetype_name or ""},
                "source": "genome_snapshot",
                "is_active": True,
                "created_at": gs.taken_at.isoformat() if gs.taken_at else None,
            }
        return None
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()
