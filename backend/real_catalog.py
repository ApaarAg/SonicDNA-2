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
import threading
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
VALID_VOCAL_STATUSES = frozenset({"vocal", "instrumental", "mixed", "spoken_word", "unknown"})
DEFAULT_REAL_CATALOG_PATH = Path(__file__).resolve().parent / "data" / "real_music_catalog.json"
DEFAULT_EXTENDED_REAL_CATALOG_PATH = (
    Path(__file__).resolve().parent / "data" / "real_music_catalog_extended.json"
)

_CATALOG_FILE_CACHE_LOCK = threading.Lock()
# Maps resolved path string -> (st_mtime_ns, st_size, validated_payload_dict)
_CATALOG_FILE_CACHE: Dict[str, Tuple[int, int, Dict[str, Any]]] = {}


def _clone_json_value(val: Any) -> Any:
    """Fast recursive copy for JSON-like dicts/lists so cache entries remain immutable."""
    if isinstance(val, dict):
        return {k: _clone_json_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_clone_json_value(item) for item in val]
    return val


def clear_real_catalog_cache(catalog_path: Optional[Path | str] = None) -> None:
    """Clear the in-memory real catalog validation cache (all entries or a single path)."""
    with _CATALOG_FILE_CACHE_LOCK:
        if catalog_path is None:
            _CATALOG_FILE_CACHE.clear()
        else:
            _CATALOG_FILE_CACHE.pop(str(_resolve_catalog_path(catalog_path).resolve()), None)


def _resolve_catalog_path(catalog_path: Optional[Path | str] = None) -> Path:
    if catalog_path is None:
        return DEFAULT_REAL_CATALOG_PATH
    return Path(catalog_path)


def _norm_dedupe_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def _track_source_audio_url(track: Dict[str, Any]) -> str:
    for key in ("source_audio_url", "audio_url", "preview_url", "playback_url"):
        val = str(track.get(key) or "").strip()
        if val.startswith(("http://", "https://")):
            return val
    return ""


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
    audio_url = str(rec.get("audio_url") or rec.get("preview_url") or rec.get("playback_url") or "").strip()
    preview_url = str(rec.get("preview_url") or audio_url).strip()
    playback_url = str(rec.get("playback_url") or audio_url).strip()
    source_audio_url = str(rec.get("source_audio_url") or "").strip()
    for u in (audio_url, preview_url, playback_url, source_audio_url):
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

    # Vocal status validation
    raw_vocal_status = rec.get("vocal_status")
    if raw_vocal_status is not None and str(raw_vocal_status).strip():
        vs_norm = str(raw_vocal_status).strip().lower()
        if vs_norm not in VALID_VOCAL_STATUSES:
            reasons.append(f"invalid_vocal_status:{vs_norm}")
        else:
            rec["vocal_status"] = vs_norm
    else:
        lang_norm = str(rec.get("language") or "").strip().lower()
        rec["vocal_status"] = "instrumental" if lang_norm == "instrumental" else "unknown"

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
    by_vocal_status: Counter[str] = Counter()

    for t in tracks:
        st = str(t.get("availability_state") or "rights_unverified")
        by_state[st] = by_state.get(st, 0) + 1
        src = str(t.get("source_id") or "unknown")
        by_source[src] += 1
        lic = str(t.get("license_id") or t.get("license") or "unverified")
        by_license[lic] += 1
        vs = str(t.get("vocal_status") or "unknown")
        by_vocal_status[vs] += 1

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
        "by_vocal_status": dict(sorted(by_vocal_status.items())),
        "validation_error_count": len(validation_errors),
    }


def _load_single_catalog_file(path: Path) -> Dict[str, Any]:
    """Load and validate a single catalog JSON file with stat-keyed in-memory caching."""
    cache_key = str(path.resolve())
    if not path.exists():
        with _CATALOG_FILE_CACHE_LOCK:
            _CATALOG_FILE_CACHE.pop(cache_key, None)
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

    st = path.stat()
    stat_sig = (st.st_mtime_ns, st.st_size)
    with _CATALOG_FILE_CACHE_LOCK:
        cached = _CATALOG_FILE_CACHE.get(cache_key)
        if cached is not None and cached[0] == stat_sig[0] and cached[1] == stat_sig[1]:
            return _clone_json_value(cached[2])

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

    stats = _compute_stats(
        valid_tracks,
        exists=True,
        catalog_path=path,
        validation_errors=validation_errors,
        generated_at_utc=generated_at,
    )
    result = {
        "exists": True,
        "catalog_path": str(path),
        "schema_version": schema_ver,
        "generated_at_utc": generated_at,
        "tracks": valid_tracks,
        "invalid_tracks": invalid_tracks,
        "validation_errors": validation_errors,
        "source_statuses": source_statuses,
        "stats": stats,
    }
    try:
        post_st = path.stat()
        with _CATALOG_FILE_CACHE_LOCK:
            _CATALOG_FILE_CACHE[cache_key] = (
                post_st.st_mtime_ns,
                post_st.st_size,
                _clone_json_value(result),
            )
    except OSError:
        pass
    return result


