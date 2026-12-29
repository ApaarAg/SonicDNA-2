"""
M11.8 Workstream tests: Complete Spotify Login Removal & Frontend Language/Playback UX.

Verifies:
- All 7 /spotify/* OAuth routes are unregistered and return 404.
- App validates and boots cleanly with zero Spotify env vars (no warnings/errors about Spotify).
- frontend/index.html and frontend/login.html contain no Spotify login buttons,
  OAuth calls, or `step: 'spotify'`.
- Inline JavaScript in frontend/index.html and frontend/login.html passes `node --check`.
- Region -> language defaulting and parameter propagation on /intelligence/recommend
  and /providers/search.
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

import main

REPO_ROOT = Path(__file__).resolve().parent.parent

REMOVED_SPOTIFY_ROUTES = [
    ("GET", "/spotify/login"),
    ("GET", "/spotify/callback"),
    ("GET", "/spotify/capabilities"),
    ("POST", "/spotify/demo/connect"),
    ("GET", "/spotify/status"),
    ("POST", "/spotify/disconnect"),
    ("POST", "/spotify/save_track"),
]


def test_removed_spotify_routes_not_registered():
    registered_paths = {getattr(r, "path", "") for r in main.app.routes}
    for _method, path in REMOVED_SPOTIFY_ROUTES:
        assert path not in registered_paths, f"Route {path} should have been removed"


def test_removed_spotify_routes_return_404():
    with TestClient(main.app) as client:
        for method, path in REMOVED_SPOTIFY_ROUTES:
            if method == "GET":
                resp = client.get(path)
            else:
                resp = client.post(path, json={"session_token": "tok"})
            assert resp.status_code == 404, f"{method} {path} returned {resp.status_code}, expected 404"


def test_app_boots_cleanly_with_zero_spotify_env_vars(monkeypatch):
    for var in (
        "SPOTIFY_CLIENT_ID",
        "SPOTIFY_CLIENT_SECRET",
        "SPOTIFY_REDIRECT_URI",
        "SPOTIFY_TOKEN_ENCRYPTION_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("SONICDNA_ENV", "development")

    report = main.validate_deployment_environment()
    all_messages = " ".join(report["warnings"] + report["errors"]).lower()
    assert "spotify" not in all_messages, f"Unexpected Spotify config message: {all_messages}"

    with TestClient(main.app) as client:
        health = client.get("/health")
        assert health.status_code == 200


def test_frontend_has_no_spotify_login_or_oauth_ui():
    index_html = (REPO_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    login_html = (REPO_ROOT / "frontend" / "login.html").read_text(encoding="utf-8")

    forbidden_index = [
        "step: 'spotify'",
        "step = 'spotify'",
        "fetchSpotifyCapabilities",
        "checkSpotifyStatus",
        "/spotify/capabilities",
        "/spotify/status",
        "/spotify/disconnect",
        "/spotify/save_track",
        "btn-spotify-connect",
        "btn-spotify-disconnect",
        "btn-pl-spotify",
        "SPOTIFY OPTIONAL",
        "Connect Spotify",
    ]
    for needle in forbidden_index:
        assert needle not in index_html, f"Found forbidden Spotify reference in index.html: {needle!r}"

    assert "Continue with Spotify" not in login_html
    assert "/spotify/capabilities" not in login_html
    assert "spotify-cap-status" not in login_html
    assert "spotify" not in login_html.lower()
    assert "${API_URL}/auth/login" not in login_html

    # Onboarding must start directly at region selection
    assert "step: 'region'" in index_html


def test_frontend_inline_js_passes_node_check():
    for rel in ("frontend/index.html", "frontend/login.html"):
        html = (REPO_ROOT / rel).read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S | re.I)
        assert scripts, f"Expected inline scripts in {rel}"
        for idx, code in enumerate(scripts):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
                tf.write(code)
                tpath = tf.name
            try:
                proc = subprocess.run(["node", "--check", tpath], capture_output=True, text=True)
                assert proc.returncode == 0, f"{rel} script[{idx}] syntax error:\n{proc.stderr}"
            finally:
                os.unlink(tpath)


def test_region_to_language_mapping():
    assert main._region_to_language("india_tamil") == "tamil"
    assert main._region_to_language("india_hindi") == "hindi"
    assert main._region_to_language("india_malayalam") == "malayalam"
    assert main._region_to_language("india_telugu") == "telugu"
    assert main._region_to_language("india_kannada") == "kannada"
    assert main._region_to_language("india_bengali") == "bengali"
    assert main._region_to_language("india_punjabi") == "punjabi"
    assert main._region_to_language("global_english") == "english"
    assert main._region_to_language("spanish") == "spanish"
    assert main._region_to_language("arabic") == "arabic"
    assert main._region_to_language("") is None


def test_intelligence_recommend_propagates_language_and_flags(monkeypatch):
    captured = {}

    class DummyEngine:
        def recommend(self, **kwargs):
            captured.update(kwargs)
            return {
                "engine": "dummy",
                "tracks": [
                    {
                        "id": "t1",
                        "title": "Test Tamil Track",
                        "artist": "Test Artist",
                        "language": kwargs.get("language"),
                    }
                ],
            }

    class DummyRecMod:
        @staticmethod
        def get_unified_intelligence_engine(user_id=None):
            return DummyEngine()

    monkeypatch.setattr(main, "_get_recommendations_module", lambda: DummyRecMod)

    with TestClient(main.app) as client:
        resp = client.post(
            "/intelligence/recommend",
            json={
                "mode": "for_you",
                "region": "india_tamil",
                "allow_multilingual": False,
                "allow_instrumental": False,
                "limit": 5,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["language"] == "tamil"
        assert data["allow_multilingual"] is False
        assert data["allow_instrumental"] is False
        assert captured["language"] == "tamil"
        assert captured["allow_multilingual"] is False
        assert captured["allow_instrumental"] is False


def test_providers_search_propagates_language_from_region(monkeypatch):
    captured = {}

    class DummyRouter:
        def search(self, query, **kwargs):
            captured["query"] = query
            captured.update(kwargs)
            return {"tracks": []}

    monkeypatch.setattr(main, "_get_music_provider_router", lambda: DummyRouter())

    with TestClient(main.app) as client:
        resp = client.get(
            "/providers/search",
            params={
                "q": "melody",
                "region": "india_malayalam",
                "allow_multilingual": "false",
                "allow_instrumental": "false",
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["language"] == "malayalam"
        assert data["allow_multilingual"] is False
        assert data["allow_instrumental"] is False
        assert captured["language"] == "malayalam"
        assert captured["allow_multilingual"] is False
        assert captured["allow_instrumental"] is False
        assert captured["vocal_filter"] == "vocal"
