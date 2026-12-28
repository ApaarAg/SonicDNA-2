"""
Tests for M11.2 Capability-Separated Music Provider Registry (`music_providers.py`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import MagicMock

import httpx
import pytest

from music_providers import (
    JamendoProvider,
    LocalCatalogProvider,
    ProviderRegistry,
    ProviderTrack,
    YouTubeEmbedPlaybackAdapter,
    YTMusicDiscoveryProvider,
    get_default_registry,
)


class _DummyResponse:
    def __init__(self, status_code: int, payload: Dict[str, Any] | None = None) -> None:
        self.status_code = status_code
        self._payload = payload or {}

    def json(self) -> Dict[str, Any]:
        return self._payload


def test_capability_matrix_separation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JAMENDO_CLIENT_ID", raising=False)
    reg1 = get_default_registry()
    reg2 = get_default_registry()
    assert reg1 is reg2

    caps_by_id = {c.provider_id: c for c in reg1.list_capabilities()}
    assert {"local_catalog", "ytmusic_discovery", "youtube_embed", "jamendo"} <= set(caps_by_id)

    ytm = caps_by_id["ytmusic_discovery"]
    assert ytm.is_official_api is False
    assert ytm.search is True
    assert ytm.direct_playback is False
    assert ytm.embedded_playback is False
    assert ytm.artist_metadata is True
    assert ytm.playlist_support is True

    yt_embed = caps_by_id["youtube_embed"]
    assert yt_embed.is_official_api is True
    assert yt_embed.embedded_playback is True
    assert yt_embed.direct_playback is False
    assert yt_embed.search is False

    local = caps_by_id["local_catalog"]
    assert local.direct_playback is True
    assert local.embedded_playback is False
    assert local.is_official_api is True


def test_ytmusic_discovery_normalization_and_methods() -> None:
    mock_client = MagicMock()
    mock_client.search.return_value = [
        {
            "videoId": "dQw4w9WgXcQ",
            "title": "Test Song",
            "artists": [{"name": "Test Artist", "id": "UC123"}],
            "album": {"name": "Test Album", "id": "MPRE1"},
            "duration": "3:33",
            "thumbnails": [{"url": "https://img.example.com/small.jpg"}, {"url": "https://img.example.com/large.jpg"}],
        }
    ]
    mock_client.get_artist.return_value = {"name": "Test Artist", "channelId": "UC123"}
    mock_client.get_watch_playlist.return_value = {
        "tracks": [
            {"videoId": "dQw4w9WgXcQ", "title": "Test Song", "artists": [{"name": "Test Artist"}]},
            {
                "videoId": "abc12345XYZ",
                "title": "Similar Track",
                "artists": [{"name": "Another Artist"}],
                "length": "4:05",
                "thumbnail": [{"url": "https://img.example.com/sim.jpg"}],
            },
        ]
    }
    mock_client.get_charts.return_value = {
        "songs": {
            "items": [
                {
                    "videoId": "chartVid001",
                    "title": "Chart Hit",
                    "artists": [{"name": "Chart Artist"}],
                    "duration_seconds": 195,
                }
            ]
        },
        "artists": {"items": [{"title": "Chart Artist"}]},
    }
    mock_client.get_mood_categories.return_value = {
        "Moods & moments": [{"title": "Chill", "params": "ggMPOg1uX1JOQWZFeS1BbXc%3D"}]
    }

    provider = YTMusicDiscoveryProvider(client=mock_client, language="en")
    results = provider.search("Test Song", limit=5, filter="songs", verify_embed=False)
    assert len(results) == 1
    track = results[0]
    assert isinstance(track, ProviderTrack)
    assert track.provider_id == "ytmusic_discovery"
    assert track.external_id == "dQw4w9WgXcQ"
    assert track.track_name == "Test Song"
    assert track.artist_name == "Test Artist"
    assert track.album == "Test Album"
    assert track.duration_sec == 213.0
    assert track.artwork_url == "https://img.example.com/large.jpg"
    assert track.direct_audio_url is None
    assert track.availability_state == "embedded_playback_candidate"
    assert track.playback_mode == "youtube_embed"
    assert track.embed_url == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert track.external_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert track.to_dict()["direct_audio_url"] is None

    artist = provider.get_artist("UC123")
    assert artist is not None and artist["name"] == "Test Artist"

    similar = provider.get_similar_tracks("dQw4w9WgXcQ", limit=5)
    assert len(similar) == 1
    assert similar[0].external_id == "abc12345XYZ"
    assert similar[0].duration_sec == 245.0
    assert similar[0].direct_audio_url is None

    charts = provider.get_charts(country="US")
    assert charts["country"] == "US"
    assert len(charts["tracks"]) == 1
    assert charts["tracks"][0]["external_id"] == "chartVid001"
    assert charts["tracks"][0]["direct_audio_url"] is None

    moods = provider.get_mood_categories()
    assert "Moods & moments" in moods


def test_ytmusic_error_handling_is_safe() -> None:
    failing_client = MagicMock()
    failing_client.search.side_effect = RuntimeError("network timeout")
    failing_client.get_artist.side_effect = RuntimeError("network timeout")
    failing_client.get_watch_playlist.side_effect = RuntimeError("network timeout")
    failing_client.get_charts.side_effect = RuntimeError("network timeout")
    failing_client.get_mood_categories.side_effect = RuntimeError("network timeout")

    provider = YTMusicDiscoveryProvider(client=failing_client)
    assert provider.search("anything") == []
    assert provider.get_artist("UC123") is None
    assert provider.get_similar_tracks("abc12345") == []
    assert provider.get_charts("ZZ")["tracks"] == []
    assert provider.get_mood_categories() == {}


def test_youtube_embed_oembed_200_vs_401_and_cache() -> None:
    http_client = MagicMock(spec=httpx.Client)
    http_client.get.side_effect = [
        _DummyResponse(200, {"title": "Embeddable Video"}),
        _DummyResponse(401, {}),
    ]

    adapter = YouTubeEmbedPlaybackAdapter(cache_ttl_sec=60.0, http_client=http_client)

    ok = adapter.resolve_playback("vidOK_12345", verify_embed=True)
    assert ok["availability_state"] == "embedded_playback_candidate"
    assert ok["playback_mode"] == "youtube_embed"
    assert ok["embed_url"] == "https://www.youtube-nocookie.com/embed/vidOK_12345"
    assert ok["external_url"] == "https://www.youtube.com/watch?v=vidOK_12345"

    # Cached hit should not invoke http_client.get again
    ok_cached = adapter.resolve_playback("vidOK_12345", verify_embed=True)
    assert ok_cached == ok
    assert http_client.get.call_count == 1

    # 401 should downgrade cleanly to discovery_only + external_handoff
    blocked = adapter.resolve_playback("vidNO_99999", verify_embed=True)
    assert blocked["availability_state"] == "discovery_only"
    assert blocked["playback_mode"] == "external_handoff"
    assert blocked["embed_url"] is None
    assert blocked["external_url"] == "https://www.youtube.com/watch?v=vidNO_99999"
    assert http_client.get.call_count == 2


def test_jamendo_configured_vs_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JAMENDO_CLIENT_ID", raising=False)
    unconfigured = JamendoProvider()
    assert unconfigured.capabilities.configured is False
    assert "cc_non_commercial_restrictions_apply_per_track" in unconfigured.capabilities.restrictions
    assert unconfigured.search("ambient") == []

    http_client = MagicMock(spec=httpx.Client)
    http_client.get.return_value = _DummyResponse(
        200,
        {
            "results": [
                {
                    "id": "j1",
                    "name": "Open Sky",
                    "artist_name": "Free Artist",
                    "album_name": "CC Album",
                    "duration": 180,
                    "audio": "https://mp3d.jamendo.com/download/track/j1/mp32/",
                    "shareurl": "https://www.jamendo.com/track/j1",
                    "license_ccurl": "http://creativecommons.org/licenses/by/4.0/",
                    "musicinfo": {"vocalinstrumental": "instrumental", "lang": "en"},
                },
                {
                    "id": "j2",
                    "name": "Restricted Sky",
                    "artist_name": "NC Artist",
                    "album_name": "NC Album",
                    "duration": 200,
                    "audio": "https://mp3d.jamendo.com/download/track/j2/mp32/",
                    "shareurl": "https://www.jamendo.com/track/j2",
                    "license_ccurl": "http://creativecommons.org/licenses/by-nc/4.0/",
                },
            ]
        },
    )

    configured = JamendoProvider(client_id="demo-client-id", http_client=http_client)
    assert configured.capabilities.configured is True
    tracks = configured.search("Sky", limit=5)
    assert len(tracks) == 2

    assert tracks[0].provider_id == "jamendo"
    assert tracks[0].availability_state == "verified_playable"
    assert tracks[0].playback_mode == "direct_audio"
    assert tracks[0].direct_audio_url == "https://mp3d.jamendo.com/download/track/j1/mp32/"
    assert tracks[0].vocal_status == "instrumental"

    # NC-licensed track is downgraded to discovery_only with no direct_audio_url
    assert tracks[1].availability_state == "discovery_only"
    assert tracks[1].playback_mode == "external_handoff"
    assert tracks[1].direct_audio_url is None


def test_cross_provider_deduplication_prefers_local_catalog(tmp_path: Path) -> None:
    from independent_catalog import CANONICAL_DIMENSIONS

    # Create a minimal valid real_music_catalog.json for LocalCatalogProvider
    catalog_file = tmp_path / "real_catalog.json"
    record = {
        "track_id": "local_001",
        "track_name": "Midnight Echoes",
        "artist_name": "Aria Nova",
        "album": "Local Sessions",
        "genre": "Ambient",
        "subgenre": "Chill",
        "region": "Global",
        "language": "en",
        "mood_tags": ["calm"],
        "duration_sec": 210.0,
        "playback_url": "/api/catalog/audio/local_001.wav",
        "local_audio_url": "/api/catalog/audio/local_001.wav",
        "source_audio_url": "https://example.org/local_001.wav",
        "source_url": "https://example.org/local_001",
        "source_id": "fma",
        "provenance": "fma_cc_by",
        "license_id": "CC-BY-4.0",
        "license": "CC-BY-4.0",
        "attribution": "Aria Nova (CC-BY-4.0)",
        "availability_state": "verified_playable",
        "vocal_status": "instrumental",
        "dimensions": {dim: 0.5 for dim in CANONICAL_DIMENSIONS},
    }
    catalog_file.write_text(json.dumps({"schema_version": "1.0.0", "tracks": [record]}), encoding="utf-8")

    local_provider = LocalCatalogProvider(catalog_path=catalog_file)

    mock_yt_client = MagicMock()
    mock_yt_client.search.return_value = [
        {
            "videoId": "dupVid12345",
            "title": "Midnight Echoes",
            "artists": [{"name": "Aria Nova"}],
            "duration": "3:30",
        },
        {
            "videoId": "uniqVid6789",
            "title": "Unique Discovery Track",
            "artists": [{"name": "Other Artist"}],
            "duration": "4:00",
        },
    ]
    yt_provider = YTMusicDiscoveryProvider(client=mock_yt_client)

    registry = ProviderRegistry([yt_provider, local_provider])
    results = registry.search_all("Midnight Echoes", limit=10)

    # Local track should win over YTMusic duplicate even though YTMusic was registered first
    assert len(results) == 2
    assert results[0].provider_id == "local_catalog"
    assert results[0].availability_state == "verified_playable"
    assert results[0].playback_mode == "direct_audio"
    assert results[0].direct_audio_url == "/api/catalog/audio/local_001.wav"

    assert results[1].provider_id == "ytmusic_discovery"
    assert results[1].external_id == "uniqVid6789"
    assert results[1].direct_audio_url is None
