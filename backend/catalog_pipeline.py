"""
catalog_pipeline.py — Pluggable Catalog Ingestion, Licensing Gate & Quarantine Pipeline (M8).

Provides:
- `CatalogSourceAdapter` (ABC)
- `JsonCatalogAdapter` (local JSON file or in-memory list)
- `MusicBrainzCC0ContractAdapter` (strictly CC0 core metadata contract; ZERO scraping,
  ZERO network calls)
- `CatalogIngestionPipeline` with sequential stages:
    1. provenance tagging
    2. license gate (quarantines `-NC`, `-ND`, `"spotify"`, and missing licenses)
    3. schema validator (required fields + 16D canonical feature bounds `[0.0, 1.0]`)
    4. duplicate resolver (deduplicates by `track_id` and normalized `(artist, title)`)
    5. audio availability verifier (non-silent check via `inspect_audio_asset`)
    6. versioning & deterministic content hashing
    7. failed-record quarantine (`quarantined_records`)
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import unquote

from audit_catalog_truth import CLIPS_DIR, inspect_audio_asset
from independent_catalog import CANONICAL_DIMENSIONS

PIPELINE_VERSION = "1.0.0"

REQUIRED_INGEST_FIELDS: Tuple[str, ...] = (
    "track_id",
    "artist_name",
    "track_name",
    "region",
    "genre",
    "language",
)

BLOCKED_LICENSE_SUBSTRINGS: Tuple[str, ...] = (
    "-nc",
    "-nd",
    "by-nc",
    "by-nd",
    "noncommercial",
    "noderivatives",
    "spotify",
)

BLOCKED_PROVENANCE_SUBSTRINGS: Tuple[str, ...] = (
    "spotify",
)

MUSICBRAINZ_CC0_ALLOWED_CORE_FIELDS: Set[str] = {
    "mbid",
    "recording_id",
    "title",
    "artist_credit",
    "artist_name",
    "release_title",
    "album",
    "length_ms",
    "duration_sec",
    "region",
    "genre",
    "subgenre",
    "language",
    "mood_tags",
    "tempo_bpm",
    "popularity",
    "novelty_score",
    "preview_url",
    "license",
    "usage_rights",
    "dimensions",
    "source_url",
}


@dataclass
class QuarantinedRecord:
    stage: str
    reasons: List[str]
    track_id: Optional[str]
    source_name: str
    record: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "reasons": list(self.reasons),
            "track_id": self.track_id,
            "source_name": self.source_name,
            "record": self.record,
        }


@dataclass
class PipelineResult:
    pipeline_version: str
    catalog_version: str
    source_name: str
    ingested_at_utc: str
    accepted_records: List[Dict[str, Any]] = field(default_factory=list)
    quarantined_records: List[QuarantinedRecord] = field(default_factory=list)
    stage_counts: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pipeline_version": self.pipeline_version,
            "catalog_version": self.catalog_version,
            "source_name": self.source_name,
            "ingested_at_utc": self.ingested_at_utc,
            "accepted_count": len(self.accepted_records),
            "quarantined_count": len(self.quarantined_records),
            "stage_counts": dict(self.stage_counts),
            "accepted_records": self.accepted_records,
            "quarantined_records": [q.to_dict() for q in self.quarantined_records],
        }


class CatalogSourceAdapter(ABC):
    """Abstract adapter interface for pluggable catalog sources."""

    source_name: str = "base_adapter"
    adapter_version: str = "1.0.0"

    @abstractmethod
    def fetch_records(self) -> List[Dict[str, Any]]:
        """Return raw catalog records from this source."""


class JsonCatalogAdapter(CatalogSourceAdapter):
    """Loads catalog records from a local JSON file or in-memory record list."""

    adapter_version = "1.0.0"

    def __init__(
        self,
        *,
        records: Optional[Sequence[Dict[str, Any]]] = None,
        json_path: Optional[Path] = None,
        source_name: str = "json_catalog_adapter",
    ) -> None:
        if records is None and json_path is None:
            raise ValueError("Provide either `records` or `json_path`.")
        self._records = [copy.deepcopy(r) for r in records] if records is not None else None
        self._json_path = Path(json_path) if json_path is not None else None
        self.source_name = source_name

    def fetch_records(self) -> List[Dict[str, Any]]:
        if self._records is not None:
            return [copy.deepcopy(r) for r in self._records]
        assert self._json_path is not None
        payload = json.loads(self._json_path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict) and isinstance(payload.get("tracks"), list):
            return payload["tracks"]
        raise ValueError(f"Unsupported JSON catalog format in {self._json_path}")


class MusicBrainzCC0ContractAdapter(CatalogSourceAdapter):
    """
    Contract-only adapter for MusicBrainz Core Data dumps licensed under CC0-1.0.

    STRICT POLICY:
    - Zero web scraping, zero automated HTTP requests.
    - Accepts only pre-obtained core metadata dictionaries conforming to CC0-1.0.
    - Strips non-contract fields and normalizes recording metadata into SonicDNA schema.
    """

    source_name = "musicbrainz_cc0_core"
    adapter_version = "1.0.0"
    scraping_enabled = False
    network_access_allowed = False

    def __init__(
        self,
        core_records: Sequence[Dict[str, Any]],
        *,
        dump_version: str = "cc0-core-contract-v1",
    ) -> None:
        self._core_records = [copy.deepcopy(r) for r in core_records]
        self.dump_version = dump_version

    def fetch_records(self) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        for raw in self._core_records:
            filtered = {k: v for k, v in raw.items() if k in MUSICBRAINZ_CC0_ALLOWED_CORE_FIELDS}
            rec_id = filtered.get("recording_id") or filtered.get("mbid")
            duration_sec = filtered.get("duration_sec")
            if duration_sec is None and filtered.get("length_ms") is not None:
                duration_sec = round(float(filtered["length_ms"]) / 1000.0, 2)

            license_val = filtered.get("license") or filtered.get("usage_rights") or ""
            normalized.append({
                "track_id": f"mb_{rec_id}" if rec_id else "",
                "artist_name": filtered.get("artist_name") or filtered.get("artist_credit") or "",
                "track_name": filtered.get("title") or "",
                "album": filtered.get("album") or filtered.get("release_title") or "Unknown Release",
                "region": filtered.get("region") or "",
                "genre": filtered.get("genre") or "",
                "subgenre": filtered.get("subgenre") or filtered.get("genre") or "",
                "language": filtered.get("language") or "",
                "mood_tags": filtered.get("mood_tags") or [],
                "duration_sec": duration_sec,
                "tempo_bpm": filtered.get("tempo_bpm"),
                "popularity": filtered.get("popularity"),
                "novelty_score": filtered.get("novelty_score"),
                "preview_url": filtered.get("preview_url") or "",
                "provenance": f"{self.source_name}:{self.dump_version}",
                "usage_rights": license_val,
                "license": license_val,
                "dimensions": filtered.get("dimensions"),
            })
        return normalized


class CatalogIngestionPipeline:
    """Deterministic multi-stage catalog ingestion pipeline with quarantine."""

    def __init__(
        self,
        *,
        catalog_version: str = "2.1.0",
        clips_dir: Optional[Path] = None,
        require_real_audio: bool = False,
    ) -> None:
        self.catalog_version = catalog_version
        self.clips_dir = Path(clips_dir) if clips_dir is not None else CLIPS_DIR
        self.require_real_audio = require_real_audio

    def _quarantine(
        self,
        result: PipelineResult,
        *,
        stage: str,
        reasons: List[str],
        record: Dict[str, Any],
        source_name: str,
    ) -> None:
        tid = record.get("track_id")
        result.quarantined_records.append(
            QuarantinedRecord(
                stage=stage,
                reasons=reasons,
                track_id=str(tid) if tid is not None else None,
                source_name=source_name,
                record=copy.deepcopy(record),
            )
        )
        key = f"quarantined_{stage}"
        result.stage_counts[key] = result.stage_counts.get(key, 0) + 1

    def _resolve_audio_path(self, preview_url: str) -> Optional[Path]:
        if not preview_url or not isinstance(preview_url, str):
            return None
        if preview_url.startswith("/audio/"):
            rel = unquote(preview_url[len("/audio/"):]).lstrip("/\\")
            return self.clips_dir / rel
        candidate = Path(preview_url)
        if candidate.is_absolute():
            return candidate
        return self.clips_dir / candidate

    def _stage_provenance(
        self,
        record: Dict[str, Any],
        adapter: CatalogSourceAdapter,
        ingested_at: str,
    ) -> Dict[str, Any]:
        tagged = copy.deepcopy(record)
        existing_prov = str(tagged.get("provenance") or "").strip()
        tagged["provenance"] = existing_prov or f"{adapter.source_name}:{adapter.adapter_version}"
        tagged["provenance_source"] = adapter.source_name
        tagged["provenance_adapter_version"] = adapter.adapter_version
        tagged["ingested_at_utc"] = ingested_at
        return tagged

    def _stage_license_gate(self, record: Dict[str, Any]) -> List[str]:
        issues: List[str] = []
        license_raw = str(record.get("license") or record.get("usage_rights") or "").strip()
        prov_raw = str(record.get("provenance") or "").strip()
        preview_raw = str(record.get("preview_url") or "").strip()

        if not license_raw:
            issues.append("missing_license")
        else:
            lic_lower = license_raw.lower()
            for tok in BLOCKED_LICENSE_SUBSTRINGS:
                if tok in lic_lower:
                    issues.append(f"blocked_license_token:{tok}")

        prov_lower = prov_raw.lower()
        for tok in BLOCKED_PROVENANCE_SUBSTRINGS:
            if tok in prov_lower:
                issues.append(f"blocked_provenance_token:{tok}")

        if "spotify" in preview_raw.lower() or "scdn.co" in preview_raw.lower():
            issues.append("blocked_spotify_audio_url")

        # Also catch any explicit spotify_uri / spotify_id fields
        for key in ("spotify_uri", "spotify_id", "spotify_url"):
            if record.get(key):
                issues.append(f"blocked_field:{key}")

        return issues

    def _stage_schema_validate(self, record: Dict[str, Any]) -> List[str]:
        issues: List[str] = []
        for field_name in REQUIRED_INGEST_FIELDS:
            val = record.get(field_name)
            if val is None or (isinstance(val, str) and not val.strip()):
                issues.append(f"missing_required_field:{field_name}")

        dims = record.get("dimensions")
        if not isinstance(dims, dict):
            issues.append("missing_or_invalid_dimensions_dict")
            return issues

        for dim in CANONICAL_DIMENSIONS:
            if dim not in dims:
                issues.append(f"missing_dimension:{dim}")
                continue
            val = dims[dim]
            if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
                issues.append(f"non_finite_dimension:{dim}")
            elif val < 0.0 or val > 1.0:
                issues.append(f"dimension_out_of_bounds:{dim}={val}")

        return issues

    def _stage_audio_verify(self, record: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        preview_url = str(record.get("preview_url") or "").strip()
        audio_path = self._resolve_audio_path(preview_url)
        if audio_path is None:
            record["audio_verified"] = False
            record["playable_real_audio"] = False
            record["audio_truth_classification"] = "illustrative_metadata_only"
            record["audio_verification_reason"] = "no_local_preview_url"
            return record, (["missing_audio_asset"] if self.require_real_audio else [])

        info = inspect_audio_asset(audio_path)
        is_playable = bool(info["exists"] and not info["is_silent_placeholder"])
        record["audio_verified"] = is_playable
        record["playable_real_audio"] = is_playable
        record["audio_sha256_prefix"] = info["sha256_prefix"]
        record["audio_truth_classification"] = (
            "verified_playable_recording" if is_playable else "illustrative_curated_metadata"
        )
        record["audio_verification_reason"] = info["silence_reason"]
        if not is_playable and self.require_real_audio:
            return record, [f"unplayable_audio:{info['silence_reason']}"]
        return record, []

    def _stage_version_and_hash(self, record: Dict[str, Any]) -> Dict[str, Any]:
        record["catalog_version"] = self.catalog_version
        record["pipeline_version"] = PIPELINE_VERSION
        canonical_payload = json.dumps(
            {
                "track_id": record.get("track_id"),
                "artist_name": record.get("artist_name"),
                "track_name": record.get("track_name"),
                "region": record.get("region"),
                "genre": record.get("genre"),
                "language": record.get("language"),
                "dimensions": record.get("dimensions"),
                "usage_rights": record.get("usage_rights") or record.get("license"),
                "provenance": record.get("provenance"),
            },
            sort_keys=True,
        )
        record["record_hash"] = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()[:16]
        return record

    def run(self, adapter: CatalogSourceAdapter) -> PipelineResult:
        ingested_at = datetime.now(timezone.utc).isoformat()
        raw_records = adapter.fetch_records()
        result = PipelineResult(
            pipeline_version=PIPELINE_VERSION,
            catalog_version=self.catalog_version,
            source_name=adapter.source_name,
            ingested_at_utc=ingested_at,
            stage_counts={"fetched": len(raw_records)},
        )

        seen_track_ids: Set[str] = set()
        seen_artist_titles: Set[Tuple[str, str]] = set()

        for raw in raw_records:
            # 1. Provenance tagging
            rec = self._stage_provenance(raw, adapter, ingested_at)

            # 2. License gate
            lic_issues = self._stage_license_gate(rec)
            if lic_issues:
                self._quarantine(
                    result,
                    stage="license_gate",
                    reasons=lic_issues,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue

            # 3. Schema validator
            schema_issues = self._stage_schema_validate(rec)
            if schema_issues:
                self._quarantine(
                    result,
                    stage="schema_validator",
                    reasons=schema_issues,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue

            # 4. Duplicate resolver
            tid = str(rec["track_id"]).strip()
            at_key = (
                str(rec["artist_name"]).strip().lower(),
                str(rec["track_name"]).strip().lower(),
            )
            dup_reasons: List[str] = []
            if tid in seen_track_ids:
                dup_reasons.append(f"duplicate_track_id:{tid}")
            if at_key in seen_artist_titles:
                dup_reasons.append(f"duplicate_artist_title:{at_key[0]}::{at_key[1]}")
            if dup_reasons:
                self._quarantine(
                    result,
                    stage="duplicate_resolver",
                    reasons=dup_reasons,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue
            seen_track_ids.add(tid)
            seen_artist_titles.add(at_key)

            # 5. Audio availability verifier
            rec, audio_issues = self._stage_audio_verify(rec)
            if audio_issues:
                self._quarantine(
                    result,
                    stage="audio_verifier",
                    reasons=audio_issues,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue

            # 6. Versioning & hash
            rec = self._stage_version_and_hash(rec)
            result.accepted_records.append(rec)

        result.stage_counts["accepted"] = len(result.accepted_records)
        result.stage_counts["quarantined_total"] = len(result.quarantined_records)
        return result
