"""
audio_feature_extractor.py — Genuine Pure-NumPy DSP Audio Feature Extractor (M9).

Extracts real time-domain, spectral, harmonic/percussive (HPSS), chroma,
tempo/beat, and rhythmic features from WAV (via stdlib `wave`) or compressed
audio (via `miniaudio` when decoding MP3/OGG/FLAC), WITHOUT requiring `scipy`.

Maps measured DSP features to the 16 canonical SonicDNA dimensions
(`CANONICAL_DIMENSIONS` from `independent_catalog.py`) with explicit per-dimension
`feature_confidence` and honest `feature_provenance` (`"dsp_measured_from_real_audio"`),
never fabricating language, cultural origin, familiarity, or lyrical importance
from raw waveforms.
"""

from __future__ import annotations

import hashlib
import ipaddress
import math
import socket
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple, Union
from urllib.parse import urlparse
from urllib.request import Request, urlopen

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from independent_catalog import CANONICAL_DIMENSIONS

FEATURE_PROVENANCE = "dsp_measured_from_real_audio"

NON_INFERABLE_FROM_AUDIO: Tuple[str, ...] = (
    "lyrical_importance",
    "familiarity_preference",
    "cultural_openness",
    "language_preference",
)

PROVENANCE_NOTE = (
    "All DSP metrics are computed directly from decoded PCM audio waveforms using "
    "NumPy STFT, HPSS, onset-flux autocorrelation, and 12-bin chroma analysis. "
    "Non-inferable dimensions (lyrical_importance, familiarity_preference, "
    "cultural_openness, language_preference) are NEVER fabricated from audio and "
    "explicitly carry feature_confidence = 0.0."
)

DEFAULT_SAMPLE_RATE = 22050


def _clamp01(value: float) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return 0.5
    return round(max(0.0, min(1.0, float(value))), 4)


