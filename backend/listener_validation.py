"""Opt-in, privacy-safe real listener validation module for SonicDNA (M8 / M9).

Provides a pure service class (`ListenerValidationService`) backed by real SQLite
persistence (with atomic JSONL compatibility log) and a FastAPI
`APIRouter(prefix="/validation")` implementing a controlled blinded listener study:

- `GET  /validation/info` — public study protocol & privacy/consent disclosure
- `POST /validation/enroll` — explicit opt-in consent & initial preference survey
- `POST /validation/rate-slate` — blinded Round 1 / Round 2 slate ratings
- `POST /validation/rate-comparison` — real/synthetic audio pair comparison ratings
- `POST /validation/assessment-complete` — assessment completion state persistence
- `GET  /validation/participants` — anonymous participant summaries (zero PII)
- `GET  /validation/summary` — honest aggregate metrics (returns
  `participant_count: 0, synthetic_participants_allowed: False,
  status: "awaiting_real_participants"` when empty)
- `GET  /validation/export?format=json|csv` — privacy-safe dataset export
- `DELETE /validation/participant/{participant_id}` — right-to-be-forgotten
  cascade deletion across SQLite tables and JSONL log

No real-participant records are ever fabricated or pre-seeded.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sqlite3
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Mapping, Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

import router_auth

DEFAULT_STORAGE_PATH: Path = (
    Path(__file__).resolve().parent / "data" / "listener_validation.jsonl"
)
DEFAULT_DB_PATH: Path = (
    Path(__file__).resolve().parent / "data" / "listener_validation.db"
)

DEFAULT_STUDY_CONSENT_VERSION: str = "v1"
DEFAULT_SALT_ENV_VAR = "LISTENER_VALIDATION_SALT"
_DEFAULT_SALT_FALLBACK = "sonicdna-m8-listener-validation-v1"

# Keys that must never be persisted or returned in validation artifacts.
PII_KEYS: frozenset[str] = frozenset(
    {
        "email",
        "name",
        "phone",
        "ip",
        "ip_address",
        "display_name",
        "full_name",
        "first_name",
        "last_name",
        "user_email",
        "phone_number",
        "participant_email",
        "contact_email",
    }
)

# Server-side blinded mapping: listeners only ever observe "A", "B", or "C".
STRATEGY_TO_BLIND_CODE: dict[str, str] = {
    "baseline_popularity": "A",
    "m6_v1": "B",
    "m7_v2": "C",
}
BLIND_CODE_TO_STRATEGY: dict[str, str] = {
    code: name for name, code in STRATEGY_TO_BLIND_CODE.items()
}
BLIND_CODES: tuple[str, ...] = ("A", "B", "C")

AUDIO_SOURCES: tuple[str, ...] = ("real_music", "synthetic_controlled")
PREFERENCE_CHOICES: tuple[str, ...] = (
    "prefer_a",
    "prefer_b",
    "both",
    "neither",
    "skip",
)

CORE_RATING_FIELDS: tuple[str, ...] = (
    "satisfaction",
    "track_relevance",
    "discovery_satisfaction",
    "familiarity_rating",
    "novelty_rating",
    "context_fit",
)
OPTIONAL_RATING_FIELDS: tuple[str, ...] = ("assessment_feedback",)

# All 6 counterbalanced permutations of ("A", "B", "C") for deterministic
# per-participant presentation ordering.
_STRATEGY_PERMUTATIONS: tuple[tuple[str, str, str], ...] = (
    ("A", "B", "C"),
    ("A", "C", "B"),
    ("B", "A", "C"),
    ("B", "C", "A"),
    ("C", "A", "B"),
    ("C", "B", "A"),
)

_EXPORT_CSV_COLUMNS: tuple[str, ...] = (
    "record_type",
    "provenance",
    "synthetic_count",
    "real_participant_count",
    "participant_id",
    "created_at",
    "consent_given",
    "consent_version",
    "assessment_completed",
    "audio_source",
    "comparisons_completed",
    "confidence_score",
    "comparison_rating_count",
    "slate_rating_count",
    "feedback_count",
    "pair_id",
    "intended_dimension",
    "perceptual_clarity_rating",
    "preference_choice",
    "round_number",
    "strategy_blind_code",
    "satisfaction",
    "track_relevance",
    "discovery_satisfaction",
    "familiarity_rating",
    "novelty_rating",
    "context_fit",
    "composite_score",
    "slate_id",
    "feedback_type",
    "familiarity",
    "novelty_openness",
    "primary_context",
    "mood",
    "assessment_feedback",
    "notes",
)


def strip_pii(data: Any) -> Any:
    """Recursively remove known PII keys from mappings and lists."""
    if isinstance(data, Mapping):
        return {
            key: strip_pii(value)
            for key, value in data.items()
            if str(key).strip().lower() not in PII_KEYS
        }
    if isinstance(data, list):
        return [strip_pii(item) for item in data]
    return data


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _composite_score(record: Mapping[str, Any]) -> float:
    values = [float(record[field]) for field in CORE_RATING_FIELDS]
    return sum(values) / len(values)


def _compute_mean_ratings(records: list[dict[str, Any]]) -> dict[str, float]:
    means: dict[str, float] = {}
    for field in CORE_RATING_FIELDS:
        means[field] = round(
            sum(float(r[field]) for r in records) / len(records), 4
        )
    feedback_vals = [
        float(r["assessment_feedback"])
        for r in records
        if r.get("assessment_feedback") is not None
    ]
    if feedback_vals:
        means["assessment_feedback"] = round(
            sum(feedback_vals) / len(feedback_vals), 4
        )
    means["composite_score"] = round(
        sum(_composite_score(r) for r in records) / len(records), 4
    )
    return means


class EnrollRequest(BaseModel):
    """Opt-in enrollment and initial preference survey payload."""

    model_config = ConfigDict(extra="ignore")

    participant_seed: str = Field(..., min_length=1, max_length=256)
    consent_given: bool = Field(
        ...,
        description="Must be explicitly True to enroll in the study.",
    )
    consent_version: str = Field(
        default=DEFAULT_STUDY_CONSENT_VERSION, min_length=1, max_length=32
    )
    familiarity: int = Field(..., ge=1, le=5)
    novelty_openness: int = Field(..., ge=1, le=5)
    primary_context: str = Field(..., min_length=1, max_length=64)
    mood: str = Field(..., min_length=1, max_length=64)


class RateSlateRequest(BaseModel):
    """Blinded recommendation slate rating for Round 1 or Round 2."""

    model_config = ConfigDict(extra="ignore")

    participant_seed: str = Field(..., min_length=1, max_length=256)
    round_number: Literal[1, 2]
    strategy_blind_code: Optional[Literal["A", "B", "C"]] = None
    strategy_name: Optional[
        Literal["baseline_popularity", "m6_v1", "m7_v2"]
    ] = None
    satisfaction: int = Field(..., ge=1, le=5)
    track_relevance: int = Field(..., ge=1, le=5)
    discovery_satisfaction: int = Field(..., ge=1, le=5)
    familiarity_rating: int = Field(..., ge=1, le=5)
    novelty_rating: int = Field(..., ge=1, le=5)
    context_fit: int = Field(..., ge=1, le=5)
    assessment_feedback: Optional[int] = Field(default=None, ge=1, le=5)
    slate_id: Optional[str] = Field(default=None, max_length=64)


class RateComparisonRequest(BaseModel):
    """Perceptual audio comparison pair rating payload."""

    model_config = ConfigDict(extra="ignore")

    participant_id: Optional[str] = Field(
        default=None, min_length=1, max_length=64
    )
    participant_seed: Optional[str] = Field(
        default=None, min_length=1, max_length=256
    )
    pair_id: str = Field(..., min_length=1, max_length=128)
    audio_source: Literal["real_music", "synthetic_controlled"]
    intended_dimension: str = Field(..., min_length=1, max_length=64)
    perceptual_clarity_rating: int = Field(..., ge=1, le=5)
    preference_choice: Literal[
        "prefer_a", "prefer_b", "both", "neither", "skip"
    ]
    notes: Optional[str] = Field(default=None, max_length=1000)


class AssessmentCompleteRequest(BaseModel):
    """Assessment completion tracking payload for an anonymous participant."""

    model_config = ConfigDict(extra="ignore")

    participant_id: Optional[str] = Field(
        default=None, min_length=1, max_length=64
    )
    participant_seed: Optional[str] = Field(
        default=None, min_length=1, max_length=256
    )
    assessment_completed: bool = Field(default=True)
    audio_source: Literal["real_music", "synthetic_controlled"] = Field(
        default="real_music"
    )
    comparisons_completed: int = Field(default=0, ge=0)
    confidence_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ListenerValidationService:
    """Privacy-safe real listener validation service backed by SQLite + atomic JSONL."""

    def __init__(
        self,
        storage_path: Optional[Path | str] = None,
        salt: Optional[str] = None,
        db_path: Optional[Path | str] = None,
    ) -> None:
        if storage_path is not None:
            raw_path = Path(storage_path)
            if raw_path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
                self.storage_path = raw_path.with_suffix(".jsonl")
                self.db_path = Path(db_path) if db_path is not None else raw_path
            else:
                self.storage_path = raw_path
                self.db_path = (
                    Path(db_path)
                    if db_path is not None
                    else raw_path.with_suffix(".db")
                )
        else:
            self.storage_path = DEFAULT_STORAGE_PATH
            self.db_path = (
                Path(db_path) if db_path is not None else DEFAULT_DB_PATH
            )

        self._salt: str = (
            salt
            if salt is not None
            else os.environ.get(DEFAULT_SALT_ENV_VAR, _DEFAULT_SALT_FALLBACK)
        )
        self._lock = threading.Lock()

    def anonymize_participant_id(self, participant_seed: str) -> str:
        """Return deterministic 16-hex-char SHA-256 participant identifier."""
        cleaned = participant_seed.strip()
        if not cleaned:
            raise ValueError("participant_seed must not be empty.")
        digest = hashlib.sha256(
            (self._salt + cleaned).encode("utf-8")
        ).hexdigest()
        return digest[:16]

    def _resolve_participant_id(
        self,
        participant_id: Optional[str] = None,
        participant_seed: Optional[str] = None,
    ) -> str:
        if participant_id is not None and participant_id.strip():
            return participant_id.strip()
        if participant_seed is not None and participant_seed.strip():
            return self.anonymize_participant_id(participant_seed)
        raise ValueError("participant_id or participant_seed is required.")

    def assign_strategy_order(self, participant_id: str) -> list[str]:
        """Deterministically assign counterbalanced blinded code order."""
        idx = int(participant_id, 16) % len(_STRATEGY_PERMUTATIONS)
        return list(_STRATEGY_PERMUTATIONS[idx])

    @staticmethod
    def map_strategy_to_blind_code(
        strategy_blind_code: Optional[str] = None,
        strategy_name: Optional[str] = None,
    ) -> str:
        """Resolve a blinded code without exposing internal strategy names."""
        if strategy_blind_code is not None:
            if strategy_blind_code not in BLIND_CODE_TO_STRATEGY:
                raise ValueError(
                    f"Unknown strategy_blind_code: {strategy_blind_code!r}"
                )
            return strategy_blind_code
        if strategy_name is not None:
            if strategy_name not in STRATEGY_TO_BLIND_CODE:
                raise ValueError(f"Unknown strategy_name: {strategy_name!r}")
            return STRATEGY_TO_BLIND_CODE[strategy_name]
        raise ValueError(
            "Either strategy_blind_code or strategy_name must be provided."
        )

    @staticmethod
    def resolve_blind_code_internal(blind_code: str) -> str:
        """Server-side only helper to unblind a code for internal analysis."""
        if blind_code not in BLIND_CODE_TO_STRATEGY:
            raise ValueError(f"Unknown strategy_blind_code: {blind_code!r}")
        return BLIND_CODE_TO_STRATEGY[blind_code]

    # ------------------------------------------------------------------
    # JSONL + SQLite persistence helpers (lazy creation on first write)
    # ------------------------------------------------------------------

    def _read_records_unlocked(self) -> list[dict[str, Any]]:
        if not self.storage_path.exists():
            return []
        records: list[dict[str, Any]] = []
        raw_text = self.storage_path.read_text(encoding="utf-8")
        for line in raw_text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                records.append(parsed)
        return records

    def _write_records_atomic_unlocked(
        self, records: list[dict[str, Any]]
    ) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.storage_path.parent),
            prefix=".listener_validation_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                for entry in records:
                    tmp_file.write(
                        json.dumps(entry, sort_keys=True, ensure_ascii=False)
                        + "\n"
                    )
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_name, self.storage_path)
        except Exception:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
            raise

    def _append_record_atomic_unlocked(self, record: Mapping[str, Any]) -> None:
        sanitized = strip_pii(dict(record))
        existing = self._read_records_unlocked()
        existing.append(sanitized)
        self._write_records_atomic_unlocked(existing)

    def _open_sqlite_unlocked(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        self._init_schema_unlocked(conn)
        return conn

    @staticmethod
    def _init_schema_unlocked(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS participants (
                participant_id TEXT PRIMARY KEY,
                consent_given INTEGER NOT NULL CHECK (consent_given = 1),
                consent_version TEXT NOT NULL,
                strategy_order_json TEXT NOT NULL,
                enrolled_at TEXT NOT NULL,
                assessment_completed INTEGER NOT NULL DEFAULT 0,
                audio_source TEXT,
                comparisons_completed INTEGER NOT NULL DEFAULT 0,
                confidence_score REAL,
                assessment_completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS slate_ratings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_id TEXT NOT NULL REFERENCES participants(participant_id) ON DELETE CASCADE,
                round_number INTEGER NOT NULL CHECK (round_number IN (1, 2)),
                strategy_blind_code TEXT NOT NULL CHECK (strategy_blind_code IN ('A', 'B', 'C')),
                satisfaction INTEGER NOT NULL CHECK (satisfaction BETWEEN 1 AND 5),
                track_relevance INTEGER NOT NULL CHECK (track_relevance BETWEEN 1 AND 5),
                discovery_satisfaction INTEGER NOT NULL CHECK (discovery_satisfaction BETWEEN 1 AND 5),
                familiarity_rating INTEGER NOT NULL CHECK (familiarity_rating BETWEEN 1 AND 5),
                novelty_rating INTEGER NOT NULL CHECK (novelty_rating BETWEEN 1 AND 5),
                context_fit INTEGER NOT NULL CHECK (context_fit BETWEEN 1 AND 5),
                assessment_feedback INTEGER CHECK (assessment_feedback IS NULL OR assessment_feedback BETWEEN 1 AND 5),
                slate_id TEXT,
                composite_score REAL NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS comparison_ratings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_id TEXT NOT NULL REFERENCES participants(participant_id) ON DELETE CASCADE,
                pair_id TEXT NOT NULL,
                audio_source TEXT NOT NULL CHECK (audio_source IN ('real_music', 'synthetic_controlled')),
                intended_dimension TEXT NOT NULL,
                perceptual_clarity_rating INTEGER NOT NULL CHECK (perceptual_clarity_rating BETWEEN 1 AND 5),
                preference_choice TEXT NOT NULL CHECK (preference_choice IN ('prefer_a', 'prefer_b', 'both', 'neither', 'skip')),
                notes TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS preference_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_id TEXT NOT NULL REFERENCES participants(participant_id) ON DELETE CASCADE,
                feedback_type TEXT NOT NULL,
                familiarity INTEGER,
                novelty_openness INTEGER,
                primary_context TEXT,
                mood TEXT,
                assessment_feedback INTEGER,
                notes TEXT,
                created_at TEXT NOT NULL
            );
            """
        )

    def _sync_from_legacy_jsonl_if_needed_unlocked(
        self, conn: sqlite3.Connection
    ) -> None:
        """Import any pre-existing M8 JSONL records if SQLite is still empty."""
        count_row = conn.execute(
            "SELECT COUNT(*) AS c FROM participants"
        ).fetchone()
        if count_row and count_row["c"] > 0:
            return
        records = self._read_records_unlocked()
        if not records:
            return

        with conn:
            for r in records:
                etype = r.get("event_type")
                pid = r.get("participant_id")
                if not pid:
                    continue
                if etype == "enroll" and r.get("consent_given") is True:
                    order = r.get("strategy_order") or self.assign_strategy_order(
                        pid
                    )
                    conn.execute(
                        """
                        INSERT INTO participants (
                            participant_id, consent_given, consent_version,
                            strategy_order_json, enrolled_at
                        ) VALUES (?, 1, ?, ?, ?)
                        ON CONFLICT(participant_id) DO UPDATE SET
                            consent_version = excluded.consent_version,
                            strategy_order_json = excluded.strategy_order_json
                        """,
                        (
                            pid,
                            str(
                                r.get(
                                    "consent_version",
                                    DEFAULT_STUDY_CONSENT_VERSION,
                                )
                            ),
                            json.dumps(order),
                            str(r.get("timestamp") or _utc_now_iso()),
                        ),
                    )
                    survey = r.get("survey") or {}
                    if survey:
                        conn.execute(
                            """
                            INSERT INTO preference_feedback (
                                participant_id, feedback_type, familiarity,
                                novelty_openness, primary_context, mood, created_at
                            ) VALUES (?, 'enrollment_survey', ?, ?, ?, ?, ?)
                            """,
                            (
                                pid,
                                survey.get("familiarity"),
                                survey.get("novelty_openness"),
                                survey.get("primary_context"),
                                survey.get("mood"),
                                str(r.get("timestamp") or _utc_now_iso()),
                            ),
                        )
                elif etype == "rate_slate":
                    exists = conn.execute(
                        "SELECT 1 FROM participants WHERE participant_id = ?",
                        (pid,),
                    ).fetchone()
                    if not exists:
                        continue
                    score = round(_composite_score(r), 4)
                    conn.execute(
                        """
                        INSERT INTO slate_ratings (
                            participant_id, round_number, strategy_blind_code,
                            satisfaction, track_relevance, discovery_satisfaction,
                            familiarity_rating, novelty_rating, context_fit,
                            assessment_feedback, slate_id, composite_score, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pid,
                            int(r["round_number"]),
                            str(r["strategy_blind_code"]),
                            int(r["satisfaction"]),
                            int(r["track_relevance"]),
                            int(r["discovery_satisfaction"]),
                            int(r["familiarity_rating"]),
                            int(r["novelty_rating"]),
                            int(r["context_fit"]),
                            r.get("assessment_feedback"),
                            r.get("slate_id"),
                            score,
                            str(r.get("timestamp") or _utc_now_iso()),
                        ),
                    )
                    if r.get("assessment_feedback") is not None:
                        conn.execute(
                            """
                            INSERT INTO preference_feedback (
                                participant_id, feedback_type, assessment_feedback, created_at
                            ) VALUES (?, 'slate_assessment_feedback', ?, ?)
                            """,
                            (
                                pid,
                                int(r["assessment_feedback"]),
                                str(r.get("timestamp") or _utc_now_iso()),
                            ),
                        )
                elif etype == "rate_comparison":
                    exists = conn.execute(
                        "SELECT 1 FROM participants WHERE participant_id = ?",
                        (pid,),
                    ).fetchone()
                    if not exists:
                        continue
                    audio_source = str(r.get("audio_source", "")).strip()
                    preference_choice = str(r.get("preference_choice", "")).strip()
                    if audio_source not in AUDIO_SOURCES or preference_choice not in PREFERENCE_CHOICES:
                        continue
                    notes = r.get("notes")
                    created_at = str(r.get("timestamp") or _utc_now_iso())
                    conn.execute(
                        """
                        INSERT INTO comparison_ratings (
                            participant_id, pair_id, audio_source,
                            intended_dimension, perceptual_clarity_rating,
                            preference_choice, notes, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pid,
                            str(r["pair_id"]),
                            audio_source,
                            str(r["intended_dimension"]),
                            int(r["perceptual_clarity_rating"]),
                            preference_choice,
                            notes,
                            created_at,
                        ),
                    )
                    if notes:
                        conn.execute(
                            """
                            INSERT INTO preference_feedback (
                                participant_id, feedback_type, notes, created_at
                            ) VALUES (?, 'comparison_notes', ?, ?)
                            """,
                            (pid, str(notes), created_at),
                        )
                elif etype == "assessment_complete":
                    exists = conn.execute(
                        "SELECT 1 FROM participants WHERE participant_id = ?",
                        (pid,),
                    ).fetchone()
                    if not exists:
                        continue
                    completed = bool(r.get("assessment_completed", True))
                    ts = str(r.get("timestamp") or _utc_now_iso())
                    conn.execute(
                        """
                        UPDATE participants
                        SET assessment_completed = ?,
                            audio_source = ?,
                            comparisons_completed = ?,
                            confidence_score = ?,
                            assessment_completed_at = ?
                        WHERE participant_id = ?
                        """,
                        (
                            1 if completed else 0,
                            r.get("audio_source"),
                            int(r.get("comparisons_completed", 0)),
                            r.get("confidence_score"),
                            ts if completed else None,
                            pid,
                        ),
                    )

    def _require_enrolled_participant_unlocked(
        self, conn: sqlite3.Connection, participant_id: str
    ) -> sqlite3.Row:
        row = conn.execute(
            """
            SELECT * FROM participants
            WHERE participant_id = ? AND consent_given = 1
            """,
            (participant_id,),
        ).fetchone()
        if row is None:
            raise PermissionError(
                "Participant must enroll with explicit consent before participating."
            )
        return row

    # ------------------------------------------------------------------
    # Public study info & participant actions
    # ------------------------------------------------------------------

    def get_study_info(self) -> dict[str, Any]:
        """Return public study protocol and privacy/consent disclosure."""
        return {
            "study_title": "SonicDNA Blinded Real-Listener Validation Study",
            "consent_version": DEFAULT_STUDY_CONSENT_VERSION,
            "synthetic_participants_allowed": False,
            "consent_statement": (
                "Participation is strictly voluntary and requires explicit opt-in "
                "consent. Your seed identifier is irreversibly hashed with SHA-256 "
                "before storage; no personal identity or contact details are kept. "
                "You may request complete deletion of your anonymous data at any time."
            ),
            "data_collected": [
                "anonymous_sha256_participant_id",
                "explicit_consent_flag_and_version",
                "initial_preference_survey",
                "blinded_recommendation_slate_ratings",
                "perceptual_audio_comparison_ratings",
                "assessment_completion_status_and_confidence",
                "optional_non_pii_notes_and_feedback",
            ],
            "data_not_collected": [
                "email",
                "name",
                "phone_number",
                "ip_address",
                "raw_participant_seed",
                "account_credentials",
                "synthetic_or_seeded_participants",
            ],
            "retention_policy": (
                "Anonymized ratings and survey responses are retained in isolated "
                "SQLite/JSONL research storage solely for perceptual and recommendation "
                "validation until you request deletion."
            ),
            "deletion_instructions": (
                "Send DELETE /validation/participant/{participant_id} with your "
                "secret participant_seed (via ?participant_seed=... or "
                "X-Participant-Seed header), a matching authenticated session "
                "token, or a valid X-Admin-Token to cascade-delete your "
                "participant record, comparison ratings, slate ratings, and "
                "preference feedback immediately."
            ),
            "comparison_protocol": {
                "audio_sources": list(AUDIO_SOURCES),
                "perceptual_clarity_scale": {"min": 1, "max": 5},
                "preference_choices": list(PREFERENCE_CHOICES),
                "blinded_strategy_codes": list(BLIND_CODES),
                "counterbalanced_rounds": [1, 2],
            },
        }

    def enroll(
        self,
        payload: EnrollRequest | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Record opt-in consent and initial listener preference survey."""
        raw = payload if isinstance(payload, Mapping) else payload.model_dump()
        if raw.get("consent_given") is not True:
            raise PermissionError(
                "Explicit opt-in consent (consent_given=true) is required."
            )

        participant_seed = str(raw.get("participant_seed", "")).strip()
        participant_id = self.anonymize_participant_id(participant_seed)
        cleaned = strip_pii(dict(raw))

        consent_version = str(
            cleaned.get("consent_version") or DEFAULT_STUDY_CONSENT_VERSION
        ).strip()
        survey = {
            "familiarity": int(cleaned["familiarity"]),
            "novelty_openness": int(cleaned["novelty_openness"]),
            "primary_context": str(cleaned["primary_context"]).strip(),
            "mood": str(cleaned["mood"]).strip(),
        }
        strategy_order = self.assign_strategy_order(participant_id)
        timestamp = _utc_now_iso()

        record: dict[str, Any] = {
            "event_type": "enroll",
            "participant_id": participant_id,
            "consent_given": True,
            "consent_version": consent_version,
            "survey": survey,
            "strategy_order": strategy_order,
            "timestamp": timestamp,
        }

        with self._lock:
            conn = self._open_sqlite_unlocked()
            try:
                self._sync_from_legacy_jsonl_if_needed_unlocked(conn)
                with conn:
                    conn.execute(
                        """
                        INSERT INTO participants (
                            participant_id, consent_given, consent_version,
                            strategy_order_json, enrolled_at
                        ) VALUES (?, 1, ?, ?, ?)
                        ON CONFLICT(participant_id) DO UPDATE SET
                            consent_given = 1,
                            consent_version = excluded.consent_version,
                            strategy_order_json = excluded.strategy_order_json
                        """,
                        (
                            participant_id,
                            consent_version,
                            json.dumps(strategy_order),
                            timestamp,
                        ),
                    )
                    conn.execute(
                        """
                        INSERT INTO preference_feedback (
                            participant_id, feedback_type, familiarity,
                            novelty_openness, primary_context, mood, created_at
                        ) VALUES (?, 'enrollment_survey', ?, ?, ?, ?, ?)
                        """,
                        (
                            participant_id,
                            survey["familiarity"],
                            survey["novelty_openness"],
                            survey["primary_context"],
                            survey["mood"],
                            timestamp,
                        ),
                    )
            finally:
                conn.close()
            self._append_record_atomic_unlocked(record)

        return {
            "status": "enrolled",
            "participant_id": participant_id,
            "consent_given": True,
            "consent_version": consent_version,
            "strategy_order": strategy_order,
            "timestamp": timestamp,
        }

    def rate_slate(
        self,
        payload: RateSlateRequest | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Record a blinded recommendation slate rating for Round 1 or 2."""
        raw = payload if isinstance(payload, Mapping) else payload.model_dump()
        participant_seed = str(raw.get("participant_seed", "")).strip()
        participant_id = self.anonymize_participant_id(participant_seed)
        blind_code = self.map_strategy_to_blind_code(
            strategy_blind_code=raw.get("strategy_blind_code"),
            strategy_name=raw.get("strategy_name"),
        )
        cleaned = strip_pii(dict(raw))
        round_number = int(cleaned["round_number"])
        if round_number not in (1, 2):
            raise ValueError("round_number must be 1 or 2.")

        timestamp = _utc_now_iso()
        assessment_feedback = (
            int(cleaned["assessment_feedback"])
            if cleaned.get("assessment_feedback") is not None
            else None
        )
        slate_id = (
            str(cleaned["slate_id"]).strip()
            if cleaned.get("slate_id") is not None
            else None
        )

        record: dict[str, Any] = {
            "event_type": "rate_slate",
            "participant_id": participant_id,
            "round_number": round_number,
            "strategy_blind_code": blind_code,
            "satisfaction": int(cleaned["satisfaction"]),
            "track_relevance": int(cleaned["track_relevance"]),
            "discovery_satisfaction": int(cleaned["discovery_satisfaction"]),
            "familiarity_rating": int(cleaned["familiarity_rating"]),
            "novelty_rating": int(cleaned["novelty_rating"]),
            "context_fit": int(cleaned["context_fit"]),
            "assessment_feedback": assessment_feedback,
            "slate_id": slate_id,
            "timestamp": timestamp,
        }
        composite = round(_composite_score(record), 4)

        with self._lock:
            if not self.db_path.exists() and not self.storage_path.exists():
                raise PermissionError(
                    "Participant must enroll with explicit consent before rating slates."
                )
            conn = self._open_sqlite_unlocked()
            try:
                self._sync_from_legacy_jsonl_if_needed_unlocked(conn)
                row = conn.execute(
                    "SELECT 1 FROM participants WHERE participant_id = ? AND consent_given = 1",
                    (participant_id,),
                ).fetchone()
                if row is None:
                    raise PermissionError(
                        "Participant must enroll with explicit consent before rating slates."
                    )
                with conn:
                    conn.execute(
                        """
                        INSERT INTO slate_ratings (
                            participant_id, round_number, strategy_blind_code,
                            satisfaction, track_relevance, discovery_satisfaction,
                            familiarity_rating, novelty_rating, context_fit,
                            assessment_feedback, slate_id, composite_score, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            participant_id,
                            round_number,
                            blind_code,
                            record["satisfaction"],
                            record["track_relevance"],
                            record["discovery_satisfaction"],
                            record["familiarity_rating"],
                            record["novelty_rating"],
                            record["context_fit"],
                            assessment_feedback,
                            slate_id,
                            composite,
                            timestamp,
                        ),
                    )
                    if assessment_feedback is not None:
                        conn.execute(
                            """
                            INSERT INTO preference_feedback (
                                participant_id, feedback_type, assessment_feedback, created_at
                            ) VALUES (?, 'slate_assessment_feedback', ?, ?)
                            """,
                            (participant_id, assessment_feedback, timestamp),
                        )
            finally:
                conn.close()
            self._append_record_atomic_unlocked(record)

        return {
            "status": "recorded",
            "participant_id": participant_id,
            "round_number": round_number,
            "strategy_blind_code": blind_code,
            "composite_score": composite,
            "timestamp": timestamp,
        }

    def rate_comparison(
        self,
        payload: RateComparisonRequest | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Record a perceptual audio comparison pair rating for an enrolled participant."""
        raw = payload if isinstance(payload, Mapping) else payload.model_dump()
        cleaned = strip_pii(dict(raw))
        participant_id = self._resolve_participant_id(
            participant_id=cleaned.get("participant_id"),
            participant_seed=cleaned.get("participant_seed"),
        )
        pair_id = str(cleaned["pair_id"]).strip()
        audio_source = str(cleaned["audio_source"]).strip()
        if audio_source not in AUDIO_SOURCES:
            raise ValueError(f"Unsupported audio_source: {audio_source!r}")
        intended_dimension = str(cleaned["intended_dimension"]).strip()
        clarity = int(cleaned["perceptual_clarity_rating"])
        if not 1 <= clarity <= 5:
            raise ValueError("perceptual_clarity_rating must be between 1 and 5.")
        preference_choice = str(cleaned["preference_choice"]).strip()
        if preference_choice not in PREFERENCE_CHOICES:
            raise ValueError(f"Unsupported preference_choice: {preference_choice!r}")

        raw_notes = cleaned.get("notes")
        notes = str(raw_notes).strip() if raw_notes is not None else None
        if notes == "":
            notes = None
        timestamp = _utc_now_iso()

        record: dict[str, Any] = {
            "event_type": "rate_comparison",
            "participant_id": participant_id,
            "pair_id": pair_id,
            "audio_source": audio_source,
            "intended_dimension": intended_dimension,
            "perceptual_clarity_rating": clarity,
            "preference_choice": preference_choice,
            "notes": notes,
            "timestamp": timestamp,
        }

        with self._lock:
            if not self.db_path.exists() and not self.storage_path.exists():
                raise PermissionError(
                    "Participant must enroll with explicit consent before rating comparisons."
                )
            conn = self._open_sqlite_unlocked()
            try:
                self._sync_from_legacy_jsonl_if_needed_unlocked(conn)
                self._require_enrolled_participant_unlocked(conn, participant_id)
                with conn:
                    conn.execute(
                        """
                        INSERT INTO comparison_ratings (
                            participant_id, pair_id, audio_source,
                            intended_dimension, perceptual_clarity_rating,
                            preference_choice, notes, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            participant_id,
                            pair_id,
                            audio_source,
                            intended_dimension,
                            clarity,
                            preference_choice,
                            notes,
                            timestamp,
                        ),
                    )
                    if notes is not None:
                        conn.execute(
                            """
                            INSERT INTO preference_feedback (
                                participant_id, feedback_type, notes, created_at
                            ) VALUES (?, 'comparison_notes', ?, ?)
                            """,
                            (participant_id, notes, timestamp),
                        )
            finally:
                conn.close()
            self._append_record_atomic_unlocked(record)

        return {
            "status": "recorded",
            "participant_id": participant_id,
            "pair_id": pair_id,
            "audio_source": audio_source,
            "intended_dimension": intended_dimension,
            "perceptual_clarity_rating": clarity,
            "preference_choice": preference_choice,
            "notes": notes,
            "timestamp": timestamp,
        }

    def complete_assessment(
        self,
        payload: AssessmentCompleteRequest | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Persist assessment completion state for an enrolled anonymous participant."""
        raw = payload if isinstance(payload, Mapping) else payload.model_dump()
        cleaned = strip_pii(dict(raw))
        participant_id = self._resolve_participant_id(
            participant_id=cleaned.get("participant_id"),
            participant_seed=cleaned.get("participant_seed"),
        )
        assessment_completed = bool(cleaned.get("assessment_completed", True))
        audio_source = str(cleaned.get("audio_source", "real_music")).strip()
        if audio_source not in AUDIO_SOURCES:
            raise ValueError(f"Unsupported audio_source: {audio_source!r}")
        comparisons_completed = int(cleaned.get("comparisons_completed", 0))
        if comparisons_completed < 0:
            raise ValueError("comparisons_completed must be >= 0.")
        raw_conf = cleaned.get("confidence_score")
        confidence_score = float(raw_conf) if raw_conf is not None else None
        if confidence_score is not None and not 0.0 <= confidence_score <= 1.0:
            raise ValueError("confidence_score must be between 0.0 and 1.0.")

        timestamp = _utc_now_iso()
        completed_at = timestamp if assessment_completed else None

        record: dict[str, Any] = {
            "event_type": "assessment_complete",
            "participant_id": participant_id,
            "assessment_completed": assessment_completed,
            "audio_source": audio_source,
            "comparisons_completed": comparisons_completed,
            "confidence_score": confidence_score,
            "timestamp": timestamp,
        }

        with self._lock:
            if not self.db_path.exists() and not self.storage_path.exists():
                raise PermissionError(
                    "Participant must enroll with explicit consent before completing assessment."
                )
            conn = self._open_sqlite_unlocked()
            try:
                self._sync_from_legacy_jsonl_if_needed_unlocked(conn)
                self._require_enrolled_participant_unlocked(conn, participant_id)
                with conn:
                    conn.execute(
                        """
                        UPDATE participants
                        SET assessment_completed = ?,
                            audio_source = ?,
                            comparisons_completed = ?,
                            confidence_score = ?,
                            assessment_completed_at = ?
                        WHERE participant_id = ?
                        """,
                        (
                            1 if assessment_completed else 0,
                            audio_source,
                            comparisons_completed,
                            confidence_score,
                            completed_at,
                            participant_id,
                        ),
                    )
            finally:
                conn.close()
            self._append_record_atomic_unlocked(record)

        return {
            "status": "updated",
            "participant_id": participant_id,
            "assessment_completed": assessment_completed,
            "audio_source": audio_source,
            "comparisons_completed": comparisons_completed,
            "confidence_score": confidence_score,
            "timestamp": timestamp,
        }

    # ------------------------------------------------------------------
    # Read & aggregate queries (never create empty storage files)
    # ------------------------------------------------------------------

    def _load_snapshot_unlocked(
        self,
    ) -> tuple[
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
    ]:
        """Return (participants, comparison_ratings, slate_ratings, feedback)."""
        if self.db_path.exists():
            conn = self._open_sqlite_unlocked()
            try:
                participants = [
                    {
                        "participant_id": r["participant_id"],
                        "consent_given": bool(r["consent_given"]),
                        "consent_version": r["consent_version"],
                        "strategy_order": json.loads(r["strategy_order_json"]),
                        "enrolled_at": r["enrolled_at"],
                        "assessment_completed": bool(r["assessment_completed"]),
                        "audio_source": r["audio_source"],
                        "comparisons_completed": int(r["comparisons_completed"]),
                        "confidence_score": r["confidence_score"],
                        "assessment_completed_at": r["assessment_completed_at"],
                    }
                    for r in conn.execute(
                        "SELECT * FROM participants WHERE consent_given = 1 ORDER BY enrolled_at ASC, participant_id ASC"
                    ).fetchall()
                ]
                comparisons = [
                    {
                        "participant_id": r["participant_id"],
                        "pair_id": r["pair_id"],
                        "audio_source": r["audio_source"],
                        "intended_dimension": r["intended_dimension"],
                        "perceptual_clarity_rating": int(
                            r["perceptual_clarity_rating"]
                        ),
                        "preference_choice": r["preference_choice"],
                        "notes": r["notes"],
                        "created_at": r["created_at"],
                    }
                    for r in conn.execute(
                        "SELECT * FROM comparison_ratings ORDER BY id ASC"
                    ).fetchall()
                ]
                slates = [
                    {
                        "participant_id": r["participant_id"],
                        "round_number": int(r["round_number"]),
                        "strategy_blind_code": r["strategy_blind_code"],
                        "satisfaction": int(r["satisfaction"]),
                        "track_relevance": int(r["track_relevance"]),
                        "discovery_satisfaction": int(
                            r["discovery_satisfaction"]
                        ),
                        "familiarity_rating": int(r["familiarity_rating"]),
                        "novelty_rating": int(r["novelty_rating"]),
                        "context_fit": int(r["context_fit"]),
                        "assessment_feedback": r["assessment_feedback"],
                        "slate_id": r["slate_id"],
                        "composite_score": float(r["composite_score"]),
                        "created_at": r["created_at"],
                    }
                    for r in conn.execute(
                        "SELECT * FROM slate_ratings ORDER BY id ASC"
                    ).fetchall()
                ]
                feedback = [
                    {
                        "participant_id": r["participant_id"],
                        "feedback_type": r["feedback_type"],
                        "familiarity": r["familiarity"],
                        "novelty_openness": r["novelty_openness"],
                        "primary_context": r["primary_context"],
                        "mood": r["mood"],
                        "assessment_feedback": r["assessment_feedback"],
                        "notes": r["notes"],
                        "created_at": r["created_at"],
                    }
                    for r in conn.execute(
                        "SELECT * FROM preference_feedback ORDER BY id ASC"
                    ).fetchall()
                ]
                return participants, comparisons, slates, feedback
            finally:
                conn.close()

        # Fallback: read-only view of legacy JSONL without creating SQLite file
        records = self._read_records_unlocked()
        if not records:
            return [], [], [], []

        p_map: dict[str, dict[str, Any]] = {}
        comparisons = []
        slates = []
        feedback = []
        for r in records:
            etype = r.get("event_type")
            pid = r.get("participant_id")
            if not pid:
                continue
            if etype == "enroll" and r.get("consent_given") is True:
                p_map.setdefault(
                    pid,
                    {
                        "participant_id": pid,
                        "consent_given": True,
                        "consent_version": str(
                            r.get("consent_version", DEFAULT_STUDY_CONSENT_VERSION)
                        ),
                        "strategy_order": r.get("strategy_order")
                        or self.assign_strategy_order(pid),
                        "enrolled_at": r.get("timestamp"),
                        "assessment_completed": False,
                        "audio_source": None,
                        "comparisons_completed": 0,
                        "confidence_score": None,
                        "assessment_completed_at": None,
                    },
                )
                survey = r.get("survey") or {}
                if survey:
                    feedback.append(
                        {
                            "participant_id": pid,
                            "feedback_type": "enrollment_survey",
                            "familiarity": survey.get("familiarity"),
                            "novelty_openness": survey.get("novelty_openness"),
                            "primary_context": survey.get("primary_context"),
                            "mood": survey.get("mood"),
                            "assessment_feedback": None,
                            "notes": None,
                            "created_at": r.get("timestamp"),
                        }
                    )
            elif etype == "rate_slate" and pid in p_map:
                slates.append(
                    {
                        "participant_id": pid,
                        "round_number": int(r["round_number"]),
                        "strategy_blind_code": r["strategy_blind_code"],
                        "satisfaction": int(r["satisfaction"]),
                        "track_relevance": int(r["track_relevance"]),
                        "discovery_satisfaction": int(r["discovery_satisfaction"]),
                        "familiarity_rating": int(r["familiarity_rating"]),
                        "novelty_rating": int(r["novelty_rating"]),
                        "context_fit": int(r["context_fit"]),
                        "assessment_feedback": r.get("assessment_feedback"),
                        "slate_id": r.get("slate_id"),
                        "composite_score": round(_composite_score(r), 4),
                        "created_at": r.get("timestamp"),
                    }
                )
                if r.get("assessment_feedback") is not None:
                    feedback.append(
                        {
                            "participant_id": pid,
                            "feedback_type": "slate_assessment_feedback",
                            "familiarity": None,
                            "novelty_openness": None,
                            "primary_context": None,
                            "mood": None,
                            "assessment_feedback": r.get("assessment_feedback"),
                            "notes": None,
                            "created_at": r.get("timestamp"),
                        }
                    )
            elif etype == "rate_comparison" and pid in p_map:
                comparisons.append(
                    {
                        "participant_id": pid,
                        "pair_id": r["pair_id"],
                        "audio_source": r["audio_source"],
                        "intended_dimension": r["intended_dimension"],
                        "perceptual_clarity_rating": int(
                            r["perceptual_clarity_rating"]
                        ),
                        "preference_choice": r["preference_choice"],
                        "notes": r.get("notes"),
                        "created_at": r.get("timestamp"),
                    }
                )
                if r.get("notes"):
                    feedback.append(
                        {
                            "participant_id": pid,
                            "feedback_type": "comparison_notes",
                            "familiarity": None,
                            "novelty_openness": None,
                            "primary_context": None,
                            "mood": None,
                            "assessment_feedback": None,
                            "notes": r.get("notes"),
                            "created_at": r.get("timestamp"),
                        }
                    )
            elif etype == "assessment_complete" and pid in p_map:
                p_map[pid]["assessment_completed"] = bool(
                    r.get("assessment_completed", True)
                )
                p_map[pid]["audio_source"] = r.get("audio_source")
                p_map[pid]["comparisons_completed"] = int(
                    r.get("comparisons_completed", 0)
                )
                p_map[pid]["confidence_score"] = r.get("confidence_score")
                p_map[pid]["assessment_completed_at"] = (
                    r.get("timestamp")
                    if p_map[pid]["assessment_completed"]
                    else None
                )

        return list(p_map.values()), comparisons, slates, feedback

    def get_participants(self) -> dict[str, Any]:
        """Return anonymous participant summaries ONLY (zero PII/emails)."""
        with self._lock:
            participants, comparisons, slates, feedback = (
                self._load_snapshot_unlocked()
            )

        comp_counts: dict[str, int] = {}
        for row in comparisons:
            pid = row["participant_id"]
            comp_counts[pid] = comp_counts.get(pid, 0) + 1

        slate_counts: dict[str, int] = {}
        for row in slates:
            pid = row["participant_id"]
            slate_counts[pid] = slate_counts.get(pid, 0) + 1

        fb_counts: dict[str, int] = {}
        for row in feedback:
            pid = row["participant_id"]
            fb_counts[pid] = fb_counts.get(pid, 0) + 1

        summaries = [
            {
                "participant_id": p["participant_id"],
                "enrolled_at": p["enrolled_at"],
                "assessment_completed": bool(p["assessment_completed"]),
                "comparison_rating_count": comp_counts.get(
                    p["participant_id"], 0
                ),
                "slate_rating_count": slate_counts.get(p["participant_id"], 0),
                "feedback_count": fb_counts.get(p["participant_id"], 0),
            }
            for p in participants
        ]

        return {
            "participant_count": len(summaries),
            "synthetic_participants_allowed": False,
            "participants": summaries,
        }

    def get_summary(self) -> dict[str, Any]:
        """Compute honest aggregate validation metrics from stored records."""
        with self._lock:
            participants, comparisons, ratings, _feedback = (
                self._load_snapshot_unlocked()
            )

        enrolled_ids = {p["participant_id"] for p in participants}
        if not enrolled_ids:
            return {
                "status": "awaiting_real_participants",
                "participant_count": 0,
                "synthetic_participants_allowed": False,
                "consent_version": DEFAULT_STUDY_CONSENT_VERSION,
                "rating_count": 0,
                "comparison_rating_count": 0,
                "assessment_completed_count": 0,
                "paired_participant_count": 0,
                "mean_ratings": None,
                "round_means": None,
                "round_1_to_2_delta": None,
                "blinded_strategy_means": {},
                "blinded_strategy_win_counts": {},
                "blinded_codes": list(BLIND_CODES),
            }

        assessment_completed_count = sum(
            1 for p in participants if p.get("assessment_completed")
        )

        if not ratings:
            return {
                "status": "active",
                "participant_count": len(enrolled_ids),
                "synthetic_participants_allowed": False,
                "consent_version": DEFAULT_STUDY_CONSENT_VERSION,
                "rating_count": 0,
                "comparison_rating_count": len(comparisons),
                "assessment_completed_count": assessment_completed_count,
                "paired_participant_count": 0,
                "mean_ratings": None,
                "round_means": None,
                "round_1_to_2_delta": None,
                "blinded_strategy_means": {},
                "blinded_strategy_win_counts": {code: 0 for code in BLIND_CODES},
                "blinded_codes": list(BLIND_CODES),
            }

        mean_ratings = _compute_mean_ratings(ratings)

        round_1 = [r for r in ratings if r.get("round_number") == 1]
        round_2 = [r for r in ratings if r.get("round_number") == 2]
        round_means: dict[str, Optional[dict[str, float]]] = {
            "round_1": _compute_mean_ratings(round_1) if round_1 else None,
            "round_2": _compute_mean_ratings(round_2) if round_2 else None,
        }

        by_participant_round: dict[str, dict[int, list[dict[str, Any]]]] = {}
        for r in ratings:
            pid = r["participant_id"]
            rnd = int(r["round_number"])
            by_participant_round.setdefault(pid, {}).setdefault(rnd, []).append(r)

        paired_deltas: dict[str, list[float]] = {
            field: [] for field in (*CORE_RATING_FIELDS, "composite_score")
        }
        paired_count = 0
        for rnd_map in by_participant_round.values():
            if 1 in rnd_map and 2 in rnd_map:
                paired_count += 1
                m1 = _compute_mean_ratings(rnd_map[1])
                m2 = _compute_mean_ratings(rnd_map[2])
                for field in paired_deltas:
                    paired_deltas[field].append(m2[field] - m1[field])

        round_1_to_2_delta: Optional[dict[str, float]] = None
        if paired_count > 0:
            round_1_to_2_delta = {
                field: round(sum(vals) / len(vals), 4)
                for field, vals in paired_deltas.items()
            }

        by_strategy: dict[str, list[dict[str, Any]]] = {}
        for r in ratings:
            code = str(r["strategy_blind_code"])
            by_strategy.setdefault(code, []).append(r)

        blinded_strategy_means: dict[str, dict[str, Any]] = {}
        for code in sorted(by_strategy):
            code_ratings = by_strategy[code]
            blinded_strategy_means[code] = {
                "count": len(code_ratings),
                **_compute_mean_ratings(code_ratings),
            }

        win_counts: dict[str, int] = {code: 0 for code in BLIND_CODES}
        for rnd_map in by_participant_round.values():
            for rnd_ratings in rnd_map.values():
                scores_by_code: dict[str, list[float]] = {}
                for r in rnd_ratings:
                    code = str(r["strategy_blind_code"])
                    scores_by_code.setdefault(code, []).append(
                        _composite_score(r)
                    )
                if len(scores_by_code) < 2:
                    continue
                avg_by_code = {
                    code: sum(scores) / len(scores)
                    for code, scores in scores_by_code.items()
                }
                top_score = max(avg_by_code.values())
                winners = [
                    code
                    for code, score in avg_by_code.items()
                    if abs(score - top_score) < 1e-9
                ]
                if len(winners) == 1:
                    win_counts[winners[0]] = win_counts.get(winners[0], 0) + 1

        return {
            "status": "active",
            "participant_count": len(enrolled_ids),
            "synthetic_participants_allowed": False,
            "consent_version": DEFAULT_STUDY_CONSENT_VERSION,
            "rating_count": len(ratings),
            "comparison_rating_count": len(comparisons),
            "assessment_completed_count": assessment_completed_count,
            "paired_participant_count": paired_count,
            "mean_ratings": mean_ratings,
            "round_means": round_means,
            "round_1_to_2_delta": round_1_to_2_delta,
            "blinded_strategy_means": blinded_strategy_means,
            "blinded_strategy_win_counts": win_counts,
            "blinded_codes": list(BLIND_CODES),
        }

    def export_dataset(self) -> dict[str, Any]:
        """Build a privacy-safe research dataset export from real opt-in records."""
        with self._lock:
            participants, comparisons, slates, feedback = (
                self._load_snapshot_unlocked()
            )

        comp_counts: dict[str, int] = {}
        for row in comparisons:
            comp_counts[row["participant_id"]] = (
                comp_counts.get(row["participant_id"], 0) + 1
            )
        slate_counts: dict[str, int] = {}
        for row in slates:
            slate_counts[row["participant_id"]] = (
                slate_counts.get(row["participant_id"], 0) + 1
            )
        fb_counts: dict[str, int] = {}
        for row in feedback:
            fb_counts[row["participant_id"]] = (
                fb_counts.get(row["participant_id"], 0) + 1
            )

        enriched_participants = [
            strip_pii(
                {
                    **p,
                    "comparison_rating_count": comp_counts.get(
                        p["participant_id"], 0
                    ),
                    "slate_rating_count": slate_counts.get(
                        p["participant_id"], 0
                    ),
                    "feedback_count": fb_counts.get(p["participant_id"], 0),
                }
            )
            for p in participants
        ]

        return {
            "provenance": "opt_in_real_participants_only",
            "synthetic_count": 0,
            "synthetic_participants_allowed": False,
            "consent_version": DEFAULT_STUDY_CONSENT_VERSION,
            "real_participant_count": len(enriched_participants),
            "participants": enriched_participants,
            "comparison_ratings": strip_pii(comparisons),
            "slate_ratings": strip_pii(slates),
            "feedback": strip_pii(feedback),
        }

    def export_dataset_csv(self) -> str:
        """Render the privacy-safe research dataset export as valid CSV."""
        dataset = self.export_dataset()
        provenance = dataset["provenance"]
        synthetic_count = dataset["synthetic_count"]
        real_count = dataset["real_participant_count"]

        buf = io.StringIO()
        writer = csv.DictWriter(
            buf,
            fieldnames=list(_EXPORT_CSV_COLUMNS),
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()

        base = {
            "provenance": provenance,
            "synthetic_count": synthetic_count,
            "real_participant_count": real_count,
        }

        for p in dataset["participants"]:
            writer.writerow(
                {
                    **base,
                    "record_type": "participant",
                    "participant_id": p["participant_id"],
                    "created_at": p["enrolled_at"],
                    "consent_given": p["consent_given"],
                    "consent_version": p["consent_version"],
                    "assessment_completed": p["assessment_completed"],
                    "audio_source": p.get("audio_source"),
                    "comparisons_completed": p.get("comparisons_completed"),
                    "confidence_score": p.get("confidence_score"),
                    "comparison_rating_count": p.get("comparison_rating_count"),
                    "slate_rating_count": p.get("slate_rating_count"),
                    "feedback_count": p.get("feedback_count"),
                }
            )

        for c in dataset["comparison_ratings"]:
            writer.writerow(
                {
                    **base,
                    "record_type": "comparison_rating",
                    "participant_id": c["participant_id"],
                    "created_at": c["created_at"],
                    "pair_id": c["pair_id"],
                    "audio_source": c["audio_source"],
                    "intended_dimension": c["intended_dimension"],
                    "perceptual_clarity_rating": c[
                        "perceptual_clarity_rating"
                    ],
                    "preference_choice": c["preference_choice"],
                    "notes": c.get("notes"),
                }
            )

        for s in dataset["slate_ratings"]:
            writer.writerow(
                {
                    **base,
                    "record_type": "slate_rating",
                    "participant_id": s["participant_id"],
                    "created_at": s["created_at"],
                    "round_number": s["round_number"],
                    "strategy_blind_code": s["strategy_blind_code"],
                    "satisfaction": s["satisfaction"],
                    "track_relevance": s["track_relevance"],
                    "discovery_satisfaction": s["discovery_satisfaction"],
                    "familiarity_rating": s["familiarity_rating"],
                    "novelty_rating": s["novelty_rating"],
                    "context_fit": s["context_fit"],
                    "composite_score": s["composite_score"],
                    "slate_id": s.get("slate_id"),
                    "assessment_feedback": s.get("assessment_feedback"),
                }
            )

        for f in dataset["feedback"]:
            writer.writerow(
                {
                    **base,
                    "record_type": "feedback",
                    "participant_id": f["participant_id"],
                    "created_at": f["created_at"],
                    "feedback_type": f["feedback_type"],
                    "familiarity": f.get("familiarity"),
                    "novelty_openness": f.get("novelty_openness"),
                    "primary_context": f.get("primary_context"),
                    "mood": f.get("mood"),
                    "assessment_feedback": f.get("assessment_feedback"),
                    "notes": f.get("notes"),
                }
            )

        return buf.getvalue()

    def delete_participant(self, participant_id: str) -> dict[str, Any]:
        """Cascade-delete a participant and all associated records (RTBF)."""
        cleaned_id = participant_id.strip()
        if not cleaned_id:
            raise KeyError("Participant not found.")

        deleted = False
        with self._lock:
            if self.db_path.exists():
                conn = self._open_sqlite_unlocked()
                try:
                    self._sync_from_legacy_jsonl_if_needed_unlocked(conn)
                    with conn:
                        cur = conn.execute(
                            "DELETE FROM participants WHERE participant_id = ?",
                            (cleaned_id,),
                        )
                        if cur.rowcount > 0:
                            deleted = True
                finally:
                    conn.close()

            if self.storage_path.exists():
                records = self._read_records_unlocked()
                remaining = [
                    r for r in records if r.get("participant_id") != cleaned_id
                ]
                if len(remaining) != len(records):
                    deleted = True
                    self._write_records_atomic_unlocked(remaining)

        if not deleted:
            raise KeyError(f"Participant {cleaned_id!r} not found.")

        return {
            "deleted": True,
            "participant_id": cleaned_id,
        }


def _authorize_participant_delete(
    request: Request,
    service: ListenerValidationService,
    participant_id: str,
    participant_seed: Optional[str] = None,
) -> None:
    """Require non-optional admin, session owner, or secret participant_seed proof."""
    target_id = participant_id.strip()

    if (request.headers.get("x-admin-token") or "").strip():
        router_auth.require_admin_request(request)
        return

    has_session_cred = bool(
        (request.headers.get("authorization") or "").strip()
        or (request.headers.get("x-session-token") or "").strip()
        or (request.query_params.get("session_token") or "").strip()
    )
    if has_session_cred:
        auth_user_id = router_auth.require_authenticated_user(request)
        matches_direct = auth_user_id.strip() == target_id
        matches_hashed = (
            service.anonymize_participant_id(auth_user_id) == target_id
        )
        if not (matches_direct or matches_hashed):
            raise HTTPException(
                status_code=403,
                detail="Forbidden: authenticated user does not match participant_id.",
            )
        return

    seed_candidate = (
        participant_seed
        or request.headers.get("x-participant-seed")
        or ""
    ).strip()
    if seed_candidate:
        if service.anonymize_participant_id(seed_candidate) != target_id:
            raise HTTPException(
                status_code=403,
                detail="Forbidden: participant_seed does not match participant_id.",
            )
        return

    raise HTTPException(
        status_code=401,
        detail=(
            "Authentication required: provide X-Admin-Token, a matching "
            "session token, or your secret participant_seed."
        ),
    )


def _authorize_validation_write(
    request: Request,
    service: ListenerValidationService,
    participant_id: Optional[str],
    participant_seed: Optional[str],
) -> None:
    """In production, require valid admin credentials or matching participant_seed."""
    if not router_auth._is_production_environment():
        return

    if (request.headers.get("x-admin-token") or "").strip():
        router_auth.require_admin_request(request)
        return

    seed_candidate = (
        participant_seed
        or request.headers.get("x-participant-seed")
        or ""
    ).strip()
    if not seed_candidate:
        auth_header = (request.headers.get("authorization") or "").strip()
        if auth_header.lower().startswith("bearer "):
            router_auth.require_admin_request(request)
            return
        raise HTTPException(
            status_code=401,
            detail="participant_seed or admin authorization required in production.",
        )

    derived_id = service.anonymize_participant_id(seed_candidate)
    if participant_id is not None and participant_id.strip() and derived_id != participant_id.strip():
        raise HTTPException(
            status_code=403,
            detail="Forbidden: participant_seed does not match participant_id.",
        )


def create_validation_router(
    service: Optional[ListenerValidationService] = None,
) -> APIRouter:
    """Build the `/validation` APIRouter bound to the given service instance."""
    active_service = service if service is not None else ListenerValidationService()
    validation_router = APIRouter(prefix="/validation", tags=["listener-validation"])

    @validation_router.get("/info")
    def validation_info() -> dict[str, Any]:
        return active_service.get_study_info()

    @validation_router.post("/enroll")
    def enroll_listener(payload: EnrollRequest) -> dict[str, Any]:
        if not payload.consent_given:
            raise HTTPException(
                status_code=400,
                detail="Explicit opt-in consent (consent_given=true) is required.",
            )
        try:
            return active_service.enroll(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @validation_router.post("/rate-slate")
    def rate_slate(payload: RateSlateRequest) -> dict[str, Any]:
        if (payload.strategy_blind_code is None) == (payload.strategy_name is None):
            raise HTTPException(
                status_code=400,
                detail="Provide exactly one of strategy_blind_code or strategy_name.",
            )
        try:
            return active_service.rate_slate(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @validation_router.post("/rate-comparison")
    def rate_comparison(payload: RateComparisonRequest, request: Request) -> dict[str, Any]:
        _authorize_validation_write(
            request=request,
            service=active_service,
            participant_id=payload.participant_id,
            participant_seed=payload.participant_seed,
        )
        try:
            return active_service.rate_comparison(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @validation_router.post("/assessment-complete")
    def assessment_complete(payload: AssessmentCompleteRequest, request: Request) -> dict[str, Any]:
        _authorize_validation_write(
            request=request,
            service=active_service,
            participant_id=payload.participant_id,
            participant_seed=payload.participant_seed,
        )
        try:
            return active_service.complete_assessment(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @validation_router.get("/participants")
    def list_participants(request: Request) -> dict[str, Any]:
        if router_auth._is_production_environment():
            router_auth.require_admin_request(request)
        return active_service.get_participants()

    @validation_router.get("/summary")
    def validation_summary() -> dict[str, Any]:
        return active_service.get_summary()

    @validation_router.get("/export")
    def export_validation_data(
        request: Request,
        format: Literal["json", "csv"] = Query(default="json"),
    ) -> Any:
        if router_auth._is_production_environment():
            router_auth.require_admin_request(request)
        if format == "csv":
            csv_body = active_service.export_dataset_csv()
            return Response(
                content=csv_body,
                media_type="text/csv",
                headers={
                    "Content-Disposition": 'attachment; filename="listener_validation_export.csv"'
                },
            )
        return active_service.export_dataset()

    @validation_router.delete("/participant/{participant_id}")
    def delete_participant(
        participant_id: str,
        request: Request,
        participant_seed: Optional[str] = Query(default=None),
    ) -> dict[str, Any]:
        _authorize_participant_delete(
            request=request,
            service=active_service,
            participant_id=participant_id,
            participant_seed=participant_seed,
        )
        try:
            return active_service.delete_participant(participant_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return validation_router


router = create_validation_router()
