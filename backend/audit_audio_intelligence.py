"""
audit_audio_intelligence.py — Real Audio DSP & Contrast-Pair Validation (M8).

Directly analyzes ALL 24 lossless WAV stems (`backend/data/assessment_audio/clip_a01.wav`
.. `clip_a24.wav`) using `wave` + `numpy` + `scipy`:
- RMS dBFS, true sample peak dBFS, crest factor, duration (s), SHA-256 prefix
- Spectral centroid (Hz), spectral rolloff 85% (Hz), zero-crossing rate
- Onset / rhythmic transient density (events/sec via scipy.signal.find_peaks)
- Low (20-250 Hz), Mid (250-2500 Hz), High (2500-Nyquist Hz) band energy ratios
- Spectral distinctiveness verification across all 24 stems
- Audit of ALL 12 contrast pairs (`clip_a01` vs `clip_a02`, ..., `clip_a23` vs `clip_a24`):
  counts how many of the 16 metadata dimensions differ by >= 0.25, flagging clean
  isolation (1-3 dimensions) vs multi-dimension confounding (>= 4 dimensions).

Outputs: `docs/product/m8_audio_validation.json`
"""

from __future__ import annotations

import hashlib
import json
import math
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.signal import find_peaks, get_window

from assessment_audio import (
    AUDIO_DIR,
    CLIP_SPECS,
    DIMENSION_NAMES,
    DURATION_SEC,
    MAX_PEAK_DBFS,
    VERIFY_RMS_MAX_DBFS,
    VERIFY_RMS_MIN_DBFS,
)

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
OUTPUT_PATH = REPO_ROOT / "docs" / "product" / "m8_audio_validation.json"

CONTRAST_DIFF_THRESHOLD = 0.25


def _load_wav(path: Path) -> Tuple[np.ndarray, int, int, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0

    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)

    return data, sr, channels, sampwidth


