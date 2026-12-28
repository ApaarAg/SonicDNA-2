"""
test_m11_6_audio_and_taste.py — M11.6 Audio Intelligence & Evolving Taste Tests.

Verifies:
1. `analyze_legitimate_audio_track` on real WAV files in `backend/data/assessment_audio/`
   and strict rejection of YouTube / Spotify / unverified / SSRF audio sources.
2. `compute_acoustic_similarity` bounds and behavior (identical ~1.0, opposite low).
3. `update_evolving_taste_profile` & `get_evolving_taste_profile` across baseline,
   likes, dislikes, single-skip damping, listening history temporal decay,
   strict per-user isolation, and DB persistence.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from audio_feature_extractor import (
    analyze_legitimate_audio_track,
    compute_acoustic_similarity,
)
from independent_catalog import CANONICAL_DIMENSIONS
from taste_evolution import (
    get_evolving_taste_profile,
    update_evolving_taste_profile,
)

BACKEND_DIR = Path(__file__).resolve().parent
ASSESSMENT_AUDIO_DIR = BACKEND_DIR / "data" / "assessment_audio"


def _make_16d(value: float, **overrides: float) -> dict[str, float]:
    vec = {dim: value for dim in CANONICAL_DIMENSIONS}
    vec.update(overrides)
    return vec


# ── 1. Legitimate Audio Analysis & YouTube/SSRF Rejection ─────────────────────


def test_analyze_legitimate_audio_track_real_wav() -> None:
    wav_path = ASSESSMENT_AUDIO_DIR / "clip_a01.wav"
    assert wav_path.exists(), f"Expected real WAV fixture at {wav_path}"

    result = analyze_legitimate_audio_track(wav_path)

    assert result["verified_audio_analysis"] is True
    assert result["analysis_source"] == "local_dsp"
    assert result["tempo_bpm"] > 0.0
    assert result["rhythmic_density"] > 0.0
    assert 0.0 < result["energy"] <= 1.0
    assert 0.0 <= result["mood_valence"] <= 1.0
    assert 0.0 <= result["instrumentation_brightness"] <= 1.0
    assert 0.0 <= result["vocal_presence_estimate"] <= 1.0
    assert 0.0 <= result["acoustic_vs_electronic"] <= 1.0

    dims = result["dimensions_16d"]
    assert set(dims.keys()) == set(CANONICAL_DIMENSIONS)
    assert all(0.0 <= float(v) <= 1.0 for v in dims.values())


@pytest.mark.parametrize(
    "youtube_input",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
        {"source": "youtube", "youtube_id": "dQw4w9WgXcQ", "title": "Never Gonna"},
        {"url": "https://music.youtube.com/watch?v=abc123", "title": "YT Music"},
    ],
)
def test_analyze_legitimate_audio_track_rejects_youtube(youtube_input: object) -> None:
    result = analyze_legitimate_audio_track(youtube_input)  # type: ignore[arg-type]
    assert result["verified_audio_analysis"] is False
    assert result["analysis_source"] == "metadata_only_not_extracted"
    assert result["reason"] == "youtube_audio_extraction_prohibited"


def test_analyze_legitimate_audio_track_rejects_spotify_and_ssrf() -> None:
    sp_res = analyze_legitimate_audio_track({"spotify_uri": "spotify:track:123456"})
    assert sp_res["verified_audio_analysis"] is False
    assert sp_res["analysis_source"] == "metadata_only_not_extracted"
    assert sp_res["reason"] == "spotify_audio_extraction_prohibited"

    ssrf_res = analyze_legitimate_audio_track(
        "http://127.0.0.1:8000/secret.wav",
        allow_remote_cc=True,
    )
    assert ssrf_res["verified_audio_analysis"] is False
    assert ssrf_res["analysis_source"] == "metadata_only_not_extracted"

    traversal_res = analyze_legitimate_audio_track(
        ASSESSMENT_AUDIO_DIR / ".." / ".." / "main.py",
    )
    assert traversal_res["verified_audio_analysis"] is False
    assert traversal_res["analysis_source"] == "metadata_only_not_extracted"


# ── 2. Acoustic Similarity ────────────────────────────────────────────────────


def test_compute_acoustic_similarity_identical_and_opposite() -> None:
    vec_a = _make_16d(0.8, energy=0.9, acoustic_vs_electronic=0.1, timbre=0.85)
    vec_b = _make_16d(0.2, energy=0.1, acoustic_vs_electronic=0.9, timbre=0.15)

    sim_same = compute_acoustic_similarity(vec_a, vec_a)
    sim_opp = compute_acoustic_similarity(vec_a, vec_b)

    assert sim_same == pytest.approx(1.0, abs=1e-4)
    assert 0.0 <= sim_opp < 0.35


def test_compute_acoustic_similarity_on_real_wav_analyses() -> None:
    res_1 = analyze_legitimate_audio_track(ASSESSMENT_AUDIO_DIR / "clip_a01.wav")
    res_2 = analyze_legitimate_audio_track(ASSESSMENT_AUDIO_DIR / "clip_a02.wav")

    assert compute_acoustic_similarity(res_1, res_1) == pytest.approx(1.0, abs=1e-4)
    cross_sim = compute_acoustic_similarity(res_1, res_2)
    assert 0.0 <= cross_sim <= 1.0


# ── 3. Evolving Taste Profile & Per-User DB Persistence ───────────────────────


def test_evolving_taste_likes_dislikes_and_single_skip_damping() -> None:
    user_id = str(uuid.uuid4())
    baseline = _make_16d(0.5)
    init_profile = update_evolving_taste_profile(user_id, assessment_16d=baseline)
    assert init_profile["has_persisted_profile"] is True
    assert init_profile["dimensions"]["energy"] == pytest.approx(0.5, abs=1e-4)

    # Explicit like toward high-energy track pulls energy up
    high_energy_track = {
        "track_id": "trk_high_1",
        "track_name": "Pulse",
        "artist_name": "SynthLab",
        "dimensions_16d": _make_16d(0.5, energy=0.95, tempo_preference=0.9),
    }
    after_like = update_evolving_taste_profile(
        user_id,
        signal_kind="like",
        track_features=high_energy_track,
    )
    assert after_like["dimensions"]["energy"] > 0.55

    # Single isolated skip on a low-energy track is heavily damped
    low_energy_track = {
        "track_id": "trk_low_1",
        "track_name": "Drift",
        "artist_name": "AmbientLab",
        "dimensions_16d": _make_16d(0.5, energy=0.05),
    }
    after_skip = update_evolving_taste_profile(
        user_id,
        signal_kind="skip",
        track_features=low_energy_track,
    )
    assert after_skip["single_skip_damped"] is True
    skip_delta = abs(after_skip["dimensions"]["energy"] - after_like["dimensions"]["energy"])
    assert skip_delta < 0.02

    # Explicit dislike moves much more strongly away from disliked track than a single skip
    after_dislike = update_evolving_taste_profile(
        user_id,
        signal_kind="dislike",
        track_features=low_energy_track,
    )
    dislike_delta = abs(after_dislike["dimensions"]["energy"] - after_skip["dimensions"]["energy"])
    assert dislike_delta > skip_delta * 3.0


def test_evolving_taste_listening_history_temporal_decay() -> None:
    recent_user = str(uuid.uuid4())
    stale_user = str(uuid.uuid4())
    baseline = _make_16d(0.5)

    update_evolving_taste_profile(recent_user, assessment_16d=baseline)
    update_evolving_taste_profile(stale_user, assessment_16d=baseline)

    target_dims = _make_16d(0.5, acoustic_vs_electronic=0.95)
    recent_res = update_evolving_taste_profile(
        recent_user,
        listening_history=[{"dimensions_16d": target_dims, "age_days": 0.0}],
    )
    stale_res = update_evolving_taste_profile(
        stale_user,
        listening_history=[{"dimensions_16d": target_dims, "age_days": 60.0}],
    )

    assert recent_res["dimensions"]["acoustic_vs_electronic"] > stale_res["dimensions"]["acoustic_vs_electronic"]


def test_evolving_taste_strict_per_user_isolation_and_persistence() -> None:
    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())

    update_evolving_taste_profile(user_a, assessment_16d=_make_16d(0.85))
    update_evolving_taste_profile(user_b, assessment_16d=_make_16d(0.15))

    loaded_a = get_evolving_taste_profile(user_a)
    loaded_b = get_evolving_taste_profile(user_b)

    assert loaded_a["has_persisted_profile"] is True
    assert loaded_b["has_persisted_profile"] is True
    assert loaded_a["dimensions"]["energy"] == pytest.approx(0.85, abs=1e-4)
    assert loaded_b["dimensions"]["energy"] == pytest.approx(0.15, abs=1e-4)

    # Fresh unknown user gets neutral default without leaking user_a or user_b
    unknown = get_evolving_taste_profile(str(uuid.uuid4()))
    assert unknown["has_persisted_profile"] is False
    assert unknown["dimensions"]["energy"] == pytest.approx(0.5, abs=1e-4)