def load_real_catalog(
    catalog_path: Optional[Path | str] = None,
    *,
    include_invalid: bool = False,
    include_extended: bool = True,
) -> Dict[str, Any]:
    """
    Load and validate the real music catalog JSON.

    When `catalog_path` is None and `include_extended=True`, merges the core local
    WAV catalog (`real_music_catalog.json`) with the extended streaming catalog
    (`real_music_catalog_extended.json`) using cross-file deduplication on
    `track_id`, normalized `(artist_name, track_name)`, and `source_audio_url`.
    When an explicit `catalog_path` is passed, loads strictly that single file.
    """
    if catalog_path is not None:
        loaded = _load_single_catalog_file(_resolve_catalog_path(catalog_path))
        if include_invalid:
            loaded = dict(loaded)
            loaded["tracks"] = loaded["tracks"] + loaded["invalid_tracks"]
        return loaded

    core = _load_single_catalog_file(DEFAULT_REAL_CATALOG_PATH)
    extended_exists = bool(include_extended and DEFAULT_EXTENDED_REAL_CATALOG_PATH.exists())
    if not extended_exists:
        if include_invalid:
            core = dict(core)
            core["tracks"] = core["tracks"] + core["invalid_tracks"]
        return core

    ext = _load_single_catalog_file(DEFAULT_EXTENDED_REAL_CATALOG_PATH)
    seen_ids = {str(t.get("track_id") or "").strip() for t in core["tracks"] if t.get("track_id")}
    seen_artist_titles = {
        (_norm_dedupe_text(t.get("artist_name")), _norm_dedupe_text(t.get("track_name")))
        for t in core["tracks"]
    }
    seen_urls = {u for t in core["tracks"] if (u := _track_source_audio_url(t))}

    merged_valid: List[Dict[str, Any]] = list(core["tracks"])
    for track in ext["tracks"]:
        tid = str(track.get("track_id") or "").strip()
        at_key = (_norm_dedupe_text(track.get("artist_name")), _norm_dedupe_text(track.get("track_name")))
        src_url = _track_source_audio_url(track)
        if tid and tid in seen_ids:
            continue
        if at_key in seen_artist_titles:
            continue
        if src_url and src_url in seen_urls:
            continue
        if tid:
            seen_ids.add(tid)
        seen_artist_titles.add(at_key)
        if src_url:
            seen_urls.add(src_url)
        merged_valid.append(track)

    merged_invalid = list(core["invalid_tracks"]) + list(ext["invalid_tracks"])
    merged_errors = list(core["validation_errors"]) + list(ext["validation_errors"])
    merged_statuses = {**core["source_statuses"], **ext["source_statuses"]}
    generated_at = ext.get("generated_at_utc") or core.get("generated_at_utc")
    exists = bool(core["exists"] or ext["exists"])

    stats = _compute_stats(
        merged_valid,
        exists=exists,
        catalog_path=DEFAULT_REAL_CATALOG_PATH,
        validation_errors=merged_errors,
        generated_at_utc=generated_at,
    )
    returned_tracks = (merged_valid + merged_invalid) if include_invalid else merged_valid
    return {
        "exists": exists,
        "catalog_path": str(DEFAULT_REAL_CATALOG_PATH),
        "extended_catalog_path": str(DEFAULT_EXTENDED_REAL_CATALOG_PATH),
        "extended_exists": ext["exists"],
        "schema_version": core.get("schema_version") or REAL_CATALOG_SCHEMA_VERSION,
        "generated_at_utc": generated_at,
        "tracks": returned_tracks,
        "invalid_tracks": merged_invalid,
        "validation_errors": merged_errors,
        "source_statuses": merged_statuses,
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
    existing_meta: Dict[str, Any] = {}
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(old, dict):
                for k in ("region_provenance",):
                    if k in old:
                        existing_meta[k] = old[k]
        except Exception:
            pass

    payload = {
        "schema_version": REAL_CATALOG_SCHEMA_VERSION,
        "generated_at_utc": generated_at,
        **existing_meta,
        "stats": stats,
        "source_statuses": copy.deepcopy(source_statuses or {}),
        "quarantined_summary": copy.deepcopy(quarantined_summary or {}),
        "validation_errors": validation_errors,
        "tracks": valid_tracks,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    clear_real_catalog_cache(path)
    return payload


def get_playable_real_tracks(
    catalog_path: Optional[Path | str] = None,
    *,
    include_preview_only: bool = True,
    include_extended: bool = True,
) -> List[Dict[str, Any]]:
    """
    Return only validated tracks with verified playable audio.

    Excludes `metadata_only`, `temporarily_unavailable`, `rights_unverified`,
    and `quarantined` records. Never fabricates tracks if JSON is absent.
    """
    loaded = load_real_catalog(
        catalog_path=catalog_path,
        include_invalid=False,
        include_extended=include_extended,
    )
    allowed_states = (
        set(PLAYABLE_AVAILABILITY_STATES)
        if include_preview_only
        else {"verified_playable"}
    )
    playable: List[Dict[str, Any]] = []
    for track in loaded["tracks"]:
        if track.get("availability_state") not in allowed_states:
            continue
        if not str(track.get("audio_url") or track.get("preview_url") or track.get("playback_url") or "").strip():
            continue
        playable.append(track)
    return playable


def get_real_catalog_stats(
    catalog_path: Optional[Path | str] = None,
    *,
    include_extended: bool = True,
) -> Dict[str, Any]:
    """Return honest counts by `availability_state` and `source_id`."""
    loaded = load_real_catalog(
        catalog_path=catalog_path,
        include_invalid=False,
        include_extended=include_extended,
    )
    return loaded["stats"]
