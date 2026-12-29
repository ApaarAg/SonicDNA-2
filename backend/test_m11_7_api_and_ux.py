"""
M11.7 API, Security, & Frontend UX Validation Tests.
Covers:
  1. IntelligenceRecommendPayload bounds & finite-float validation
  2. IntelligenceAudioAnalyzePayload SSRF, YouTube, Spotify, scheme & path-traversal rejections (no stack traces)
  3. GET /intelligence/profile 401 auth & cross-user isolation
  4. POST /recommendations/feedback 401/403 & evolving taste update
  5. Frontend slider/aria/label/breakdown/empty-state contracts & node --check
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

import main as app_main
import taste_evolution

FRONTEND_HTML = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "index.html"


@pytest.fixture()
def client():
    with TestClient(app_main.app) as c:
        yield c


def _create_anon_session(client: TestClient) -> tuple[str, str]:
    resp = client.post("/user/session", json={"display_name": f"m11_7_{uuid.uuid4().hex[:8]}"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200, me.text
    return token, str(me.json()["user_id"])


# ──────────────────────────────────────────────────────────────────────────────
# 1. IntelligenceRecommendPayload bounds & validation
# ──────────────────────────────────────────────────────────────────────────────


def test_intelligence_recommend_rejects_out_of_bounds_and_nonfinite(client: TestClient):
    # Raw JSON NaN / Infinity must be rejected with 422
    for raw_val in ("NaN", "Infinity", "-Infinity"):
        raw_body = json.dumps({"mode": "for_you", "exploration_ratio": 0.5}).replace("0.5", raw_val)
        resp = client.post(
            "/intelligence/recommend",
            content=raw_body,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 422, f"Expected 422 for exploration_ratio={raw_val}, got {resp.status_code}"

    # Out-of-range exploration_ratio
    for bad_ratio in (-0.01, 1.01, -5.0, 99.0):
        resp = client.post("/intelligence/recommend", json={"mode": "for_you", "exploration_ratio": bad_ratio})
        assert resp.status_code == 422

    # Out-of-bounds limit
    for bad_limit in (0, -1, 51, 500):
        resp = client.post("/intelligence/recommend", json={"mode": "for_you", "limit": bad_limit})
        assert resp.status_code == 422

    # Overlong query
    resp_q = client.post("/intelligence/recommend", json={"mode": "for_you", "query": "x" * 501})
    assert resp_q.status_code == 422

    # Overlong exclude_track_ids list
    resp_excl = client.post(
        "/intelligence/recommend",
        json={"mode": "for_you", "exclude_track_ids": [f"trk_{i}" for i in range(201)]},
    )
    assert resp_excl.status_code == 422

    # Invalid mode -> 400
    resp_mode = client.post("/intelligence/recommend", json={"mode": "nonexistent_mode_xyz"})
    assert resp_mode.status_code == 400


# ──────────────────────────────────────────────────────────────────────────────
# 2. IntelligenceAudioAnalyzePayload SSRF / YouTube / Spotify / Path Traversal
# ──────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"track_path": ""},
        {"audio_url": "   "},
        {"audio_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        {"audio_url": "https://youtu.be/dQw4w9WgXcQ"},
        {"audio_url": "https://music.youtube.com/watch?v=dQw4w9WgXcQ"},
        {"audio_url": "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"},
        {"audio_url": "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC", "license_id": "CC-BY-4.0"},
        {"audio_url": "spotify:track:4uLU6hMCjMI75M1A2tKUQC"},
        {"track_path": "spotify:track:4uLU6hMCjMI75M1A2tKUQC"},
        {"audio_url": "http://127.0.0.1:8000/secret.wav"},
        {"audio_url": "http://localhost/secret.wav"},
        {"audio_url": "http://169.254.169.254/latest/meta-data/"},
        {"audio_url": "http://10.0.0.1/internal.mp3"},
        {"audio_url": "http://172.16.0.1/internal.mp3"},
        {"audio_url": "http://192.168.1.10/internal.mp3"},
        {"audio_url": "http://[::1]/internal.mp3"},
        {"audio_url": "http://2130706433/internal.mp3"},
        {"audio_url": "http://metadata.google.internal/computeMetadata/v1/"},
        {"audio_url": "file:///etc/passwd"},
        {"audio_url": "ftp://example.com/audio.mp3"},
        {"track_path": "/real-audio/../../backend/.env"},
        {"track_path": "../../etc/passwd"},
    ],
)
def test_audio_analyze_rejects_ssrf_youtube_spotify_and_traversal(client: TestClient, payload: dict):
    token, _uid = _create_anon_session(client)
    req_payload = {**payload, "session_token": token}
    resp = client.post("/intelligence/audio/analyze", json=req_payload)
    assert resp.status_code in (400, 422), f"Expected 400/422 for {payload}, got {resp.status_code}: {resp.text}"
    assert "Traceback" not in resp.text


def test_audio_analyze_requires_auth_and_blocks_existence_oracle(client: TestClient, tmp_path: pathlib.Path):
    unauth = client.post("/intelligence/audio/analyze", json={"track_path": "/real-audio/nonexistent.wav"})
    assert unauth.status_code == 401

    token, _uid = _create_anon_session(client)
    existing_outside = tmp_path / "existing_outside.wav"
    existing_outside.write_bytes(b"RIFF")
    missing_outside = tmp_path / "missing_outside.wav"

    r1 = client.post(
        "/intelligence/audio/analyze",
        json={"session_token": token, "track_path": str(existing_outside)},
    )
    r2 = client.post(
        "/intelligence/audio/analyze",
        json={"session_token": token, "track_path": str(missing_outside)},
    )
    assert r1.status_code == 400
    assert r2.status_code == 400
    assert r1.json()["detail"] == r2.json()["detail"] == "Audio path is outside permitted local audio directories."


def test_audio_analyze_no_stack_trace_on_internal_error(client: TestClient, monkeypatch):
    assessment_dir = pathlib.Path(__file__).resolve().parent / "data" / "assessment_audio"
    real_wavs = sorted(assessment_dir.glob("*.wav"))
    assert real_wavs

    import audio_feature_extractor

    def _boom(*args, **kwargs):
        raise RuntimeError("internal secret path /var/secrets/key")

    monkeypatch.setattr(audio_feature_extractor, "analyze_legitimate_audio_track", _boom)
    token, _uid = _create_anon_session(client)
    resp = client.post("/intelligence/audio/analyze", json={"session_token": token, "track_path": str(real_wavs[0])})
    assert resp.status_code == 400
    body = resp.json()
    assert "Traceback" not in resp.text
    assert "/var/secrets/key" not in body.get("detail", "")


# ──────────────────────────────────────────────────────────────────────────────
# 3. GET /intelligence/profile auth & cross-user isolation
# ──────────────────────────────────────────────────────────────────────────────


def test_intelligence_profile_auth_and_isolation(client: TestClient, monkeypatch):
    assert client.get("/intelligence/profile").status_code == 401
    assert client.get("/intelligence/profile?session_token=invalid_tok").status_code == 401

    token_a, user_a = _create_anon_session(client)
    token_b, user_b = _create_anon_session(client)
    assert user_a != user_b

    # Even if evolving profile dict had a stale/mismatched user_id, endpoint enforces authenticated user_a
    monkeypatch.setattr(
        taste_evolution,
        "get_evolving_taste_profile",
        lambda user_id: {"user_id": user_b, "archetype": "Sonic Explorer"},
        raising=False,
    )
    resp_a = client.get(f"/intelligence/profile?session_token={token_a}")
    assert resp_a.status_code == 200
    assert str(resp_a.json()["user_id"]) == user_a


# ──────────────────────────────────────────────────────────────────────────────
# 4. POST /recommendations/feedback auth, 403, & evolving taste update
# ──────────────────────────────────────────────────────────────────────────────


def test_recommendations_feedback_auth_cross_user_and_taste_update(client: TestClient, monkeypatch):
    # Unauthenticated -> 401
    unauth = client.post(
        "/recommendations/feedback",
        json={"track_id": "t1", "signal_type": "like"},
    )
    assert unauth.status_code == 401

    token_a, user_a = _create_anon_session(client)
    _token_b, user_b = _create_anon_session(client)

    # Cross-user -> 403
    cross = client.post(
        "/recommendations/feedback",
        json={"session_token": token_a, "user_id": user_b, "track_id": "t1", "signal_type": "like"},
    )
    assert cross.status_code == 403

    # Invalid signal -> 400
    bad_sig = client.post(
        "/recommendations/feedback",
        json={"session_token": token_a, "track_id": "t1", "signal_type": "invalid_sig_xyz"},
    )
    assert bad_sig.status_code == 400

    # Valid signal -> 200 & taste_profile_updated
    captured = []
    monkeypatch.setattr(
        taste_evolution,
        "update_evolving_taste_profile",
        lambda **kw: captured.append(kw) or {"updated": True},
        raising=False,
    )
    ok_resp = client.post(
        "/recommendations/feedback",
        json={
            "session_token": token_a,
            "user_id": user_a,
            "track_id": "t_m11_7",
            "signal_type": "like",
        },
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["ok"] is True
    assert body["taste_profile_updated"] is True
    assert len(captured) == 1
    assert str(captured[0]["user_id"]) == user_a


# ──────────────────────────────────────────────────────────────────────────────
# 5. Frontend UX contracts & node --check
# ──────────────────────────────────────────────────────────────────────────────


def test_frontend_m11_7_slider_aria_breakdown_and_empty_states():
    html = FRONTEND_HTML.read_text(encoding="utf-8")

    # Accessible slider + dynamic labels
    assert 'id="intel-exploration-slider"' in html
    assert 'aria-label="Familiar vs Discovery balance"' in html
    assert 'aria-valuetext=' in html
    assert 'id="intel-exploration-label"' in html
    for label_text in ("Familiar Focus", "Balanced", "Discovery Focus"):
        assert label_text in html, f"Missing slider label state: {label_text}"

    # Slider input/change wiring triggers loadDiscoveryFeed
    assert "intelSliderEl.addEventListener('input', syncIntelLabel)" in html
    assert "loadDiscoveryFeed(sonicState.activeFeedMode || 'for_you')" in html

    # Breakdown & empty/unavailable/error states
    assert "rec-intel-breakdown" in html
    assert "renderRecommendationsEmpty" in html
    assert "unavailable:" in html
    assert 'role="status" aria-live="polite"' in html


def test_frontend_m11_7_inline_scripts_pass_node_check():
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
