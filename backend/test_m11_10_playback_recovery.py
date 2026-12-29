"""
M11.10 Tests: Frontend YouTube Fetch-Error Handling, Direct /playback/recover
Integration with playback_service.recover_playback_track, and Lifecycle Safety.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as backend_main  # noqa: E402
import playback_service  # noqa: E402

INDEX_HTML = ROOT / "frontend" / "index.html"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(backend_main.app)


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/user/session", json={"display_name": "m11_10_recovery_test"})
    assert resp.status_code == 200, resp.text
    token = resp.json().get("session_token") or resp.json().get("token")
    assert token
    return {"Authorization": f"Bearer {token}"}


class TestM1110BackendRecoveryIntegration:
    def test_recover_requires_auth(self, client: TestClient):
        resp = client.post(
            "/playback/recover",
            json={"track_id": "yt-unauth-1", "error_code": 100, "provider": "youtube_embed"},
        )
        assert resp.status_code == 401

    def test_recover_delegates_directly_to_playback_service_and_returns_verified_replacement(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        monkeypatch: pytest.MonkeyPatch,
    ):
        captured: Dict[str, Any] = {}

        def _fake_recover(track, *, error_code=None, failure_reason=None, failed_video_ids=None, max_attempts=2, **kwargs):
            captured["track"] = dict(track)
            captured["error_code"] = error_code
            captured["failure_reason"] = failure_reason
            captured["failed_video_ids"] = list(failed_video_ids or ())
            captured["max_attempts"] = max_attempts
            return {
                "recovered": True,
                "playability_status": "playable",
                "failure_reason": failure_reason or "video_not_found_or_private",
                "candidate": {
                    "track_id": "yt-alt-001",
                    "track_name": "Munbe Vaa",
                    "artist_name": "A.R. Rahman",
                    "video_id": "dQw4w9WgXcQ",
                    "embed_url": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
                    "playback_mode": "youtube_embed",
                    "language": "Tamil",
                },
                "attempts": 1,
                "fallback_external_url": "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
            }

        monkeypatch.setattr(playback_service, "recover_playback_track", _fake_recover)

        resp = client.post(
            "/playback/recover",
            headers=auth_headers,
            json={
                "track_id": "yt-broken-001",
                "error_code": 100,
                "provider": "youtube_embed",
                "title": "Munbe Vaa",
                "artist": "A.R. Rahman",
                "video_id": "badVid00001",
                "language": "Tamil",
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True
        assert body["recovered"] is True
        assert body["playable"] is True
        assert body["playability_status"] == "playable"
        assert body["replacement_candidate"] is not None
        assert body["replacement_candidate"]["video_id"] == "dQw4w9WgXcQ"
        assert body["replacement_candidate"]["artwork_url"] == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"
        assert captured["error_code"] == 100
        assert "badVid00001" in captured["failed_video_ids"]
        assert captured["track"]["language"] == "Tamil"
        assert captured["max_attempts"] <= 3

    def test_recover_handles_service_exception_safely_without_leaking_internals(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        monkeypatch: pytest.MonkeyPatch,
    ):
        def _boom(*args, **kwargs):
            raise RuntimeError("secret_token=abc123 upstream failure")

        monkeypatch.setattr(playback_service, "recover_playback_track", _boom)

        resp = client.post(
            "/playback/recover",
            headers=auth_headers,
            json={
                "track_id": "yt-boom-001",
                "error_code": 5,
                "provider": "youtube_embed",
                "title": "Crash Track",
                "artist": "Artist",
                "video_id": "dQw4w9WgXcQ",
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True
        assert body["recovered"] is False
        assert body["playable"] is False
        assert body["replacement_candidate"] is None
        assert body["playability_status"] == "provider_error"
        assert "secret_token" not in resp.text
        assert "Traceback" not in resp.text

    def test_recover_deduplicates_in_flight_request_and_cleans_up(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        monkeypatch: pytest.MonkeyPatch,
    ):
        me = client.get("/auth/me", headers=auth_headers).json()
        uid = me["user_id"]
        inflight_key = f"{uid}:yt-dup-001:dQw4w9WgXcQ"
        with backend_main._playback_recovery_lock:
            backend_main._playback_recovery_in_flight.add(inflight_key)
        try:
            resp = client.post(
                "/playback/recover",
                headers=auth_headers,
                json={
                    "track_id": "yt-dup-001",
                    "error_code": 5,
                    "provider": "youtube_embed",
                    "title": "Dup Track",
                    "artist": "Artist",
                    "video_id": "dQw4w9WgXcQ",
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["recovery_in_progress"] is True
            assert body["recovered"] is False
            assert body["playability_status"] == "verification_pending"
        finally:
            with backend_main._playback_recovery_lock:
                backend_main._playback_recovery_in_flight.discard(inflight_key)


class TestM1110FrontendErrorHandlingContracts:
    def test_handle_youtube_player_error_surfaces_fetch_failures_and_guards_duplicates(self):
        html = INDEX_HTML.read_text(encoding="utf-8")
        assert "const ytRecoveryInFlight = new Set();" in html
        assert "function formatRecoveryFetchError(err)" in html
        assert "ensureSessionTokenSafe" in html
        assert "failed_video_ids:" in html
        fn_src = html[html.index("async function handleYouTubePlayerError"):html.index("function openYoutubeEmbedModal")]
        assert "catch (_) {}" not in fn_src
        assert "Network error while trying to recover playback" in html
        assert "Playback recovery timed out" in html
        assert "temporarily rate-limited" in html
        assert "Invalid recovery response received" in html
        assert "YouTube Player API could not load; using privacy-enhanced embed fallback." in html

    def test_all_inline_scripts_pass_node_check(self):
        node = shutil.which("node")
        if not node:
            pytest.skip("node not installed")
        html = INDEX_HTML.read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S | re.I)
        assert scripts
        for idx, body in enumerate(scripts):
            if not body.strip():
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
                fh.write(body)
                tmp_path = fh.name
            try:
                res = subprocess.run([node, "--check", tmp_path], capture_output=True, text=True)
                assert res.returncode == 0, f"Inline script #{idx} failed node --check: {res.stderr}"
            finally:
                os.unlink(tmp_path)
