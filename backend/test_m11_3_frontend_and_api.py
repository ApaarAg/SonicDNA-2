"""Tests for M11.3 API endpoints, frontend contracts, and CI workflow."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import main

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND_HTML = REPO_ROOT / "frontend" / "index.html"
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"


@pytest.fixture()
def client():
    return TestClient(main.app)


# ──────────────────────────────────────────────────────────────────────────────
# 1. GET /providers/health
# ──────────────────────────────────────────────────────────────────────────────


def test_providers_health_sanitizes_secrets_from_router(client, monkeypatch):
    class _FakeRouter:
        def get_health(self):
            return {
                "providers": {
                    "jamendo": {
                        "healthy": True,
                        "circuit_state": "closed",
                        "client_id": "DO_NOT_LEAK_ID",
                        "client_secret": "DO_NOT_LEAK_SECRET",
                        "api_key": "AIzaSecretKey",
                        "token": "tok_123",
                    },
                    "ytmusic_discovery": {
                        "healthy": True,
                        "circuit_state": "closed",
                        "authorization": "Bearer xyz",
                    },
                }
            }

    monkeypatch.setattr(main, "_get_music_provider_router", lambda: _FakeRouter())
    resp = client.get("/providers/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is True
    assert body["degraded"] is False
    assert "jamendo" in body["providers"]
    jamendo = body["providers"]["jamendo"]
    assert jamendo["healthy"] is True
    assert jamendo["circuit_state"] == "closed"
    for forbidden in ("client_id", "client_secret", "api_key", "token"):
        assert forbidden not in jamendo
    assert "authorization" not in body["providers"]["ytmusic_discovery"]
    assert "DO_NOT_LEAK" not in resp.text
    assert "AIzaSecretKey" not in resp.text


def test_providers_health_graceful_fallback_when_unavailable(client, monkeypatch):
    monkeypatch.setattr(main, "_get_music_provider_router", lambda: None)
    monkeypatch.setattr(main, "_get_music_provider_registry", lambda: None)
    resp = client.get("/providers/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is False
    assert body["degraded"] is True
    assert body["providers"] == {}


# ──────────────────────────────────────────────────────────────────────────────
# 2. GET /providers/search (router + vocal/version filters + offset)
# ──────────────────────────────────────────────────────────────────────────────


def test_providers_search_uses_router_and_filters(client, monkeypatch):
    captured = {}

    class _FakeRouter:
        def search(
            self,
            q,
            provider="all",
            provider_ids=None,
            limit=12,
            offset=0,
            verify_embed=False,
            adaptive=True,
            vocal_filter=None,
            version_filter=None,
        ):
            captured.update(
                {
                    "q": q,
                    "provider": provider,
                    "limit": limit,
                    "offset": offset,
                    "adaptive": adaptive,
                    "vocal_filter": vocal_filter,
                    "version_filter": version_filter,
                }
            )
            return {
                "tracks": [
                    {
                        "track_id": "t1",
                        "track_name": "Ocean Drift",
                        "artist_name": "Aether",
                        "vocal_status": "instrumental",
                        "track_version": "acoustic",
                    },
                    {
                        "track_id": "t2",
                        "track_name": "City Lights",
                        "artist_name": "Nova",
                        "vocal_status": "vocal",
                        "track_version": "original",
                    },
                ]
            }

    monkeypatch.setattr(main, "_get_music_provider_router", lambda: _FakeRouter())
    resp = client.get(
        "/providers/search",
        params={
            "q": "ambient",
            "adaptive": "false",
            "offset": 1,
            "vocal_filter": "instrumental",
            "version_filter": "acoustic",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert captured["adaptive"] is False
    assert captured["offset"] == 1
    assert captured["vocal_filter"] == "instrumental"
    assert captured["version_filter"] == "acoustic"
    assert body["count"] == 1
    assert body["tracks"][0]["track_id"] == "t1"


def test_providers_search_falls_back_to_registry_with_offset(client, monkeypatch):
    class _FakeRegistry:
        def search_all(self, q, provider_ids=None, limit=12, verify_embed=False):
            return {
                "tracks": [
                    {"track_id": "r1", "track_name": "First", "artist_name": "Art1", "vocal_status": "vocal"},
                    {"track_id": "r2", "track_name": "Second", "artist_name": "Art2", "vocal_status": "instrumental"},
                    {"track_id": "r3", "track_name": "Third", "artist_name": "Art3", "vocal_status": "instrumental"},
                ]
            }

    monkeypatch.setattr(main, "_get_music_provider_router", lambda: None)
    monkeypatch.setattr(main, "_get_music_provider_registry", lambda: _FakeRegistry())

    resp = client.get(
        "/providers/search",
        params={"q": "synth", "limit": 1, "offset": 1, "vocal_filter": "instrumental"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 1
    assert body["tracks"][0]["track_id"] == "r3"


# ──────────────────────────────────────────────────────────────────────────────
# 3. POST /providers/playback/select (route selection + SSRF + embed pinning)
# ──────────────────────────────────────────────────────────────────────────────


def test_playback_select_local_and_jamendo_and_embed_pinning(client):
    # Local audio
    r_local = client.post(
        "/providers/playback/select",
        json={"track": {"track_id": "loc1", "playback_url": "/real-audio/ambient_01.mp3"}},
    )
    assert r_local.status_code == 200
    assert r_local.json()["route"] == "local_audio"
    assert r_local.json()["playable"] is True

    # Jamendo stream (requires verified CC license)
    r_jam = client.post(
        "/providers/playback/select",
        json={
            "track": {
                "track_id": "jam1",
                "provider": "jamendo",
                "license_id": "cc-by-4.0",
                "playback_url": "https://prod-1.storage.jamendo.com/track123.mp3",
            }
        },
    )
    assert r_jam.status_code == 200
    assert r_jam.json()["route"] == "jamendo_stream"
    assert r_jam.json()["playable"] is True

    # Jamendo without license metadata is safely marked unavailable
    r_jam_unlicensed = client.post(
        "/providers/playback/select",
        json={
            "track": {
                "track_id": "jam_nolic",
                "provider": "jamendo",
                "playback_url": "https://prod-1.storage.jamendo.com/track123.mp3",
            }
        },
    )
    assert r_jam_unlicensed.status_code == 200
    assert r_jam_unlicensed.json()["route"] == "unavailable"
    assert r_jam_unlicensed.json()["playable"] is False

    # YouTube embed rewritten/pinned to youtube-nocookie.com
    r_yt = client.post(
        "/providers/playback/select",
        json={
            "track": {
                "track_id": "yt1",
                "embed_url": "https://www.youtube.com/embed/dQw4w9WgXcQ",
            }
        },
    )
    assert r_yt.status_code == 200
    assert r_yt.json()["playback_mode"] == "youtube_embed"
    assert r_yt.json()["embed_url"] == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"track": {"playback_url": "http://127.0.0.1:8080/internal.mp3"}},
        {"track": {"playback_url": "http://169.254.169.254/latest/meta-data"}},
        {"track": {"playback_url": "https://localhost/secret.mp3"}},
        {"track": {"playback_url": "javascript:alert(1)"}},
        {"track": {"embed_url": "https://evil.example.com/embed/dQw4w9WgXcQ"}},
        {"track": {"external_url": "http://10.0.0.1/admin"}},
    ],
)
def test_playback_select_rejects_ssrf_and_unpinned_embeds(client, bad_payload):
    resp = client.post("/providers/playback/select", json=bad_payload)
    assert resp.status_code == 400


def test_playback_select_uses_service_selector_and_revalidates(client, monkeypatch):
    def _fake_selector(track, **kwargs):
        return {
            "playable": True,
            "playback_mode": "youtube_embed",
            "route": "youtube_embed",
            "embed_url": "https://www.youtube.com/embed/abc123XYZ00",
        }

    monkeypatch.setattr(main.playback_service, "select_playback_route", _fake_selector, raising=False)
    resp = client.post("/providers/playback/select", json={"track": {"track_id": "t99"}})
    assert resp.status_code == 200
    assert resp.json()["embed_url"] == "https://www.youtube-nocookie.com/embed/abc123XYZ00"


# ──────────────────────────────────────────────────────────────────────────────
# 4. POST /recommendations/feedback (auth & cross-user isolation)
# ──────────────────────────────────────────────────────────────────────────────


def test_recommendations_feedback_rejects_unauthenticated(client):
    resp = client.post(
        "/recommendations/feedback",
        json={"track_id": "t1", "signal_type": "like"},
    )
    assert resp.status_code == 401


def test_recommendations_feedback_rejects_cross_user(client, monkeypatch):
    monkeypatch.setattr(main, "get_user_by_id", lambda uid: {"id": uid, "token_version": 1})
    tok_alice = main.make_session_token("user_alice", token_version=1)
    resp = client.post(
        "/recommendations/feedback",
        json={
            "session_token": tok_alice,
            "user_id": "user_bob",
            "track_id": "t1",
            "signal_type": "like",
        },
    )
    assert resp.status_code == 403


def test_recommendations_feedback_rejects_invalid_signal(client, monkeypatch):
    monkeypatch.setattr(main, "get_user_by_id", lambda uid: {"id": uid, "token_version": 1})
    tok_alice = main.make_session_token("user_alice", token_version=1)
    resp = client.post(
        "/recommendations/feedback",
        json={
            "session_token": tok_alice,
            "user_id": "user_alice",
            "track_id": "t1",
            "signal_type": "not_a_real_signal",
        },
    )
    assert resp.status_code == 400


@pytest.mark.parametrize(
    "signal_type",
    [
        "like",
        "dislike",
        "skip",
        "replay",
        "completed_listen",
        "playlist_add",
        "manual_search",
        "vocal_preference",
    ],
)
def test_recommendations_feedback_records_valid_signals(client, monkeypatch, signal_type):
    calls = []

    def _fake_record(**kwargs):
        calls.append(kwargs)
        return {"stored": True, "signal_kind": kwargs.get("signal_kind")}

    monkeypatch.setattr(main, "get_user_by_id", lambda uid: {"id": uid, "token_version": 1})
    fake_rec_mod = SimpleNamespace(record_user_feedback_signal=_fake_record)
    monkeypatch.setitem(sys.modules, "recommendations", fake_rec_mod)

    tok_alice = main.make_session_token("user_alice", token_version=1)
    resp = client.post(
        "/recommendations/feedback",
        json={
            "session_token": tok_alice,
            "user_id": "user_alice",
            "track_id": "track_42",
            "signal_type": signal_type,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["recorded"] is True
    assert body["user_id"] == "user_alice"
    assert body["signal_type"] == signal_type
    assert len(calls) == 1
    assert calls[0]["user_id"] == "user_alice"
    assert calls[0]["signal_kind"] == signal_type


# ──────────────────────────────────────────────────────────────────────────────
# 5. Frontend HTML/JS contracts + node --check
# ──────────────────────────────────────────────────────────────────────────────


def test_frontend_html_contracts():
    html_text = FRONTEND_HTML.read_text(encoding="utf-8")

    # Version badges (non-original)
    for ver in ("LIVE", "REMIX", "ACOUSTIC", "REMASTER", "INSTRUMENTAL", "COVER"):
        assert ver in html_text

    # 5-class vocal/instrumental badges
    for v_cls in ("VOCAL", "INSTRUMENTAL", "MINIMAL VOCAL", "MIXED", "SPOKEN WORD"):
        assert v_cls in html_text

    # Provider attribution badges
    for p_badge in ("LOCAL AUDIO", "JAMENDO CC", "YOUTUBE EMBED", "YOUTUBE MUSIC ↗"):
        assert p_badge in html_text

    # Clean UNAVAILABLE state
    assert "UNAVAILABLE" in html_text
    assert "rec-unavailable-box" in html_text

    # Unified queue playback + YouTube embed handoff
    assert "playQueueIndex" in html_text
    assert "openYoutubeEmbedModal(target)" in html_text
    assert "/recommendations/feedback" in html_text


def test_frontend_inline_scripts_pass_node_check():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node is not installed in PATH")

    html_text = FRONTEND_HTML.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html_text, re.DOTALL | re.IGNORECASE)
    assert len(scripts) > 0

    for idx, js in enumerate(scripts):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(js)
            tmp_path = pathlib.Path(f.name)
        try:
            res = subprocess.run([node_bin, "--check", str(tmp_path)], check=False, capture_output=True, text=True)
            assert res.returncode == 0, f"Inline script #{idx} failed node --check:\n{res.stderr}"
        finally:
            tmp_path.unlink(missing_ok=True)


def test_ci_workflow_includes_jamendo_live_job():
    ci_text = CI_YML.read_text(encoding="utf-8")
    assert "jamendo-live-integration:" in ci_text
    assert "SONICDNA_RUN_LIVE_JAMENDO" in ci_text
    assert "secrets.JAMENDO_CLIENT_ID" in ci_text
    assert "test_m11_3_jamendo_live.py" in ci_text


def test_providers_health_real_router_health_snapshot(client):
    """Unmocked test: GET /providers/health reads real ProviderHealthTracker.health_snapshot()."""
    import music_providers

    router = music_providers.get_default_router()
    router.health_tracker.reset("jamendo")
    router.health_tracker.record_failure("jamendo", "http_500", latency_ms=123.0)
    try:
        res = client.get("/providers/health")
        assert res.status_code == 200
        body = res.json()
        assert body["available"] is True
        assert "jamendo" in body["providers"]
        assert body["providers"]["jamendo"]["failure_count"] >= 1
    finally:
        router.health_tracker.reset("jamendo")


def test_recommendations_feedback_real_unmocked_service(client):
    """Unmocked test: POST /recommendations/feedback calls real recommendations.record_user_feedback_signal."""
    import recommendations

    reg = client.post(
        "/auth/register",
        json={
            "email": "m11_3_unmocked_fb@example.com",
            "password": "StrongPassword!123",
            "display_name": "M11_3 Unmocked FB",
        },
    )
    assert reg.status_code in (200, 201), reg.text
    reg_data = reg.json()
    token = reg_data["session_token"]
    user_id = reg_data.get("user_id") or (reg_data.get("user") or {}).get("id") or reg_data.get("id")
    try:
        res_like = client.post(
            "/recommendations/feedback",
            json={
                "session_token": token,
                "user_id": user_id,
                "track_id": "real_fb_1",
                "track_name": "Real Song",
                "artist_name": "Real Artist",
                "signal_type": "like",
            },
        )
        assert res_like.status_code == 200, res_like.text
        assert res_like.json()["ok"] is True

        res_vp = client.post(
            "/recommendations/feedback",
            json={
                "session_token": token,
                "user_id": user_id,
                "track_id": "real_fb_2",
                "signal_type": "vocal_preference",
                "value": "instrumental",
            },
        )
        assert res_vp.status_code == 200, res_vp.text
        assert res_vp.json()["ok"] is True
    finally:
        recommendations.clear_user_feedback_store(user_id)
