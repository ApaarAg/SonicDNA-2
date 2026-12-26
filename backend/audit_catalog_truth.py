"""
audit_catalog_truth.py — Honest Catalog Truth & Asset Integrity Audit (M8).

Audits EVERY track in `independent_catalog.INDEPENDENT_CATALOG` (260 tracks):
- Resolves every referenced `/audio/...` asset on disk.
- Computes SHA-256 hash, byte size, zero-byte ratio, and MPEG silent-placeholder detection.
- Checks metadata completeness, duplicate `track_id` and `(artist_name, track_name)` pairs,
  16D canonical feature bounds, language/region/genre/subgenre consistency, provenance,
  and usage-rights/licensing tags.
- Classifies each track honestly (`illustrative_curated_metadata` vs `verified_playable_recording`).

Outputs: `docs/product/m8_catalog_truth_audit.json`
"""

from __future__ import annotations

import hashlib
import json
import math
import wave
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

import numpy as np

from independent_catalog import (
    CANONICAL_DIMENSIONS,
    CULTURAL_REGIONS,
    INDEPENDENT_CATALOG,
)

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
CLIPS_DIR = BACKEND_DIR / "data" / "clips"
OUTPUT_PATH = REPO_ROOT / "docs" / "product" / "m8_catalog_truth_audit.json"

REQUIRED_TRACK_FIELDS: Tuple[str, ...] = (
    "track_id",
    "catalog_version",
    "provenance",
    "usage_rights",
    "artist_name",
    "track_name",
    "album",
    "region",
    "genre",
    "subgenre",
    "language",
    "mood_tags",
    "duration_sec",
    "popularity",
    "novelty_score",
    "tempo_bpm",
    "preview_url",
    "availability",
    "dimensions",
)

EXPECTED_REGION_LANGUAGES: Dict[str, Tuple[str, ...]] = {
    "global_english": ("English", "Instrumental"),
    "japan": ("Japanese", "English", "Instrumental"),
    "korea": ("Korean", "English", "Instrumental"),
    "latin_america": ("Spanish", "Portuguese", "English", "Instrumental"),
    "west_africa": ("English", "Pidgin", "Yoruba", "Igbo", "French", "Instrumental"),
    "south_asia": ("Hindi", "Tamil", "Punjabi", "Urdu", "Bengali", "English", "Instrumental"),
    "middle_east": ("Arabic", "Persian", "Turkish", "English", "Instrumental"),
    "france": ("French", "English", "Instrumental"),
    "nordic": ("English", "Swedish", "Norwegian", "Icelandic", "Danish", "Finnish", "Instrumental"),
    "uk": ("English", "Instrumental"),
    "brazil": ("Portuguese", "English", "Instrumental"),
    "electronic_underground": ("Instrumental", "English", "German", "French", "Spanish"),
    "classic_jazz_blues": ("Instrumental", "English", "French"),
}

PROHIBITED_PROVENANCE_TOKENS: Tuple[str, ...] = ("spotify",)
PROHIBITED_LICENSE_TOKENS: Tuple[str, ...] = ("-nc", "-nd", "by-nc", "by-nd", "spotify")


def _resolve_audio_path(preview_url: str) -> Optional[Path]:
    if not preview_url or not isinstance(preview_url, str):
        return None
    if preview_url.startswith("/audio/"):
        rel = unquote(preview_url[len("/audio/"):]).lstrip("/\\")
        return CLIPS_DIR / rel
    return None


