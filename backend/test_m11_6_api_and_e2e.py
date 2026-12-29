"""Tests for M11.6 Unified Music Intelligence APIs, Frontend UX, and Evaluation."""

from __future__ import annotations

import math
import pathlib
import re
import shutil
import struct
import subprocess
import tempfile
import uuid
import wave

import eval_m11_6_unified as eval_u
import main
import pytest
import taste_evolution
from fastapi.testclient import TestClient

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND_HTML = REPO_ROOT / "frontend" / "index.html"


@pytest.fixture()
def client():
    return TestClient(main.app)


def _create_anon_session(client: TestClient) -> tuple[str, str]:
    resp = client.post("/user/session", json={"display_name": f"m11_6_{uuid.uuid4().hex[:8]}"})
    assert resp.status_code == 200
    token = resp.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200
    return token, me.json()["user_id"]


def _write_test_wav(path: pathlib.Path, duration_sec: float = 1.0, sr: int = 22050) -> None:
    num_frames = int(duration_sec * sr)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(num_frames):
            sample = int(12000 * math.sin(2.0 * math.pi * 440.0 * (i / sr)))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


# ──────────────────────────────────────────────────────────────────────────────
# 1. POST /intelligence/recommend
# ──────────────────────────────────────────────────────────────────────────────


def test_intelligence_recommend_basic_and_exclude_tracks(client: TestClient):
    token, _ = _create_anon_session(client)
    resp1 = client.post(
        "/intelligence/recommend",
        json={
            "mode": "for_you",
            "region": "IN",
            "exploration_ratio": 0.35,
            "limit": 5,
            "session_token": token,
        },
    )
    assert resp1.status_code == 200
    body1 = resp1.json()
    assert body1["ok"] is True
    assert body1["mode"] == "for_you"
    assert isinstance(body1["tracks"], list)

    first_ids = [t.get("track_id") or t.get("id") for t in body1["tracks"] if (t.get("track_id") or t.get("id"))]
    if first_ids:
        resp2 = client.post(
            "/intelligence/recommend",
            json={
                "mode": "for_you",
                "region": "IN",
                "exploration_ratio": 0.85,
                "exclude_track_ids": first_ids[:2],
                "limit": 5,
                "session_token": token,
            },
        )
        assert resp2.status_code == 200
        returned_ids = {t.get("track_id") or t.get("id") for t in resp2.json()["tracks"]}
        assert not (set(first_ids[:2]) & returned_ids)


def test_intelligence_recommend_rejects_invalid_mode(client: TestClient):
    resp = client.post("/intelligence/recommend", json={"mode": "invalid_mode_xyz"})
    assert resp.status_code == 400