def load_audio_samples(
    path: Union[str, Path],
    *,
    target_sr: int = DEFAULT_SAMPLE_RATE,
) -> Tuple[np.ndarray, int, str]:
    """
    Decode an audio file into mono float64 samples in [-1.0, 1.0].

    Uses stdlib `wave` for `.wav` files and `miniaudio` for compressed formats
    (`.mp3`, `.ogg`, `.flac`, etc.). Returns `(samples, sample_rate, sha256_hex)`.
    """
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"Audio file not found: {p}")

    raw_bytes = p.read_bytes()
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    ext = p.suffix.lower()

    if ext == ".wav":
        with wave.open(str(p), "rb") as wf:
            sr = wf.getframerate()
            channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            n_frames = wf.getnframes()
            frames = wf.readframes(n_frames)

        if sampwidth == 2:
            samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
        elif sampwidth == 3:
            raw_u8 = np.frombuffer(frames, dtype=np.uint8).reshape(-1, 3)
            padded = np.empty((raw_u8.shape[0], 4), dtype=np.uint8)
            padded[:, 1:] = raw_u8
            padded[:, 0] = 0
            samples = (padded.view("<i4").ravel() >> 8).astype(np.float64) / 8388608.0
        elif sampwidth == 4:
            samples = np.frombuffer(frames, dtype=np.int32).astype(np.float64) / 2147483648.0
        elif sampwidth == 1:
            samples = (np.frombuffer(frames, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
        else:
            raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)
        return samples, int(sr), sha256_hex

    try:
        import miniaudio
    except ImportError as exc:
        raise RuntimeError(
            f"Cannot decode non-WAV audio '{p.name}': miniaudio is not installed."
        ) from exc

    decoded = miniaudio.decode_file(
        str(p),
        output_format=miniaudio.SampleFormat.SIGNED16,
        nchannels=1,
        sample_rate=target_sr,
    )
    samples = np.asarray(decoded.samples, dtype=np.float64) / 32768.0
    return samples, int(decoded.sample_rate), sha256_hex


def _compute_stft(
    samples: np.ndarray,
    *,
    n_fft: int = 1024,
    hop_length: int = 512,
) -> np.ndarray:
    """Compute Hann-windowed STFT magnitude matrix `(n_bins, n_frames)` using pure NumPy."""
    if samples.size < n_fft:
        padded = np.zeros(n_fft, dtype=np.float64)
        padded[: samples.size] = samples
        samples = padded

    n_frames = 1 + (samples.size - n_fft) // hop_length
    frames = sliding_window_view(samples, n_fft)[::hop_length][:n_frames]
    window = np.hanning(n_fft)
    windowed = frames * window[None, :]
    spec = np.fft.rfft(windowed, axis=1)
    return np.abs(spec).T  # (n_bins, n_frames)


def _hpss_numpy(mag: np.ndarray, kernel_t: int = 11, kernel_f: int = 11) -> Tuple[float, float]:
    """
    Pure-NumPy Harmonic-Percussive Source Separation via directional median filtering.
    Returns `(harmonic_ratio, percussive_ratio)` summing to 1.0 (or 0.5/0.5 on silence).
    """
    n_bins, n_frames = mag.shape
    if n_bins < 3 or n_frames < 3:
        return 0.5, 0.5

    kt = min(kernel_t, n_frames if n_frames % 2 == 1 else max(3, n_frames - 1))
    kf = min(kernel_f, n_bins if n_bins % 2 == 1 else max(3, n_bins - 1))
    pad_t = kt // 2
    pad_f = kf // 2

    mag_pad_t = np.pad(mag, ((0, 0), (pad_t, pad_t)), mode="edge")
    win_t = sliding_window_view(mag_pad_t, kt, axis=1)
    harmonic_spec = np.median(win_t, axis=-1)

    mag_pad_f = np.pad(mag, ((pad_f, pad_f), (0, 0)), mode="edge")
    win_f = sliding_window_view(mag_pad_f, kf, axis=0)
    # sliding_window_view along axis 0 moves window dim to the end
    percussive_spec = np.median(win_f, axis=-1)

    h2 = harmonic_spec ** 2
    p2 = percussive_spec ** 2
    denom = h2 + p2 + 1e-18
    mask_h = h2 / denom
    mask_p = p2 / denom

    power = mag ** 2
    e_h = float(np.sum(power * mask_h))
    e_p = float(np.sum(power * mask_p))
    total = e_h + e_p
    if total <= 1e-18:
        return 0.5, 0.5
    return e_h / total, e_p / total


def _detect_onsets(
    flux: np.ndarray,
    frame_rate: float,
    min_sep_sec: float = 0.11,
) -> np.ndarray:
    """Pure-NumPy adaptive local-maximum onset picker on positive spectral flux."""
    if flux.size < 5:
        return np.array([], dtype=np.int64)

    win = max(3, int(round(0.4 * frame_rate)))
    if win % 2 == 0:
        win += 1
    half = win // 2
    padded = np.pad(flux, (half, half), mode="edge")
    local_means = np.mean(sliding_window_view(padded, win), axis=-1)
    global_std = float(np.std(flux))
    thresh = local_means + 0.55 * global_std + 1e-6

    candidates = [
        i
        for i in range(1, flux.size - 1)
        if flux[i] >= flux[i - 1] and flux[i] > flux[i + 1] and flux[i] > thresh[i]
    ]
    if not candidates:
        return np.array([], dtype=np.int64)

    min_frames = max(1, int(round(min_sep_sec * frame_rate)))
    selected: List[int] = []
    for idx in candidates:
        if not selected or (idx - selected[-1]) >= min_frames:
            selected.append(idx)
        elif flux[idx] > flux[selected[-1]]:
            selected[-1] = idx
    return np.asarray(selected, dtype=np.int64)


def _estimate_tempo_and_beat(
    flux: np.ndarray,
    frame_rate: float,
) -> Tuple[float, float]:
    """
    Estimate tempo (BPM) and beat strength in [0, 1] via autocorrelation of
    zero-mean spectral onset flux in [55, 185] BPM.
    """
    if flux.size < int(frame_rate * 2.0):
        return 90.0, 0.0

    centered = flux - float(np.mean(flux))
    energy = float(np.dot(centered, centered))
    if energy <= 1e-12:
        return 80.0, 0.0

    n = centered.size
    n_fft = 1 << (2 * n - 1).bit_length()
    acf = np.fft.irfft(np.abs(np.fft.rfft(centered, n=n_fft)) ** 2, n=n_fft)[:n]
    acf = acf / energy

    min_bpm, max_bpm = 55.0, 185.0
    min_lag = max(1, int(math.floor(60.0 * frame_rate / max_bpm)))
    max_lag = min(n - 1, int(math.ceil(60.0 * frame_rate / min_bpm)))
    if max_lag <= min_lag:
        return 90.0, 0.0

    lags = np.arange(min_lag, max_lag + 1)
    # Mild perceptual prior favoring ~105 BPM over extreme octave multiples
    bpms = 60.0 * frame_rate / lags
    prior = np.exp(-0.5 * ((np.log2(bpms / 108.0)) / 0.65) ** 2)
    scores = np.maximum(0.0, acf[lags]) * prior

    best_idx = int(np.argmax(scores))
    best_lag = int(lags[best_idx])
    raw_acf_strength = float(max(0.0, min(1.0, acf[best_lag])))

    # Parabolic interpolation around best_lag for sub-frame BPM accuracy
    if 0 < best_idx < len(lags) - 1:
        y0, y1, y2 = acf[best_lag - 1], acf[best_lag], acf[best_lag + 1]
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-12:
            shift = 0.5 * (y0 - y2) / denom
            refined_lag = best_lag + max(-0.5, min(0.5, float(shift)))
        else:
            refined_lag = float(best_lag)
    else:
        refined_lag = float(best_lag)

    tempo_bpm = 60.0 * frame_rate / max(1.0, refined_lag)
    # Normalize beat_strength gently into [0, 1]
    beat_strength = max(0.0, min(1.0, raw_acf_strength * 1.45))
    return round(float(tempo_bpm), 2), round(float(beat_strength), 4)


def _compute_chroma(
    power: np.ndarray,
    freqs: np.ndarray,
) -> Tuple[np.ndarray, float, float]:
    """
    Map STFT power spectrum `(n_bins, n_frames)` onto 12 pitch classes (C..B).
    Returns `(mean_chroma_12, chroma_entropy_norm, chroma_flux)`.
    """
    valid = (freqs >= 65.0) & (freqs <= 4200.0)
    if not np.any(valid):
        uniform = np.full(12, 1.0 / 12.0)
        return uniform, 1.0, 0.0

    v_freqs = freqs[valid]
    midi = 69.0 + 12.0 * np.log2(v_freqs / 440.0)
    pitch_classes = np.mod(np.round(midi).astype(np.int64), 12)

    v_power = power[valid, :]  # (n_valid, n_frames)
    chroma_frames = np.zeros((12, v_power.shape[1]), dtype=np.float64)
    for pc in range(12):
        mask = pitch_classes == pc
        if np.any(mask):
            chroma_frames[pc] = np.sum(v_power[mask], axis=0)

    mean_chroma = np.sum(chroma_frames, axis=1)
    total = float(np.sum(mean_chroma))
    if total <= 1e-18:
        uniform = np.full(12, 1.0 / 12.0)
        return uniform, 1.0, 0.0

    probs = mean_chroma / total
    nonzero = probs > 1e-12
    entropy = float(-np.sum(probs[nonzero] * np.log2(probs[nonzero])) / math.log2(12.0))

    # Frame-to-frame chroma variation (melodic movement)
    frame_totals = np.sum(chroma_frames, axis=0, keepdims=True) + 1e-18
    norm_frames = chroma_frames / frame_totals
    if norm_frames.shape[1] > 1:
        chroma_flux = float(np.mean(np.sum(np.abs(np.diff(norm_frames, axis=1)), axis=0)) * 0.5)
    else:
        chroma_flux = 0.0

    return probs, max(0.0, min(1.0, entropy)), max(0.0, min(1.0, chroma_flux))


def extract_dsp_metrics(
    samples: np.ndarray,
    sample_rate: int,
    *,
    sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compute full DSP metrics directly from mono float64 samples in [-1, 1].
    Works completely without `scipy`.
    """
    samples = np.asarray(samples, dtype=np.float64).ravel()
    duration_sec = float(samples.size / sample_rate) if sample_rate > 0 else 0.0

    if samples.size == 0 or sample_rate <= 0:
        return {
            "duration_sec": 0.0,
            "sample_rate": int(sample_rate),
            "rms_dbfs": -120.0,
            "peak_dbfs": -120.0,
            "crest_factor_db": 0.0,
            "dynamic_range_db": 0.0,
            "tempo_bpm": 0.0,
            "beat_strength": 0.0,
            "onset_density": 0.0,
            "spectral_centroid_hz": 0.0,
            "spectral_bandwidth_hz": 0.0,
            "spectral_rolloff_hz": 0.0,
            "harmonic_ratio": 0.5,
            "percussive_ratio": 0.5,
            "chroma_entropy": 0.0,
            "chroma_flux": 0.0,
            "rhythmic_complexity": 0.0,
            "vocal_presence_score": 0.0,
            "acoustic_electronic_index": 0.5,
            "spectral_flatness": 0.0,
            "zero_crossing_rate": 0.0,
            "sha256": sha256 or "",
            "is_silent": True,
            "is_clipped": False,
        }

    rms = float(np.sqrt(np.mean(samples ** 2)))
    peak = float(np.max(np.abs(samples)))
    rms_dbfs = 20.0 * math.log10(rms) if rms > 1e-12 else -120.0
    peak_dbfs = 20.0 * math.log10(peak) if peak > 1e-12 else -120.0
    crest_factor_db = max(0.0, peak_dbfs - rms_dbfs)

    clipped_frac = float(np.mean(np.abs(samples) >= 0.999))
    is_clipped = bool(peak_dbfs > -0.2 or clipped_frac >= 0.001)
    is_silent = bool(rms_dbfs < -55.0 or peak_dbfs < -40.0)

    # Frame-level dynamic range (95th - 10th percentile RMS dB on non-silent 50ms windows)
    dr_win = max(1, int(0.05 * sample_rate))
    dr_hop = max(1, dr_win // 2)
    if samples.size >= dr_win:
        dr_frames = sliding_window_view(samples, dr_win)[::dr_hop]
        frame_rms = np.sqrt(np.mean(dr_frames ** 2, axis=1))
        active = frame_rms[frame_rms > 1e-5]
        if active.size >= 5:
            frame_dbs = 20.0 * np.log10(active)
            dynamic_range_db = float(max(0.0, np.percentile(frame_dbs, 95) - np.percentile(frame_dbs, 10)))
        else:
            dynamic_range_db = crest_factor_db
    else:
        dynamic_range_db = crest_factor_db

    # Zero-crossing rate
    if samples.size > 1:
        signs = np.signbit(samples)
        zcr = float(np.mean(signs[1:] != signs[:-1]))
    else:
        zcr = 0.0

    # STFT
    n_fft = 1024
    hop_length = 512
    frame_rate = sample_rate / hop_length
    mag = _compute_stft(samples, n_fft=n_fft, hop_length=hop_length)
    power = mag ** 2
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)

    # Standard MIR spectral centroid, bandwidth, and rolloff on magnitude spectrum
    frame_mag = np.sum(mag, axis=0) + 1e-18
    centroids = np.sum(freqs[:, None] * mag, axis=0) / frame_mag
    bandwidths = np.sqrt(
        np.sum(((freqs[:, None] - centroids[None, :]) ** 2) * mag, axis=0) / frame_mag
    )

    frame_power = np.sum(power, axis=0) + 1e-18
    # Energy-weighted mean across active frames (avoids silence skew)
    weights = frame_power / np.sum(frame_power)
    spectral_centroid_hz = float(np.sum(centroids * weights))
    spectral_bandwidth_hz = float(np.sum(bandwidths * weights))

    # Spectral rolloff 85% on power spectrum (standard)
    cum_power = np.cumsum(power, axis=0) / frame_power[None, :]
    rolloff_indices = np.argmax(cum_power >= 0.85, axis=0)
    spectral_rolloff_hz = float(np.sum(freqs[rolloff_indices] * weights))

    # Spectral flatness (geometric / arithmetic mean of power in 50..8000 Hz)
    flat_mask = (freqs >= 50.0) & (freqs <= min(8000.0, sample_rate * 0.48))
    if np.any(flat_mask):
        sub_p = np.maximum(power[flat_mask], 1e-18)
        geo = np.exp(np.mean(np.log(sub_p), axis=0))
        arith = np.mean(sub_p, axis=0)
        flatness_frames = geo / (arith + 1e-18)
        spectral_flatness = float(np.sum(flatness_frames * weights))
    else:
        spectral_flatness = 0.0

    # HPSS
    harmonic_ratio, percussive_ratio = _hpss_numpy(mag)

    # Log-compressed spectral flux for onset & tempo detection
    log_mag = np.log1p(10.0 * mag)
    if log_mag.shape[1] > 1:
        diff_mag = np.maximum(0.0, np.diff(log_mag, axis=1))
        flux = np.mean(diff_mag, axis=0)
        flux = np.concatenate(([0.0], flux))
    else:
        flux = np.zeros(log_mag.shape[1], dtype=np.float64)

    onsets = _detect_onsets(flux, frame_rate=frame_rate)
    onset_density = float(onsets.size / duration_sec) if duration_sec > 0 else 0.0
    tempo_bpm, beat_strength = _estimate_tempo_and_beat(flux, frame_rate=frame_rate)

    # Rhythmic complexity from onset density, IOI irregularity, and percussive energy
    if onsets.size >= 3:
        iois = np.diff(onsets) / frame_rate
        ioi_mean = float(np.mean(iois))
        ioi_cv = float(np.std(iois) / ioi_mean) if ioi_mean > 1e-6 else 0.0
    else:
        ioi_cv = 0.0

    rhythmic_complexity = _clamp01(
        0.38 * min(1.0, onset_density / 6.5)
        + 0.32 * min(1.0, ioi_cv / 0.85)
        + 0.30 * percussive_ratio
    )

    # Chroma entropy & melodic motion
    _, chroma_entropy, chroma_flux = _compute_chroma(power, freqs)

    # Weakly inferred vocal presence (mid-formant 300-3400Hz concentration + 3-8Hz syllabic modulation + harmonicity)
    vocal_band = (freqs >= 300.0) & (freqs <= 3400.0)
    total_pow_sum = float(np.sum(power)) + 1e-18
    vocal_band_ratio = float(np.sum(power[vocal_band]) / total_pow_sum) if np.any(vocal_band) else 0.0

    # Syllabic amplitude envelope modulation (3-8 Hz) inside vocal band
    if np.any(vocal_band) and mag.shape[1] >= 16:
        v_env = np.sqrt(np.sum(power[vocal_band], axis=0))
        v_env = v_env - np.mean(v_env)
        env_spec = np.abs(np.fft.rfft(v_env)) ** 2
        env_freqs = np.fft.rfftfreq(v_env.size, d=1.0 / frame_rate)
        syl_mask = (env_freqs >= 2.5) & (env_freqs <= 8.5)
        syl_ratio = float(np.sum(env_spec[syl_mask]) / (np.sum(env_spec) + 1e-18))
    else:
        syl_ratio = 0.0

    vocal_presence_score = _clamp01(
        0.45 * min(1.0, max(0.0, (vocal_band_ratio - 0.25) / 0.55))
        + 0.30 * min(1.0, syl_ratio / 0.45)
        + 0.25 * harmonic_ratio
    )

    # Acoustic vs Electronic index (0.0 = organic acoustic, 1.0 = synthetic/electronic)
    high_air = freqs >= 2500.0
    high_air_ratio = float(np.sum(power[high_air]) / total_pow_sum) if np.any(high_air) else 0.0
    centroid_elec = max(0.0, min(1.0, (spectral_centroid_hz - 650.0) / 2200.0))
    flatness_score = min(1.0, math.log1p(spectral_flatness * 80.0) / math.log1p(6.0))
    # Electronic music tends to have higher spectral flatness, high-frequency harmonic extension,
    # lower natural dynamic range, higher centroid/ZCR, and tighter quantized beat energy.
    acoustic_electronic_index = _clamp01(
        0.34 * flatness_score
        + 0.22 * min(1.0, high_air_ratio / 0.25)
        + 0.16 * (1.0 - min(1.0, max(0.0, (dynamic_range_db - 4.0) / 16.0)))
        + 0.14 * centroid_elec
        + 0.14 * min(1.0, beat_strength * percussive_ratio * 2.2)
    )

    return {
        "duration_sec": round(duration_sec, 4),
        "sample_rate": int(sample_rate),
        "rms_dbfs": round(rms_dbfs, 3),
        "peak_dbfs": round(peak_dbfs, 3),
        "crest_factor_db": round(crest_factor_db, 3),
        "dynamic_range_db": round(dynamic_range_db, 3),
        "tempo_bpm": tempo_bpm,
        "beat_strength": beat_strength,
        "onset_density": round(onset_density, 4),
        "spectral_centroid_hz": round(spectral_centroid_hz, 2),
        "spectral_bandwidth_hz": round(spectral_bandwidth_hz, 2),
        "spectral_rolloff_hz": round(spectral_rolloff_hz, 2),
        "harmonic_ratio": round(harmonic_ratio, 4),
        "percussive_ratio": round(percussive_ratio, 4),
        "chroma_entropy": round(chroma_entropy, 4),
        "chroma_flux": round(chroma_flux, 4),
        "rhythmic_complexity": rhythmic_complexity,
        "vocal_presence_score": vocal_presence_score,
        "acoustic_electronic_index": acoustic_electronic_index,
        "spectral_flatness": round(spectral_flatness, 5),
        "zero_crossing_rate": round(zcr, 5),
        "sha256": sha256 or "",
        "is_silent": is_silent,
        "is_clipped": is_clipped,
    }


def map_dsp_to_16d(dsp: Dict[str, Any]) -> Dict[str, Any]:
    """
    Map measured DSP metrics onto the 16 canonical SonicDNA dimensions with
    calibrated per-dimension `feature_confidence` and honest provenance.
    """
    if dsp.get("is_silent"):
        dims = {dim: 0.5 for dim in CANONICAL_DIMENSIONS}
        conf = {dim: 0.0 for dim in CANONICAL_DIMENSIONS}
        return {
            "dimensions": dims,
            "feature_confidence": conf,
            "feature_provenance": FEATURE_PROVENANCE,
            "non_inferable_from_audio": list(NON_INFERABLE_FROM_AUDIO),
            "provenance_note": PROVENANCE_NOTE,
        }

    centroid = float(dsp["spectral_centroid_hz"])
    bandwidth = float(dsp["spectral_bandwidth_hz"])
    rolloff = float(dsp["spectral_rolloff_hz"])
    onset_d = float(dsp["onset_density"])
    beat_str = float(dsp["beat_strength"])
    tempo_bpm = float(dsp["tempo_bpm"])
    dyn_range = float(dsp["dynamic_range_db"])
    harmonic = float(dsp["harmonic_ratio"])
    percussive = float(dsp["percussive_ratio"])
    chroma_ent = float(dsp["chroma_entropy"])
    chroma_flux = float(dsp.get("chroma_flux", 0.3))
    flatness = float(dsp.get("spectral_flatness", 0.05))
    rhythm_cx = float(dsp["rhythmic_complexity"])
    vocal_sc = float(dsp["vocal_presence_score"])
    ae_idx = float(dsp["acoustic_electronic_index"])

    # Normalized spectral primitives (calibrated for magnitude centroid + power rolloff)
    centroid_norm = _clamp01((centroid - 500.0) / 2400.0)
    rolloff_norm = _clamp01((rolloff - 200.0) / 2800.0)
    bw_norm = _clamp01((bandwidth - 500.0) / 2000.0)
    onset_norm = _clamp01(onset_d / 6.5)
    tempo_norm = _clamp01((tempo_bpm - 60.0) / 110.0)
    compression_norm = _clamp01(1.0 - (dyn_range - 2.5) / 18.0)

    # 16 canonical dimensions (all strictly in [0.0, 1.0])
    # Note: energy intentionally avoids raw RMS (since clips are loudness-normalized to -16 dBFS)
    energy = _clamp01(
        0.34 * onset_norm
        + 0.24 * percussive
        + 0.22 * beat_str
        + 0.20 * centroid_norm
    )
    timbre = _clamp01(0.55 * centroid_norm + 0.45 * rolloff_norm)
    production_density = _clamp01(
        0.38 * compression_norm
        + 0.28 * min(1.0, flatness / 0.20)
        + 0.20 * bw_norm
        + 0.14 * onset_norm
    )
    atmospheric_preference = _clamp01(
        0.38 * (1.0 - onset_norm)
        + 0.32 * harmonic
        + 0.18 * (1.0 - beat_str)
        + 0.12 * (1.0 - percussive)
    )
    melodic_complexity = _clamp01(
        0.48 * chroma_ent
        + 0.32 * min(1.0, chroma_flux / 0.45)
        + 0.20 * harmonic
    )
    instrumentation = _clamp01(
        0.42 * bw_norm
        + 0.30 * (1.0 - abs(harmonic - percussive))
        + 0.28 * chroma_ent
    )
    # Weakly inferred proxies (low confidence explicitly recorded)
    emotional_valence = _clamp01(
        0.40 * centroid_norm + 0.35 * tempo_norm + 0.25 * beat_str
    )
    novelty_tolerance = _clamp01(
        0.45 * chroma_ent + 0.30 * min(1.0, flatness / 0.25) + 0.25 * rhythm_cx
    )

    dimensions: Dict[str, float] = {
        "energy": energy,
        "emotional_valence": emotional_valence,
        "acoustic_vs_electronic": _clamp01(ae_idx),
        "vocal_vs_instrumental": _clamp01(vocal_sc),
        "rhythmic_complexity": _clamp01(rhythm_cx),
        "melodic_complexity": melodic_complexity,
        "instrumentation": instrumentation,
        "timbre": timbre,
        "production_density": production_density,
        "tempo_preference": tempo_norm,
        "lyrical_importance": 0.5,
        "familiarity_preference": 0.5,
        "cultural_openness": 0.5,
        "language_preference": 0.5,
        "novelty_tolerance": novelty_tolerance,
        "atmospheric_preference": atmospheric_preference,
    }

    # Verify exact canonical ordering
    ordered_dimensions = {dim: dimensions[dim] for dim in CANONICAL_DIMENSIONS}

    tempo_conf = round(0.58 + 0.26 * beat_str, 3)  # [0.58, 0.84]
    feature_confidence: Dict[str, float] = {
        "energy": 0.86,
        "emotional_valence": 0.20,          # weakly inferred
        "acoustic_vs_electronic": 0.74,
        "vocal_vs_instrumental": 0.22,      # weakly inferred
        "rhythmic_complexity": 0.79,
        "melodic_complexity": 0.68,
        "instrumentation": 0.62,
        "timbre": 0.84,
        "production_density": 0.78,
        "tempo_preference": tempo_conf,
        "lyrical_importance": 0.0,          # non-inferable from audio
        "familiarity_preference": 0.0,      # non-inferable from audio
        "cultural_openness": 0.0,           # non-inferable from audio
        "language_preference": 0.0,         # non-inferable from audio
        "novelty_tolerance": 0.24,          # weakly inferred
        "atmospheric_preference": 0.71,
    }

    return {
        "dimensions": ordered_dimensions,
        "feature_confidence": {dim: feature_confidence[dim] for dim in CANONICAL_DIMENSIONS},
        "feature_provenance": FEATURE_PROVENANCE,
        "non_inferable_from_audio": list(NON_INFERABLE_FROM_AUDIO),
        "provenance_note": PROVENANCE_NOTE,
    }


def extract_audio_features(
    path: Union[str, Path],
    *,
    target_sr: int = DEFAULT_SAMPLE_RATE,
) -> Dict[str, Any]:
    """
    End-to-end extraction: decode audio file, compute DSP metrics, and map to
    the 16 canonical SonicDNA dimensions with confidence and provenance.
    """
    p = Path(path)
    samples, sr, sha256_hex = load_audio_samples(p, target_sr=target_sr)
    dsp = extract_dsp_metrics(samples, sr, sha256=sha256_hex)
    mapped = map_dsp_to_16d(dsp)
    return {
        "file_path": str(p),
        "dsp_metrics": dsp,
        **mapped,
    }


_BACKEND_DATA_DIR = (Path(__file__).resolve().parent / "data").resolve()
_VERIFIED_LOCAL_AUDIO_DIRS: Tuple[Path, ...] = (
    (_BACKEND_DATA_DIR / "assessment_audio").resolve(),
    (_BACKEND_DATA_DIR / "real_assessment_audio").resolve(),
    (_BACKEND_DATA_DIR / "real_catalog_audio").resolve(),
    (_BACKEND_DATA_DIR / "real_catalog_previews").resolve(),
    (_BACKEND_DATA_DIR / "clips").resolve(),
)
_SUPPORTED_AUDIO_EXTS: Tuple[str, ...] = (".wav", ".mp3", ".ogg", ".flac", ".m4a")
_YOUTUBE_HOST_MARKERS: Tuple[str, ...] = (
    "youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "music.youtube.com",
)
_SPOTIFY_HOST_MARKERS: Tuple[str, ...] = (
    "open.spotify.com",
    "api.spotify.com",
    "p.scdn.co",
)
_JAMENDO_HOST_SUFFIXES: Tuple[str, ...] = (".jamendo.com", "jamendo.com")
_MAX_REMOTE_CC_BYTES = 15 * 1024 * 1024  # 15 MB safety cap


def _extract_similarity_vector(raw: Mapping[str, Any]) -> Dict[str, float]:
    """Extract normalized [0.0, 1.0] feature coordinates from a 16D or DSP mapping."""
    if not isinstance(raw, Mapping):
        return {}

    dims_block = raw.get("dimensions_16d") or raw.get("dimensions")
    if isinstance(dims_block, Mapping):
        source: Mapping[str, Any] = dims_block
    else:
        source = raw

    vec: Dict[str, float] = {}
    for dim in CANONICAL_DIMENSIONS:
        if dim in source and source[dim] is not None:
            try:
                vec[dim] = _clamp01(float(source[dim]))
            except (TypeError, ValueError):
                pass

    if vec:
        return vec

    # Fall back to DSP-level keys when 16D dimensions are not provided
    dsp_block = raw.get("dsp_metrics") if isinstance(raw.get("dsp_metrics"), Mapping) else raw
    dsp_normalizers: Dict[str, Tuple[float, float]] = {
        "tempo_bpm": (60.0, 120.0),
        "spectral_centroid_hz": (500.0, 2400.0),
        "onset_density": (0.0, 6.5),
        "dynamic_range_db": (2.5, 18.0),
    }
    direct_unit_keys = (
        "energy",
        "rhythmic_density",
        "mood_valence",
        "instrumentation_brightness",
        "vocal_presence_estimate",
        "vocal_presence_score",
        "acoustic_vs_electronic",
        "acoustic_electronic_index",
        "rhythmic_complexity",
        "beat_strength",
        "harmonic_ratio",
        "percussive_ratio",
        "chroma_entropy",
    )
    for key in direct_unit_keys:
        if key in dsp_block and dsp_block[key] is not None:
            try:
                vec[key] = _clamp01(float(dsp_block[key]))
            except (TypeError, ValueError):
                pass
    for key, (offset, scale) in dsp_normalizers.items():
        if key in dsp_block and dsp_block[key] is not None:
            try:
                vec[key] = _clamp01((float(dsp_block[key]) - offset) / scale)
            except (TypeError, ValueError):
                pass
    return vec


def compute_acoustic_similarity(
    vec_a: Mapping[str, Any],
    vec_b: Mapping[str, Any],
) -> float:
    """
    Compute acoustic similarity in [0.0, 1.0] between two 16D or DSP feature vectors.

    Combines RMSE proximity with centered cosine similarity so identical vectors
    return 1.0 and opposite vectors (e.g. 0.0 vs 1.0) return low similarity.
    """
    feats_a = _extract_similarity_vector(vec_a)
    feats_b = _extract_similarity_vector(vec_b)
    common_keys = sorted(set(feats_a.keys()) & set(feats_b.keys()))
    if not common_keys:
        return 0.0

    arr_a = np.asarray([feats_a[k] for k in common_keys], dtype=np.float64)
    arr_b = np.asarray([feats_b[k] for k in common_keys], dtype=np.float64)

    rmse = float(np.sqrt(np.mean((arr_a - arr_b) ** 2)))
    proximity = max(0.0, min(1.0, 1.0 - rmse))

    centered_a = arr_a - 0.5
    centered_b = arr_b - 0.5
    norm_a = float(np.linalg.norm(centered_a))
    norm_b = float(np.linalg.norm(centered_b))
    if norm_a > 1e-9 and norm_b > 1e-9:
        cos_sim = float(np.dot(centered_a, centered_b) / (norm_a * norm_b))
        cos_unit = max(0.0, min(1.0, (cos_sim + 1.0) * 0.5))
        score = 0.6 * proximity + 0.4 * cos_unit
    else:
        score = proximity

    return round(max(0.0, min(1.0, score)), 4)


def _is_youtube_reference(value: str) -> bool:
    low = value.strip().lower()
    return any(marker in low for marker in _YOUTUBE_HOST_MARKERS)


def _is_spotify_reference(value: str) -> bool:
    low = value.strip().lower()
    return low.startswith("spotify:") or any(marker in low for marker in _SPOTIFY_HOST_MARKERS)


def _is_verified_local_audio_path(candidate: Path) -> Optional[Path]:
    """Resolve candidate path and ensure it resides inside a verified local audio dir."""
    try:
        resolved = candidate.resolve()
    except OSError:
        return None
    if not resolved.exists() or not resolved.is_file():
        return None
    if resolved.suffix.lower() not in _SUPPORTED_AUDIO_EXTS:
        return None
    for allowed_dir in _VERIFIED_LOCAL_AUDIO_DIRS:
        if resolved.is_relative_to(allowed_dir):
            return resolved
    return None


def _resolve_local_audio_candidate(raw_path: str) -> Optional[Path]:
    """Attempt to resolve a local path or `/audio/...` asset URL to a verified file."""
    text = raw_path.strip()
    if not text or text.startswith(("http://", "https://", "spotify:")):
        return None
    if text.startswith("/audio/"):
        rel = text[len("/audio/"):].lstrip("/")
        return _is_verified_local_audio_path(_BACKEND_DATA_DIR / "clips" / rel)

    p = Path(text)
    if p.is_absolute():
        return _is_verified_local_audio_path(p)

    # Support paths relative to repo root (`backend/data/...`) or backend (`data/...`)
    backend_dir = Path(__file__).resolve().parent
    for base in (backend_dir, backend_dir.parent):
        verified = _is_verified_local_audio_path(base / p)
        if verified is not None:
            return verified
    return None


def _validate_jamendo_cc_url(url: str) -> Tuple[bool, str]:
    """Validate an explicit CC-licensed Jamendo stream URL with SSRF protections."""
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ("https", "http"):
        return False, "unsupported_url_scheme"
    if parsed.username or parsed.password:
        return False, "url_credentials_prohibited"
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname or hostname in ("localhost", "localhost.localdomain"):
        return False, "ssrf_localhost_blocked"
    if not any(hostname == s or hostname.endswith(s) for s in _JAMENDO_HOST_SUFFIXES):
        return False, "non_jamendo_remote_audio_prohibited"

    try:
        addr_infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False, "remote_dns_resolution_failed"

    for info in addr_infos:
        ip_str = info[4][0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            return False, "invalid_resolved_ip"
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            return False, "ssrf_private_ip_blocked"

    return True, "ok"


def _build_verified_analysis_result(
    extracted: Dict[str, Any],
    *,
    analysis_source: str,
) -> Dict[str, Any]:
    dsp = extracted["dsp_metrics"]
    dims = extracted["dimensions"]
    return {
        "tempo_bpm": float(dsp["tempo_bpm"]),
        "rhythmic_density": _clamp01(float(dsp["onset_density"]) / 6.5),
        "energy": float(dims["energy"]),
        "mood_valence": float(dims["emotional_valence"]),
        "instrumentation_brightness": float(dims["timbre"]),
        "vocal_presence_estimate": float(dsp["vocal_presence_score"]),
        "acoustic_vs_electronic": float(dims["acoustic_vs_electronic"]),
        "dimensions_16d": dict(dims),
        "feature_confidence": dict(extracted["feature_confidence"]),
        "dsp_metrics": dict(dsp),
        "file_path": extracted["file_path"],
        "analysis_source": analysis_source,
        "verified_audio_analysis": True,
    }


def _metadata_only_rejection(reason: str) -> Dict[str, Any]:
    return {
        "verified_audio_analysis": False,
        "analysis_source": "metadata_only_not_extracted",
        "reason": reason,
    }


def analyze_legitimate_audio_track(
    track_or_path: Union[str, Path, Mapping[str, Any]],
    *,
    allow_remote_cc: bool = False,
) -> Dict[str, Any]:
    """
    Analyze a verified local audio file (or explicit CC-licensed Jamendo stream when
    `allow_remote_cc=True` with SSRF checks).

    NEVER extracts, downloads, or analyzes YouTube or Spotify audio.
    """
    if isinstance(track_or_path, (str, Path)):
        raw_str = str(track_or_path).strip()
        if _is_youtube_reference(raw_str):
            return _metadata_only_rejection("youtube_audio_extraction_prohibited")
        if _is_spotify_reference(raw_str):
            return _metadata_only_rejection("spotify_audio_extraction_prohibited")

        if raw_str.startswith(("http://", "https://")):
            if not allow_remote_cc:
                return _metadata_only_rejection("remote_audio_not_permitted")
            ok, reason = _validate_jamendo_cc_url(raw_str)
            if not ok:
                return _metadata_only_rejection(reason)
            return _analyze_remote_jamendo_stream(raw_str)

        verified_path = _resolve_local_audio_candidate(raw_str)
        if verified_path is None:
            return _metadata_only_rejection("unverified_or_missing_local_audio")
        extracted = extract_audio_features(verified_path)
        return _build_verified_analysis_result(extracted, analysis_source="local_dsp")

    if isinstance(track_or_path, Mapping):
        provider_text = " ".join(
            str(track_or_path.get(k) or "")
            for k in ("source", "provider", "origin", "platform")
        ).lower()
        url_fields = [
            str(track_or_path.get(k) or "")
            for k in ("youtube_url", "url", "preview_url", "stream_url", "audio_url", "external_url")
            if track_or_path.get(k)
        ]
        if (
            track_or_path.get("youtube_id")
            or "youtube" in provider_text
            or any(_is_youtube_reference(u) for u in url_fields)
        ):
            return _metadata_only_rejection("youtube_audio_extraction_prohibited")

        if (
            track_or_path.get("spotify_id")
            or track_or_path.get("spotify_uri")
            or "spotify" in provider_text
            or any(_is_spotify_reference(u) for u in url_fields)
        ):
            return _metadata_only_rejection("spotify_audio_extraction_prohibited")

        for path_key in ("local_path", "file_path", "path", "preview_url", "audio_path"):
            val = track_or_path.get(path_key)
            if isinstance(val, str) and val.strip():
                verified_path = _resolve_local_audio_candidate(val)
                if verified_path is not None:
                    extracted = extract_audio_features(verified_path)
                    return _build_verified_analysis_result(extracted, analysis_source="local_dsp")

        if allow_remote_cc:
            license_text = str(
                track_or_path.get("license") or track_or_path.get("usage_rights") or ""
            ).lower()
            is_cc = bool(track_or_path.get("is_cc_licensed")) or (
                "cc" in license_text or "creative commons" in license_text
            )
            for u in url_fields:
                if u.startswith(("http://", "https://")):
                    ok, reason = _validate_jamendo_cc_url(u)
                    if ok and (is_cc or "jamendo" in provider_text or "jamendo.com" in u.lower()):
                        return _analyze_remote_jamendo_stream(u)
                    return _metadata_only_rejection(reason if not ok else "cc_license_required")

        return _metadata_only_rejection("no_verified_local_audio")

    return _metadata_only_rejection("unsupported_track_input")


def _analyze_remote_jamendo_stream(url: str) -> Dict[str, Any]:
    """Safely download and DSP-analyze a validated Jamendo CC stream."""
    req = Request(url, headers={"User-Agent": "SonicDNA-AudioAnalyzer/1.0"})
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix not in _SUPPORTED_AUDIO_EXTS:
        suffix = ".mp3"

    with urlopen(req, timeout=10) as resp:  # noqa: S310 - SSRF & domain validated above
        final_ok, final_reason = _validate_jamendo_cc_url(resp.geturl())
        if not final_ok:
            return _metadata_only_rejection(final_reason)
        data = resp.read(_MAX_REMOTE_CC_BYTES + 1)
        if len(data) > _MAX_REMOTE_CC_BYTES:
            return _metadata_only_rejection("remote_audio_too_large")

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
        tmp.write(data)
        tmp.flush()
        extracted = extract_audio_features(Path(tmp.name))
    return _build_verified_analysis_result(extracted, analysis_source="jamendo_cc_dsp")
