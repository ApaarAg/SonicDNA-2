"""
real_catalog.py — Verified Real Music Catalog Loader, Validator & Persistence (M9).

Manages `backend/data/real_music_catalog.json` (or an explicit path for testing).
Validates every record's:
- permissive commercial-safe license & `license_id` (rejects `-NC`, `-ND`, `spotify`,
  missing, or unverified licenses)
- `provenance` and `source_id`
- `attribution`
- `availability_state` (the 6 M9 states: `verified_playable`, `verified_preview_only`,
  `metadata_only`, `temporarily_unavailable`, `rights_unverified`, `quarantined`)
- 16D canonical feature vector in `[0.0, 1.0]`

Never fabricates tracks if the catalog JSON does not exist yet.
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from catalog_pipeline import (
    AVAILABILITY_STATES,
    BLOCKED_PROVENANCE_SUBSTRINGS,
    PLAYABLE_AVAILABILITY_STATES,
    REQUIRED_INGEST_FIELDS,
    detect_blocked_license_tokens,
    detect_unverified_license_tokens,
    normalize_license_id,
    validate_remote_url,
)
from independent_catalog import CANONICAL_DIMENSIONS

REAL_CATALOG_SCHEMA_VERSION = "1.0.0"
DEFAULT_REAL_CATALOG_PATH = Path(__file__).resolve().parent / "data" / "real_music_catalog.json"


def _resolve_catalog_path(catalog_path: Optional[Path | str] = None) -> Path:
    if catalog_path is None:
        return DEFAULT_REAL_CATALOG_PATH
    return Path(catalog_path)


def validate_real_catalog_record(record: Dict[str, Any]) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Validate a single M9 real-catalog record.

    Returns `(is_valid, reasons, sanitized_record)`.
    Never allows `-NC`/`-ND`/`spotify` or unverified/missing licenses into
    `verified_playable` or `verified_preview_only`.
    """
    rec = copy.deepcopy(record)
    reasons: List[str] = []

    # Required base fields
    for field_name in REQUIRED_INGEST_FIELDS:
        val = rec.get(field_name)
        if val is None or (isinstance(val, str) and not val.strip()):
            reasons.append(f"missing_required_field:{field_name}")

    # Provenance & source_id
    source_id = str(rec.get("source_id") or "").strip()
    provenance = str(rec.get("provenance") or "").strip()
    attribution = str(rec.get("attribution") or "").strip()
    if not source_id:
        reasons.append("missing_source_id")
    if not provenance:
        reasons.append("missing_provenance")
    if not attribution:
        reasons.append("missing_attribution")

    prov_lower = f"{source_id} {provenance}".lower()
    for tok in BLOCKED_PROVENANCE_SUBSTRINGS:
        if tok in prov_lower:
            reasons.append(f"blocked_provenance:{tok}")

    # License & license_id
    raw_lic = str(rec.get("license") or rec.get("usage_rights") or rec.get("license_id") or "").strip()
    raw_lic_url = str(rec.get("license_url") or "").strip()
    explicit_lic_id = str(rec.get("license_id") or "").strip()

    if not raw_lic:
        reasons.append("missing_license")
    else:
        combined_lic = f"{raw_lic} {raw_lic_url} {explicit_lic_id}".strip()
        for tok in detect_blocked_license_tokens(combined_lic):
            reasons.append(f"blocked_license:{tok}")
        for tok in detect_unverified_license_tokens(combined_lic):
            reasons.append(f"unverified_license:{tok}")

    norm_lic_id = normalize_license_id(raw_lic, raw_lic_url)
    norm_explicit_id = normalize_license_id(explicit_lic_id, raw_lic_url) if explicit_lic_id else None
    if not explicit_lic_id:
        reasons.append("missing_license_id")
    elif norm_lic_id is None or norm_explicit_id is None:
        reasons.append("unverified_license_id")
    else:
        rec["license_id"] = norm_explicit_id or norm_lic_id

    # Spotify URL / field guard + remote SSRF scheme/IP guard
    audio_url = str(rec.get("audio_url") or rec.get("preview_url") or "").strip()
    preview_url = str(rec.get("preview_url") or audio_url).strip()
    for u in (audio_url, preview_url):
        if "spotify" in u.lower() or "scdn.co" in u.lower():
            reasons.append("blocked_spotify_url")
            break
        if u and re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", u):
            ok_url, url_reason = validate_remote_url(u, resolve_dns=False)
            if not ok_url:
                reasons.append(f"unsafe_audio_url:{url_reason}")
                break
    for key in ("spotify_uri", "spotify_id", "spotify_url"):
        if rec.get(key):
            reasons.append(f"blocked_field:{key}")

    raw_fsize = rec.get("file_size_bytes")
    if raw_fsize is not None:
        try:
            if int(raw_fsize) <= 0:
                reasons.append("zero_byte_audio_file")
        except (TypeError, ValueError):
            reasons.append("invalid_file_size_bytes")

    # Availability state
    state = str(rec.get("availability_state") or "").strip()
    if state not in AVAILABILITY_STATES:
        reasons.append(f"invalid_availability_state:{state or 'missing'}")

    if state in PLAYABLE_AVAILABILITY_STATES and not audio_url:
        reasons.append("playable_state_missing_audio_url")

    # 16D vector validation
    dims = rec.get("dimensions")
    if not isinstance(dims, dict):
        reasons.append("missing_or_invalid_dimensions")
    else:
        for dim in CANONICAL_DIMENSIONS:
            if dim not in dims:
                reasons.append(f"missing_dimension:{dim}")
                continue
            val = dims[dim]
            if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
                reasons.append(f"non_finite_dimension:{dim}")
            elif val < 0.0 or val > 1.0:
                reasons.append(f"dimension_out_of_bounds:{dim}={val}")

    # Enforce safety downgrade on invalid records so they can never be served as playable
    if reasons:
        if any(r.startswith(("blocked_license", "blocked_provenance", "blocked_spotify", "blocked_field")) for r in reasons):
            rec["availability_state"] = "quarantined"
        elif any("license" in r for r in reasons):
            rec["availability_state"] = "rights_unverified"
        elif state in PLAYABLE_AVAILABILITY_STATES:
            rec["availability_state"] = "quarantined"
        rec["playable_real_audio"] = False
        rec["audio_verified"] = False

    return len(reasons) == 0, reasons, rec


