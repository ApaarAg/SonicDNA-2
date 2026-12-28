"""Tests for M11.4 music discovery endpoints, frontend tabs/cards, and JS syntax."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import tempfile

import main
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND_HTML = REPO_ROOT / "frontend" / "index.html"

VALID_FEED_MODES = (
    "for_you",
    "trending",
    "classics",
    "similar",
    "instrumentals",
    "independent",
)


@pytest.fixture()
def client():
    return TestClient(main.app)


# ──────────────────────────────────────────────────────────────────────────────
# 1. GET /music/trending
# ──────────────────────────────────────────────────────────────────────────────


def test_music_trending_uses_music_providers_get_trending_tracks(client, monkeypatch):
    captured = {}

    def _fake_trending(region="IN", limit=20):
        captured["region"] = region
        captured["limit"] = limit
        return {
            "tracks": [
                {
                    "track_id": "yt_tr_1",
                    "track_name": "Kesariya",
                    "artist_name": "Arijit Singh",
                    "release_year": 2022,
                    "popularity_tier": "trending",
                    "vocal_status": "vocal",
                }
            ]
        }

    monkeypatch.setattr(main.music_providers, "get_trending_tracks", _fake_trending, raising=False)
    resp = client.get("/music/trending", params={"region": "in", "limit": 10})
    assert resp.status_code == 200
    body = resp.json()
    assert captured == {"region": "IN", "limit": 10}
    assert body["region"] == "IN"
    assert body["available"] is True
    assert body["degraded"] is False
    assert body["count"] == 1
    assert body["tracks"][0]["track_id"] == "yt_tr_1"


def test_music_trending_falls_back_to_charts_and_degrades_gracefully(client, monkeypatch):
    monkeypatch.setattr(main.music_providers, "get_trending_tracks", None, raising=False)
    monkeypatch.setattr(main, "_get_music_provider_router", lambda: None)
    monkeypatch.setattr(
        main,
        "get_provider_charts",
        lambda country="ZZ": {
            "country": country,
            "available": True,
            "degraded": False,
            "tracks": [
                {"track_id": "ch_1", "track_name": "Chart Hit", "artist_name": "Artist One"},
            ],
        },
    )

    resp = client.get("/music/trending", params={"region": "IN", "limit": 5})
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is True
    assert body["count"] == 1
    assert body["tracks"][0]["track_id"] == "ch_1"

    # Now both unavailable -> clean degraded empty response
    monkeypatch.setattr(
        main,
        "get_provider_charts",
        lambda country="ZZ": {"country": country, "tracks": [], "available": False, "degraded": True},
    )
    resp2 = client.get("/music/trending", params={"region": "IN"})
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert body2["available"] is False
    assert body2["degraded"] is True
    assert body2["tracks"] == []
    assert body2["count"] == 0


# ──────────────────────────────────────────────────────────────────────────────
# 2. GET /music/classics
# ──────────────────────────────────────────────────────────────────────────────


def test_music_classics_calls_discover_classic_tracks(client, monkeypatch):
    captured = {}

    class _FakeRecMod:
        @staticmethod
        def discover_classic_tracks(language=None, genre=None, artist=None, era=None, limit=20):
            captured.update(
                {
                    "language": language,
                    "genre": genre,
                    "artist": artist,
                    "era": era,
                    "limit": limit,
                }
            )
            return {
                "tracks": [
                    {
                        "track_id": "cl_1",
                        "track_name": "Lag Ja Gale",
                        "artist_name": "Lata Mangeshkar",
                        "release_year": 1964,
                        "song_category": "classic",
                        "vocal_status": "vocal",
                    }
                ]
            }

    monkeypatch.setattr(main, "_get_recommendations_module", lambda: _FakeRecMod())
    resp = client.get(
        "/music/classics",
        params={"language": "Hindi", "genre": "Bollywood", "artist": "Lata", "era": "1960s", "limit": 15},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert captured == {
        "language": "Hindi",
        "genre": "Bollywood",
        "artist": "Lata",
        "era": "1960s",
        "limit": 15,
    }
    assert body["available"] is True
    assert body["degraded"] is False
    assert body["count"] == 1
    assert body["tracks"][0]["track_id"] == "cl_1"


def test_music_classics_degrades_gracefully_when_unavailable(client, monkeypatch):
    monkeypatch.setattr(main, "_get_recommendations_module", lambda: None)
    resp = client.get("/music/classics", params={"era": "1990s"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is False
    assert body["degraded"] is True
    assert body["tracks"] == []
    assert body["filters"]["era"] == "1990s"


# ──────────────────────────────────────────────────────────────────────────────
# 3. GET /music/feed
# ──────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("mode", VALID_FEED_MODES)
def test_music_feed_supports_all_six_modes(client, monkeypatch, mode):
    captured = {}

    class _FakeRecMod:
        @staticmethod
        def generate_discovery_feed(mode="for_you", region="IN", limit=12, user_id=None):
            captured.update({"mode": mode, "region": region, "limit": limit})
            return {
                "tracks": [
                    {
                        "track_id": f"feed_{mode}_1",
                        "track_name": f"Track {mode}",
                        "artist_name": "Sonic Artist",
                    }
                ]
            }

    monkeypatch.setattr(main, "_get_recommendations_module", lambda: _FakeRecMod())
    resp = client.get("/music/feed", params={"mode": mode, "region": "in", "limit": 8})
    assert resp.status_code == 200
    body = resp.json()
    assert captured == {"mode": mode, "region": "IN", "limit": 8}
    assert body["mode"] == mode
    assert body["region"] == "IN"
    assert body["available"] is True
    assert body["degraded"] is False
    assert body["count"] == 1
    assert body["tracks"][0]["track_id"] == f"feed_{mode}_1"


def test_music_feed_rejects_invalid_mode_with_400(client):
    resp = client.get("/music/feed", params={"mode": "nonexistent_mode"})
    assert resp.status_code == 400
    assert "Invalid feed mode" in resp.json()["detail"]


def test_music_feed_degrades_gracefully_when_generator_missing(client, monkeypatch):
    monkeypatch.setattr(main, "_get_recommendations_module", lambda: None)
    resp = client.get("/music/feed", params={"mode": "for_you", "region": "IN"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "for_you"
    assert body["available"] is False
    assert body["degraded"] is True
    assert body["tracks"] == []


# ──────────────────────────────────────────────────────────────────────────────
# 4. Frontend HTML/JS Contracts & node --check
# ──────────────────────────────────────────────────────────────────────────────


def test_frontend_m11_4_discovery_tabs_default_external_and_card_badges():
    html = FRONTEND_HTML.read_text(encoding="utf-8")

    # 1. Feed mode tabs present with all 6 data-feed-mode values
    assert 'id="discovery-feed-tabs"' in html
    for mode in VALID_FEED_MODES:
        assert f'data-feed-mode="{mode}"' in html

    # 2. loadDiscoveryFeed wired to /music/feed
    assert "async function loadDiscoveryFeed(" in html
    assert "/music/feed?" in html

    # 3. #nl-include-external defaults to checked
    assert re.search(r'<input\s+[^>]*id="nl-include-external"[^>]*\bchecked\b', html)

    # 4. buildTrackCardHtml renders release_year, TRENDING/CLASSIC badge, and song_category / vocal badge
    assert "t.release_year" in html
    assert "rec-release-year" in html
    assert "t.popularity_tier" in html
    assert "t.song_category" in html
    assert "TRENDING" in html
    assert "CLASSIC" in html
    assert "rec-tier-badge" in html
    assert "rec-vocal-badge" in html

    # 5. Existing SonicDNA sections preserved
    assert 'id="nl-discovery-panel"' in html
    assert 'id="rec-grid"' in html


def test_frontend_inline_scripts_pass_node_check():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not installed in environment")

    html = FRONTEND_HTML.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE)
    assert len(scripts) >= 1

    with tempfile.TemporaryDirectory() as tmpdir:
        for idx, code in enumerate(scripts):
            script_path = pathlib.Path(tmpdir) / f"inline_{idx}.js"
            script_path.write_text(code, encoding="utf-8")
            proc = subprocess.run(
                [node_bin, "--check", str(script_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"Inline script {idx} failed node --check: {proc.stderr}"


def test_unmocked_music_feed_all_modes_including_similar_and_classics(client):
    """Unmocked regression test: all 6 feed modes (including similar & trending) + classics succeed."""
    for mode in ("for_you", "trending", "classics", "similar", "instrumentals", "independent"):
        res = client.get(f"/music/feed?mode={mode}&limit=5")
        assert res.status_code == 200, f"mode={mode} returned {res.status_code}"
        body = res.json()
        assert body["available"] is True, f"mode={mode} unavailable: {body}"
        assert body["degraded"] is False, f"mode={mode} degraded: {body}"
        assert body["count"] >= 1, f"mode={mode} returned 0 tracks: {body}"

    res_cls = client.get("/music/classics?limit=5")
    assert res_cls.status_code == 200
    assert res_cls.json()["count"] >= 1
    assert res_cls.json()["tracks"][0].get("popularity_tier") == "classic"
