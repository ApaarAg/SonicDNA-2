"""
test_m9_catalog_pipeline.py — M9 Multi-Source Catalog Ingestion & Provenance Suite.

Covers:
1. All 6 M9 availability states & strict license gating (-NC/-ND/Spotify/unverified).
2. InternetArchiveCatalogAdapter (mocked search + metadata, 429/5xx retry, cover & empty-file filtering).
3. JamendoCatalogAdapter (missing client ID -> clean [], pagination, Error 6/11 retry, NC/ND vs commercial override).
4. MusicBrainzEnrichmentAdapter (User-Agent enforcement, <=1 req/sec throttle, strictly metadata_only CC0).
5. FreeMusicArchiveStatusAdapter (deprecated_api_unavailable + optional pre-vetted local export).
6. Cross-provider dedup (track_id, normalized artist+title, mbid, isrc) with secondary_sources provenance,
   per-adapter failure isolation, and incremental sync checkpoints.
7. real_catalog.py validation, persistence, stats, and non-fabrication when JSON is absent.
8. ingest_catalog.py CLI (--dry-run vs write).
9. audit_m9_assets.py 6-class asset audit on repo assets and synthetic mixed catalogs.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest

from audit_m9_assets import M9_ASSET_CLASSES, _resolve_local_path, run_m9_asset_audit
from catalog_pipeline import (
    AVAILABILITY_STATES,
    PIPELINE_VERSION,
    CatalogIngestionPipeline,
    CatalogSourceAdapter,
    FreeMusicArchiveStatusAdapter,
    InternetArchiveCatalogAdapter,
    JamendoCatalogAdapter,
    JsonCatalogAdapter,
    MusicBrainzCC0ContractAdapter,
    MusicBrainzEnrichmentAdapter,
    PipelineReport,
    PipelineResult,
    QuarantinedRecord,
    default_remote_audio_verifier,
    validate_remote_url,
)
from independent_catalog import CANONICAL_DIMENSIONS
from ingest_catalog import run_cli
from real_catalog import (
    get_playable_real_tracks,
    get_real_catalog_stats,
    load_real_catalog,
    save_real_catalog,
    validate_real_catalog_record,
)


def _dims(val: float = 0.5) -> Dict[str, float]:
    return {d: val for d in CANONICAL_DIMENSIONS}


def test_preserved_m8_symbols_and_six_availability_states() -> None:
    assert isinstance(PIPELINE_VERSION, str) and PIPELINE_VERSION
    assert PipelineReport is PipelineResult
    assert len(AVAILABILITY_STATES) == 6
    assert set(AVAILABILITY_STATES) == {
        "verified_playable",
        "verified_preview_only",
        "metadata_only",
        "temporarily_unavailable",
        "rights_unverified",
        "quarantined",
    }
    assert QuarantinedRecord is not None
    assert MusicBrainzCC0ContractAdapter.scraping_enabled is False


def test_internet_archive_adapter_filters_retries_and_extracts_audio() -> None:
    attempts = {"search": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "advancedsearch.php" in url:
            attempts["search"] += 1
            if attempts["search"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0.01"}, json={"error": "rate_limit"})
            return httpx.Response(
                200,
                json={
                    "response": {
                        "docs": [
                            {"identifier": "cc0_ambient_01", "title": "Northern Drift"},
                            {"identifier": "nc_blocked_02", "title": "NC Album"},
                            {"identifier": "cover_song_03", "title": "Famous Song (Cover Version)"},
                            {"identifier": "empty_item_04", "title": "No Audio"},
                        ]
                    }
                },
            )
        if "/metadata/cc0_ambient_01" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": {
                        "identifier": "cc0_ambient_01",
                        "title": "Northern Drift",
                        "creator": "Klara Sol",
                        "licenseurl": "https://creativecommons.org/publicdomain/zero/1.0/",
                        "subject": ["ambient", "electronic"],
                        "language": "zxx",
                    },
                    "files": [
                        {"name": "cc0_ambient_01_meta.xml", "format": "Metadata", "size": "512"},
                        {"name": "silent_empty.mp3", "format": "VBR MP3", "size": "0"},
                        {"name": "northern_drift.wav", "format": "WAVE", "size": "8400000", "length": "120.0"},
                        {"name": "northern_drift.mp3", "format": "VBR MP3", "size": "1920000", "length": "120.5"},
                    ],
                },
            )
        if "/metadata/nc_blocked_02" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": {
                        "identifier": "nc_blocked_02",
                        "title": "NC Album",
                        "creator": "Artist NC",
                        "licenseurl": "https://creativecommons.org/licenses/by-nc/4.0/",
                    },
                    "files": [{"name": "track.mp3", "format": "VBR MP3", "size": "10000", "length": "60"}],
                },
            )
        if "/metadata/cover_song_03" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": {
                        "identifier": "cover_song_03",
                        "title": "Famous Song (Cover Version)",
                        "creator": "Cover Band",
                        "licenseurl": "https://creativecommons.org/licenses/by/4.0/",
                    },
                    "files": [{"name": "cover.mp3", "format": "VBR MP3", "size": "10000", "length": "90"}],
                },
            )
        if "/metadata/empty_item_04" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": {
                        "identifier": "empty_item_04",
                        "title": "No Audio",
                        "creator": "Nobody",
                        "licenseurl": "https://creativecommons.org/publicdomain/mark/1.0/",
                    },
                    "files": [{"name": "cover.png", "format": "PNG", "size": "4000"}],
                },
            )
        return httpx.Response(404)

    sleeps: List[float] = []
    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = InternetArchiveCatalogAdapter(
        limit=10,
        http_client=client,
        backoff_base_sec=0.01,
        sleep_fn=sleeps.append,
    )
    records = adapter.fetch_records()
    assert attempts["search"] == 2
    assert len(sleeps) == 1
    assert len(records) == 1
    rec = records[0]
    assert rec["track_id"] == "ia_cc0_ambient_01"
    assert rec["audio_url"] == "https://archive.org/download/cc0_ambient_01/northern_drift.mp3"
    assert rec["audio_format"] == "mp3"
    assert rec["duration_sec"] == 120.5
    assert rec["license_id"] == "CC0-1.0"
    assert rec["availability_state"] == "verified_playable"
    assert "Internet Archive: cc0_ambient_01" in rec["attribution"]
    assert adapter.last_status["skipped"]["bad_or_unverified_license"] == 1
    assert adapter.last_status["skipped"]["cover_song_filtered"] == 1
    assert adapter.last_status["skipped"]["no_playable_audio_files"] == 1


def test_jamendo_adapter_unconfigured_pagination_errors_and_licenses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JAMENDO_CLIENT_ID", raising=False)
    unconf = JamendoCatalogAdapter()
    assert unconf.fetch_records() == []
    assert unconf.last_status["status"] == "credentials_unconfigured"

    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        offset = int(request.url.params.get("offset", "0"))
        if calls["n"] == 1:
            return httpx.Response(200, json={"headers": {"code": 6, "error_message": "rate limit"}, "results": []})
        if offset == 0:
            return httpx.Response(
                200,
                json={
                    "headers": {"code": 0},
                    "results": [
                        {
                            "id": "101",
                            "name": "Clean CC-BY",
                            "artist_name": "Lina",
                            "duration": 180,
                            "license_ccurl": "http://creativecommons.org/licenses/by/4.0/",
                            "audiodownload_allowed": True,
                            "audiodownload": "https://cdn.jamendo.example/101.mp3",
                            "audio": "https://cdn.jamendo.example/101_stream.mp3",
                            "musicinfo": {"tags": {"genres": ["electronic"], "vartags": ["calm"]}},
                        },
                        {
                            "id": "102",
                            "name": "Free Tier NC",
                            "artist_name": "Bob",
                            "duration": 150,
                            "license_ccurl": "http://creativecommons.org/licenses/by-nc-nd/3.0/",
                            "audiodownload_allowed": True,
                            "audiodownload": "https://cdn.jamendo.example/102.mp3",
                        },
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "headers": {"code": 0},
                "results": [
                    {
                        "id": "103",
                        "name": "Clean CC0 Page 2",
                        "artist_name": "Mila",
                        "duration": 200,
                        "license_ccurl": "http://creativecommons.org/publicdomain/zero/1.0/",
                        "audiodownload_allowed": True,
                        "audiodownload": "https://cdn.jamendo.example/103.mp3",
                        "musicinfo": {"vocalinstrumental": "instrumental", "tags": {"genres": ["ambient"]}},
                    }
                ],
            },
        )

    sleeps: List[float] = []
    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = JamendoCatalogAdapter(
        client_id="demo_client_id",
        limit=3,
        page_size=2,
        http_client=client,
        backoff_base_sec=0.01,
        sleep_fn=sleeps.append,
    )
    rows = adapter.fetch_records()
    assert len(sleeps) == 1
    assert [r["track_id"] for r in rows] == ["jamendo_101", "jamendo_103"]
    assert rows[0]["license_id"] == "CC-BY-4.0"
    assert rows[1]["license_id"] == "CC0-1.0"
    assert adapter.last_status["skipped"]["license_rejected"] == 1

    # Explicit commercial override allows Jamendo NC track under commercial license flag
    calls2 = {"n": 0}

    def handler_override(request: httpx.Request) -> httpx.Response:
        calls2["n"] += 1
        return httpx.Response(
            200,
            json={
                "headers": {"code": 0},
                "results": [
                    {
                        "id": "102",
                        "name": "Commercial Licensed",
                        "artist_name": "Bob",
                        "duration": 150,
                        "license_ccurl": "http://creativecommons.org/licenses/by-nc/3.0/",
                        "audiodownload_allowed": True,
                        "audiodownload": "https://cdn.jamendo.example/102.mp3",
                    }
                ],
            },
        )

    override_adapter = JamendoCatalogAdapter(
        client_id="demo_client_id",
        limit=1,
        allow_commercial_override=True,
        http_client=httpx.Client(transport=httpx.MockTransport(handler_override)),
    )
    override_rows = override_adapter.fetch_records()
    assert len(override_rows) == 1
    assert override_rows[0]["commercial_override"] is True
    assert override_rows[0]["license_id"] == "JAMENDO-COMMERCIAL"


def test_musicbrainz_enrichment_throttle_user_agent_and_metadata_only() -> None:
    with pytest.raises(ValueError):
        MusicBrainzEnrichmentAdapter(user_agent="")
    with pytest.raises(ValueError):
        MusicBrainzEnrichmentAdapter(min_interval_sec=0.5)

    captured_ua: List[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_ua.append(request.headers.get("User-Agent", ""))
        offset = int(request.url.params.get("offset", "0"))
        if offset == 0:
            return httpx.Response(
                200,
                json={
                    "recordings": [
                        {
                            "id": "mbid-0001",
                            "title": "Glacier Echo",
                            "length": 215000,
                            "artist-credit": [{"name": "Nord Ensemble", "joinphrase": ""}],
                            "releases": [{"title": "Ice", "country": "IS"}],
                            "isrcs": ["ISRC12345678"],
                            "tags": [{"name": "ambient"}],
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"recordings": []})

    fake_now = {"t": 100.0}
    sleeps: List[float] = []

    def fake_clock() -> float:
        return fake_now["t"]

    def fake_sleep(dt: float) -> None:
        sleeps.append(dt)
        fake_now["t"] += dt

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = MusicBrainzEnrichmentAdapter(
        limit=2,
        min_interval_sec=1.1,
        http_client=client,
        clock_fn=fake_clock,
        sleep_fn=fake_sleep,
    )
    # Call fetch_records twice without advancing clock -> second call must throttle >= 1.1s
    rows = adapter.fetch_records()
    rows2 = adapter.fetch_records()
    assert len(rows) == 1
    assert len(rows2) == 1
    assert captured_ua and "SonicDNA" in captured_ua[0]
    assert sleeps and sleeps[0] >= 1.0
    rec = rows[0]
    assert rec["availability_state"] == "metadata_only"
    assert rec["playable_real_audio"] is False
    assert rec["audio_verified"] is False
    assert rec["license_id"] == "CC0-1.0"
    assert rec["isrc"] == "ISRC12345678"


def test_fma_status_adapter_default_and_vetted_export(tmp_path: Path) -> None:
    fma = FreeMusicArchiveStatusAdapter()
    assert fma.fetch_records() == []
    assert fma.last_status["status"] == "deprecated_api_unavailable"

    vetted_file = tmp_path / "fma_vetted.json"
    vetted_file.write_text(
        json.dumps([
            {
                "track_id": "fma_1",
                "artist_name": "Vetted Artist",
                "track_name": "Open Tune",
                "region": "global_english",
                "genre": "folk",
                "language": "English",
                "license": "CC-BY-4.0",
                "audio_url": "https://fma.example/open.mp3",
                "audio_verified": True,
                "dimensions": _dims(0.4),
            },
            {
                "track_id": "fma_nc",
                "artist_name": "NC Artist",
                "track_name": "NC Tune",
                "region": "global_english",
                "genre": "folk",
                "language": "English",
                "license": "CC-BY-NC-4.0",
                "dimensions": _dims(0.4),
            },
        ]),
        encoding="utf-8",
    )
    fma_vetted = FreeMusicArchiveStatusAdapter(vetted_export_path=vetted_file)
    res = CatalogIngestionPipeline().run(fma_vetted)
    assert [r["track_id"] for r in res.accepted_records] == ["fma_1"]
    assert len(res.quarantined_records) == 1
    assert res.quarantined_records[0].stage == "license_gate"


def test_multi_source_dedup_isolation_remote_verify_and_incremental(tmp_path: Path) -> None:
    class FailingAdapter(CatalogSourceAdapter):
        source_name = "broken_provider"

        def fetch_records(self) -> List[Dict[str, Any]]:
            raise RuntimeError("upstream timeout")

    # MusicBrainz metadata_only runs BEFORE IA playable, verifying playable promotion + secondary_sources!
    mb_seed = JsonCatalogAdapter(
        source_name="musicbrainz_enrichment",
        records=[
            {
                "track_id": "mb_rec_1",
                "mbid": "MBID-999",
                "isrc": "USXYZ2500001",
                "source_id": "musicbrainz_enrichment",
                "source_url": "https://musicbrainz.org/recording/MBID-999",
                "artist_name": "Klara Sol",
                "track_name": "Northern Drift",
                "region": "nordic",
                "genre": "ambient",
                "language": "Instrumental",
                "license": "CC0-1.0",
                "availability_state": "metadata_only",
                "dimensions": _dims(0.45),
            }
        ],
    )
    ia_seed = JsonCatalogAdapter(
        source_name="internet_archive",
        records=[
            {
                "track_id": "ia_northern_drift",
                "source_id": "internet_archive",
                "source_url": "https://archive.org/details/northern_drift",
                "artist_name": "  klara sol ",
                "track_name": "NORTHERN DRIFT",
                "region": "nordic",
                "genre": "ambient",
                "language": "Instrumental",
                "license": "CC0-1.0",
                "audio_url": "https://archive.org/download/northern_drift/track.mp3",
                "preview_url": "https://archive.org/download/northern_drift/track.mp3",
                "audio_verified": True,
                "file_size_bytes": 1024000,
                "dimensions": _dims(0.45),
            },
            {
                "track_id": "ia_down_track",
                "source_id": "internet_archive",
                "source_url": "https://archive.org/details/down_track",
                "artist_name": "Offline Band",
                "track_name": "Temporary Outage",
                "region": "uk",
                "genre": "indie",
                "language": "English",
                "license": "CC-BY-4.0",
                "audio_url": "https://archive.org/download/down_track/missing.mp3",
                "audio_verified": True,
                "file_size_bytes": 1024,
                "dimensions": _dims(0.5),
            },
            {
                "track_id": "bad_unverified",
                "source_id": "internet_archive",
                "artist_name": "Mystery",
                "track_name": "All Rights",
                "region": "uk",
                "genre": "indie",
                "language": "English",
                "license": "All Rights Reserved",
                "audio_url": "https://archive.org/download/bad/track.mp3",
                "dimensions": _dims(0.5),
            },
        ],
    )

    def mock_remote_probe(url: str) -> Dict[str, Any]:
        if "missing.mp3" in url:
            return {"reachable": False, "status_code": 404, "reason": "http_404"}
        return {"reachable": True, "status_code": 200, "reason": "ok"}

    checkpoint = tmp_path / "ckpt.json"
    pipeline = CatalogIngestionPipeline(
        verify_remote_audio=True,
        remote_audio_verifier=mock_remote_probe,
    )
    res = pipeline.run_sources(
        [FailingAdapter(), mb_seed, ia_seed],
        checkpoint_path=checkpoint,
        incremental=True,
        dry_run=False,
    )

    assert res.source_statuses["broken_provider"]["status"] == "failed"
    assert len(res.accepted_records) == 2
    by_id = {r["track_id"]: r for r in res.accepted_records}

    # Promoted from metadata_only to verified_playable while preserving MusicBrainz in secondary_sources
    promoted = by_id["mb_rec_1"]
    assert promoted["availability_state"] == "verified_playable"
    assert promoted["playable_real_audio"] is True
    assert promoted["source_id"] == "internet_archive"
    assert promoted["mbid"] == "MBID-999"
    assert promoted["isrc"] == "USXYZ2500001"
    assert len(promoted["secondary_sources"]) == 1
    assert promoted["secondary_sources"][0]["source_id"] == "musicbrainz_enrichment"

    # Down remote URL becomes temporarily_unavailable (NOT playable!)
    down = by_id["ia_down_track"]
    assert down["availability_state"] == "temporarily_unavailable"
    assert down["playable_real_audio"] is False

    # Bad license quarantined as rights_unverified
    assert any(
        q.track_id == "bad_unverified" and q.record["availability_state"] == "rights_unverified"
        for q in res.quarantined_records
    )

    # Second incremental run detects unchanged records
    assert checkpoint.exists()
    res2 = pipeline.run_sources([mb_seed, ia_seed], checkpoint_path=checkpoint, incremental=True)
    assert res2.incremental_stats["unchanged"] == 2
    assert res2.incremental_stats["new"] == 0


def test_real_catalog_non_fabrication_validation_and_cli(tmp_path: Path) -> None:
    missing_path = tmp_path / "does_not_exist.json"
    empty_loaded = load_real_catalog(missing_path)
    assert empty_loaded["exists"] is False
    assert empty_loaded["tracks"] == []
    assert get_playable_real_tracks(missing_path) == []
    stats_empty = get_real_catalog_stats(missing_path)
    assert stats_empty["total_records"] == 0
    assert stats_empty["playable_count"] == 0

    # Tampered NC/Spotify/unverified records must never enter playable tracks
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(
        json.dumps({
            "tracks": [
                {
                    "track_id": "ok_play",
                    "source_id": "internet_archive",
                    "provenance": "internet_archive:ok_play",
                    "attribution": "Artist - Song (CC0-1.0)",
                    "artist_name": "Artist",
                    "track_name": "Song",
                    "region": "global_english",
                    "genre": "ambient",
                    "language": "Instrumental",
                    "license": "CC0-1.0",
                    "license_id": "CC0-1.0",
                    "audio_url": "https://archive.org/download/ok_play/song.mp3",
                    "availability_state": "verified_playable",
                    "dimensions": _dims(0.5),
                },
                {
                    "track_id": "bad_nc",
                    "source_id": "jamendo",
                    "provenance": "jamendo:bad",
                    "attribution": "Bad - NC",
                    "artist_name": "Bad",
                    "track_name": "NC",
                    "region": "global_english",
                    "genre": "pop",
                    "language": "English",
                    "license": "CC-BY-NC-4.0",
                    "license_id": "CC-BY-NC-4.0",
                    "audio_url": "https://cdn.example/bad.mp3",
                    "availability_state": "verified_playable",
                    "dimensions": _dims(0.5),
                },
            ]
        }),
        encoding="utf-8",
    )
    loaded = load_real_catalog(tampered_path)
    assert len(loaded["tracks"]) == 1
    assert len(loaded["validation_errors"]) == 1
    playable = get_playable_real_tracks(tampered_path)
    assert [t["track_id"] for t in playable] == ["ok_play"]
    ok_valid, _, _ = validate_real_catalog_record(playable[0])
    assert ok_valid is True

    # CLI --dry-run does not write output; non-dry-run writes output
    seed_path = tmp_path / "seed.json"
    seed_path.write_text(
        json.dumps([
            {
                "track_id": "seed_01",
                "source_id": "internet_archive",
                "artist_name": "Seed Artist",
                "track_name": "Seed Track",
                "region": "global_english",
                "genre": "ambient",
                "language": "Instrumental",
                "license": "CC-BY-4.0",
                "audio_url": "https://archive.org/download/seed_01/seed.mp3",
                "audio_verified": True,
                "file_size_bytes": 50000,
                "dimensions": _dims(0.4),
            }
        ]),
        encoding="utf-8",
    )
    out_path = tmp_path / "real_music_catalog.json"
    dry_summary = run_cli([
        "--sources", "json,fma",
        "--seed-json", str(seed_path),
        "--output", str(out_path),
        "--dry-run",
    ])
    assert dry_summary["dry_run"] is True
    assert dry_summary["wrote_output"] is False
    assert not out_path.exists()
    assert dry_summary["accepted_count"] == 1
    assert dry_summary["source_statuses"]["fma"]["status"] == "deprecated_api_unavailable"

    write_summary = run_cli([
        "--sources", "json",
        "--seed-json", str(seed_path),
        "--output", str(out_path),
    ])
    assert write_summary["wrote_output"] is True
    assert out_path.exists()
    stats = get_real_catalog_stats(out_path)
    assert stats["total_records"] == 1
    assert stats["by_availability_state"]["verified_playable"] == 1
    assert stats["by_source_id"]["internet_archive"] == 1


def test_audit_m9_assets_classifies_all_six_classes(tmp_path: Path) -> None:
    # 1. Verify real repo baseline audit
    repo_audit = run_m9_asset_audit()
    counts = repo_audit["summary"]["counts_by_class"]
    assert set(counts.keys()) == set(M9_ASSET_CLASSES)
    assert counts["silent_or_invalid_placeholder"] == 16
    assert counts["illustrative_metadata"] == 260
    assert counts["original_synthesized_assessment_audio"] == 24

    # 2. Verify synthetic real catalogs cover remaining classes cleanly
    real_music_path = tmp_path / "real_music_catalog.json"
    save_real_catalog(
        [
            {
                "track_id": "real_01",
                "source_id": "internet_archive",
                "provenance": "internet_archive:real_01",
                "attribution": "A - B (CC0-1.0)",
                "artist_name": "A",
                "track_name": "B",
                "region": "global_english",
                "genre": "ambient",
                "language": "Instrumental",
                "license": "CC0-1.0",
                "license_id": "CC0-1.0",
                "audio_url": "https://archive.org/download/real_01/b.mp3",
                "audio_verified": True,
                "availability_state": "verified_playable",
                "dimensions": _dims(0.5),
            },
            {
                "track_id": "down_01",
                "source_id": "internet_archive",
                "provenance": "internet_archive:down_01",
                "attribution": "A - C (CC0-1.0)",
                "artist_name": "A",
                "track_name": "C",
                "region": "global_english",
                "genre": "ambient",
                "language": "Instrumental",
                "license": "CC0-1.0",
                "license_id": "CC0-1.0",
                "audio_url": "https://archive.org/download/down_01/c.mp3",
                "audio_verified": False,
                "availability_state": "temporarily_unavailable",
                "dimensions": _dims(0.5),
            },
        ],
        catalog_path=real_music_path,
    )
    # Also inject an unverified_licensing entry directly into JSON to test classification
    raw = json.loads(real_music_path.read_text(encoding="utf-8"))
    raw["tracks"].append({
        "track_id": "unver_01",
        "source_id": "unknown_src",
        "provenance": "unknown_src:1",
        "artist_name": "X",
        "track_name": "Y",
        "region": "uk",
        "genre": "indie",
        "language": "English",
        "license": "CC-BY-NC-4.0",
        "availability_state": "verified_playable",
        "dimensions": _dims(0.5),
    })
    real_music_path.write_text(json.dumps(raw), encoding="utf-8")

    synth_audit = run_m9_asset_audit(
        real_catalog_path=real_music_path,
        real_assessment_catalog_path=tmp_path / "missing_real_assess.json",
    )
    synth_counts = synth_audit["summary"]["counts_by_class"]
    assert synth_counts["verified_real_recording"] == 1
    assert synth_counts["unavailable_recording"] == 1
    assert synth_counts["unverified_licensing"] == 1
    assert synth_counts["original_synthesized_assessment_audio"] == 24
    assert synth_counts["illustrative_metadata"] == 260
    assert synth_counts["silent_or_invalid_placeholder"] == 16


def test_ssrf_blocking_dns_and_redirect_validation() -> None:
    for bad_url in (
        "http://127.0.0.1/track.mp3",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost:8080/track.mp3",
        "http://10.0.0.5/internal.mp3",
        "http://[::1]/loopback.mp3",
        "file:///etc/passwd",
        "ftp://example.com/file.mp3",
    ):
        ok, _ = validate_remote_url(bad_url, resolve_dns=False)
        assert ok is False, bad_url
        probe = default_remote_audio_verifier(bad_url)
        assert probe["reachable"] is False
        assert probe["reason"].startswith("ssrf_blocked:")

    # DNS resolution pointing to metadata/loopback IP must also be blocked
    probe_dns = default_remote_audio_verifier(
        "https://public.example/track.mp3",
        dns_resolver=lambda _host: ["169.254.169.254"],
    )
    assert probe_dns["reachable"] is False
    assert "blocked_resolved_ip" in probe_dns["reason"]

    # Redirect from public host to 127.0.0.1 must be blocked without following
    seen_urls: List[str] = []

    def redir_handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if "public.example" in str(request.url):
            return httpx.Response(302, headers={"Location": "http://127.0.0.1/secret"})
        return httpx.Response(200)

    mock_client = httpx.Client(transport=httpx.MockTransport(redir_handler), follow_redirects=False)
    redir_probe = default_remote_audio_verifier(
        "https://public.example/track.mp3",
        http_client=mock_client,
        dns_resolver=lambda _host: ["93.184.216.34"],
    )
    assert redir_probe["reachable"] is False
    assert "ssrf_blocked_redirect" in redir_probe["reason"]
    assert len(seen_urls) == 1

    # Pipeline quarantines SSRF / non-HTTP URLs even when require_real_audio=False
    res = CatalogIngestionPipeline(require_real_audio=False).run(
        JsonCatalogAdapter(
            records=[
                {
                    "track_id": "ssrf_loop",
                    "artist_name": "Attacker",
                    "track_name": "Loopback",
                    "region": "global_english",
                    "genre": "ambient",
                    "language": "Instrumental",
                    "license": "CC0-1.0",
                    "audio_url": "http://127.0.0.1:8000/admin",
                    "audio_verified": True,
                    "dimensions": _dims(0.5),
                },
                {
                    "track_id": "ssrf_meta",
                    "artist_name": "Attacker",
                    "track_name": "Metadata",
                    "region": "global_english",
                    "genre": "ambient",
                    "language": "Instrumental",
                    "license": "CC0-1.0",
                    "audio_url": "http://169.254.169.254/latest/meta-data/",
                    "audio_verified": True,
                    "dimensions": _dims(0.5),
                },
            ]
        )
    )
    assert res.accepted_records == []
    assert len(res.quarantined_records) == 2
    assert all(q.stage == "audio_verifier" for q in res.quarantined_records)


def test_jamendo_client_id_redaction_and_commercial_override_persistence(tmp_path: Path) -> None:
    secret = "jamendo_super_secret_987654"

    def err_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, request=request, json={"error": "forbidden"})

    bad_jamendo = JamendoCatalogAdapter(
        client_id=secret,
        http_client=httpx.Client(transport=httpx.MockTransport(err_handler), follow_redirects=False),
        backoff_base_sec=0.01,
    )
    ckpt = tmp_path / "ckpt.json"
    out_path = tmp_path / "out.json"
    res = CatalogIngestionPipeline().run_sources([bad_jamendo], checkpoint_path=ckpt, incremental=True)
    status_err = res.source_statuses["jamendo"]["error"]
    assert res.source_statuses["jamendo"]["status"] == "failed"
    assert secret not in status_err
    assert "client_id=[REDACTED]" in status_err or "[REDACTED]" in status_err
    assert secret not in ckpt.read_text(encoding="utf-8")

    cli_summary = run_cli(
        ["--sources", "jamendo", "--output", str(out_path), "--dry-run"],
        adapter_overrides={"jamendo": bad_jamendo},
    )
    assert secret not in json.dumps(cli_summary)

    # Commercial override with NC free-tier URL must validate & persist cleanly in real_catalog.py
    def ok_override_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "headers": {"code": 0},
                "results": [
                    {
                        "id": "555",
                        "name": "Licensed Track",
                        "artist_name": "Studio Artist",
                        "duration": 180,
                        "license_ccurl": "http://creativecommons.org/licenses/by-nc/3.0/",
                        "audiodownload_allowed": True,
                        "audiodownload": "https://cdn.jamendo.example/555.mp3",
                    }
                ],
            },
        )

    override_adapter = JamendoCatalogAdapter(
        client_id=secret,
        limit=1,
        allow_commercial_override=True,
        http_client=httpx.Client(transport=httpx.MockTransport(ok_override_handler), follow_redirects=False),
    )
    pipe_res = CatalogIngestionPipeline().run(override_adapter)
    assert len(pipe_res.accepted_records) == 1
    rec = pipe_res.accepted_records[0]
    assert rec["license_id"] == "JAMENDO-COMMERCIAL"
    assert rec["original_license_url"] == "http://creativecommons.org/licenses/by-nc/3.0/"
    save_real_catalog(pipe_res.accepted_records, catalog_path=out_path)
    playable = get_playable_real_tracks(out_path)
    assert [t["track_id"] for t in playable] == ["jamendo_555"]


def test_path_traversal_license_edge_cases_and_zero_byte_rejection(tmp_path: Path) -> None:
    # 1. Path traversal confinement in pipeline and audit_m9_assets
    assert _resolve_local_path("/audio/../../etc/passwd", clips_dir=tmp_path, backend_dir=tmp_path) is None
    assert _resolve_local_path("../../secret.wav", clips_dir=tmp_path, backend_dir=tmp_path) is None

    records = [
        {
            "track_id": "trav_1",
            "artist_name": "A",
            "track_name": "T1",
            "region": "global_english",
            "genre": "ambient",
            "language": "Instrumental",
            "license": "CC0-1.0",
            "preview_url": "/audio/../../etc/passwd",
            "dimensions": _dims(0.5),
        },
        {
            "track_id": "trav_2",
            "artist_name": "A",
            "track_name": "T2",
            "region": "global_english",
            "genre": "ambient",
            "language": "Instrumental",
            "license": "CC0-1.0",
            "preview_url": "../../secret.wav",
            "dimensions": _dims(0.5),
        },
        {
            "track_id": "lic_spaced_nc",
            "artist_name": "A",
            "track_name": "T3",
            "region": "global_english",
            "genre": "ambient",
            "language": "Instrumental",
            "license": "CC BY NC 4.0",
            "dimensions": _dims(0.5),
        },
        {
            "track_id": "lic_noncomm",
            "artist_name": "A",
            "track_name": "T4",
            "region": "global_english",
            "genre": "ambient",
            "language": "Instrumental",
            "license": "non-commercial",
            "dimensions": _dims(0.5),
        },
        {
            "track_id": "lic_nod_url",
            "artist_name": "A",
            "track_name": "T5",
            "region": "global_english",
            "genre": "ambient",
            "language": "Instrumental",
            "license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by-nd/4.0/",
            "dimensions": _dims(0.5),
        },
        {
            "track_id": "zero_byte",
            "artist_name": "A",
            "track_name": "T6",
            "region": "global_english",
            "genre": "ambient",
            "language": "Instrumental",
            "license": "CC0-1.0",
            "audio_url": "https://archive.org/download/item/empty.mp3",
            "audio_verified": True,
            "file_size_bytes": 0,
            "dimensions": _dims(0.5),
        },
    ]

    res = CatalogIngestionPipeline(clips_dir=tmp_path, require_real_audio=False).run(
        JsonCatalogAdapter(records=records)
    )
    assert res.accepted_records == []
    q_by_id = {q.track_id: q for q in res.quarantined_records}
    assert q_by_id["trav_1"].stage == "audio_verifier"
    assert q_by_id["trav_2"].stage == "audio_verifier"
    assert q_by_id["lic_spaced_nc"].stage == "license_gate"
    assert q_by_id["lic_noncomm"].stage == "license_gate"
    assert q_by_id["lic_nod_url"].stage == "license_gate"
    assert q_by_id["zero_byte"].stage == "audio_verifier"
    assert "zero_byte_audio_file" in q_by_id["zero_byte"].reasons

    # real_catalog validator also rejects zero-byte and spaced CC BY NC
    ok_zero, reasons_zero, _ = validate_real_catalog_record(
        {
            "track_id": "z",
            "source_id": "internet_archive",
            "provenance": "ia:z",
            "attribution": "A - Z (CC0-1.0)",
            "artist_name": "A",
            "track_name": "Z",
            "region": "global_english",
            "genre": "ambient",
            "language": "Instrumental",
            "license": "CC0-1.0",
            "license_id": "CC0-1.0",
            "audio_url": "https://archive.org/download/z/z.mp3",
            "availability_state": "verified_playable",
            "file_size_bytes": 0,
            "dimensions": _dims(0.5),
        }
    )
    assert ok_zero is False
    assert "zero_byte_audio_file" in reasons_zero
