"""
YouTube Data API v3 latest releases, hidden gems & CI verification tests (M11.5).

Includes:
- Offline mocked unit tests (always run in CI and locally)
- Live YouTube Data API v3 test gated strictly by `SONICDNA_RUN_LIVE_YT_DATA=1`
  and `YOUTUBE_API_KEY`. Never prints or logs `YOUTUBE_API_KEY`.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from music_providers import (  # noqa: E402
    AdaptiveQueryRouter,
    JamendoProvider,
    LocalCatalogProvider,
    ProviderRegistry,
    ProviderTrack,
    YTMusicDiscoveryProvider,
    YouTubeDataV3Provider,
    discover_hidden_gems_candidates,
    get_latest_tracks_by_artists,
)


class _StubYouTubeHttpClient:
    """Offline stub for httpx.Client capturing YouTube Data v3 request params."""

    def __init__(self, payload: Dict[str, Any], status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code
        self.calls: List[Dict[str, Any]] = []

    def get(self, url: str, params: Dict[str, Any] | None = None, timeout: float = 8.0) -> httpx.Response:
        self.calls.append({"url": url, "params": dict(params or {}), "timeout": timeout})
        req = httpx.Request("GET", url, params=params)
        return httpx.Response(self.status_code, json=self.payload, request=req)


class _StubYTMusicClient:
    """Offline stub for ytmusicapi.YTMusic."""

    def __init__(self, results_by_query: Dict[str, List[Dict[str, Any]]]) -> None:
        self.results_by_query = results_by_query
        self.queries: List[str] = []

    def search(self, query: str, filter: str = "songs", limit: int = 10) -> List[Dict[str, Any]]:
        self.queries.append(query)
        return list(self.results_by_query.get(query, []))[:limit]


class _StubJamendoHttpClient:
    """Offline stub for Jamendo httpx.Client."""

    def __init__(self, results: List[Dict[str, Any]]) -> None:
        self.results = results

    def get(self, url: str, params: Dict[str, Any] | None = None, timeout: float = 8.0) -> httpx.Response:
        req = httpx.Request("GET", url, params=params)
        return httpx.Response(200, json={"results": self.results}, request=req)


class _StubLocalCatalogProvider(LocalCatalogProvider):
    """Offline stub for LocalCatalogProvider returning deterministic tracks."""

    def __init__(self, tracks: List[ProviderTrack]) -> None:
        self._stub_tracks = tracks

    def search(self, query: str, limit: int = 10, **kwargs: Any) -> List[ProviderTrack]:
        return list(self._stub_tracks)[:limit]


def test_provider_track_discovery_bucket_and_reasons_serialization() -> None:
    track = ProviderTrack(
        provider_id="youtube_data_v3",
        external_id="vid12345",
        track_name="Midnight Echoes",
        artist_name="Arijit Singh",
        discovery_bucket="latest_release",
        personalization_reasons=["Recent release by Arijit Singh"],
    )
    d = track.to_dict()
    assert d["discovery_bucket"] == "latest_release"
    assert d["personalization_reasons"] == ["Recent release by Arijit Singh"]
    assert d["direct_audio_url"] is None

    invalid_bucket = ProviderTrack(
        provider_id="local_catalog",
        external_id="loc1",
        track_name="Valid Song",
        artist_name="Artist",
        discovery_bucket="not_a_real_bucket",
    )
    assert invalid_bucket.discovery_bucket == "standard"
    assert invalid_bucket.personalization_reasons == []


def test_search_latest_by_artist_params_and_secret_redaction(caplog: pytest.LogCaptureFixture) -> None:
    fake_secret = "AIzaSyMockSecretKeyValue1234567890"
    stub_payload = {
        "items": [
            {
                "id": {"videoId": "abc12345xyz"},
                "snippet": {
                    "title": "Sajni (Official Song)",
                    "channelTitle": "Arijit Singh",
                    "publishedAt": "2026-11-01T10:00:00Z",
                    "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/abc12345xyz/hqdefault.jpg"}},
                },
            }
        ]
    }
    stub_client = _StubYouTubeHttpClient(stub_payload)
    provider = YouTubeDataV3Provider(api_key=fake_secret, http_client=stub_client)  # type: ignore[arg-type]

    assert provider.capabilities.is_official_api is True
    assert provider.capabilities.direct_playback is False

    tracks = provider.search_latest_by_artist("Arijit Singh", days_back=90, limit=5, region_code="IN")
    assert len(tracks) == 1
    assert tracks[0].discovery_bucket == "latest_release"
    assert tracks[0].direct_audio_url is None
    assert tracks[0].playback_mode in {"youtube_embed", "external_handoff"}

    assert len(stub_client.calls) == 1
    sent_params = stub_client.calls[0]["params"]
    assert stub_client.calls[0]["url"] == "https://www.googleapis.com/youtube/v3/search"
    assert sent_params["order"] == "date"
    assert sent_params["videoCategoryId"] == "10"
    assert sent_params["videoEmbeddable"] == "true"
    assert sent_params["regionCode"] == "IN"
    assert sent_params["publishedAfter"].endswith("Z")

    # Verify error path redacts API key from logs
    class _FailingClient:
        def get(self, url: str, params: Dict[str, Any] | None = None, timeout: float = 8.0) -> httpx.Response:
            raise RuntimeError(f"GET {url}?key={fake_secret} failed")

    failing_provider = YouTubeDataV3Provider(api_key=fake_secret, http_client=_FailingClient())  # type: ignore[arg-type]
    with caplog.at_level(logging.WARNING):
        err_tracks = failing_provider.search_latest_by_artist("Arijit Singh")
    assert err_tracks == []
    assert fake_secret not in caplog.text


def test_get_latest_tracks_by_artists_fallback_and_filtering() -> None:
    # No YOUTUBE_API_KEY configured -> falls back cleanly to YTMusicDiscoveryProvider
    yt_v3 = YouTubeDataV3Provider(api_key="")
    ytm_stub = _StubYTMusicClient(
        {
            "Arijit Singh new song": [
                {
                    "videoId": "ytm11111",
                    "title": "Naina (From Crew)",
                    "artists": [{"name": "Arijit Singh"}],
                    "duration_seconds": 210,
                },
                {
                    "videoId": "ytm22222",
                    "title": "Naina (Karaoke Version)",
                    "artists": [{"name": "Karaoke Studio"}],
                    "duration_seconds": 210,
                },
                {
                    "videoId": "ytm33333",
                    "title": "Lo-fi Type Beat (Free Beat)",
                    "artists": [{"name": "BeatMaker"}],
                    "duration_seconds": 180,
                },
            ]
        }
    )
    ytmusic = YTMusicDiscoveryProvider(client=ytm_stub)

    registry = ProviderRegistry(providers=[yt_v3, ytmusic])
    router = AdaptiveQueryRouter(registry=registry)

    res = get_latest_tracks_by_artists(["Arijit Singh"], region="IN", limit=10, router=router)
    assert res["region"] == "IN"
    assert res["sources"] == ["ytmusic_discovery"]
    assert res["total"] == 1
    track = res["tracks"][0]
    assert track["external_id"] == "ytm11111"
    assert track["discovery_bucket"] == "latest_release"
    assert track["direct_audio_url"] is None


def test_discover_hidden_gems_candidates_combines_sources_and_excludes_charts_and_beats() -> None:
    ytm_stub = _StubYTMusicClient(
        {
            "melancholic acoustic indie": [
                {
                    "videoId": "gem_ytm_1",
                    "title": "Baarishein (Acoustic)",
                    "artists": [{"name": "Anuv Jain"}],
                    "duration_seconds": 205,
                },
                {
                    "videoId": "gem_ytm_beat",
                    "title": "Sad Acoustic Type Beat",
                    "artists": [{"name": "Beats99"}],
                    "duration_seconds": 160,
                },
            ]
        }
    )
    ytmusic = YTMusicDiscoveryProvider(client=ytm_stub)
    jamendo = JamendoProvider(
        client_id="stub_jamendo_id",
        http_client=_StubJamendoHttpClient(
            [
                {
                    "id": "9001",
                    "name": "Paper Lanterns",
                    "artist_name": "Clara Vale",
                    "duration": 195,
                    "audio": "https://cdn.jamendo.example/9001.mp3",
                    "shareurl": "https://www.jamendo.com/track/9001",
                    "musicinfo": {"vocalinstrumental": "vocal", "lang": "en"},
                },
                {
                    "id": "9002",
                    "name": "Quiet Piano Sketch",
                    "artist_name": "Studio Keys",
                    "duration": 150,
                    "audio": "https://cdn.jamendo.example/9002.mp3",
                    "shareurl": "https://www.jamendo.com/track/9002",
                    "musicinfo": {"vocalinstrumental": "instrumental", "lang": "en"},
                },
            ]
        ),  # type: ignore[arg-type]
    )
    local = _StubLocalCatalogProvider(
        [
            ProviderTrack(
                provider_id="local_catalog",
                external_id="loc_vocal_1",
                track_name="Monsoon Courtyard",
                artist_name="Meera Nair",
                vocal_status="vocal",
                song_category="independent_vocal_song",
                availability_state="verified_playable",
                playback_mode="direct_audio",
                direct_audio_url="http://localhost:8000/audio/monsoon.wav",
            ),
            ProviderTrack(
                provider_id="local_catalog",
                external_id="loc_inst_1",
                track_name="Rainy Pad Loop",
                artist_name="Synth Lab",
                vocal_status="instrumental",
                song_category="instrumental_beat",
                availability_state="verified_playable",
                playback_mode="direct_audio",
                direct_audio_url="http://localhost:8000/audio/loop.wav",
            ),
        ]
    )

    registry = ProviderRegistry(providers=[ytmusic, jamendo, local])
    router = AdaptiveQueryRouter(registry=registry)

    res = discover_hidden_gems_candidates("melancholic acoustic", region="IN", limit=10, router=router)
    ids = {t["external_id"] for t in res["tracks"]}
    assert ids == {"gem_ytm_1", "9001", "loc_vocal_1"}
    assert set(res["sources"]) == {"ytmusic_discovery", "jamendo", "local_catalog"}
    for t in res["tracks"]:
        assert t["discovery_bucket"] == "hidden_gem"


@pytest.mark.skipif(
    os.getenv("SONICDNA_RUN_LIVE_YT_DATA", "").strip() != "1",
    reason="Live YouTube Data API v3 test gated by SONICDNA_RUN_LIVE_YT_DATA=1",
)
def test_live_youtube_data_v3_search_latest_and_viewcount() -> None:
    api_key = (
        os.getenv("YOUTUBE_API_KEY", "").strip()
        or os.getenv("YOUTUBE_DATA_API_KEY", "").strip()
    )
    if not api_key:
        pytest.skip("YOUTUBE_API_KEY is not set")

    provider = YouTubeDataV3Provider(api_key=api_key, timeout_sec=10.0)
    assert provider.capabilities.configured is True
    assert provider.capabilities.is_official_api is True
    assert provider.capabilities.direct_playback is False

    latest_tracks = provider.search_latest_by_artist(
        "Arijit Singh",
        days_back=365,
        limit=5,
        region_code="IN",
    )
    assert len(latest_tracks) > 0, "Expected non-empty live YouTube Data v3 order='date' results"
    for track in latest_tracks:
        assert track.provider_id == "youtube_data_v3"
        assert track.discovery_bucket == "latest_release"
        assert track.direct_audio_url is None
        assert track.track_name
        assert track.artist_name

    viewcount_tracks = provider.search(
        "Arijit Singh",
        limit=5,
        order="viewCount",
        region_code="IN",
    )
    assert len(viewcount_tracks) > 0, "Expected non-empty live YouTube Data v3 order='viewCount' results"
    for track in viewcount_tracks:
        assert track.provider_id == "youtube_data_v3"
        assert track.direct_audio_url is None
        assert track.popularity_tier in {"established_popular", "recently_popular", "classic"}