def test_intelligence_recommend_uses_unified_engine_when_available(client: TestClient, monkeypatch):
    import recommendations as rec_mod

    class _FakeEngine:
        def recommend(self, **kwargs):
            return {
                "engine": "unified_music_intelligence",
                "tracks": [
                    {
                        "track_id": "fake_u1",
                        "track_name": "Unified Signal",
                        "artist_name": "Test Ensemble",
                        "genre": "ambient",
                        "vocal_status": "instrumental",
                        "local_audio_url": "/real-audio/synth_0.mp3",
                        "availability_state": "verified_playable",
                        "personalization_reasons": ["Matches instrumental focus"],
                        "intelligence_breakdown": {"taste_match": 0.92, "acoustic_similarity": 0.88},
                    }
                ],
            }

    monkeypatch.setattr(rec_mod, "get_unified_intelligence_engine", lambda **kw: _FakeEngine(), raising=False)
    resp = client.post(
        "/intelligence/recommend",
        json={"mode": "instrumentals", "exploration_ratio": 0.6, "limit": 4},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["engine"] == "unified_music_intelligence"
    assert len(data["tracks"]) == 1
    assert data["tracks"][0]["track_id"] == "fake_u1"


# ──────────────────────────────────────────────────────────────────────────────
# 2. GET /intelligence/profile
# ──────────────────────────────────────────────────────────────────────────────


def test_intelligence_profile_requires_auth_and_returns_profile(client: TestClient):
    unauth = client.get("/intelligence/profile")
    assert unauth.status_code == 401

    invalid = client.get("/intelligence/profile", params={"session_token": "not-a-valid-token"})
    assert invalid.status_code == 401

    token, user_id = _create_anon_session(client)
    auth_resp = client.get("/intelligence/profile", params={"session_token": token})
    assert auth_resp.status_code == 200
    body = auth_resp.json()
    assert body["ok"] is True
    assert body["user_id"] == user_id
    assert body["source"] in {"evolving_taste_profile", "evolving_taste", "genome_snapshot", "default", "default_neutral"}


def test_intelligence_profile_uses_evolving_profile_when_present(client: TestClient, monkeypatch):
    token, user_id = _create_anon_session(client)
    monkeypatch.setattr(
        taste_evolution,
        "get_evolving_taste_profile",
        lambda user_id: {"dimensions_16d": {"energy": 0.72}, "feedback_count": 3},
        raising=False,
    )
    resp = client.get("/intelligence/profile", params={"session_token": token})
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "evolving_taste_profile"
    assert body["user_id"] == user_id
    assert body["dimensions_16d"]["energy"] == 0.72


# ──────────────────────────────────────────────────────────────────────────────
# 3. POST /intelligence/audio/analyze
# ──────────────────────────────────────────────────────────────────────────────


def test_intelligence_audio_analyze_real_wav_and_rejects_youtube_ssrf(client: TestClient, tmp_path: pathlib.Path):
    token, _uid = _create_anon_session(client)
    assessment_dir = pathlib.Path(__file__).resolve().parent / "data" / "assessment_audio"
    real_wavs = sorted(assessment_dir.glob("*.wav"))
    assert real_wavs, "Expected real WAV assets in backend/data/assessment_audio/"

    ok_resp = client.post(
        "/intelligence/audio/analyze",
        json={"session_token": token, "track_path": str(real_wavs[0]), "track_id": "local_wav_test"},
    )
    assert ok_resp.status_code == 200, ok_resp.text
    ok_body = ok_resp.json()
    assert ok_body["ok"] is True
    assert ok_body["verified_audio_analysis"] is True
    assert "dimensions_16d" in ok_body
    assert "tempo_bpm" in ok_body

    # Path outside allowed local audio roots is rejected (path-traversal protection)
    wav_file = tmp_path / "sine_440.wav"
    _write_test_wav(wav_file, duration_sec=0.8)
    outside_resp = client.post(
        "/intelligence/audio/analyze",
        json={"session_token": token, "track_path": str(wav_file), "track_id": "outside_wav_test"},
    )
    assert outside_resp.status_code == 400

    for bad_url in (
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
        "http://169.254.169.254/latest/meta-data/",
        "https://example.com/unverified.mp3",
    ):
        bad_resp = client.post("/intelligence/audio/analyze", json={"session_token": token, "audio_url": bad_url})
        assert bad_resp.status_code == 400


# ──────────────────────────────────────────────────────────────────────────────
# 4. Feedback -> evolving taste profile wiring
# ──────────────────────────────────────────────────────────────────────────────


def test_feedback_wires_evolving_taste_profile_when_available(client: TestClient, monkeypatch):
    token, user_id = _create_anon_session(client)
    captured = []

    def _fake_update(**kwargs):
        captured.append(kwargs)
        return {"updated": True}

    monkeypatch.setattr(taste_evolution, "update_evolving_taste_profile", _fake_update, raising=False)
    resp = client.post(
        "/recommendations/feedback",
        json={
            "session_token": token,
            "track_id": "track_m11_6_1",
            "track_name": "Solaris Drift",
            "artist_name": "Aether Lab",
            "signal_type": "like",
            "track_features": {"energy": 0.35, "acousticness": 0.8},
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["recorded"] is True
    assert body["taste_profile_updated"] is True
    assert len(captured) == 1
    assert captured[0]["user_id"] == user_id
    assert captured[0]["signal_kind"] == "like"


# ──────────────────────────────────────────────────────────────────────────────
# 5. Offline Evaluation Harness (eval_m11_6_unified.py)
# ──────────────────────────────────────────────────────────────────────────────


def test_eval_m11_6_unified_metrics():
    report = eval_u.run_m11_6_unified_evaluation()
    assert "SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY" in report["disclaimer"]
    assert report["feedback_adaptation"]["ndcg_lift"] > 0
    assert report["repetition_reduction"]["repetition_reduction"] > 0
    assert report["exploration_familiarity_shift"]["exploration_novelty_shift"] > 0
    assert report["acoustic_similarity"]["acoustic_similarity_lift"] > 0
    assert report["multi_facet_nl_intent"]["multi_facet_intent_accuracy"] >= 0.75


# ──────────────────────────────────────────────────────────────────────────────
# 6. Frontend HTML Contracts & node --check
# ──────────────────────────────────────────────────────────────────────────────


def test_frontend_m11_6_unified_ux_contracts():
    html = FRONTEND_HTML.read_text(encoding="utf-8")
    for marker in (
        'id="nl-discovery-panel"',
        'id="discovery-feed-tabs"',
        'id="intel-exploration-slider"',
        'id="intel-exploration-label"',
        'id="yt-embed-modal"',
        "rec-intel-breakdown",
        "/intelligence/recommend",
        "/music/feed?",
    ):
        assert marker in html, f"Missing expected frontend marker: {marker}"


def test_frontend_inline_scripts_pass_node_check():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node is not available on PATH")

    html = FRONTEND_HTML.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE)
    assert len(scripts) > 0

    with tempfile.TemporaryDirectory() as tmpdir:
        for idx, body in enumerate(scripts):
            if not body.strip():
                continue
            js_path = pathlib.Path(tmpdir) / f"inline_{idx}.js"
            js_path.write_text(body, encoding="utf-8")
            proc = subprocess.run([node_bin, "--check", str(js_path)], capture_output=True, text=True)
            assert proc.returncode == 0, f"node --check failed on script #{idx}: {proc.stderr}"
