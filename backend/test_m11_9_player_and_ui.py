"""
M11.9 Tests: In-App YouTube IFrame Player API, Real Album Artwork Provenance,
and Interactive Listening Queue UI contracts.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as backend_main  # noqa: E402

INDEX_HTML = ROOT / "frontend" / "index.html"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(backend_main.app)


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/user/session", json={"display_name": "m11_9_player_test"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    token = data.get("session_token") or data.get("token")
    assert token, f"Missing session token in response: {data}"
    return {"Authorization": f"Bearer {token}"}


class TestM119ArtworkAndPlayabilityNormalization:
    def test_valid_11char_youtube_video_id_thumbnail_fallback(self):
        track = {
            "id": "yt-test-1",
            "title": "Sample Track",
            "artist": "Sample Artist",
            "video_id": "dQw4w9WgXcQ",
            "playback_mode": "youtube_embed",
            "embed_url": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
        }
        norm = backend_main._normalize_user_recommendation_track(track, 0)
        assert norm["artwork_url"] == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"
        assert norm["artwork_source"] == "youtube_thumbnail"
        assert norm["artwork_verified"] is True
        assert norm["playability_status"] == "playable"

    def test_invalid_youtube_video_id_rejected(self):
        track = {
            "id": "yt-bad-1",
            "title": "Bad ID Track",
            "artist": "Artist",
            "video_id": "short",
        }
        norm = backend_main._normalize_user_recommendation_track(track, 0)
        assert norm["artwork_url"] is None
        assert norm["artwork_source"] in (None, "none")
        assert norm["artwork_verified"] is False
        assert norm["playability_status"] == "metadata_only"

    @pytest.mark.parametrize(
        "unsafe_url",
        [
            "javascript:alert(1)",
            "data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=",
            "vbscript:msgbox(1)",
            "file:///etc/passwd",
            "//evil.example.com/img.jpg",
        ],
    )
    def test_rejects_unsafe_artwork_urls(self, unsafe_url: str):
        track = {
            "id": "unsafe-art-1",
            "title": "Unsafe Artwork",
            "artist": "Artist",
            "artwork_url": unsafe_url,
            "album_image": unsafe_url,
        }
        norm = backend_main._normalize_user_recommendation_track(track, 0)
        assert norm["artwork_url"] is None
        assert norm["album_image"] is None

    def test_explicit_https_artwork_preserved(self):
        track = {
            "id": "safe-art-1",
            "title": "Verified Cover",
            "artist": "Artist",
            "artwork_url": "https://usercontent.jamendo.com/covers/album-1.jpg",
            "artwork_source": "provider_cover",
            "artwork_verified": True,
        }
        norm = backend_main._normalize_user_recommendation_track(track, 0)
        assert norm["artwork_url"] == "https://usercontent.jamendo.com/covers/album-1.jpg"
        assert norm["artwork_verified"] is True

        untrusted = {
            "id": "bad-art-host",
            "title": "Untrusted Host Cover",
            "artist": "Artist",
            "artwork_url": "https://evil.example.com/tracker.jpg",
        }
        norm_bad = backend_main._normalize_user_recommendation_track(untrusted, 0)
        assert norm_bad["artwork_url"] is None
        assert norm["artwork_source"] == "jamendo_cover"
        assert norm["artwork_verified"] is True


class TestM119PlaybackEndpoints:
    @pytest.mark.parametrize(
        "code,expected_status,expected_reason",
        [
            (2, "unavailable", "invalid_video_id"),
            (5, "provider_error", "html5_player_error"),
            (100, "unavailable", "video_not_found"),
            (101, "embedding_restricted", "embedding_disabled_by_owner"),
            (150, "embedding_restricted", "embedding_disabled_by_owner"),
        ],
    )
    def test_report_error_normalizes_youtube_codes(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        code: int,
        expected_status: str,
        expected_reason: str,
    ):
        resp = client.post(
            "/playback/report-error",
            headers=auth_headers,
            json={
                "track_id": "yt-missing-id-001",
                "error_code": code,
                "provider": "youtube_embed",
                "title": "Test Song",
                "artist": "Test Artist",
                "video_id": "dQw4w9WgXcQ",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert body["playable"] is False
        assert body["playability_status"] == expected_status
        assert body["failure_reason"] == expected_reason
        assert body["error_code"] == code
        assert body["recovered"] is False
        assert body["external_url"].startswith("https://music.youtube.com/")

    @pytest.mark.parametrize(
        "code,expected_status",
        [
            (2, "unavailable"),
            (5, "provider_error"),
            (100, "unavailable"),
            (101, "embedding_restricted"),
            (150, "embedding_restricted"),
        ],
    )
    def test_recover_never_fabricates_playable_for_youtube_errors(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        code: int,
        expected_status: str,
    ):
        resp = client.post(
            "/playback/recover",
            headers=auth_headers,
            json={
                "track_id": "yt-recover-id-001",
                "error_code": code,
                "provider": "youtube_embed",
                "title": "Blocked Song",
                "artist": "Artist",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert body["playable"] is False
        assert body["recovered"] is False
        assert body["replacement_candidate"] is None
        assert body["playability_status"] == expected_status
        assert body["external_url"].startswith("https://music.youtube.com/")

    def test_resolve_nonexistent_track_returns_404(self, client: TestClient):
        resp = client.post(
            "/playback/resolve",
            json={"track_id": "definitely-nonexistent-track-id-m119"},
        )
        assert resp.status_code == 404


class TestM119FrontendContracts:
    @pytest.fixture(scope="class")
    def html(self) -> str:
        return INDEX_HTML.read_text(encoding="utf-8")

    def test_youtube_iframe_api_loader_and_single_player_guard(self, html: str):
        assert "https://www.youtube.com/iframe_api" in html
        assert "window.__ytApiLoadPromise" in html
        assert "let ytApiPlayer = null;" in html
        assert "new YT.Player(" in html
        assert "youtube-nocookie.com" in html
        assert 'id="yt-embed-iframe"' in html

    def test_youtube_error_code_handlers_present(self, html: str):
        for code in ("2:", "5:", "100:", "101:", "150:"):
            assert code in html, f"Missing YT error code mapping for {code}"
        assert "/playback/recover" in html
        assert "ytAutoRecoveryAttempted" in html

    def test_square_lazy_artwork_and_onerror_fallback(self, html: str):
        assert 'loading="lazy"' in html
        assert "aspect-square" in html
        assert "object-cover" in html
        assert "onerror=" in html
        assert "resolveClientArtworkUrl" in html

    def test_queue_drawer_and_mini_player_controls(self, html: str):
        for element_id in (
            "sonic-mini-player",
            "mini-queue-toggle",
            "mini-volume-slider",
            "mini-seek-slider",
            "mini-playback-status",
            "sonic-queue-drawer",
            "sonic-queue-list",
            "sonic-queue-clear-btn",
            "sonic-queue-close-btn",
        ):
            assert f'id="{element_id}"' in html, f"Missing element #{element_id}"
        assert "addToListeningQueue" in html
        assert "removeFromListeningQueue" in html
        assert "rec-queue-add-btn" in html
        assert "rec-queue-next-btn" in html

    def test_preserves_zero_spotify_login_ui_and_aria_slider(self, html: str):
        assert 'id="intel-exploration-slider"' in html
        assert "aria-valuetext=" in html
        assert "Connect Spotify" not in html
        assert "Login with Spotify" not in html

    def test_inline_scripts_pass_node_check(self, html: str):
        node_bin = shutil.which("node")
        if not node_bin:
            pytest.skip("node binary not found on PATH")
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S | re.I)
        assert scripts, "No inline <script> blocks found in index.html"
        for idx, script in enumerate(scripts):
            if not script.strip():
                continue
            with tempfile.NamedTemporaryFile(
                mode="w",
                suffix=f"_inline_{idx}.js",
                encoding="utf-8",
                delete=False,
            ) as tmp:
                tmp.write(script)
                tmp_path = Path(tmp.name)
            try:
                proc = subprocess.run(
                    [node_bin, "--check", str(tmp_path)],
                    capture_output=True,
                    text=True,
                )
                assert proc.returncode == 0, (
                    f"Inline script #{idx} failed node --check:\n{proc.stderr}\n{proc.stdout}"
                )
            finally:
                tmp_path.unlink(missing_ok=True)