def _compute_stats(
    tracks: Sequence[Dict[str, Any]],
    *,
    exists: bool,
    catalog_path: Path,
    validation_errors: Sequence[Dict[str, Any]],
    generated_at_utc: Optional[str] = None,
) -> Dict[str, Any]:
    by_state = {state: 0 for state in AVAILABILITY_STATES}
    by_source: Counter[str] = Counter()
    by_license: Counter[str] = Counter()

    for t in tracks:
        st = str(t.get("availability_state") or "rights_unverified")
        by_state[st] = by_state.get(st, 0) + 1
        src = str(t.get("source_id") or "unknown")
        by_source[src] += 1
        lic = str(t.get("license_id") or t.get("license") or "unverified")
        by_license[lic] += 1

    playable_count = sum(by_state.get(st, 0) for st in PLAYABLE_AVAILABILITY_STATES)
    return {
        "exists": exists,
        "catalog_path": str(catalog_path),
        "schema_version": REAL_CATALOG_SCHEMA_VERSION,
        "generated_at_utc": generated_at_utc,
        "total_records": len(tracks),
        "playable_count": playable_count,
        "by_availability_state": by_state,
        "by_source_id": dict(sorted(by_source.items())),
        "by_license_id": dict(sorted(by_license.items())),
        "validation_error_count": len(validation_errors),
    }


