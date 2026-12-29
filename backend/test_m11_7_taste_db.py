"""
test_m11_7_taste_db.py — M11.7 Taste Evolution & Database Integrity Tests.

Verifies:
1. Per-user thread-safety under concurrent `update_evolving_taste_profile` /
   `get_evolving_taste_profile` calls.
2. Duplicate-event idempotency (`event_id` and short-window `(user_id, signal_kind, track_id)`).
3. Dimension validation & sanitization (NaN, Inf, -Inf, out-of-range, bool, corrupted JSON)
   on both write and read.
4. Exact 14-day exponential decay (`0.5 ** (age_days / 14.0)`), single-skip damping,
   and timezone-aware / naive timestamp handling.
5. Clean SQLAlchemy transaction rollback and graceful recovery on `SQLAlchemyError` /
   connection errors without crashing or leaking another user's profile.
6. Strict per-user isolation across all operations.
"""

from __future__ import annotations

import concurrent.futures
import json
import math
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import OperationalError, SQLAlchemyError

import app_database
import taste_evolution
from independent_catalog import CANONICAL_DIMENSIONS
from taste_evolution import (
    _compute_temporal_decay,
    get_evolving_taste_profile,
    sanitize_16d_dimensions,
    update_evolving_taste_profile,
)


def _make_16d(value: float, **overrides: float) -> dict[str, float]:
    vec = {dim: value for dim in CANONICAL_DIMENSIONS}
    vec.update(overrides)
    return vec


# ── 1. Per-User Thread-Safety ────────────────────────────────────────────────


def test_concurrent_updates_preserve_state_and_versioning() -> None:
    user_id = f"m117-concurrent-{uuid.uuid4()}"
    update_evolving_taste_profile(user_id, assessment_16d=_make_16d(0.5))

    def _worker(idx: int) -> dict:
        return update_evolving_taste_profile(
            user_id,
            signal_kind="like",
            event_id=f"evt-{user_id}-{idx}",
            track_features={
                "track_id": f"trk-{idx}",
                "track_name": f"Track {idx}",
                "artist_name": "Concurrent Artist",
                "dimensions_16d": _make_16d(0.5, energy=0.9),
            },
        )

    num_workers = 12
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(_worker, i) for i in range(num_workers)]
        results = [f.result() for f in futures]

    assert len(results) == num_workers
    final = get_evolving_taste_profile(user_id)
    assert final["has_persisted_profile"] is True
    assert final["signal_counts"].get("like") == num_workers
    assert final["version_number"] == num_workers + 1
    assert 0.5 < final["dimensions"]["energy"] <= 1.0
    for dim, val in final["dimensions"].items():
        assert math.isfinite(val), f"{dim} not finite: {val}"
        assert 0.0 <= val <= 1.0, f"{dim} out of range: {val}"


# ── 2. Duplicate-Event Idempotency ───────────────────────────────────────────


def test_duplicate_event_id_is_idempotent() -> None:
    user_id = f"m117-evt-{uuid.uuid4()}"
    update_evolving_taste_profile(user_id, assessment_16d=_make_16d(0.5))

    track = {
        "track_id": "trk_dup_1",
        "track_name": "Echoes",
        "artist_name": "Synth",
        "dimensions_16d": _make_16d(0.5, energy=0.95),
    }
    first = update_evolving_taste_profile(
        user_id,
        signal_kind="like",
        track_features=track,
        event_id="click-abc-123",
    )
    assert first["duplicate_ignored"] is False
    energy_after_first = first["dimensions"]["energy"]
    ver_after_first = first["version_number"]

    # Replay with same event_id (even with dedupe_window_seconds=0)
    second = update_evolving_taste_profile(
        user_id,
        signal_kind="like",
        track_features=track,
        event_id="click-abc-123",
        dedupe_window_seconds=0.0,
    )
    assert second["duplicate_ignored"] is True
    assert second["dimensions"]["energy"] == pytest.approx(energy_after_first, abs=1e-6)
    assert second["version_number"] == ver_after_first
    assert second["signal_counts"].get("like") == 1


