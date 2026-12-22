"""
taste_evolution.py
==================
SonicDNA — Longitudinal Taste Drift Engine (Non-Spotify Compliant)

Tracks how a user's musical taste evolves over time by comparing persisted
non-Spotify profile history (``ProfileVersion`` when available, otherwise
``GenomeSnapshot`` calibration/adaptive snapshots) and appending immutable
``TasteDriftSnapshot`` records.

Spotify Compliance Boundary
---------------------------
* NEVER calls Spotify Web API endpoints, NEVER refreshes Spotify OAuth tokens,
  and NEVER fabricates taste profiles or drift snapshots from Spotify
  listening tracks.
* Users without persisted non-Spotify profile/genome snapshots are skipped
  cleanly.

Public surface
--------------
  track_taste_drift()   — async coroutine; call once per scheduled interval.
  DRIFT_INTERVAL_DAYS   — how many days between automatic refreshes (default 7).
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("sonicdna.taste_evolution")

# ── Constants ─────────────────────────────────────────────────────────────────

DRIFT_INTERVAL_DAYS: int = int(os.getenv("TASTE_DRIFT_INTERVAL_DAYS", "7"))
MAX_USERS_PER_RUN: int = 100

# Audio features tracked in TasteDriftSnapshot (all 0–1 normalised)
_DRIFT_FEATURES = ("energy", "valence", "danceability", "acousticness")

# Genome feature names expected by centroid similarity classification
_SHARED_FEATURES = (
    "danceability", "energy", "valence",
    "acousticness", "instrumentalness", "speechiness", "tempo",
)

# Cluster centroids from engine.py (self-contained to preserve lazy-load semantics)
_CLUSTER_CENTROIDS: Dict[int, Dict[str, float]] = {
    0: {"danceability": -0.213, "energy": -0.112, "valence": -0.644,
        "acousticness": -0.090, "instrumentalness": 1.779,
        "speechiness": -0.082, "tempo": -0.122},
    1: {"danceability": -0.836, "energy": 1.184, "valence": -0.319,
        "acousticness": -1.024, "instrumentalness": -0.228,
        "speechiness": 0.311, "tempo": 0.776},
    2: {"danceability": -0.333, "energy": -0.230, "valence": -0.256,
        "acousticness": 0.218, "instrumentalness": -0.402,
        "speechiness": -0.370, "tempo": 0.331},
    3: {"danceability": 0.839, "energy": 0.180, "valence": 0.914,
        "acousticness": -0.212, "instrumentalness": -0.440,
        "speechiness": -0.248, "tempo": -0.316},
    4: {"danceability": 0.067, "energy": -0.111, "valence": 0.084,
        "acousticness": 0.119, "instrumentalness": 0.042,
        "speechiness": -0.144, "tempo": -0.057},
    5: {"danceability": -0.438, "energy": -1.776, "valence": -0.925,
        "acousticness": 1.845, "instrumentalness": 0.403,
        "speechiness": -0.611, "tempo": -0.803},
    6: {"danceability": 1.219, "energy": 0.232, "valence": 0.804,
        "acousticness": -0.328, "instrumentalness": -0.359,
        "speechiness": 2.488, "tempo": -0.295},
}

_ARCHETYPE_NAMES: Dict[int, str] = {
    0: "The Architect of Silence",
    1: "The Storm Chaser",
    2: "The Midnight Drifter",
    3: "The Eternal Optimist",
    4: "The Cartographer",
    5: "The Quiet Storm",
    6: "The Groove Architect",
}


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ── Pure-Python Genome Helpers (no pandas / sklearn) ──────────────────────────

def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Cosine similarity between two equal-length float lists."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    denom = norm_a * norm_b
    return dot / denom if denom > 1e-9 else 0.0


def _classify_archetype(feature_avgs: Dict[str, float]) -> str:
    """Classify a 0–1 normalised feature dict into the closest SonicDNA archetype."""
    user_vec = [
        float(feature_avgs.get(f, 0.5)) * 2.0 - 1.0
        for f in _SHARED_FEATURES
    ]
    best_cluster, best_sim = 0, -999.0
    for cluster_id, centroid in _CLUSTER_CENTROIDS.items():
        c_vec = [float(centroid.get(f, 0.0)) for f in _SHARED_FEATURES]
        sim = _cosine_similarity(user_vec, c_vec)
        if sim > best_sim:
            best_sim = sim
            best_cluster = cluster_id
    return _ARCHETYPE_NAMES.get(best_cluster, "Unknown")


def _average_features(feature_rows: List[Dict[str, Any]]) -> Dict[str, float]:
    """Compute per-feature averages across non-Spotify feature dictionaries."""
    all_keys = set(_DRIFT_FEATURES) | set(_SHARED_FEATURES)
    totals: Dict[str, float] = {k: 0.0 for k in all_keys}
    counts: Dict[str, int] = {k: 0 for k in all_keys}

    for row in feature_rows:
        for key in all_keys:
            raw = row.get(key)
            if raw is not None:
                try:
                    totals[key] += float(raw)
                    counts[key] += 1
                except (TypeError, ValueError):
                    pass

    return {
        k: round(totals[k] / counts[k], 4) if counts[k] > 0 else 0.5
        for k in all_keys
    }


def _normalize_feature_dict(raw_genome: Dict[str, Any]) -> Dict[str, float]:
    """
    Normalise a persisted genome/profile vector (either 0–1 scale or -2..+2
    z-score space) into 0–1 floats for drift comparison.
    """
    if not isinstance(raw_genome, dict):
        return {k: 0.5 for k in _SHARED_FEATURES}

    # Support v2 16-dimension profiles alongside 7-factor genome dicts
    mapped: Dict[str, Any] = dict(raw_genome)
    if "valence" not in mapped and "emotional_valence" in mapped:
        mapped["valence"] = mapped["emotional_valence"]
    if "acousticness" not in mapped and "acoustic_vs_electronic" in mapped:
        mapped["acousticness"] = mapped["acoustic_vs_electronic"]
    if "instrumentalness" not in mapped and "vocal_vs_instrumental" in mapped:
        try:
            mapped["instrumentalness"] = 1.0 - float(mapped["vocal_vs_instrumental"])
        except (TypeError, ValueError):
            pass
    if "tempo" not in mapped and "tempo_preference" in mapped:
        mapped["tempo"] = mapped["tempo_preference"]

    unit_keys = ("danceability", "energy", "valence", "acousticness", "instrumentalness", "speechiness")
    is_z_scored = False
    for k in unit_keys:
        val = mapped.get(k)
        if val is not None:
            try:
                fval = float(val)
                if fval < 0.0 or fval > 1.0:
                    is_z_scored = True
                    break
            except (TypeError, ValueError):
                pass

    out: Dict[str, float] = {}
    for k in _SHARED_FEATURES:
        raw = mapped.get(k)
        if raw is None:
            out[k] = 0.5
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            out[k] = 0.5
            continue

        if k == "tempo" and val > 5.0:
            norm = (val - 60.0) / 140.0
        elif is_z_scored:
            norm = (val + 2.0) / 4.0
        else:
            norm = val
        out[k] = round(max(0.0, min(1.0, norm)), 4)
    return out


def _get_profile_version_model() -> Optional[Any]:
    """Return optional ProfileVersion ORM class if defined in app_database or models."""
    import app_database

    model = getattr(app_database, "ProfileVersion", None)
    if model is not None:
        return model
    try:
        import models.persistence_models as pm
        return getattr(pm, "ProfileVersion", None)
    except Exception:
        return None


def _parse_json_dict(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _load_non_spotify_snapshots(user_id: str) -> Tuple[List[Dict[str, Any]], str]:
    """
    Load chronological non-Spotify persisted profile snapshots for a user.
    Prefers ``ProfileVersion`` rows if that table exists; falls back to
    ``GenomeSnapshot`` rows. Never queries Spotify tables or APIs.
    """
    import app_database
    from app_database import GenomeSnapshot

    with app_database.SessionLocal() as db:
        pv_model = _get_profile_version_model()
        if pv_model is not None:
            try:
                order_col = getattr(pv_model, "created_at", None) or getattr(pv_model, "version", None)
                q = db.query(pv_model).filter(pv_model.user_id == user_id)
                if order_col is not None:
                    q = q.order_by(order_col.asc())
                pv_rows = q.all()
                entries: List[Dict[str, Any]] = []
                for row in pv_rows:
                    src = str(getattr(row, "source", "") or "").lower()
                    if "spotify" in src:
                        continue
                    dims = _parse_json_dict(
                        getattr(row, "dimensions", None)
                        or getattr(row, "dimensions_json", None)
                        or getattr(row, "profile_json", None)
                        or getattr(row, "genome", None)
                    )
                    if not dims:
                        continue
                    entries.append({
                        "features": _normalize_feature_dict(dims),
                        "archetype": getattr(row, "archetype", None) or getattr(row, "archetype_name", None),
                    })
                if entries:
                    return entries, "profile_version"
            except Exception as exc:
                logger.debug("[drift.profile_version_skip] user=%s err=%s", user_id, exc)

        gs_rows = (
            db.query(GenomeSnapshot)
            .filter(GenomeSnapshot.user_id == user_id)
            .order_by(GenomeSnapshot.taken_at.asc())
            .all()
        )
        entries = []
        for row in gs_rows:
            raw_dict = _parse_json_dict(row.genome)
            if not raw_dict:
                continue
            entries.append({
                "features": _normalize_feature_dict(raw_dict),
                "archetype": row.archetype_name,
            })
        return entries, "genome_snapshot"


def compute_snapshot_drift(
    previous_features: Dict[str, float],
    latest_features: Dict[str, float],
) -> Dict[str, float]:
    """Compute signed per-feature drift deltas between two non-Spotify snapshots."""
    return {
        k: round(float(latest_features.get(k, 0.5)) - float(previous_features.get(k, 0.5)), 4)
        for k in _DRIFT_FEATURES
    }


# ── User Eligibility Query ────────────────────────────────────────────────────

def _get_eligible_users() -> List[Dict[str, Any]]:
    """
    Return users who have persisted non-Spotify profile/genome snapshots AND
    whose latest TasteDriftSnapshot is missing or older than DRIFT_INTERVAL_DAYS.
    Never queries SpotifyConnection or Spotify tokens.
    """
    import app_database
    from app_database import GenomeSnapshot, TasteDriftSnapshot, User
    from sqlalchemy import func

    cutoff = _utcnow_naive() - timedelta(days=DRIFT_INTERVAL_DAYS)
    pv_model = _get_profile_version_model()

    with app_database.SessionLocal() as db:
        latest_drift_sq = (
            db.query(
                TasteDriftSnapshot.user_id,
                func.max(TasteDriftSnapshot.recorded_at).label("last_drift"),
            )
            .group_by(TasteDriftSnapshot.user_id)
            .subquery()
        )

        # Users with at least one GenomeSnapshot (or ProfileVersion if available)
        gs_users_sq = db.query(GenomeSnapshot.user_id.label("user_id")).distinct()
        if pv_model is not None:
            try:
                pv_users_sq = db.query(pv_model.user_id.label("user_id")).distinct()
                snapshot_users_sq = gs_users_sq.union(pv_users_sq).subquery()
            except Exception:
                snapshot_users_sq = gs_users_sq.subquery()
        else:
            snapshot_users_sq = gs_users_sq.subquery()

        rows = (
            db.query(User, latest_drift_sq.c.last_drift)
            .join(snapshot_users_sq, snapshot_users_sq.c.user_id == User.id)
            .outerjoin(latest_drift_sq, latest_drift_sq.c.user_id == User.id)
            .filter(
                (latest_drift_sq.c.last_drift == None)  # noqa: E711
                | (latest_drift_sq.c.last_drift < cutoff),
            )
            .order_by(func.coalesce(latest_drift_sq.c.last_drift, User.created_at).asc())
            .limit(MAX_USERS_PER_RUN)
            .all()
        )

    return [{"user_id": str(user.id)} for user, _last_drift in rows]


# ── Per-User Processing ───────────────────────────────────────────────────────

def _process_user(user_entry: Dict[str, Any]) -> Optional[str]:
    """
    Compare persisted non-Spotify profile/genome snapshots for a single user
    and persist an immutable TasteDriftSnapshot row.

    Strictly non-Spotify: never fetches or synthesizes data from Spotify APIs.
    """
    user_id = str(user_entry["user_id"])
    snapshots, source_label = _load_non_spotify_snapshots(user_id)

    if not snapshots:
        logger.info("[drift.no_non_spotify_snapshots] user=%s — skipping snapshot", user_id)
        return None

    latest = snapshots[-1]
    latest_features = latest["features"]
    if len(snapshots) >= 2:
        deltas = compute_snapshot_drift(snapshots[-2]["features"], latest_features)
        logger.info("[drift.delta_computed] user=%s source=%s deltas=%s", user_id, source_label, deltas)

    archetype_name = latest.get("archetype") or _classify_archetype(latest_features)

    from app_database import save_taste_drift_snapshot

    snap_id = save_taste_drift_snapshot(
        user_id=user_id,
        energy=latest_features.get("energy"),
        valence=latest_features.get("valence"),
        danceability=latest_features.get("danceability"),
        acousticness=latest_features.get("acousticness"),
        active_archetype=archetype_name,
        source=source_label,
    )

    logger.info(
        "[drift.snapshot_saved] user=%s source=%s archetype=%r snap_id=%s",
        user_id, source_label, archetype_name, snap_id,
    )
    return snap_id


# ── Main Scheduler Coroutine ──────────────────────────────────────────────────

async def track_taste_drift() -> Dict[str, Any]:
    """
    Async coroutine — entry point for the background drift scheduler.

    Evaluates eligible users using persisted non-Spotify profile/adaptive
    snapshots, records TasteDriftSnapshot rows, and returns a summary dict.
    """
    logger.info("[drift.run_start] Scanning for users due for non-Spotify taste drift update...")

    loop = asyncio.get_event_loop()
    try:
        eligible = await loop.run_in_executor(None, _get_eligible_users)
    except Exception as exc:
        logger.error("[drift.eligible_query_failed] %s", exc)
        return {"status": "error", "error": str(exc), "processed": 0}

    logger.info("[drift.eligible_count] count=%d", len(eligible))

    processed, succeeded, failed = 0, 0, 0
    for user_entry in eligible:
        processed += 1
        try:
            snap_id = await loop.run_in_executor(None, _process_user, user_entry)
            if snap_id:
                succeeded += 1
            else:
                failed += 1
        except Exception as exc:
            failed += 1
            logger.warning(
                "[drift.user_failed] user=%s err=%s",
                user_entry.get("user_id", "?"), exc,
            )

        await asyncio.sleep(0.05)

    summary = {
        "status": "ok",
        "processed": processed,
        "succeeded": succeeded,
        "failed": failed,
        "run_at": _utcnow_naive().isoformat() + "Z",
    }
    logger.info("[drift.run_complete] %s", summary)
    return summary
