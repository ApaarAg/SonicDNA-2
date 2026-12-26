"""
test_m9_audio_and_playback.py — M9 Audio Intelligence, Real Licensed Audio & Playback Tests.

Covers:
1. Pure-NumPy DSP feature extraction (`audio_feature_extractor.py`, zero scipy runtime, 24-bit WAV).
2. Honest 16D confidence & provenance (`dsp_measured_from_real_audio`, 0.0 for non-inferable).
3. Real licensed Internet Archive assessment clips (12 x 10.0s WAVs, -16 dBFS, zero clipping)
   and zero fabricated/stereotyped region labels (`region="unspecified"`).
4. Honest pair isolation audit across 6 real contrast pairs + 12 synthetic pairs
   (0 confounders + matching polarity required for `clean_isolation`).
5. Real playable catalog (24 x 15.0s WAVs, CC0/CC-BY only, zero -NC/-ND/Spotify).
6. Hardened `PlaybackService`: path traversal, SSRF (`127.0.0.1`, `169.254.169.254`,
   DNS-to-private), `javascript:`/`file:`/`data:` URI rejection, Spotify `i.scdn.co`/`spotify_uri`
   rejection, `"All Rights Reserved"`/`"CC BY NC"`/unallowlisted license fail-closed gates,
   unrecognized state fail-closed gate, legacy silent placeholder rejection (`cd0f7e9949f84e1f`),
   and error/recovery lifecycle.
"""

from __future__ import annotations

import ast
import json
import math
import socket
import wave
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pytest

from audio_feature_extractor import (
    FEATURE_PROVENANCE,
    NON_INFERABLE_FROM_AUDIO,
    extract_audio_features,
    extract_dsp_metrics,
    map_dsp_to_16d,
)
from catalog_pipeline import CatalogIngestionPipeline, JsonCatalogAdapter
from independent_catalog import CANONICAL_DIMENSIONS
from playback_service import (
    AVAILABILITY_STATES,
    LEGACY_SILENT_MP3_PREFIX,
    PlaybackService,
)
from real_assessment_audio import (
    REAL_ASSESSMENT_CATALOG_PATH,
    REAL_ASSESSMENT_DIR,
    REAL_CATALOG_PREVIEWS_DIR,
    REAL_MUSIC_CATALOG_PATH,
    REGION_PROVENANCE,
)

BACKEND_DIR = Path(__file__).resolve().parent


def _make_tone(freq_hz: float = 440.0, dur_sec: float = 4.0, sr: int = 22050) -> np.ndarray:
    t = np.arange(int(dur_sec * sr)) / sr
    sig = 0.25 * np.sin(2.0 * math.pi * freq_hz * t) + 0.1 * np.sin(2.0 * math.pi * 2.0 * freq_hz * t)
    return sig


def _make_click_track(bpm: float = 120.0, dur_sec: float = 6.0, sr: int = 22050) -> np.ndarray:
    n = int(dur_sec * sr)
    sig = np.zeros(n, dtype=np.float64)
    step = int(round((60.0 / bpm) * sr))
    burst_len = int(0.03 * sr)
    t_b = np.arange(burst_len) / sr
    burst = np.exp(-t_b * 85.0) * (0.6 * np.sin(2.0 * math.pi * 160.0 * t_b) + 0.25 * np.sin(2.0 * math.pi * 1200.0 * t_b))
    for pos in range(0, n - burst_len, step):
        sig[pos : pos + burst_len] += burst
    return sig


def _write_24bit_wav(path: Path, samples: np.ndarray, sr: int = 22050) -> None:
    ints = np.round(np.clip(samples, -1.0, 1.0) * 8388607.0).astype("<i4")
    raw_bytes = ints.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(sr)
        wf.writeframes(raw_bytes)