def test_short_window_identical_signal_deduplication_and_user_isolation() -> None:
    user_a = f"m117-win-a-{uuid.uuid4()}"
    user_b = f"m117-win-b-{uuid.uuid4()}"
    update_evolving_taste_profile(user_a, assessment_16d=_make_16d(0.5))
    update_evolving_taste_profile(user_b, assessment_16d=_make_16d(0.5))

    track = {
        "track_id": "trk_double_click",
        "dimensions_16d": _make_16d(0.5, rhythmic_complexity=0.95),
    }
    first_a = update_evolving_taste_profile(
        user_a,
        signal_kind="like",
        track_features=track,
        dedupe_window_seconds=5.0,
    )
    dup_a = update_evolving_taste_profile(
        user_a,
        signal_kind="like",
        track_features=track,
        dedupe_window_seconds=5.0,
    )
    assert first_a["duplicate_ignored"] is False
    assert dup_a["duplicate_ignored"] is True
    assert dup_a["dimensions"]["rhythmic_complexity"] == pytest.approx(
        first_a["dimensions"]["rhythmic_complexity"], abs=1e-6
    )

    # Different user with identical (signal_kind, track_id) must NOT be deduplicated
    first_b = update_evolving_taste_profile(
        user_b,
        signal_kind="like",
        track_features=track,
        dedupe_window_seconds=5.0,
    )
    assert first_b["duplicate_ignored"] is False
    assert first_b["signal_counts"].get("like") == 1

    # Different signal_kind for user_a on same track must NOT be deduplicated
    diff_sig_a = update_evolving_taste_profile(
        user_a,
        signal_kind="save",
        track_features=track,
        dedupe_window_seconds=5.0,
    )
    assert diff_sig_a["duplicate_ignored"] is False
    assert diff_sig_a["signal_counts"].get("save") == 1


# ── 3. NaN / Inf / Out-of-Range / Corrupted Profile Sanitization ─────────────


def test_sanitize_corrupted_dimensions_on_write_and_read() -> None:
    sanitized = sanitize_16d_dimensions(
        {
            "energy": float("nan"),
            "valence": float("inf"),
            "emotional_valence": float("-inf"),
            "rhythmic_complexity": 4.2,
            "acoustic_vs_electronic": -1.5,
            "timbre": True,
            "tempo_preference": "not-a-number",
        }
    )
    assert set(sanitized.keys()) == set(CANONICAL_DIMENSIONS)
    for dim, val in sanitized.items():
        assert math.isfinite(val), f"{dim} should be finite"
        assert 0.0 <= val <= 1.0, f"{dim} should be in [0, 1]"
    assert sanitized["rhythmic_complexity"] == 1.0
    assert sanitized["acoustic_vs_electronic"] == 0.0
    assert sanitized["energy"] == 0.5
    assert sanitized["timbre"] == 0.5

    user_id = f"m117-nan-{uuid.uuid4()}"
    res = update_evolving_taste_profile(
        user_id,
        assessment_16d={
            "energy": float("nan"),
            "emotional_valence": float("inf"),
            "rhythmic_complexity": 99.0,
            "timbre": -5.0,
        },
        signal_kind="like",
        track_features={
            "track_id": "trk_nan",
            "dimensions_16d": {"energy": float("nan"), "timbre": 1.8},
        },
    )
    for val in res["dimensions"].values():
        assert math.isfinite(val)
        assert 0.0 <= val <= 1.0

    # Corrupt the persisted ProfileVersion row directly in DB and verify read recovery
    with app_database.SessionLocal() as db:
        pv = (
            db.query(app_database.ProfileVersion)
            .filter(
                app_database.ProfileVersion.user_id == user_id,
                app_database.ProfileVersion.is_active == True,  # noqa: E712
            )
            .first()
        )
        assert pv is not None
        pv.dimensions_json = json.dumps({"energy": "NaN", "timbre": -9.0, "rhythmic_complexity": 42.0})
        pv.profile_json = "{corrupted-json"
        db.commit()

    recovered = get_evolving_taste_profile(user_id)
    assert recovered["has_persisted_profile"] is True
    for val in recovered["dimensions"].values():
        assert math.isfinite(val)
        assert 0.0 <= val <= 1.0
    assert recovered["dimensions"]["timbre"] == 0.0
    assert recovered["dimensions"]["rhythmic_complexity"] == 1.0


# ── 4. Exact 14-Day Decay, Single-Skip Damping & Timezones ───────────────────