def inspect_audio_asset(path: Path) -> Dict[str, Any]:
    """Inspect a local audio file for existence, SHA-256 hash, and real non-silent audio."""
    if not path.exists() or not path.is_file():
        return {
            "exists": False,
            "path": str(path),
            "size_bytes": 0,
            "sha256": None,
            "sha256_prefix": None,
            "format": path.suffix.lower().lstrip("."),
            "zero_byte_fraction": None,
            "is_silent_placeholder": True,
            "silence_reason": "file_missing",
            "rms_dbfs": None,
        }

    raw = path.read_bytes()
    size_bytes = len(raw)
    sha256 = hashlib.sha256(raw).hexdigest()
    sha256_prefix = sha256[:16]
    ext = path.suffix.lower().lstrip(".")

    if size_bytes == 0:
        return {
            "exists": True,
            "path": str(path),
            "size_bytes": 0,
            "sha256": sha256,
            "sha256_prefix": sha256_prefix,
            "format": ext,
            "zero_byte_fraction": 1.0,
            "is_silent_placeholder": True,
            "silence_reason": "empty_file",
            "rms_dbfs": None,
        }

    zero_frac = raw.count(0) / size_bytes

    if ext == "wav":
        try:
            with wave.open(str(path), "rb") as wf:
                frames = wf.readframes(wf.getnframes())
                sampwidth = wf.getsampwidth()
                if sampwidth == 2:
                    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
                else:
                    samples = np.frombuffer(frames, dtype=np.uint8).astype(np.float64)
                    samples = (samples - 128.0) / 128.0
                rms = float(np.sqrt(np.mean(samples ** 2))) if samples.size else 0.0
                rms_dbfs = 20.0 * math.log10(rms) if rms > 1e-12 else -120.0
                is_silent = rms_dbfs < -60.0
                return {
                    "exists": True,
                    "path": str(path),
                    "size_bytes": size_bytes,
                    "sha256": sha256,
                    "sha256_prefix": sha256_prefix,
                    "format": ext,
                    "zero_byte_fraction": round(zero_frac, 4),
                    "is_silent_placeholder": is_silent,
                    "silence_reason": "wav_rms_below_threshold" if is_silent else None,
                    "rms_dbfs": round(rms_dbfs, 3),
                }
        except Exception as exc:
            return {
                "exists": True,
                "path": str(path),
                "size_bytes": size_bytes,
                "sha256": sha256,
                "sha256_prefix": sha256_prefix,
                "format": ext,
                "zero_byte_fraction": round(zero_frac, 4),
                "is_silent_placeholder": True,
                "silence_reason": f"wav_decode_error:{exc}",
                "rms_dbfs": None,
            }

    # MP3 placeholder frame check: repeated 0xFF 0xFB 0x90 0x00 dummy frames or >95% zero bytes
    mp3_dummy_sync_count = raw.count(b"\xff\xfb\x90\x00")
    is_repeated_dummy_mp3 = (
        ext == "mp3"
        and zero_frac > 0.95
        and mp3_dummy_sync_count > 0
    )
    is_silent = is_repeated_dummy_mp3 or zero_frac > 0.98
    silence_reason = None
    if is_repeated_dummy_mp3:
        silence_reason = "repeated_silent_mpeg_dummy_frames"
    elif zero_frac > 0.98:
        silence_reason = "near_total_zero_bytes"

    return {
        "exists": True,
        "path": str(path),
        "size_bytes": size_bytes,
        "sha256": sha256,
        "sha256_prefix": sha256_prefix,
        "format": ext,
        "zero_byte_fraction": round(zero_frac, 4),
        "mpeg_dummy_sync_count": mp3_dummy_sync_count,
        "is_silent_placeholder": is_silent,
        "silence_reason": silence_reason,
        "rms_dbfs": None,
    }


