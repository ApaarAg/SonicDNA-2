"""
audit_m9_assets.py — M9 Multi-Class Asset Truth & Licensing Classifier.

Inspects and classifies ALL existing + M9 catalog/audio assets into the 6 M9 classes:
1. `verified_real_recording`
2. `original_synthesized_assessment_audio`
3. `illustrative_metadata`
4. `silent_or_invalid_placeholder`
5. `unverified_licensing`
6. `unavailable_recording`

Covers:
- `backend/data/clips/**/*.mp3` -> `silent_or_invalid_placeholder`
- Legacy 260 `INDEPENDENT_CATALOG` records -> `illustrative_metadata`
- `backend/data/assessment_audio/*.wav` (`assessment_catalog.json`) ->
  `original_synthesized_assessment_audio`
- `backend/data/real_music_catalog.json` & `backend/data/real_assessment_catalog.json`
  (when present) -> `verified_real_recording` / `unavailable_recording` /
  `unverified_licensing` / `illustrative_metadata` / `silent_or_invalid_placeholder`
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote

from audit_catalog_truth import CLIPS_DIR, inspect_audio_asset
from catalog_pipeline import PLAYABLE_AVAILABILITY_STATES
from independent_catalog import INDEPENDENT_CATALOG
from real_catalog import (
    DEFAULT_EXTENDED_REAL_CATALOG_PATH,
    DEFAULT_REAL_CATALOG_PATH,
    validate_real_catalog_record,
)

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_ASSESSMENT_CATALOG_PATH = BACKEND_DIR / "data" / "assessment_catalog.json"
DEFAULT_REAL_ASSESSMENT_CATALOG_PATH = BACKEND_DIR / "data" / "real_assessment_catalog.json"

M9_ASSET_CLASSES: Tuple[str, ...] = (
    "verified_real_recording",
    "original_synthesized_assessment_audio",
    "illustrative_metadata",
    "silent_or_invalid_placeholder",
    "unverified_licensing",
    "unavailable_recording",
)


def _resolve_local_path(raw_ref: str, *, clips_dir: Path, backend_dir: Path) -> Optional[Path]:
    ref = str(raw_ref or "").strip()
    if not ref or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", ref):
        return None

    allowed_roots = (
        clips_dir.resolve(),
        (backend_dir / "data").resolve(),
    )

    if ref.startswith("/audio/"):
        rel = unquote(ref[len("/audio/"):]).lstrip("/\\")
        if ".." in re.split(r"[/\\]+", rel):
            return None
        resolved = (clips_dir / rel).resolve()
        return resolved if resolved.is_relative_to(clips_dir.resolve()) else None

    if ref.startswith("/assessment-audio/"):
        rel = unquote(ref[len("/assessment-audio/"):]).lstrip("/\\")
        if ".." in re.split(r"[/\\]+", rel):
            return None
        root = (backend_dir / "data" / "assessment_audio").resolve()
        resolved = (root / rel).resolve()
        return resolved if resolved.is_relative_to(root) else None

    if ref.startswith("/real-assessment-audio/"):
        rel = unquote(ref[len("/real-assessment-audio/"):]).lstrip("/\\")
        if ".." in re.split(r"[/\\]+", rel):
            return None
        root = (backend_dir / "data" / "real_assessment_audio").resolve()
        resolved = (root / rel).resolve()
        return resolved if resolved.is_relative_to(root) else None

    if ref.startswith("/real-audio/"):
        rel = unquote(ref[len("/real-audio/"):]).lstrip("/\\")
        if ".." in re.split(r"[/\\]+", rel):
            return None
        root = (backend_dir / "data" / "real_catalog_previews").resolve()
        resolved = (root / rel).resolve()
        return resolved if resolved.is_relative_to(root) else None

    unquoted = unquote(ref)
    if ".." in re.split(r"[/\\]+", unquoted):
        return None
    p = Path(unquoted)
    resolved = p.resolve() if p.is_absolute() else (backend_dir / p).resolve()
    if not any(resolved.is_relative_to(root) for root in allowed_roots):
        return None
    return resolved


def _classify_real_record(
    row: Dict[str, Any],
    *,
    source_file_label: str,
    clips_dir: Path,
    backend_dir: Path,
) -> Dict[str, Any]:
    is_valid, reasons, sanitized = validate_real_catalog_record(row)
    tid = str(row.get("track_id") or row.get("asset_id") or "")
    state = str(sanitized.get("availability_state") or row.get("availability_state") or "")
    raw_ref = str(
        row.get("file_path") or row.get("audio_url") or row.get("preview_url") or ""
    ).strip()

    # Any licensing / blocked-token failure classifies as unverified_licensing
    if not is_valid and any(
        "license" in r or "spotify" in r or "provenance" in r or "attribution" in r
        for r in reasons
    ):
        asset_class = "unverified_licensing"
        detail = ";".join(reasons)
    elif state == "rights_unverified":
        asset_class = "unverified_licensing"
        detail = "rights_unverified"
    elif state == "metadata_only":
        asset_class = "illustrative_metadata"
        detail = "metadata_only"
    elif state == "temporarily_unavailable":
        asset_class = "unavailable_recording"
        detail = "temporarily_unavailable"
    elif raw_ref.startswith(("http://", "https://")):
        if is_valid and state in PLAYABLE_AVAILABILITY_STATES and bool(row.get("audio_verified", True)):
            asset_class = "verified_real_recording"
            detail = f"remote_verified:{state}"
        else:
            asset_class = "unavailable_recording"
            detail = ";".join(reasons) if reasons else f"unverified_remote_state:{state}"
    else:
        local_path = _resolve_local_path(raw_ref, clips_dir=clips_dir, backend_dir=backend_dir)
        if local_path is None:
            asset_class = "unavailable_recording"
            detail = "missing_audio_reference"
        else:
            info = inspect_audio_asset(local_path)
            if not info["exists"]:
                asset_class = "unavailable_recording"
                detail = "file_missing"
            elif info["is_silent_placeholder"]:
                asset_class = "silent_or_invalid_placeholder"
                detail = str(info["silence_reason"] or "silent_placeholder")
            elif is_valid and state in PLAYABLE_AVAILABILITY_STATES:
                asset_class = "verified_real_recording"
                detail = "local_verified_audio"
            else:
                asset_class = "unverified_licensing" if not is_valid else "unavailable_recording"
                detail = ";".join(reasons) or f"state:{state}"

    return {
        "asset_id": tid,
        "source_file": source_file_label,
        "source_id": row.get("source_id"),
        "license_id": sanitized.get("license_id") or row.get("license_id") or row.get("license"),
        "availability_state": state,
        "asset_class": asset_class,
        "detail": detail,
    }


def run_m9_asset_audit(
    *,
    clips_dir: Optional[Path] = None,
    assessment_catalog_path: Optional[Path] = None,
    real_catalog_path: Optional[Path] = None,
    real_extended_catalog_path: Optional[Path] = None,
    real_assessment_catalog_path: Optional[Path] = None,
    legacy_catalog: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Run the full M9 6-class asset audit across legacy, assessment, and real catalogs."""
    eff_clips_dir = Path(clips_dir) if clips_dir is not None else CLIPS_DIR
    eff_assess_path = (
        Path(assessment_catalog_path)
        if assessment_catalog_path is not None
        else DEFAULT_ASSESSMENT_CATALOG_PATH
    )
    eff_real_path = (
        Path(real_catalog_path)
        if real_catalog_path is not None
        else DEFAULT_REAL_CATALOG_PATH
    )
    eff_real_ext_path: Optional[Path] = (
        Path(real_extended_catalog_path)
        if real_extended_catalog_path is not None
        else (DEFAULT_EXTENDED_REAL_CATALOG_PATH if real_catalog_path is None else None)
    )
    eff_real_assess_path = (
        Path(real_assessment_catalog_path)
        if real_assessment_catalog_path is not None
        else DEFAULT_REAL_ASSESSMENT_CATALOG_PATH
    )
    eff_legacy = list(INDEPENDENT_CATALOG if legacy_catalog is None else legacy_catalog)

    class_counts: Dict[str, int] = {cls: 0 for cls in M9_ASSET_CLASSES}
    by_source_bucket: Dict[str, Dict[str, int]] = {}
    items: List[Dict[str, Any]] = []

    def _record(bucket: str, entry: Dict[str, Any]) -> None:
        cls = entry["asset_class"]
        class_counts[cls] = class_counts.get(cls, 0) + 1
        bucket_map = by_source_bucket.setdefault(bucket, {c: 0 for c in M9_ASSET_CLASSES})
        bucket_map[cls] = bucket_map.get(cls, 0) + 1
        items.append(entry)

    # 1. Legacy placeholder MP3 files under backend/data/clips/**/*.mp3
    mp3_files = sorted(eff_clips_dir.rglob("*.mp3")) if eff_clips_dir.exists() else []
    for mp3_path in mp3_files:
        info = inspect_audio_asset(mp3_path)
        rel = mp3_path.relative_to(eff_clips_dir).as_posix()
        if not info["exists"]:
            cls = "unavailable_recording"
            detail = "file_missing"
        elif info["is_silent_placeholder"]:
            cls = "silent_or_invalid_placeholder"
            detail = str(info["silence_reason"] or "silent_placeholder")
        else:
            cls = "unverified_licensing"
            detail = "non_silent_mp3_without_verified_license_manifest"
        _record(
            "legacy_clips_mp3",
            {
                "asset_id": rel,
                "source_file": str(mp3_path),
                "sha256_prefix": info.get("sha256_prefix"),
                "size_bytes": info.get("size_bytes"),
                "asset_class": cls,
                "detail": detail,
            },
        )

    # 2. Legacy 260 INDEPENDENT_CATALOG metadata records
    for rec in eff_legacy:
        _record(
            "legacy_independent_catalog",
            {
                "asset_id": str(rec.get("track_id") or ""),
                "source_file": "backend/independent_catalog.py::INDEPENDENT_CATALOG",
                "provenance": rec.get("provenance"),
                "usage_rights": rec.get("usage_rights"),
                "asset_class": "illustrative_metadata",
                "detail": "curated_metadata_referencing_silent_or_placeholder_clips",
            },
        )

    # 3. Synthesized assessment WAVs (`assessment_catalog.json`)
    if eff_assess_path.exists():
        assess_payload = json.loads(eff_assess_path.read_text(encoding="utf-8"))
        assess_clips = assess_payload.get("clips") or []
        for clip in assess_clips:
            file_rel = str(clip.get("file_path") or clip.get("audio_url") or "")
            wav_path = _resolve_local_path(
                file_rel, clips_dir=eff_clips_dir, backend_dir=eff_assess_path.parent.parent
            )
            if wav_path is None:
                cls = "unavailable_recording"
                detail = "missing_file_path"
                info = {}
            else:
                info = inspect_audio_asset(wav_path)
                if not info["exists"]:
                    cls = "unavailable_recording"
                    detail = "wav_file_missing"
                elif info["is_silent_placeholder"]:
                    cls = "silent_or_invalid_placeholder"
                    detail = str(info["silence_reason"] or "silent_wav")
                else:
                    cls = "original_synthesized_assessment_audio"
                    detail = f"rms_dbfs={info.get('rms_dbfs')}"
            _record(
                "assessment_audio_wav",
                {
                    "asset_id": str(clip.get("asset_id") or ""),
                    "source_file": str(eff_assess_path),
                    "file_path": file_rel,
                    "provenance": clip.get("provenance"),
                    "usage_rights": clip.get("usage_rights"),
                    "sha256_prefix": info.get("sha256_prefix"),
                    "asset_class": cls,
                    "detail": detail,
                },
            )

    # 4. Real music catalog (`backend/data/real_music_catalog.json`) if present
    real_catalog_present = eff_real_path.exists()
    if real_catalog_present:
        real_payload = json.loads(eff_real_path.read_text(encoding="utf-8"))
        real_rows = real_payload if isinstance(real_payload, list) else (real_payload.get("tracks") or [])
        for row in real_rows:
            _record(
                "real_music_catalog",
                _classify_real_record(
                    row,
                    source_file_label=str(eff_real_path),
                    clips_dir=eff_clips_dir,
                    backend_dir=eff_real_path.parent.parent,
                ),
            )

    # 4b. Extended real music catalog (`backend/data/real_music_catalog_extended.json`) if present
    real_extended_present = bool(eff_real_ext_path is not None and eff_real_ext_path.exists())
    if real_extended_present and eff_real_ext_path is not None:
        ext_payload = json.loads(eff_real_ext_path.read_text(encoding="utf-8"))
        ext_rows = ext_payload if isinstance(ext_payload, list) else (ext_payload.get("tracks") or [])
        for row in ext_rows:
            _record(
                "real_music_catalog_extended",
                _classify_real_record(
                    row,
                    source_file_label=str(eff_real_ext_path),
                    clips_dir=eff_clips_dir,
                    backend_dir=eff_real_ext_path.parent.parent,
                ),
            )

    # 5. Real assessment catalog (`backend/data/real_assessment_catalog.json`) if present
    real_assess_present = eff_real_assess_path.exists()
    if real_assess_present:
        ra_payload = json.loads(eff_real_assess_path.read_text(encoding="utf-8"))
        ra_rows = ra_payload if isinstance(ra_payload, list) else (
            ra_payload.get("clips") or ra_payload.get("tracks") or []
        )
        for row in ra_rows:
            normalized_row = dict(row)
            normalized_row.setdefault("track_id", normalized_row.get("asset_id") or "")
            normalized_row.setdefault("track_name", normalized_row.get("title") or "")
            normalized_row.setdefault(
                "provenance",
                normalized_row.get("experiment_tier") or normalized_row.get("source_id") or "",
            )
            normalized_row.setdefault(
                "license",
                normalized_row.get("license_id") or normalized_row.get("usage_rights") or "",
            )
            _record(
                "real_assessment_catalog",
                _classify_real_record(
                    normalized_row,
                    source_file_label=str(eff_real_assess_path),
                    clips_dir=eff_clips_dir,
                    backend_dir=eff_real_assess_path.parent.parent,
                ),
            )

    return {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "asset_classes": list(M9_ASSET_CLASSES),
        "sources_inspected": {
            "legacy_clips_mp3_count": len(mp3_files),
            "legacy_independent_catalog_count": len(eff_legacy),
            "assessment_catalog_present": eff_assess_path.exists(),
            "real_music_catalog_present": real_catalog_present,
            "real_music_catalog_extended_present": real_extended_present,
            "real_assessment_catalog_present": real_assess_present,
        },
        "summary": {
            "total_assets_classified": len(items),
            "counts_by_class": class_counts,
            "counts_by_source_bucket": by_source_bucket,
        },
        "assets": items,
    }


def main() -> None:
    report = run_m9_asset_audit()
    # Print concise summary + bucket breakdown cleanly as JSON
    output = {
        "schema_version": report["schema_version"],
        "generated_at_utc": report["generated_at_utc"],
        "sources_inspected": report["sources_inspected"],
        "summary": report["summary"],
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
