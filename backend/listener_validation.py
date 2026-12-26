"""Opt-in, privacy-safe real listener validation module for SonicDNA (M8).

Provides a pure service class (`ListenerValidationService`) backed by atomic
JSONL storage and a FastAPI `APIRouter(prefix="/validation")` implementing a
controlled two-phase blinded listener study:

- `POST /validation/enroll` — explicit opt-in consent & initial preference survey
- `POST /validation/rate-slate` — blinded Round 1 / Round 2 slate ratings
- `GET /validation/summary` — honest aggregate metrics (returns
  `participant_count: 0, status: "awaiting_real_participants"` when empty)

No real-participant records are ever fabricated or pre-seeded.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Mapping, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

DEFAULT_STORAGE_PATH: Path = (
    Path(__file__).resolve().parent / "data" / "listener_validation.jsonl"
)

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
    consent_version: str = Field(default="v1", min_length=1, max_length=32)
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


class ListenerValidationService:
    """Privacy-safe real listener validation service backed by atomic JSONL."""

    def __init__(
        self,
        storage_path: Optional[Path | str] = None,
        salt: Optional[str] = None,
    ) -> None:
        self.storage_path: Path = (
            Path(storage_path)
            if storage_path is not None
            else DEFAULT_STORAGE_PATH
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

    def _append_record_atomic_unlocked(self, record: Mapping[str, Any]) -> None:
        sanitized = strip_pii(dict(record))
        existing = self._read_records_unlocked()
        existing.append(sanitized)

        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.storage_path.parent),
            prefix=".listener_validation_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                for entry in existing:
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

    def enroll(
        self,
        payload: EnrollRequest | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Record opt-in consent and initial listener preference survey."""
        raw = (
            payload
            if isinstance(payload, Mapping)
            else payload.model_dump()
        )
        if not raw.get("consent_given", False):
            raise PermissionError(
                "Explicit opt-in consent (consent_given=true) is required."
            )

        participant_seed = str(raw.get("participant_seed", "")).strip()
        participant_id = self.anonymize_participant_id(participant_seed)
        cleaned = strip_pii(dict(raw))

        record: dict[str, Any] = {
            "event_type": "enroll",
            "participant_id": participant_id,
            "consent_given": True,
            "consent_version": str(cleaned.get("consent_version", "v1")).strip(),
            "survey": {
                "familiarity": int(cleaned["familiarity"]),
                "novelty_openness": int(cleaned["novelty_openness"]),
                "primary_context": str(cleaned["primary_context"]).strip(),
                "mood": str(cleaned["mood"]).strip(),
            },
            "strategy_order": self.assign_strategy_order(participant_id),
            "timestamp": _utc_now_iso(),
        }

        with self._lock:
            self._append_record_atomic_unlocked(record)

        return {
            "status": "enrolled",
            "participant_id": participant_id,
            "consent_given": True,
            "consent_version": record["consent_version"],
            "strategy_order": record["strategy_order"],
            "timestamp": record["timestamp"],
        }

    def rate_slate(
        self,
        payload: RateSlateRequest | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Record a blinded recommendation slate rating for Round 1 or 2."""
        raw = (
            payload
            if isinstance(payload, Mapping)
            else payload.model_dump()
        )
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
            "assessment_feedback": (
                int(cleaned["assessment_feedback"])
                if cleaned.get("assessment_feedback") is not None
                else None
            ),
            "slate_id": (
                str(cleaned["slate_id"]).strip()
                if cleaned.get("slate_id") is not None
                else None
            ),
            "timestamp": _utc_now_iso(),
        }

        with self._lock:
            existing = self._read_records_unlocked()
            enrolled_ids = {
                r["participant_id"]
                for r in existing
                if r.get("event_type") == "enroll" and r.get("consent_given") is True
            }
            if participant_id not in enrolled_ids:
                raise PermissionError(
                    "Participant must enroll with explicit consent before rating slates."
                )
            self._append_record_atomic_unlocked(record)

        return {
            "status": "recorded",
            "participant_id": participant_id,
            "round_number": round_number,
            "strategy_blind_code": blind_code,
            "composite_score": round(_composite_score(record), 4),
            "timestamp": record["timestamp"],
        }

    def get_summary(self) -> dict[str, Any]:
        """Compute honest aggregate validation metrics from stored records."""
        with self._lock:
            records = self._read_records_unlocked()

        enrolled_ids = {
            r["participant_id"]
            for r in records
            if r.get("event_type") == "enroll" and r.get("consent_given") is True
        }
        if not enrolled_ids:
            return {
                "status": "awaiting_real_participants",
                "participant_count": 0,
                "rating_count": 0,
                "paired_participant_count": 0,
                "mean_ratings": None,
                "round_means": None,
                "round_1_to_2_delta": None,
                "blinded_strategy_means": {},
                "blinded_strategy_win_counts": {},
                "blinded_codes": list(BLIND_CODES),
            }

        ratings = [
            r
            for r in records
            if r.get("event_type") == "rate_slate"
            and r.get("participant_id") in enrolled_ids
        ]

        if not ratings:
            return {
                "status": "active",
                "participant_count": len(enrolled_ids),
                "rating_count": 0,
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

        # Paired Round 1 -> Round 2 delta per participant who rated both rounds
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

        # Blinded strategy means (no algorithm names exposed)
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

        # Blinded strategy win counts per (participant, round) comparing >= 2 codes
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
            "rating_count": len(ratings),
            "paired_participant_count": paired_count,
            "mean_ratings": mean_ratings,
            "round_means": round_means,
            "round_1_to_2_delta": round_1_to_2_delta,
            "blinded_strategy_means": blinded_strategy_means,
            "blinded_strategy_win_counts": win_counts,
            "blinded_codes": list(BLIND_CODES),
        }


def create_validation_router(
    service: Optional[ListenerValidationService] = None,
) -> APIRouter:
    """Build the `/validation` APIRouter bound to the given service instance."""
    active_service = service if service is not None else ListenerValidationService()
    validation_router = APIRouter(prefix="/validation", tags=["listener-validation"])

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

    @validation_router.get("/summary")
    def validation_summary() -> dict[str, Any]:
        return active_service.get_summary()

    return validation_router


router = create_validation_router()