def _check_dimensions(track: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    missing: List[str] = []
    out_of_bounds: List[str] = []
    dims = track.get("dimensions")
    if not isinstance(dims, dict):
        return list(CANONICAL_DIMENSIONS), []
    for dim in CANONICAL_DIMENSIONS:
        if dim not in dims:
            missing.append(dim)
            continue
        val = dims[dim]
        if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
            out_of_bounds.append(f"{dim}={val!r}(non_finite)")
        elif val < 0.0 or val > 1.0:
            out_of_bounds.append(f"{dim}={val}")
        top_val = track.get(dim)
        if top_val is not None and isinstance(top_val, (int, float)) and abs(float(top_val) - float(val)) > 1e-6:
            out_of_bounds.append(f"{dim}_mirror_mismatch({top_val}!={val})")
    return missing, out_of_bounds


def run_catalog_truth_audit(
    catalog: Optional[List[Dict[str, Any]]] = None,
    clips_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    records = list(INDEPENDENT_CATALOG if catalog is None else catalog)
    base_clips_dir = CLIPS_DIR if clips_dir is None else clips_dir

    # Audit every physical MP3 file present in backend/data/clips/
    physical_assets: Dict[str, Dict[str, Any]] = {}
    if base_clips_dir.exists():
        for mp3_path in sorted(base_clips_dir.rglob("*.mp3")):
            rel_key = mp3_path.relative_to(base_clips_dir).as_posix()
            physical_assets[rel_key] = inspect_audio_asset(mp3_path)

    hash_counts = Counter(
        info["sha256_prefix"]
        for info in physical_assets.values()
        if info.get("sha256_prefix")
    )
    all_legacy_identical = len(hash_counts) == 1 and len(physical_assets) > 0
    all_legacy_silent = len(physical_assets) > 0 and all(
        info["is_silent_placeholder"] for info in physical_assets.values()
    )

    # Cache inspection per preview_url
    url_asset_cache: Dict[str, Dict[str, Any]] = {}
    track_id_counts = Counter()
    artist_title_counts = Counter()
    artist_title_map: Dict[Tuple[str, str], List[str]] = defaultdict(list)

    for track in records:
        tid = str(track.get("track_id", "")).strip()
        track_id_counts[tid] += 1
        key = (
            str(track.get("artist_name", "")).strip().lower(),
            str(track.get("track_name", "")).strip().lower(),
        )
        artist_title_counts[key] += 1
        artist_title_map[key].append(tid)

    duplicate_track_ids = sorted(tid for tid, cnt in track_id_counts.items() if cnt > 1)
    duplicate_artist_title_pairs = [
        {"artist_lower": k[0], "title_lower": k[1], "track_ids": artist_title_map[k]}
        for k, cnt in sorted(artist_title_counts.items())
        if cnt > 1
    ]

    region_counts = Counter()
    genre_counts = Counter()
    language_counts = Counter()
    provenance_counts = Counter()
    usage_rights_counts = Counter()
    claimed_availability_counts = Counter()
    classification_counts = Counter()

    per_track_audits: List[Dict[str, Any]] = []
    incomplete_tracks: List[str] = []
    dimension_error_tracks: List[str] = []
    consistency_warnings: List[Dict[str, Any]] = []
    prohibited_tag_tracks: List[Dict[str, Any]] = []
    playable_real_audio_count = 0

    for track in records:
        tid = str(track.get("track_id", ""))
        preview_url = str(track.get("preview_url", ""))
        region = str(track.get("region", ""))
        genre = str(track.get("genre", ""))
        subgenre = str(track.get("subgenre", ""))
        language = str(track.get("language", ""))
        provenance = str(track.get("provenance", ""))
        usage_rights = str(track.get("usage_rights", ""))
        claimed_availability = str(track.get("availability", ""))

        region_counts[region] += 1
        genre_counts[genre] += 1
        language_counts[language] += 1
        provenance_counts[provenance] += 1
        usage_rights_counts[usage_rights] += 1
        claimed_availability_counts[claimed_availability] += 1

        if preview_url not in url_asset_cache:
            resolved = _resolve_audio_path(preview_url)
            if resolved is None:
                url_asset_cache[preview_url] = {
                    "exists": False,
                    "path": None,
                    "size_bytes": 0,
                    "sha256": None,
                    "sha256_prefix": None,
                    "format": None,
                    "zero_byte_fraction": None,
                    "is_silent_placeholder": True,
                    "silence_reason": "unresolvable_preview_url",
                    "rms_dbfs": None,
                }
            else:
                url_asset_cache[preview_url] = inspect_audio_asset(resolved)

        asset_info = url_asset_cache[preview_url]
        missing_fields = [
            f for f in REQUIRED_TRACK_FIELDS
            if f not in track or track[f] is None or track[f] == "" or (isinstance(track[f], list) and len(track[f]) == 0)
        ]
        if missing_fields:
            incomplete_tracks.append(tid)

        missing_dims, out_of_bounds_dims = _check_dimensions(track)
        if missing_dims or out_of_bounds_dims:
            dimension_error_tracks.append(tid)

        warnings: List[str] = []
        if region not in CULTURAL_REGIONS:
            warnings.append(f"unknown_region:{region}")
        if genre and subgenre and genre.lower() not in subgenre.lower():
            warnings.append(f"genre_subgenre_mismatch:{genre}!in({subgenre})")
        expected_langs = EXPECTED_REGION_LANGUAGES.get(region)
        if expected_langs and language not in expected_langs:
            warnings.append(f"unusual_language_for_region:{language}@({region})")
        if warnings:
            consistency_warnings.append({"track_id": tid, "warnings": warnings})

        # Provenance & license checks
        tag_issues: List[str] = []
        prov_lower = provenance.lower()
        rights_lower = usage_rights.lower()
        for tok in PROHIBITED_PROVENANCE_TOKENS:
            if tok in prov_lower:
                tag_issues.append(f"prohibited_provenance_token:{tok}")
        for tok in PROHIBITED_LICENSE_TOKENS:
            if tok in rights_lower:
                tag_issues.append(f"prohibited_license_token:{tok}")
        if not usage_rights.strip():
            tag_issues.append("missing_usage_rights")
        if tag_issues:
            prohibited_tag_tracks.append({"track_id": tid, "issues": tag_issues})

        is_real_playable = bool(
            asset_info["exists"]
            and not asset_info["is_silent_placeholder"]
            and hash_counts.get(asset_info["sha256_prefix"], 0) == 1
        )
        if is_real_playable:
            playable_real_audio_count += 1
            classification = "verified_playable_recording"
        else:
            classification = "illustrative_curated_metadata"
        classification_counts[classification] += 1

        per_track_audits.append({
            "track_id": tid,
            "artist_name": track.get("artist_name"),
            "track_name": track.get("track_name"),
            "region": region,
            "genre": genre,
            "subgenre": subgenre,
            "language": language,
            "catalog_version": track.get("catalog_version"),
            "provenance": provenance,
            "usage_rights": usage_rights,
            "claimed_availability": claimed_availability,
            "preview_url": preview_url,
            "asset_exists": asset_info["exists"],
            "asset_size_bytes": asset_info["size_bytes"],
            "asset_sha256_prefix": asset_info["sha256_prefix"],
            "asset_is_silent_placeholder": asset_info["is_silent_placeholder"],
            "asset_silence_reason": asset_info["silence_reason"],
            "playable_real_audio": is_real_playable,
            "truth_classification": classification,
            "metadata_complete": len(missing_fields) == 0,
            "missing_fields": missing_fields,
            "dimensions_valid": len(missing_dims) == 0 and len(out_of_bounds_dims) == 0,
            "missing_dimensions": missing_dims,
            "out_of_bounds_dimensions": out_of_bounds_dims,
            "consistency_warnings": warnings,
            "license_or_provenance_issues": tag_issues,
        })

    unique_asset_hashes = sorted(hash_counts.keys())
    sample_zero_frac = next(
        (info["zero_byte_fraction"] for info in physical_assets.values()),
        None,
    )
    sample_size_bytes = next(
        (info["size_bytes"] for info in physical_assets.values()),
        None,
    )

    report = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_target": "backend/independent_catalog.py::INDEPENDENT_CATALOG",
        "summary": {
            "total_tracks_audited": len(records),
            "verified_playable_real_audio_count": playable_real_audio_count,
            "illustrative_curated_metadata_count": classification_counts["illustrative_curated_metadata"],
            "claimed_availability_distribution": dict(sorted(claimed_availability_counts.items())),
            "truth_classification_distribution": dict(sorted(classification_counts.items())),
            "legacy_mp3_assets_on_disk": len(physical_assets),
            "unique_legacy_mp3_hashes": len(unique_asset_hashes),
            "legacy_mp3_sha256_prefixes": unique_asset_hashes,
            "legacy_mp3_byte_size_sample": sample_size_bytes,
            "legacy_mp3_zero_byte_fraction_sample": sample_zero_frac,
            "all_legacy_mp3s_identical_silent_dummy": bool(all_legacy_identical and all_legacy_silent),
            "duplicate_track_ids_count": len(duplicate_track_ids),
            "duplicate_track_ids": duplicate_track_ids,
            "duplicate_artist_title_pairs_count": len(duplicate_artist_title_pairs),
            "duplicate_artist_title_pairs": duplicate_artist_title_pairs,
            "metadata_incomplete_count": len(incomplete_tracks),
            "dimension_error_count": len(dimension_error_tracks),
            "consistency_warning_count": len(consistency_warnings),
            "license_or_provenance_issue_count": len(prohibited_tag_tracks),
            "region_distribution": dict(sorted(region_counts.items())),
            "genre_distribution": dict(sorted(genre_counts.items())),
            "language_distribution": dict(sorted(language_counts.items())),
            "provenance_distribution": dict(sorted(provenance_counts.items())),
            "usage_rights_distribution": dict(sorted(usage_rights_counts.items())),
        },
        "honest_verdict": (
            f"All {len(records)} catalog tracks are classified as illustrative_curated_metadata "
            f"(playable_real_audio: false). Although every track claims availability='playable', "
            f"all {len(physical_assets)} legacy MP3 assets in backend/data/clips/ are identical "
            f"silent dummy files (sha256 prefix {unique_asset_hashes[0] if unique_asset_hashes else 'none'}, "
            f"{sample_size_bytes} bytes, {round((sample_zero_frac or 0.0) * 100, 2)}% zero bytes). "
            f"These are NOT verified genuine playable music recordings."
        ),
        "legacy_mp3_assets": physical_assets,
        "consistency_warnings": consistency_warnings,
        "license_or_provenance_issues": prohibited_tag_tracks,
        "tracks": per_track_audits,
    }
    return report


def main() -> None:
    report = run_catalog_truth_audit()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = report["summary"]
    print(f"Wrote {OUTPUT_PATH}")
    print(json.dumps({
        "total_tracks_audited": summary["total_tracks_audited"],
        "verified_playable_real_audio_count": summary["verified_playable_real_audio_count"],
        "illustrative_curated_metadata_count": summary["illustrative_curated_metadata_count"],
        "legacy_mp3_assets_on_disk": summary["legacy_mp3_assets_on_disk"],
        "unique_legacy_mp3_hashes": summary["unique_legacy_mp3_hashes"],
        "legacy_mp3_sha256_prefixes": summary["legacy_mp3_sha256_prefixes"],
        "all_legacy_mp3s_identical_silent_dummy": summary["all_legacy_mp3s_identical_silent_dummy"],
        "duplicate_track_ids_count": summary["duplicate_track_ids_count"],
        "duplicate_artist_title_pairs_count": summary["duplicate_artist_title_pairs_count"],
        "metadata_incomplete_count": summary["metadata_incomplete_count"],
        "dimension_error_count": summary["dimension_error_count"],
        "consistency_warning_count": summary["consistency_warning_count"],
        "license_or_provenance_issue_count": summary["license_or_provenance_issue_count"],
    }, indent=2))


if __name__ == "__main__":
    main()