def analyze_wav_file(path: Path) -> Dict[str, Any]:
    """Compute real time-domain, spectral, and rhythmic DSP metrics for a WAV stem."""
    raw_bytes = path.read_bytes()
    sha256_prefix = hashlib.sha256(raw_bytes).hexdigest()[:16]
    samples, sr, channels, sampwidth = _load_wav(path)
    duration_sec = float(samples.size / sr) if sr > 0 else 0.0

    # Time-domain level metrics
    rms = float(np.sqrt(np.mean(samples ** 2))) if samples.size else 0.0
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    rms_dbfs = 20.0 * math.log10(rms) if rms > 1e-12 else -120.0
    peak_dbfs = 20.0 * math.log10(peak) if peak > 1e-12 else -120.0
    crest_factor_db = peak_dbfs - rms_dbfs

    # Zero-crossing rate
    if samples.size > 1:
        signs = np.signbit(samples)
        zcr = float(np.mean(signs[1:] != signs[:-1]))
    else:
        zcr = 0.0

    # Spectral metrics via Hann-windowed magnitude power spectrum
    window = get_window("hann", samples.size) if samples.size else np.array([1.0])
    spectrum = np.abs(np.fft.rfft(samples * window))
    power = spectrum ** 2
    freqs = np.fft.rfftfreq(samples.size, d=1.0 / sr)
    total_power = float(np.sum(power)) + 1e-18

    spectral_centroid_hz = float(np.sum(freqs * power) / total_power)
    cumulative_power = np.cumsum(power) / total_power
    rolloff_idx = int(np.searchsorted(cumulative_power, 0.85))
    rolloff_idx = min(rolloff_idx, freqs.size - 1)
    spectral_rolloff_hz = float(freqs[rolloff_idx])

    # Band energy ratios
    low_mask = (freqs >= 20.0) & (freqs < 250.0)
    mid_mask = (freqs >= 250.0) & (freqs < 2500.0)
    high_mask = freqs >= 2500.0
    low_ratio = float(np.sum(power[low_mask]) / total_power)
    mid_ratio = float(np.sum(power[mid_mask]) / total_power)
    high_ratio = float(np.sum(power[high_mask]) / total_power)

    # Onset / rhythmic density via short-time RMS positive flux + scipy.signal.find_peaks
    hop = max(1, int(sr * 0.02))  # 20 ms hop
    frame_len = max(hop, int(sr * 0.04))  # 40 ms frame
    n_frames = max(0, (samples.size - frame_len) // hop + 1)
    if n_frames > 3:
        frame_rms = np.array([
            math.sqrt(float(np.mean(samples[i * hop : i * hop + frame_len] ** 2)))
            for i in range(n_frames)
        ])
        flux = np.maximum(0.0, np.diff(frame_rms, prepend=frame_rms[0]))
        flux_std = float(np.std(flux))
        flux_mean = float(np.mean(flux))
        prominence = max(1e-4, flux_mean + 0.8 * flux_std)
        min_distance = max(1, int(0.12 / 0.02))  # >= 120 ms between onsets
        peaks, _ = find_peaks(flux, prominence=prominence, distance=min_distance)
        onset_count = int(peaks.size)
        onset_density = float(onset_count / duration_sec) if duration_sec > 0 else 0.0
    else:
        onset_count = 0
        onset_density = 0.0

    dsp_checks = {
        "duration_ok": abs(duration_sec - DURATION_SEC) <= 0.05,
        "rms_ok": VERIFY_RMS_MIN_DBFS <= rms_dbfs <= VERIFY_RMS_MAX_DBFS,
        "peak_ok": peak_dbfs <= MAX_PEAK_DBFS + 0.05,
        "non_silent": rms_dbfs > -60.0 and peak_dbfs > -40.0,
    }

    return {
        "file": path.name,
        "asset_id": path.stem,
        "size_bytes": len(raw_bytes),
        "sha256_prefix": sha256_prefix,
        "sample_rate_hz": sr,
        "channels": channels,
        "sample_width_bytes": sampwidth,
        "duration_sec": round(duration_sec, 4),
        "rms_dbfs": round(rms_dbfs, 3),
        "peak_dbfs": round(peak_dbfs, 3),
        "crest_factor_db": round(crest_factor_db, 3),
        "spectral_centroid_hz": round(spectral_centroid_hz, 2),
        "spectral_rolloff_85_hz": round(spectral_rolloff_hz, 2),
        "zero_crossing_rate": round(zcr, 5),
        "onset_count": onset_count,
        "onset_density_per_sec": round(onset_density, 3),
        "low_band_energy_ratio": round(low_ratio, 4),
        "mid_band_energy_ratio": round(mid_ratio, 4),
        "high_band_energy_ratio": round(high_ratio, 4),
        "dsp_checks": dsp_checks,
        "dsp_pass": all(dsp_checks.values()),
    }


def _compute_distinctiveness(clip_metrics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify all 24 WAVs have distinct SHA-256 hashes and distinct DSP feature signatures."""
    hashes = [m["sha256_prefix"] for m in clip_metrics]
    unique_hashes = len(set(hashes))

    raw_mat = np.array([
        [
            m["spectral_centroid_hz"],
            m["spectral_rolloff_85_hz"],
            m["zero_crossing_rate"],
            m["onset_density_per_sec"],
            m["low_band_energy_ratio"],
            m["mid_band_energy_ratio"],
            m["high_band_energy_ratio"],
            m["crest_factor_db"],
        ]
        for m in clip_metrics
    ], dtype=np.float64)

    stds = np.std(raw_mat, axis=0)
    stds[stds < 1e-12] = 1.0
    norm_mat = (raw_mat - np.mean(raw_mat, axis=0)) / stds

    n = len(clip_metrics)
    min_dist = float("inf")
    closest_pair: Tuple[str, str] = ("", "")
    for i in range(n):
        for j in range(i + 1, n):
            d = float(np.linalg.norm(norm_mat[i] - norm_mat[j]))
            if d < min_dist:
                min_dist = d
                closest_pair = (clip_metrics[i]["asset_id"], clip_metrics[j]["asset_id"])

    return {
        "total_clips": n,
        "unique_sha256_hashes": unique_hashes,
        "all_hashes_unique": unique_hashes == n,
        "min_normalized_dsp_distance": round(min_dist, 4) if n > 1 else 0.0,
        "closest_dsp_pair": list(closest_pair),
        "all_spectra_distinct": (unique_hashes == n) and (min_dist > 0.05),
    }


def _audit_contrast_pairs(metrics_by_id: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    spec_by_id = {spec.asset_id: spec for spec in CLIP_SPECS}
    pairs_report: List[Dict[str, Any]] = []

    for idx in range(1, 25, 2):
        id_a = f"clip_a{idx:02d}"
        id_b = f"clip_a{idx + 1:02d}"
        spec_a = spec_by_id.get(id_a)
        spec_b = spec_by_id.get(id_b)
        dsp_a = metrics_by_id.get(id_a)
        dsp_b = metrics_by_id.get(id_b)

        if spec_a is None or spec_b is None:
            continue

        feats_a = spec_a.derive_features()
        feats_b = spec_b.derive_features()

        dim_deltas: Dict[str, float] = {}
        large_diff_dims: List[str] = []
        for dim in DIMENSION_NAMES:
            delta = round(abs(feats_a[dim] - feats_b[dim]), 4)
            dim_deltas[dim] = delta
            if delta >= CONTRAST_DIFF_THRESHOLD:
                large_diff_dims.append(dim)

        diff_count = len(large_diff_dims)
        if 1 <= diff_count <= 3:
            isolation_status = "clean_isolation"
        elif diff_count == 0:
            isolation_status = "insufficient_contrast"
        else:
            isolation_status = "multi_dimension_confounding"

        # Check overlap with declared relevant_dimensions
        declared_relevant = sorted(set(spec_a.relevant_dimensions) | set(spec_b.relevant_dimensions))
        unexpected_large_diffs = sorted(set(large_diff_dims) - set(declared_relevant))

        dsp_deltas = {}
        if dsp_a and dsp_b:
            dsp_deltas = {
                "delta_rms_dbfs": round(abs(dsp_a["rms_dbfs"] - dsp_b["rms_dbfs"]), 3),
                "delta_spectral_centroid_hz": round(
                    abs(dsp_a["spectral_centroid_hz"] - dsp_b["spectral_centroid_hz"]), 2
                ),
                "delta_spectral_rolloff_hz": round(
                    abs(dsp_a["spectral_rolloff_85_hz"] - dsp_b["spectral_rolloff_85_hz"]), 2
                ),
                "delta_onset_density_per_sec": round(
                    abs(dsp_a["onset_density_per_sec"] - dsp_b["onset_density_per_sec"]), 3
                ),
                "delta_low_band_ratio": round(
                    abs(dsp_a["low_band_energy_ratio"] - dsp_b["low_band_energy_ratio"]), 4
                ),
                "delta_mid_band_ratio": round(
                    abs(dsp_a["mid_band_energy_ratio"] - dsp_b["mid_band_energy_ratio"]), 4
                ),
                "delta_high_band_ratio": round(
                    abs(dsp_a["high_band_energy_ratio"] - dsp_b["high_band_energy_ratio"]), 4
                ),
            }

        pairs_report.append({
            "pair_index": (idx + 1) // 2,
            "contrast_group": spec_a.contrast_group,
            "clip_a": id_a,
            "clip_b": id_b,
            "title_a": spec_a.title,
            "title_b": spec_b.title,
            "declared_relevant_dimensions": declared_relevant,
            "diff_threshold": CONTRAST_DIFF_THRESHOLD,
            "dimensions_differing_gte_threshold": sorted(large_diff_dims),
            "dimensions_differing_count": diff_count,
            "unexpected_confounding_dimensions": unexpected_large_diffs,
            "isolation_status": isolation_status,
            "dsp_deltas": dsp_deltas,
            "all_dimension_deltas": dim_deltas,
        })

    return pairs_report


def run_audio_validation(audio_dir: Optional[Path] = None) -> Dict[str, Any]:
    target_dir = AUDIO_DIR if audio_dir is None else Path(audio_dir)
    wav_paths = [target_dir / f"clip_a{i:02d}.wav" for i in range(1, 25)]

    clip_metrics: List[Dict[str, Any]] = []
    missing_files: List[str] = []
    for p in wav_paths:
        if not p.exists():
            missing_files.append(p.name)
            continue
        clip_metrics.append(analyze_wav_file(p))

    metrics_by_id = {m["asset_id"]: m for m in clip_metrics}
    distinctiveness = _compute_distinctiveness(clip_metrics)
    contrast_pairs = _audit_contrast_pairs(metrics_by_id)

    clean_pairs = [p["contrast_group"] for p in contrast_pairs if p["isolation_status"] == "clean_isolation"]
    confounded_pairs = [
        p["contrast_group"] for p in contrast_pairs if p["isolation_status"] == "multi_dimension_confounding"
    ]
    insufficient_pairs = [
        p["contrast_group"] for p in contrast_pairs if p["isolation_status"] == "insufficient_contrast"
    ]

    passed_count = sum(1 for m in clip_metrics if m["dsp_pass"])
    rms_values = [m["rms_dbfs"] for m in clip_metrics]
    centroid_values = [m["spectral_centroid_hz"] for m in clip_metrics]
    onset_values = [m["onset_density_per_sec"] for m in clip_metrics]

    return {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audio_dir": str(target_dir),
        "summary": {
            "total_wavs_expected": 24,
            "total_wavs_analyzed": len(clip_metrics),
            "missing_files": missing_files,
            "dsp_pass_count": passed_count,
            "all_wavs_pass_dsp_bounds": (len(clip_metrics) == 24 and passed_count == 24),
            "rms_dbfs_range": [min(rms_values), max(rms_values)] if rms_values else None,
            "spectral_centroid_hz_range": [min(centroid_values), max(centroid_values)] if centroid_values else None,
            "onset_density_range_per_sec": [min(onset_values), max(onset_values)] if onset_values else None,
            "distinctiveness": distinctiveness,
            "contrast_pairs_audited": len(contrast_pairs),
            "contrast_diff_threshold": CONTRAST_DIFF_THRESHOLD,
            "clean_isolation_pair_count": len(clean_pairs),
            "multi_dimension_confounding_pair_count": len(confounded_pairs),
            "insufficient_contrast_pair_count": len(insufficient_pairs),
            "clean_isolation_groups": clean_pairs,
            "multi_dimension_confounding_groups": confounded_pairs,
            "insufficient_contrast_groups": insufficient_pairs,
        },
        "contrast_pairs": contrast_pairs,
        "clips": clip_metrics,
    }


def main() -> None:
    report = run_audio_validation()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = report["summary"]
    print(f"Wrote {OUTPUT_PATH}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