def test_audio_feature_extractor_has_no_scipy_dependency() -> None:
    src = (BACKEND_DIR / "audio_feature_extractor.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "scipy" not in imported


def test_dsp_extractor_distinguishes_harmonic_percussive_silence_and_24bit(tmp_path: Path) -> None:
    sr = 22050
    tone = _make_tone(440.0, dur_sec=4.0, sr=sr)
    clicks = _make_click_track(bpm=120.0, dur_sec=6.0, sr=sr)
    silence = np.zeros(sr * 2, dtype=np.float64)
    clipped = np.clip(_make_tone(440.0, dur_sec=2.0, sr=sr) * 10.0, -1.0, 1.0)

    tone_dsp = extract_dsp_metrics(tone, sr)
    click_dsp = extract_dsp_metrics(clicks, sr)
    silent_dsp = extract_dsp_metrics(silence, sr)
    clipped_dsp = extract_dsp_metrics(clipped, sr)

    assert tone_dsp["is_silent"] is False
    assert tone_dsp["is_clipped"] is False
    assert tone_dsp["harmonic_ratio"] > 0.65
    assert tone_dsp["percussive_ratio"] < 0.35

    assert click_dsp["is_silent"] is False
    assert abs(click_dsp["tempo_bpm"] - 120.0) <= 5.0
    assert click_dsp["beat_strength"] >= 0.45
    assert click_dsp["onset_density"] >= 1.5
    assert click_dsp["percussive_ratio"] > tone_dsp["percussive_ratio"]

    assert silent_dsp["is_silent"] is True
    assert clipped_dsp["is_clipped"] is True

    # 24-bit PCM WAV decoding check
    wav24 = tmp_path / "tone24.wav"
    _write_24bit_wav(wav24, tone, sr=sr)
    feats24 = extract_audio_features(wav24)
    assert feats24["dsp_metrics"]["is_silent"] is False
    assert feats24["dsp_metrics"]["harmonic_ratio"] > 0.65

    mapped_silent = map_dsp_to_16d(silent_dsp)
    assert all(c == 0.0 for c in mapped_silent["feature_confidence"].values())

    mapped_click = map_dsp_to_16d(click_dsp)
    assert mapped_click["feature_provenance"] == FEATURE_PROVENANCE
    assert set(mapped_click["dimensions"].keys()) == set(CANONICAL_DIMENSIONS)
    assert all(0.0 <= v <= 1.0 for v in mapped_click["dimensions"].values())

    conf = mapped_click["feature_confidence"]
    for dim in NON_INFERABLE_FROM_AUDIO:
        assert conf[dim] == 0.0
        assert mapped_click["dimensions"][dim] == 0.5
    for weak_dim in ("emotional_valence", "vocal_vs_instrumental", "novelty_tolerance"):
        assert 0.15 <= conf[weak_dim] <= 0.25
    for strong_dim in (
        "energy",
        "tempo_preference",
        "production_density",
        "rhythmic_complexity",
        "acoustic_vs_electronic",
        "atmospheric_preference",
        "melodic_complexity",
        "timbre",
        "instrumentation",
    ):
        assert 0.55 <= conf[strong_dim] <= 0.90


def test_real_assessment_wavs_and_catalog_integrity() -> None:
    assert REAL_ASSESSMENT_CATALOG_PATH.exists()
    catalog = json.loads(REAL_ASSESSMENT_CATALOG_PATH.read_text(encoding="utf-8"))

    assert catalog["clip_count"] >= 12
    assert catalog["real_pair_count"] >= 6
    assert catalog["synthetic_pair_audit_count"] == 12
    assert catalog["experiment_tier"] == "real_recording_comparison"
    assert catalog["human_perceptual_validation_status"] == "pending_real_listener_study"
    assert catalog["region_provenance"] == REGION_PROVENANCE

    clips = catalog["clips"]
    assert len(clips) >= 12
    seen_hashes = set()

    for clip in clips:
        wav_path = BACKEND_DIR / clip["file_path"]
        assert wav_path.exists(), f"Missing WAV: {wav_path}"
        assert wav_path.parent == REAL_ASSESSMENT_DIR

        feats = extract_audio_features(wav_path)
        dsp = feats["dsp_metrics"]
        assert abs(dsp["duration_sec"] - 10.0) <= 0.05
        assert dsp["sample_rate"] == 22050
        assert -16.5 <= dsp["rms_dbfs"] <= -15.5
        assert dsp["peak_dbfs"] <= -0.5
        assert dsp["is_silent"] is False
        assert dsp["is_clipped"] is False
        assert dsp["sha256"] == clip["sha256"]
        seen_hashes.add(dsp["sha256"])

        assert clip["region"] == "unspecified"
        assert clip["region_provenance"] == REGION_PROVENANCE

        lic = clip["license_id"].lower()
        assert lic in {"cc0-1.0", "pdm-1.0", "cc-by-3.0", "cc-by-4.0"}
        assert "-nc" not in lic and "-nd" not in lic
        assert "spotify" not in clip["source_url"].lower()
        assert clip["source_id"] == "internet_archive"
        assert clip["attribution"]
        assert clip["feature_provenance"] == FEATURE_PROVENANCE
        for dim in NON_INFERABLE_FROM_AUDIO:
            assert clip["feature_confidence"][dim] == 0.0

    assert len(seen_hashes) == len(clips)


def test_pair_isolation_audit_covers_real_and_synthetic_tiers_honestly() -> None:
    catalog = json.loads(REAL_ASSESSMENT_CATALOG_PATH.read_text(encoding="utf-8"))
    real_pairs = catalog["real_contrast_pairs"]
    synth_pairs = catalog["synthetic_contrast_pairs_audit"]
    summary = catalog["pair_isolation_summary"]

    assert len(real_pairs) >= 6
    assert len(synth_pairs) == 12

    required_keys = {
        "experiment_tier",
        "human_perceptual_validation_status",
        "loudness_diff_db",
        "tempo_diff_bpm",
        "centroid_diff_hz",
        "bandwidth_diff_hz",
        "onset_density_diff",
        "harmonic_ratio_diff",
        "intended_dimension",
        "intended_dimension_delta",
        "polarity_matches",
        "confounding_dimensions",
        "isolation_status",
    }

    for tier_key, pairs in (("real_recording_comparison", real_pairs), ("controlled_synthetic_experiment", synth_pairs)):
        tier_sum = summary[tier_key]
        assert (
            tier_sum["clean_isolation_count"]
            + tier_sum["confounded_count"]
            + tier_sum["weak_contrast_count"]
        ) == tier_sum["total_pairs"]

        for p in pairs:
            assert required_keys.issubset(p.keys())
            assert p["experiment_tier"] == tier_key
            assert p["human_perceptual_validation_status"] == "pending_real_listener_study"
            # Strict honesty rule: clean_isolation NEVER allowed if any confounder or polarity mismatch exists
            if p["isolation_status"] == "clean_isolation":
                assert p["confounding_count"] == 0
                assert p["confounding_dimensions"] == []
                assert p["intended_dimension_delta"] >= 0.12
                assert p["polarity_matches"] is True
            if p["confounding_count"] >= 1 or not p["polarity_matches"]:
                assert p["isolation_status"] != "clean_isolation"

    for p in real_pairs:
        assert p["loudness_diff_db"] <= 0.6

    # Synthetic pair 6 (melodic_simple_vs_complex) has a vocal_vs_instrumental confounder >= 0.20,
    # so it MUST NOT be labeled clean_isolation.
    synth_p6 = next(p for p in synth_pairs if p["pair_index"] == 6)
    assert "vocal_vs_instrumental" in synth_p6["confounding_dimensions"]
    assert synth_p6["isolation_status"] != "clean_isolation"

    # Directional sanity on real pairs
    clips_by_id = {c["asset_id"]: c for c in catalog["clips"]}
    assert clips_by_id["real_a02"]["dimensions"]["acoustic_vs_electronic"] > clips_by_id["real_a01"]["dimensions"]["acoustic_vs_electronic"]
    assert clips_by_id["real_a04"]["dimensions"]["production_density"] > clips_by_id["real_a03"]["dimensions"]["production_density"]
    assert clips_by_id["real_a05"]["dimensions"]["vocal_vs_instrumental"] > clips_by_id["real_a06"]["dimensions"]["vocal_vs_instrumental"]
    assert clips_by_id["real_a08"]["dimensions"]["energy"] > clips_by_id["real_a07"]["dimensions"]["energy"]
    assert clips_by_id["real_a10"]["dimensions"]["timbre"] > clips_by_id["real_a09"]["dimensions"]["timbre"]
    assert clips_by_id["real_a12"]["dimensions"]["rhythmic_complexity"] > clips_by_id["real_a11"]["dimensions"]["rhythmic_complexity"]


def test_real_music_catalog_previews_and_pipeline_acceptance() -> None:
    assert REAL_MUSIC_CATALOG_PATH.exists()
    catalog = json.loads(REAL_MUSIC_CATALOG_PATH.read_text(encoding="utf-8"))
    tracks = catalog["tracks"]

    assert 18 <= len(tracks) <= 30
    assert len(tracks) >= 20
    assert len({t["genre"] for t in tracks}) >= 6
    assert len({t["artist_name"] for t in tracks}) >= 6
    assert catalog["region_provenance"] == REGION_PROVENANCE

    seen_hashes = set()
    for t in tracks:
        wav_path = BACKEND_DIR / t["file_path"]
        assert wav_path.exists()
        assert wav_path.parent == REAL_CATALOG_PREVIEWS_DIR

        feats = extract_audio_features(wav_path)
        dsp = feats["dsp_metrics"]
        assert abs(dsp["duration_sec"] - 15.0) <= 0.05
        assert dsp["sample_rate"] == 22050
        assert -16.5 <= dsp["rms_dbfs"] <= -15.5
        assert dsp["peak_dbfs"] <= -0.5
        assert dsp["is_silent"] is False
        assert dsp["is_clipped"] is False
        seen_hashes.add(dsp["sha256"])

        assert t["region"] == "unspecified"
        assert t["region_provenance"] == REGION_PROVENANCE
        assert t["availability_state"] == "verified_playable"
        assert t["source_id"] == "internet_archive"
        assert t["license_id"] in {"CC0-1.0", "PDM-1.0", "CC-BY-3.0", "CC-BY-4.0"}
        assert t["attribution"]
        assert t["source_url"].startswith("https://archive.org/details/")
        assert t["source_audio_url"].startswith("https://archive.org/download/")

    assert len(seen_hashes) == len(tracks)

    pipeline = CatalogIngestionPipeline(catalog_version="3.0.0-real-ia", require_real_audio=False)
    res = pipeline.run(JsonCatalogAdapter(records=tracks, source_name="real_music_catalog"))
    assert len(res.quarantined_records) == 0
    assert len(res.accepted_records) == len(tracks)


def test_playback_service_resolves_real_catalog_all_states_and_rejects_silent_mp3s(tmp_path: Path) -> None:
    svc = PlaybackService(allowed_roots=[
        BACKEND_DIR / "data" / "real_catalog_previews",
        BACKEND_DIR / "data" / "real_assessment_audio",
        BACKEND_DIR / "data" / "assessment_audio",
        BACKEND_DIR / "data" / "clips",
        tmp_path,
    ])
    loaded = svc.load_catalog_file(REAL_MUSIC_CATALOG_PATH)
    assert loaded >= 20

    catalog = json.loads(REAL_MUSIC_CATALOG_PATH.read_text(encoding="utf-8"))
    for t in catalog["tracks"]:
        res = svc.resolve_by_id(t["track_id"])
        assert res.availability_state == "verified_playable"
        assert res.playable is True
        assert res.playback_url == t["playback_url"]
        assert res.mime_type == "audio/wav"
        assert res.license_id == t["license_id"]
        assert res.attribution == t["attribution"]
        assert res.source_id == "internet_archive"
        assert res.error_reason is None

    assert len(AVAILABILITY_STATES) == 6

    preview_only = svc.resolve_track({
        "track_id": "prev_1",
        "availability_state": "verified_preview_only",
        "playback_url": "/real-audio/real_cat_01.wav",
        "duration_sec": 15.0,
        "license_id": "CC0-1.0",
        "attribution": "Test CC0",
        "source_id": "internet_archive",
    })
    assert preview_only.availability_state == "verified_preview_only"
    assert preview_only.playable is True
    assert preview_only.is_preview is True

    meta_only = svc.resolve_track({
        "track_id": "meta_1",
        "availability_state": "metadata_only",
        "license_id": "CC-BY-4.0",
        "source_id": "musicbrainz",
    })
    assert meta_only.availability_state == "metadata_only"
    assert meta_only.playable is False
    assert meta_only.playback_url is None

    unavail = svc.resolve_track({
        "track_id": "unavail_1",
        "availability_state": "temporarily_unavailable",
        "license_id": "CC-BY-4.0",
        "source_id": "internet_archive",
    })
    assert unavail.availability_state == "temporarily_unavailable"
    assert unavail.playable is False
    assert unavail.playback_url is None

    unverified = svc.resolve_track({
        "track_id": "unver_1",
        "playback_url": "https://archive.org/download/foo/bar.mp3",
        "license_id": "",
        "source_id": "internet_archive",
    })
    assert unverified.availability_state == "rights_unverified"
    assert unverified.playable is False
    assert unverified.playback_url is None

    # Reject legacy silent dummy MP3s (cd0f7e9949f84e1f)
    legacy_res = svc.resolve_track({
        "track_id": "ind_001",
        "preview_url": "/audio/blues/blues_01.mp3",
        "license_id": "CC0-1.0",
        "source_id": "legacy_clips",
    })
    assert legacy_res.playable is False
    assert legacy_res.playback_url is None
    assert LEGACY_SILENT_MP3_PREFIX in (legacy_res.error_reason or "")

    # Reject zero-amplitude 16-bit and 24-bit WAV files
    silent_wav = tmp_path / "zero.wav"
    with wave.open(str(silent_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(22050)
        wf.writeframes(np.zeros(22050, dtype="<i2").tobytes())
    silent_wav_res = svc.resolve_track({
        "track_id": "silent_wav_1",
        "playback_url": str(silent_wav),
        "license_id": "CC0-1.0",
        "source_id": "test",
    })
    assert silent_wav_res.playable is False
    assert silent_wav_res.playback_url is None
    assert "silent_wav_rejected" in (silent_wav_res.error_reason or "")

    silent_wav24 = tmp_path / "zero24.wav"
    _write_24bit_wav(silent_wav24, np.zeros(22050, dtype=np.float64))
    silent_wav24_res = svc.resolve_track({
        "track_id": "silent_wav_24",
        "playback_url": str(silent_wav24),
        "license_id": "CC0-1.0",
        "source_id": "test",
    })
    assert silent_wav24_res.playable is False
    assert "silent_wav_rejected" in (silent_wav24_res.error_reason or "")

    # Playback error reporting & recovery lifecycle
    first_id = catalog["tracks"][0]["track_id"]
    err_res = svc.report_playback_error(first_id, "403_expired_signed_url")
    assert err_res.availability_state == "temporarily_unavailable"
    assert err_res.playable is False
    assert err_res.playback_url is None
    assert err_res.error_reason == "403_expired_signed_url"
    assert svc.resolve_by_id(first_id).availability_state == "temporarily_unavailable"

    rec_res = svc.recover_track(first_id)
    assert rec_res.availability_state == "verified_playable"
    assert rec_res.playable is True
    assert rec_res.error_reason is None


def test_playback_service_security_traversal_ssrf_xss_spotify_and_licenses(monkeypatch: pytest.MonkeyPatch) -> None:
    # Test BOTH verify_disk_assets=True and verify_disk_assets=False
    for verify_disk in (True, False):
        svc = PlaybackService(verify_disk_assets=verify_disk)

        # 1. Path traversal rejections
        for bad_path in (
            "/real-audio/../../etc/passwd",
            "/real-audio/%2e%2e/assessment_audio/clip_a01.wav",
            "/real-audio/%252e%252e/secrets.wav",
            "/real-audio/..\\..\\main.py",
            "/real-audio/real_cat_01.wav\x00.mp3",
            "C:\\Windows\\System32\\drivers\\etc\\hosts",
            "/etc/passwd",
        ):
            res = svc.resolve_track({
                "track_id": "trav",
                "playback_url": bad_path,
                "license_id": "CC0-1.0",
                "source_id": "internet_archive",
            })
            assert res.playable is False, bad_path
            assert res.playback_url is None, bad_path
            assert res.availability_state == "quarantined", bad_path

        # 2. Unsafe URL schemes (XSS / local file / ftp)
        for bad_url in (
            "javascript:alert(1)",
            "JAVASCRIPT:fetch('http://evil')",
            "data:audio/wav;base64,AAAA",
            "vbscript:msgbox(1)",
            "file:///etc/passwd",
            "ftp://example.com/track.mp3",
        ):
            res = svc.resolve_track({
                "track_id": "xss",
                "playback_url": bad_url,
                "license_id": "CC0-1.0",
                "source_id": "internet_archive",
            })
            assert res.playable is False, bad_url
            assert res.playback_url is None, bad_url
            assert res.availability_state == "quarantined", bad_url

        # 3. SSRF literal IPs & internal hostnames
        for ssrf_url in (
            "http://127.0.0.1:8080/track.mp3",
            "https://169.254.169.254/latest/meta-data/",
            "http://localhost/track.mp3",
            "http://10.0.0.5/audio.mp3",
            "http://192.168.1.1/audio.mp3",
            "http://[::1]/audio.mp3",
            "https://service.internal/audio.mp3",
            "https://printer.local/audio.mp3",
        ):
            res = svc.resolve_track({
                "track_id": "ssrf",
                "playback_url": ssrf_url,
                "license_id": "CC0-1.0",
                "source_id": "internet_archive",
            })
            assert res.playable is False, ssrf_url
            assert res.playback_url is None, ssrf_url
            assert res.availability_state == "quarantined", ssrf_url

    # 4. SSRF DNS rebinding / domain resolving to loopback
    def _fake_getaddrinfo(host: str, port: Any, *args: Any, **kwargs: Any) -> Any:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]

    monkeypatch.setattr(socket, "getaddrinfo", _fake_getaddrinfo)
    svc = PlaybackService(verify_disk_assets=False)
    dns_ssrf = svc.resolve_track({
        "track_id": "dns_ssrf",
        "playback_url": "https://rebind.example.com/track.mp3",
        "license_id": "CC0-1.0",
        "source_id": "internet_archive",
    })
    assert dns_ssrf.playable is False
    assert dns_ssrf.availability_state == "quarantined"
    assert "ssrf_blocked_resolved_ip" in (dns_ssrf.error_reason or "")

    # 5. Spotify rejection across URLs and metadata ID fields
    for sp_rec in (
        {"track_id": "s1", "playback_url": "https://i.scdn.co/image/123", "license_id": "CC0-1.0"},
        {"track_id": "s2", "playback_url": "https://p.scdn.co/mp3-preview/abc", "license_id": "CC0-1.0"},
        {"track_id": "s3", "playback_url": "https://open.spotify.com/track/xyz", "license_id": "CC0-1.0"},
        {"track_id": "s4", "playback_url": "/real-audio/real_cat_01.wav", "spotify_uri": "spotify:track:123", "license_id": "CC0-1.0"},
        {"track_id": "s5", "playback_url": "/real-audio/real_cat_01.wav", "spotify_id": "4uLU6hMCjMI75M1A2tKUQC", "license_id": "CC0-1.0"},
        {"track_id": "s6", "playback_url": "/real-audio/real_cat_01.wav", "source_url": "https://api.spotify.com/v1/tracks/1", "license_id": "CC0-1.0"},
    ):
        res = svc.resolve_track(sp_rec)
        assert res.playable is False, sp_rec
        assert res.playback_url is None, sp_rec
        assert res.availability_state == "quarantined", sp_rec

    # 6. License normalization, blocked licenses, allowlist, & unrecognized state fail-closed
    for bad_lic in ("All Rights Reserved", "CC BY NC", "CC-BY-NC-4.0", "CC BY-ND 3.0", "NonCommercial"):
        res = svc.resolve_track({
            "track_id": "bad_lic",
            "playback_url": "/real-audio/real_cat_01.wav",
            "license_id": bad_lic,
            "source_id": "internet_archive",
        })
        assert res.playable is False, bad_lic
        assert res.availability_state == "quarantined", bad_lic

    custom_lic = svc.resolve_track({
        "track_id": "custom_lic",
        "playback_url": "/real-audio/real_cat_01.wav",
        "license_id": "Proprietary Editorial Promo",
        "source_id": "label",
    })
    assert custom_lic.playable is False
    assert custom_lic.playback_url is None

    unlisted_lic = svc.resolve_track({
        "track_id": "unlisted_lic",
        "playback_url": "/real-audio/real_cat_01.wav",
        "license_id": "WTFPL",
        "source_id": "internet_archive",
    })
    assert unlisted_lic.playable is False
    assert unlisted_lic.availability_state == "rights_unverified"

    bad_state = svc.resolve_track({
        "track_id": "bad_state",
        "availability_state": "magic_playable_override",
        "playback_url": "/real-audio/real_cat_01.wav",
        "license_id": "CC0-1.0",
        "source_id": "internet_archive",
    })
    assert bad_state.playable is False
    assert bad_state.playback_url is None
    assert bad_state.availability_state == "quarantined"