def load_real_catalog(
    catalog_path: Optional[Path | str] = None,
    *,
    include_invalid: bool = False,
) -> Dict[str, Any]:
    """
    Load and validate the real music catalog JSON.

    If the file does not exist yet, returns an empty `tracks` list and honest
    metadata without fabricating any tracks.
    """
    path = _resolve_catalog_path(catalog_path)
    if not path.exists():
        stats = _compute_stats(
            [],
            exists=False,
            catalog_path=path,
            validation_errors=[],
            generated_at_utc=None,
        )
        return {
            "exists": False,
            "catalog_path": str(path),
            "schema_version": REAL_CATALOG_SCHEMA_VERSION,
            "generated_at_utc": None,
            "tracks": [],
            "invalid_tracks": [],
            "validation_errors": [],
            "source_statuses": {},
            "stats": stats,
        }

    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        raw_tracks = payload
        generated_at = None
        source_statuses: Dict[str, Any] = {}
        schema_ver = REAL_CATALOG_SCHEMA_VERSION
    elif isinstance(payload, dict):
        raw_tracks = payload.get("tracks") or []
        generated_at = payload.get("generated_at_utc")
        source_statuses = payload.get("source_statuses") or {}
        schema_ver = str(payload.get("schema_version") or REAL_CATALOG_SCHEMA_VERSION)
    else:
        raise ValueError(f"Unsupported real catalog JSON structure in {path}")

    valid_tracks: List[Dict[str, Any]] = []
    invalid_tracks: List[Dict[str, Any]] = []
    validation_errors: List[Dict[str, Any]] = []

    for row in raw_tracks:
        if not isinstance(row, dict):
            validation_errors.append({"track_id": None, "reasons": ["non_dict_record"]})
            continue
        ok, reasons, sanitized = validate_real_catalog_record(row)
        if ok:
            valid_tracks.append(sanitized)
        else:
            invalid_tracks.append(sanitized)
            validation_errors.append({
                "track_id": row.get("track_id"),
                "reasons": reasons,
            })

    returned_tracks = (valid_tracks + invalid_tracks) if include_invalid else valid_tracks
    stats = _compute_stats(
        valid_tracks,
        exists=True,
        catalog_path=path,
        validation_errors=validation_errors,
        generated_at_utc=generated_at,
    )
    return {
        "exists": True,
        "catalog_path": str(path),
        "schema_version": schema_ver,
        "generated_at_utc": generated_at,
        "tracks": returned_tracks,
        "invalid_tracks": invalid_tracks,
        "validation_errors": validation_errors,
        "source_statuses": source_statuses,
        "stats": stats,
    }


def save_real_catalog(
    records: Sequence[Dict[str, Any]],
    catalog_path: Optional[Path | str] = None,
    *,
    source_statuses: Optional[Dict[str, Any]] = None,
    quarantined_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validate and persist M9 real catalog records to JSON.

    Invalid/unverified records are excluded from `tracks` and recorded under
    `validation_errors`.
    """
    path = _resolve_catalog_path(catalog_path)
    generated_at = datetime.now(timezone.utc).isoformat()

    valid_tracks: List[Dict[str, Any]] = []
    validation_errors: List[Dict[str, Any]] = []
    for row in records:
        ok, reasons, sanitized = validate_real_catalog_record(row)
        if ok:
            valid_tracks.append(sanitized)
        else:
            validation_errors.append({
                "track_id": row.get("track_id"),
                "reasons": reasons,
            })

    stats = _compute_stats(
        valid_tracks,
        exists=True,
        catalog_path=path,
        validation_errors=validation_errors,
        generated_at_utc=generated_at,
    )
    payload = {
        "schema_version": REAL_CATALOG_SCHEMA_VERSION,
        "generated_at_utc": generated_at,
        "stats": stats,
        "source_statuses": copy.deepcopy(source_statuses or {}),
        "quarantined_summary": copy.deepcopy(quarantined_summary or {}),
        "validation_errors": validation_errors,
        "tracks": valid_tracks,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def get_playable_real_tracks(
    catalog_path: Optional[Path | str] = None,
    *,
    include_preview_only: bool = True,
) -> List[Dict[str, Any]]:
    """
    Return only validated tracks with verified playable audio.

    Excludes `metadata_only`, `temporarily_unavailable`, `rights_unverified`,
    and `quarantined` records. Never fabricates tracks if JSON is absent.
    """
    loaded = load_real_catalog(catalog_path=catalog_path, include_invalid=False)
    allowed_states = (
        set(PLAYABLE_AVAILABILITY_STATES)
        if include_preview_only
        else {"verified_playable"}
    )
    playable: List[Dict[str, Any]] = []
    for track in loaded["tracks"]:
        if track.get("availability_state") not in allowed_states:
            continue
        if not str(track.get("audio_url") or track.get("preview_url") or "").strip():
            continue
        playable.append(track)
    return playable


def get_real_catalog_stats(catalog_path: Optional[Path | str] = None) -> Dict[str, Any]:
    """Return honest counts by `availability_state` and `source_id`."""
    loaded = load_real_catalog(catalog_path=catalog_path, include_invalid=False)
    return loaded["stats"]
