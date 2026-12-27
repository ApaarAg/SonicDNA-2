"""
ingest_catalog.py — Multi-Source Compliant Catalog Ingestion CLI (M9).

Usage examples:
    python ingest_catalog.py --sources ia,mb --limit 10 --dry-run
    python ingest_catalog.py --sources json,ia,jamendo,mb,fma --seed-json seed.json --verify-audio --output data/real_music_catalog.json
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from catalog_pipeline import (
    AVAILABILITY_STATES,
    CatalogIngestionPipeline,
    CatalogSourceAdapter,
    FreeMusicArchiveStatusAdapter,
    InternetArchiveCatalogAdapter,
    JamendoCatalogAdapter,
    JsonCatalogAdapter,
    MusicBrainzEnrichmentAdapter,
    sanitize_url_secrets,
)
from real_catalog import DEFAULT_REAL_CATALOG_PATH, save_real_catalog

DEFAULT_CHECKPOINT_PATH = Path(__file__).resolve().parent / "data" / "real_catalog_checkpoint.json"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingest compliant, license-verified real music catalog records across multiple providers."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run full ingestion and verification without writing --output or checkpoint files.",
    )
    parser.add_argument(
        "--sources",
        default="ia,jamendo,mb,fma",
        help="Comma-separated source keys from {json,ia,jamendo,mb,fma}. Default: ia,jamendo,mb,fma",
    )
    parser.add_argument(
        "--seed-json",
        type=Path,
        default=None,
        help="Path to local seed JSON file when `json` is included in --sources.",
    )
    parser.add_argument(
        "--fma-vetted-json",
        type=Path,
        default=None,
        help="Optional pre-vetted CC0/CC-BY FMA local export JSON path.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum records to request per provider adapter (default: 20).",
    )
    parser.add_argument(
        "--ia-query",
        type=str,
        default=None,
        help="Optional custom Internet Archive search query.",
    )
    parser.add_argument(
        "--ia-identifiers",
        type=str,
        default=None,
        help="Optional comma-separated Internet Archive item identifiers.",
    )
    parser.add_argument(
        "--ia-max-pages",
        type=int,
        default=10,
        help="Maximum search result pages per Internet Archive query (default: 10).",
    )
    parser.add_argument(
        "--mb-query",
        type=str,
        default="tag:ambient OR tag:electronic OR tag:jazz",
        help="MusicBrainz recording search query.",
    )
    parser.add_argument(
        "--verify-audio",
        action="store_true",
        help="Perform live HTTP HEAD/Range probe on remote audio URLs.",
    )
    parser.add_argument(
        "--require-real-audio",
        action="store_true",
        help="Quarantine records without verified playable audio (e.g. metadata_only).",
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Enable incremental content-hash checkpoint comparison.",
    )
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=DEFAULT_CHECKPOINT_PATH,
        help="Checkpoint JSON path used when --incremental is set.",
    )
    parser.add_argument(
        "--jamendo-commercial-override",
        action="store_true",
        help="Explicit commercial license override for Jamendo (default False; free tier is NC).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_REAL_CATALOG_PATH,
        help=f"Output catalog JSON path (default: {DEFAULT_REAL_CATALOG_PATH}).",
    )
    return parser


def run_ingestion_from_args(
    args: argparse.Namespace,
    *,
    adapter_overrides: Optional[Dict[str, CatalogSourceAdapter]] = None,
) -> Dict[str, Any]:
    overrides = adapter_overrides or {}
    requested_sources = [s.strip().lower() for s in str(args.sources).split(",") if s.strip()]
    adapters: List[CatalogSourceAdapter] = []
    skipped_sources: Dict[str, Dict[str, Any]] = {}

    for src in requested_sources:
        if src in overrides:
            adapters.append(overrides[src])
            continue
        if src == "json":
            if args.seed_json is None:
                skipped_sources["json"] = {
                    "status": "skipped_no_seed_json",
                    "source_id": "json_catalog_adapter",
                    "fetched_count": 0,
                }
                continue
            adapters.append(JsonCatalogAdapter(json_path=args.seed_json))
        elif src == "ia":
            ia_idents = (
                [s.strip() for s in str(args.ia_identifiers).split(",") if s.strip()]
                if getattr(args, "ia_identifiers", None)
                else None
            )
            adapters.append(
                InternetArchiveCatalogAdapter(
                    query=args.ia_query,
                    identifiers=ia_idents,
                    limit=args.limit,
                    max_pages_per_query=getattr(args, "ia_max_pages", 10),
                )
            )
        elif src == "jamendo":
            adapters.append(
                JamendoCatalogAdapter(
                    limit=args.limit,
                    allow_commercial_override=bool(args.jamendo_commercial_override),
                )
            )
        elif src == "mb":
            adapters.append(
                MusicBrainzEnrichmentAdapter(
                    query=args.mb_query,
                    limit=args.limit,
                )
            )
        elif src == "fma":
            adapters.append(
                FreeMusicArchiveStatusAdapter(
                    vetted_export_path=args.fma_vetted_json,
                )
            )
        else:
            raise ValueError(f"Unknown catalog source key: {src!r} (expected json, ia, jamendo, mb, fma)")

    pipeline = CatalogIngestionPipeline(
        require_real_audio=bool(args.require_real_audio),
        verify_remote_audio=bool(args.verify_audio),
    )

    checkpoint_path = args.checkpoint if args.incremental else None
    result = pipeline.run_sources(
        adapters,
        checkpoint_path=checkpoint_path,
        incremental=bool(args.incremental),
        dry_run=bool(args.dry_run),
    )

    def _sanitize_obj(obj: Any, secrets: Sequence[str]) -> Any:
        if isinstance(obj, str):
            return sanitize_url_secrets(obj, secrets)
        if isinstance(obj, list):
            return [_sanitize_obj(v, secrets) for v in obj]
        if isinstance(obj, dict):
            return {k: _sanitize_obj(v, secrets) for k, v in obj.items()}
        return obj

    env_secret = os.environ.get("JAMENDO_CLIENT_ID", "").strip()
    extra_secrets = (env_secret,) if env_secret else ()
    merged_statuses = _sanitize_obj({**skipped_sources, **result.source_statuses}, extra_secrets)
    by_state = {st: 0 for st in AVAILABILITY_STATES}
    by_source: Counter[str] = Counter()
    for rec in result.accepted_records:
        st = str(rec.get("availability_state") or "metadata_only")
        by_state[st] = by_state.get(st, 0) + 1
        by_source[str(rec.get("source_id") or "unknown")] += 1

    quarantine_by_stage: Counter[str] = Counter()
    for q in result.quarantined_records:
        quarantine_by_stage[q.stage] += 1

    wrote_output = False
    if not args.dry_run:
        save_real_catalog(
            result.accepted_records,
            catalog_path=args.output,
            source_statuses=merged_statuses,
            quarantined_summary={
                "total": len(result.quarantined_records),
                "by_stage": dict(sorted(quarantine_by_stage.items())),
            },
        )
        wrote_output = True

    return {
        "pipeline_version": result.pipeline_version,
        "catalog_version": result.catalog_version,
        "ingested_at_utc": result.ingested_at_utc,
        "dry_run": bool(args.dry_run),
        "wrote_output": wrote_output,
        "output_path": str(args.output),
        "verify_audio": bool(args.verify_audio),
        "sources_requested": requested_sources,
        "source_statuses": merged_statuses,
        "stage_counts": result.stage_counts,
        "accepted_count": len(result.accepted_records),
        "quarantined_count": len(result.quarantined_records),
        "quarantined_by_stage": dict(sorted(quarantine_by_stage.items())),
        "by_availability_state": by_state,
        "by_source_id": dict(sorted(by_source.items())),
        "incremental_stats": result.incremental_stats,
    }


def run_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    adapter_overrides: Optional[Dict[str, CatalogSourceAdapter]] = None,
) -> Dict[str, Any]:
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    return run_ingestion_from_args(args, adapter_overrides=adapter_overrides)


def main() -> None:
    summary = run_cli()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