def test_exact_14_day_decay_and_timezone_handling() -> None:
    assert _compute_temporal_decay({"age_days": 0.0}) == pytest.approx(1.0, abs=1e-9)
    assert _compute_temporal_decay({"age_days": 14.0}) == pytest.approx(0.5, abs=1e-9)
    assert _compute_temporal_decay({"age_days": 28.0}) == pytest.approx(0.25, abs=1e-9)
    assert _compute_temporal_decay({"age_days": float("nan")}) == pytest.approx(1.0, abs=1e-9)

    ref_aware = datetime(2026, 6, 15, 12, 0, 0, tzinfo=timezone.utc)
    ts_14d_ago_z = (ref_aware - timedelta(days=14)).isoformat().replace("+00:00", "Z")
    ts_14d_ago_offset = (ref_aware - timedelta(days=14)).astimezone(
        timezone(timedelta(hours=5, minutes=30))
    ).isoformat()
    ts_14d_ago_naive = (ref_aware - timedelta(days=14)).replace(tzinfo=None)

    assert _compute_temporal_decay({"timestamp": ts_14d_ago_z}, now=ref_aware) == pytest.approx(0.5, abs=1e-6)
    assert _compute_temporal_decay({"timestamp": ts_14d_ago_offset}, now=ref_aware) == pytest.approx(0.5, abs=1e-6)
    assert _compute_temporal_decay({"timestamp": ts_14d_ago_naive}, now=ref_aware) == pytest.approx(0.5, abs=1e-6)


def test_single_skip_damping_vs_repeated_skip() -> None:
    user_id = f"m117-skip-{uuid.uuid4()}"
    update_evolving_taste_profile(user_id, assessment_16d=_make_16d(0.5))

    track_1 = {"track_id": "trk_skip_1", "dimensions_16d": _make_16d(0.5, energy=0.0)}
    first_skip = update_evolving_taste_profile(user_id, signal_kind="skip", track_features=track_1)
    assert first_skip["single_skip_damped"] is True
    first_delta = abs(first_skip["dimensions"]["energy"] - 0.5)
    assert first_delta == pytest.approx(0.0075, abs=1e-4)

    track_2 = {"track_id": "trk_skip_2", "dimensions_16d": _make_16d(0.5, energy=0.0)}
    second_skip = update_evolving_taste_profile(user_id, signal_kind="skip", track_features=track_2)
    assert second_skip["single_skip_damped"] is False
    second_delta = abs(second_skip["dimensions"]["energy"] - first_skip["dimensions"]["energy"])
    assert second_delta > first_delta * 2.5


# ── 5. DB Failure Rollback & Graceful Recovery ───────────────────────────────


def test_db_failure_graceful_recovery_and_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    other_user = f"m117-other-{uuid.uuid4()}"
    update_evolving_taste_profile(other_user, assessment_16d=_make_16d(0.9))

    target_user = f"m117-fail-{uuid.uuid4()}"

    def _boom_load(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection lost"))

    monkeypatch.setattr(app_database, "load_evolving_taste_state", _boom_load)

    recovered = get_evolving_taste_profile(target_user)
    assert recovered["user_id"] == target_user
    assert recovered["db_error"] is True
    assert recovered["source"] == "db_error_fallback"
    assert recovered["dimensions"]["energy"] == pytest.approx(0.5, abs=1e-4)

    def _boom_save(*args, **kwargs):
        raise SQLAlchemyError("simulated write failure")

    monkeypatch.setattr(app_database, "save_evolving_taste_state", _boom_save)
    res = update_evolving_taste_profile(
        target_user,
        signal_kind="like",
        track_features={"track_id": "trk_err", "dimensions_16d": _make_16d(0.8)},
    )
    assert res["user_id"] == target_user
    assert res["db_error"] is True
    assert res["source"] == "db_error_fallback"
    assert res["dimensions"]["energy"] > 0.5


def test_db_rollback_keeps_caller_session_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    user_id = f"m117-rollback-{uuid.uuid4()}"
    with app_database.SessionLocal() as db:
        app_database.ensure_user_exists(user_id, db=db)

        original_add = db.add

        def _failing_add(obj):
            if isinstance(obj, app_database.ProfileVersion):
                raise SQLAlchemyError("simulated flush/add error")
            return original_add(obj)

        monkeypatch.setattr(db, "add", _failing_add)

        with pytest.raises(SQLAlchemyError):
            app_database.save_evolving_taste_state(
                user_id,
                {"dimensions": _make_16d(0.75), "archetype_name": "Test"},
                db=db,
            )

        # Session was rolled back cleanly and remains usable without PendingRollbackError
        monkeypatch.setattr(db, "add", original_add)
        user_row = db.query(app_database.User).filter(app_database.User.id == user_id).first()
        assert user_row is not None
        assert taste_evolution.get_evolving_taste_profile(user_id, db=db)["has_persisted_profile"] is False
