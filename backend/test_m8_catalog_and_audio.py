"""
test_m8_catalog_and_audio.py — M8 Wave 1 Verification Suite.

Tests:
1. Audio DSP validation on all 24 real WAV stems (`clip_a01.wav`..`clip_a24.wav`).
2. Contrast-group isolation audit across all 12 pairs.
3. Catalog truth audit across all 260 tracks & silent dummy MP3 detection (`cd0f7e9949f84e1f`).
4. Pluggable catalog ingestion pipeline quarantine gates (`-NC`, `-ND`, Spotify,
   missing license, incomplete schema, out-of-bounds 16D, duplicates, silent audio).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pytest

from audit_audio_intelligence import OUTPUT_PATH as AUDIO_REPORT_PATH
from audit_audio_intelligence import run_audio_validation
from audit_catalog_truth import OUTPUT_PATH as CATALOG_REPORT_PATH
from audit_catalog_truth import run_catalog_truth_audit
from catalog_pipeline import (
    CatalogIngestionPipeline,
    JsonCatalogAdapter,
    MusicBrainzCC0ContractAdapter,
)
from independent_catalog import CANONICAL_DIMENSIONS


def _valid_dims(base: float = 0.5) -> Dict[str, float]:
    return {dim: base for dim in CANONICAL_DIMENSIONS}


def _valid_record(
    track_id: str = "test_001",
    artist_name: str = "Echo Meridian",
    track_name: str = "Glass Harbor",
    license_tag: str = "CC0-1.0",
    provenance: str = "sonicdna_test_suite",
    preview_url: str = "",
    dims: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    return {
        "track_id": track_id,
        "artist_name": artist_name,
        "track_name": track_name,
        "album": "Test EP",
        "region": "global_english",
        "genre": "ambient",
        "subgenre": "ambient · synth",
        "language": "Instrumental",
        "mood_tags": ["calm", "focus"],
        "duration_sec": 210,
        "tempo_bpm": 92,
        "popularity": 40,
        "novelty_score": 0.65,
        "preview_url": preview_url,
        "provenance": provenance,
        "usage_rights": license_tag,
        "license": license_tag,
        "dimensions": _valid_dims() if dims is None else dims,
    }


def test_all_24_wavs_pass_real_dsp_bounds() -> None:
    report = run_audio_validation()
    summary = report["summary"]

    assert summary["total_wavs_expected"] == 24
    assert summary["total_wavs_analyzed"] == 24
    assert summary["missing_files"] == []
    assert summary["dsp_pass_count"] == 24
    assert summary["all_wavs_pass_dsp_bounds"] is True

    distinct = summary["distinctiveness"]
    assert distinct["unique_sha256_hashes"] == 24
    assert distinct["all_hashes_unique"] is True
    assert distinct["all_spectra_distinct"] is True
    assert distinct["min_normalized_dsp_distance"] > 0.05

    for clip in report["clips"]:
        assert abs(clip["duration_sec"] - 10.0) <= 0.05, clip["file"]
        assert -17.0 <= clip["rms_dbfs"] <= -15.0, clip["file"]
        assert clip["peak_dbfs"] <= -0.95, clip["file"]
        assert clip["dsp_checks"]["non_silent"] is True, clip["file"]
        assert clip["spectral_centroid_hz"] > 0.0
        assert clip["spectral_rolloff_85_hz"] >= clip["spectral_centroid_hz"] * 0.5
        band_sum = (
            clip["low_band_energy_ratio"]
            + clip["mid_band_energy_ratio"]
            + clip["high_band_energy_ratio"]
        )
        assert 0.90 <= band_sum <= 1.05, clip["file"]


def test_all_12_contrast_groups_audited() -> None:
    report = run_audio_validation()
    pairs = report["contrast_pairs"]
    summary = report["summary"]

    assert len(pairs) == 12
    assert summary["contrast_pairs_audited"] == 12
    assert (
        summary["clean_isolation_pair_count"]
        + summary["multi_dimension_confounding_pair_count"]
        + summary["insufficient_contrast_pair_count"]
    ) == 12

    for pair in pairs:
        assert pair["isolation_status"] in {
            "clean_isolation",
            "multi_dimension_confounding",
            "insufficient_contrast",
        }
        assert len(pair["all_dimension_deltas"]) == 16
        assert pair["delta_count"] if "delta_count" in pair else pair["dimensions_differing_count"] >= 0
        if pair["isolation_status"] == "clean_isolation":
            assert 1 <= pair["dimensions_differing_count"] <= 3
        elif pair["isolation_status"] == "multi_dimension_confounding":
            assert pair["dimensions_differing_count"] >= 4


def test_catalog_truth_audit_covers_260_and_flags_silent_mp3s() -> None:
    report = run_catalog_truth_audit()
    summary = report["summary"]

    assert summary["total_tracks_audited"] == 260
    assert len(report["tracks"]) == 260
    assert summary["verified_playable_real_audio_count"] == 0
    assert summary["illustrative_curated_metadata_count"] == 260
    assert summary["legacy_mp3_assets_on_disk"] == 16
    assert summary["unique_legacy_mp3_hashes"] == 1
    assert summary["legacy_mp3_sha256_prefixes"] == ["cd0f7e9949f84e1f"]
    assert summary["all_legacy_mp3s_identical_silent_dummy"] is True
    assert summary["legacy_mp3_zero_byte_fraction_sample"] > 0.98
    assert summary["duplicate_track_ids_count"] == 0
    assert summary["dimension_error_count"] == 0
    assert summary["metadata_incomplete_count"] == 0
    assert "illustrative_curated_metadata" in report["honest_verdict"]

    for track in report["tracks"]:
        assert track["playable_real_audio"] is False
        assert track["truth_classification"] == "illustrative_curated_metadata"
        assert track["asset_is_silent_placeholder"] is True
        assert track["asset_sha256_prefix"] == "cd0f7e9949f84e1f"


def test_pipeline_quarantines_bad_license_spotify_incomplete_and_duplicates() -> None:
    bad_dims = _valid_dims()
    bad_dims["energy"] = 1.4  # out of [0, 1]

    records = [
        _valid_record(track_id="ok_01", artist_name="Artist A", track_name="Song One"),
        _valid_record(track_id="nc_01", artist_name="Artist B", track_name="NC Song", license_tag="CC-BY-NC-4.0"),
        _valid_record(track_id="nd_01", artist_name="Artist C", track_name="ND Song", license_tag="CC-BY-ND-4.0"),
        _valid_record(track_id="sp_lic", artist_name="Artist D", track_name="Spotify Lic", license_tag="spotify_preview"),
        _valid_record(track_id="sp_prov", artist_name="Artist E", track_name="Spotify Prov", provenance="spotify_web_api"),
        _valid_record(track_id="no_lic", artist_name="Artist F", track_name="No License", license_tag=""),
        {**_valid_record(track_id="miss_f", artist_name="Artist G", track_name="Missing Genre"), "genre": ""},
        _valid_record(track_id="oob_d", artist_name="Artist H", track_name="OOB Dim", dims=bad_dims),
        _valid_record(track_id="ok_01", artist_name="Artist I", track_name="Dup ID"),
        _valid_record(track_id="dup_at", artist_name="  artist a ", track_name="SONG ONE"),
    ]

    pipeline = CatalogIngestionPipeline(catalog_version="2.1.0", require_real_audio=False)
    res = pipeline.run(JsonCatalogAdapter(records=records, source_name="unit_test_json"))

    assert len(res.accepted_records) == 1
    assert res.accepted_records[0]["track_id"] == "ok_01"
    assert res.accepted_records[0]["catalog_version"] == "2.1.0"
    assert len(res.accepted_records[0]["record_hash"]) == 16
    assert res.accepted_records[0]["playable_real_audio"] is False

    q_by_id = {q.track_id: q for q in res.quarantined_records}
    assert len(res.quarantined_records) == 9
    assert q_by_id["nc_01"].stage == "license_gate"
    assert q_by_id["nd_01"].stage == "license_gate"
    assert q_by_id["sp_lic"].stage == "license_gate"
    assert q_by_id["sp_prov"].stage == "license_gate"
    assert q_by_id["no_lic"].stage == "license_gate"
    assert q_by_id["miss_f"].stage == "schema_validator"
    assert q_by_id["oob_d"].stage == "schema_validator"
    assert q_by_id["dup_at"].stage == "duplicate_resolver"
    assert any(q.stage == "duplicate_resolver" and any("duplicate_track_id:ok_01" in r for r in q.reasons) for q in res.quarantined_records)


def test_pipeline_audio_verifier_distinguishes_silent_mp3_and_real_wav() -> None:
    real_wav = Path(__file__).resolve().parent / "data" / "assessment_audio" / "clip_a01.wav"
    records = [
        _valid_record(
            track_id="silent_mp3",
            artist_name="Dummy Artist",
            track_name="Silent Dummy",
            preview_url="/audio/blues/blues_01.mp3",
        ),
        _valid_record(
            track_id="real_wav",
            artist_name="Synth Artist",
            track_name="Real Stem",
            preview_url=str(real_wav),
        ),
    ]
    pipeline = CatalogIngestionPipeline(require_real_audio=True)
    res = pipeline.run(JsonCatalogAdapter(records=records))

    assert [r["track_id"] for r in res.accepted_records] == ["real_wav"]
    assert res.accepted_records[0]["playable_real_audio"] is True
    assert res.accepted_records[0]["audio_truth_classification"] == "verified_playable_recording"
    assert len(res.quarantined_records) == 1
    assert res.quarantined_records[0].track_id == "silent_mp3"
    assert res.quarantined_records[0].stage == "audio_verifier"


def test_musicbrainz_cc0_contract_adapter() -> None:
    adapter = MusicBrainzCC0ContractAdapter(
        core_records=[
            {
                "mbid": "abc-123",
                "title": "Nordic Rain",
                "artist_credit": "Soren Lind",
                "release_title": "Fjord Echoes",
                "length_ms": 245000,
                "region": "nordic",
                "genre": "ambient",
                "language": "Instrumental",
                "license": "CC0-1.0",
                "dimensions": _valid_dims(0.45),
                "scraped_html": "should_be_stripped",
            },
            {
                "mbid": "bad-nc",
                "title": "Restricted Track",
                "artist_credit": "Locked Artist",
                "region": "uk",
                "genre": "indie",
                "language": "English",
                "license": "CC-BY-NC-4.0",
                "dimensions": _valid_dims(0.5),
            },
        ]
    )
    assert adapter.scraping_enabled is False
    assert adapter.network_access_allowed is False

    pipeline = CatalogIngestionPipeline()
    res = pipeline.run(adapter)
    assert [r["track_id"] for r in res.accepted_records] == ["mb_abc-123"]
    assert "scraped_html" not in res.accepted_records[0]
    assert res.accepted_records[0]["duration_sec"] == 245.0
    assert len(res.quarantined_records) == 1
    assert res.quarantined_records[0].track_id == "mb_bad-nc"
    assert res.quarantined_records[0].stage == "license_gate"


@pytest.mark.parametrize("path", [CATALOG_REPORT_PATH, AUDIO_REPORT_PATH])
def test_generated_json_artifacts_exist_and_parse(path: Path) -> None:
    assert path.exists(), f"Missing generated audit report: {path}"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert "summary" in data
