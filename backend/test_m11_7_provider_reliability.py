"""
Offline reliability, failure-recovery, and security tests for M11.7.

Covers:
1. Malformed HTTP/JSON payloads (`None`, non-dict JSON, invalid JSON, missing `items`/`results`,
   invalid `videoId`, bad `duration`/`year` types) across all providers and embed adapter.
2. HTTP 429/403 quota errors, timeouts, and unavailable/unconfigured providers.
3. `ProviderHealthTracker` circuit breaker open/half-open/closed recovery, reset, and secret redaction.
4. Version-preserving cross-provider deduplication across all 7 recording versions.
5. Licensing & audio-extraction restrictions (`direct_playback=False`, `direct_audio_url=None`,
   Jamendo CC-NC/CC-ND direct-audio rejection).
6. Zero secret exposure in logs and health snapshots.
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from music_providers import (  # noqa: E402
    AdaptiveQueryRouter,
    BaseMusicProvider,
    JamendoProvider,
    ProviderCapabilities,
    ProviderHealthTracker,
    ProviderRegistry,
    ProviderTrack,
    VALID_RECORDING_VERSIONS,
    YTMusicDiscoveryProvider,
    YouTubeDataV3Provider,
    YouTubeEmbedPlaybackAdapter,
    normalize_recording_identity,
)


def _mock_transport(status_code: int = 200, *, json_body: Any = None, content: bytes | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if content is not None:
            return httpx.Response(status_code, content=content, request=request)
        return httpx.Response(status_code, json=json_body, request=request)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_youtube_data_v3_malformed_payloads_and_bad_types() -> None:
    # 1. None JSON body
    p_none = YouTubeDataV3Provider(api_key="test-key", http_client=_mock_transport(200, json_body=None))
    assert p_none.search("test") == []

    # 2. Non-dict JSON body (list / string)
    p_list = YouTubeDataV3Provider(api_key="test-key", http_client=_mock_transport(200, json_body=["bad"]))
    assert p_list.search("test") == []
    p_str = YouTubeDataV3Provider(api_key="test-key", http_client=_mock_transport(200, json_body="not-a-dict"))
    assert p_str.search("test") == []

    # 3. Invalid raw JSON body
    p_bad_json = YouTubeDataV3Provider(api_key="test-key", http_client=_mock_transport(200, content=b"{not-json"))
    assert p_bad_json.search("test") == []

    # 4. Missing or non-list `items`
    p_missing = YouTubeDataV3Provider(api_key="test-key", http_client=_mock_transport(200, json_body={"kind": "yt"}))
    assert p_missing.search("test") == []
    p_bad_items = YouTubeDataV3Provider(api_key="test-key", http_client=_mock_transport(200, json_body={"items": 123}))
    assert p_bad_items.search("test") == []

    # 5. Invalid videoId and bad year/publishedAt types
    payload = {
        "items": [
            "not-a-dict",
            {"id": {"videoId": "bad id!"}, "snippet": {"title": "Invalid ID"}},
            {"id": {"videoId": "ab"}, "snippet": {"title": "Too Short ID"}},
            {
                "id": {"videoId": "validVid123"},
                "snippet": {
                    "title": "Valid Track",
                    "channelTitle": "Valid Artist",
                    "publishedAt": 99999,
                    "thumbnails": {"high": {"url": "javascript:alert(1)"}},
                },
            },
        ]
    }
    p_mixed = YouTubeDataV3Provider(api_key="test-key", http_client=_mock_transport(200, json_body=payload))
    tracks = p_mixed.search("Valid Track")
    assert len(tracks) == 1
    assert tracks[0].external_id == "validVid123"
    assert tracks[0].release_year is None
    assert tracks[0].artwork_url is None
    assert tracks[0].direct_audio_url is None
    assert p_mixed.capabilities.direct_playback is False


def test_ytmusic_discovery_malformed_payloads_and_bad_types() -> None:
    class _MalformedYTMClient:
        def search(self, query: str, filter: str = "songs", limit: int = 10) -> Any:
            if query == "int":
                return 42
            if query == "none":
                return None
            if query == "dict":
                return {"unexpected": True}
            return [
                "not-a-dict",
                {"videoId": "bad id!", "title": "Should Skip"},
                {
                    "videoId": "ytmValid123",
                    "title": "Good Song",
                    "artists": [{"name": "Artist One"}],
                    "duration_seconds": True,
                    "year": {"bad": "year"},
                },
                {
                    "videoId": "ytmNaN456",
                    "title": "NaN Duration Song",
                    "artists": [{"name": "Artist Two"}],
                    "duration_seconds": float("nan"),
                    "year": False,
                },
            ]

        def get_similar_tracks_raw(self) -> Any:
            return None

        def get_watch_playlist(self, videoId: str, limit: int = 10) -> Any:
            return {"tracks": 999}

        def get_charts(self, country: str = "ZZ") -> Any:
            return {"songs": {"items": "bad-items"}, "artists": {"items": 123}}

        def get_artist(self, browse_id: str) -> Any:
            return ["not-a-dict"]

        def get_mood_categories(self) -> Any:
            return "not-a-dict"

    yt = YTMusicDiscoveryProvider(client=_MalformedYTMClient())
    assert yt.capabilities.direct_playback is False
    assert yt.search("int") == []
    assert yt.search("none") == []
    assert yt.search("dict") == []

    tracks = yt.search("valid")
    assert len(tracks) == 2
    assert tracks[0].duration_sec is None
    assert tracks[0].release_year is None
    assert tracks[0].direct_audio_url is None
    assert tracks[1].duration_sec is None
    assert tracks[1].release_year is None

    assert yt.get_similar_tracks("ytmValid123") == []
    charts = yt.get_charts("IN")
    assert charts["tracks"] == []
    assert charts["artists"] == []
    assert yt.get_artist("UC123") is None
    assert yt.get_mood_categories() == {}


def test_jamendo_malformed_payloads_and_license_restrictions() -> None:
    # Unconfigured Jamendo returns []
    unconfigured = JamendoProvider(client_id="")
    assert unconfigured.capabilities.configured is False
    assert unconfigured.search("ambient") == []

    # None / non-dict / invalid JSON / missing results
    for bad_client in (
        _mock_transport(200, json_body=None),
        _mock_transport(200, json_body=["list"]),
        _mock_transport(200, content=b"not-json"),
        _mock_transport(200, json_body={"results": "not-a-list"}),
    ):
        p = JamendoProvider(client_id="cid-123", http_client=bad_client)
        assert p.search("ambient") == []

    # CC-BY-NC / CC-BY-ND tracks must not expose direct_audio_url and must downgrade to discovery_only
    payload = {
        "results": [
            "not-a-dict",
            {
                "id": "j-nc",
                "name": "NonCommercial Track",
                "artist_name": "Indie Artist",
                "duration": True,
                "releasedate": False,
                "audio": "https://cdn.jamendo.example/nc.mp3",
                "license_ccurl": "https://creativecommons.org/licenses/by-nc/4.0/",
                "shareurl": "https://www.jamendo.com/track/j-nc",
            },
            {
                "id": "j-nd",
                "name": "NoDerivs Track",
                "artist_name": "Indie Artist",
                "duration": "bad:dur",
                "audio": "https://cdn.jamendo.example/nd.mp3",
                "license_ccurl": "https://creativecommons.org/licenses/by-nd/4.0/",
                "shareurl": "https://www.jamendo.com/track/j-nd",
            },
            {
                "id": "j-ccby",
                "name": "Commercial Safe Track",
                "artist_name": "Indie Artist",
                "duration": "03:20",
                "releasedate": "2024-05-10",
                "audio": "https://cdn.jamendo.example/ok.mp3",
                "license_ccurl": "https://creativecommons.org/licenses/by/4.0/",
                "shareurl": "https://www.jamendo.com/track/j-ccby",
            },
        ]
    }
    p_lic = JamendoProvider(client_id="cid-123", http_client=_mock_transport(200, json_body=payload))
    tracks = p_lic.search("indie", limit=10)
    assert len(tracks) == 3

    by_id = {t.external_id: t for t in tracks}
    assert by_id["j-nc"].availability_state == "discovery_only"
    assert by_id["j-nc"].playback_mode == "external_handoff"
    assert by_id["j-nc"].direct_audio_url is None
    assert by_id["j-nc"].duration_sec is None
    assert by_id["j-nc"].release_year is None

    assert by_id["j-nd"].availability_state == "discovery_only"
    assert by_id["j-nd"].playback_mode == "external_handoff"
    assert by_id["j-nd"].direct_audio_url is None

    assert by_id["j-ccby"].availability_state == "verified_playable"
    assert by_id["j-ccby"].playback_mode == "direct_audio"
    assert by_id["j-ccby"].direct_audio_url == "https://cdn.jamendo.example/ok.mp3"
    assert by_id["j-ccby"].duration_sec == 200.0
    assert by_id["j-ccby"].release_year == 2024


def test_youtube_embed_adapter_malformed_oembed_and_non_200() -> None:
    adapter_bad_json = YouTubeEmbedPlaybackAdapter(http_client=_mock_transport(200, json_body=["not-a-dict"]))
    check = adapter_bad_json.check_oembed("dQw4w9WgXcQ")
    assert check["status_code"] == 200
    assert check["embeddable"] is True
    assert check["oembed"] is None

    adapter_404 = YouTubeEmbedPlaybackAdapter(http_client=_mock_transport(404, json_body={"error": "Not Found"}))
    res_404 = adapter_404.resolve_playback("dQw4w9WgXcQ", verify_embed=True)
    assert res_404["availability_state"] == "discovery_only"
    assert res_404["playback_mode"] == "external_handoff"
    assert res_404["embed_url"] is None

    # Invalid videoId always downgrades
    res_bad_id = adapter_404.resolve_playback("bad id!", verify_embed=False)
    assert res_bad_id["availability_state"] == "discovery_only"
    assert res_bad_id["embed_url"] is None
    assert res_bad_id["external_url"] is None


def test_http_429_quota_timeouts_and_secret_redaction(caplog: pytest.LogCaptureFixture) -> None:
    secret_yt = "AIzaSySecretKey999"
    secret_jam = "jam_secret_client_999"

    # 429 and 403 quota errors return [] cleanly
    yt_429 = YouTubeDataV3Provider(api_key=secret_yt, http_client=_mock_transport(429, json_body={"error": "quota"}))
    yt_403 = YouTubeDataV3Provider(api_key=secret_yt, http_client=_mock_transport(403, json_body={"error": "quotaExceeded"}))
    jam_429 = JamendoProvider(client_id=secret_jam, http_client=_mock_transport(429, json_body={"headers": {"status": "failed"}}))
    assert yt_429.search("rock") == []
    assert yt_403.search("rock") == []
    assert jam_429.search("rock") == []

    # Timeout client that leaks secrets in exception message
    class _TimeoutClient:
        def get(self, url: str, params: Dict[str, Any] | None = None, timeout: float = 8.0) -> httpx.Response:
            raise httpx.ReadTimeout(f"Timeout calling {url}?key={secret_yt}&client_id={secret_jam}")

    yt_to = YouTubeDataV3Provider(api_key=secret_yt, http_client=_TimeoutClient())  # type: ignore[arg-type]
    jam_to = JamendoProvider(client_id=secret_jam, http_client=_TimeoutClient())  # type: ignore[arg-type]

    with caplog.at_level(logging.WARNING):
        assert yt_to.search("ambient") == []
        assert jam_to.search("ambient") == []

    assert secret_yt not in caplog.text
    assert secret_jam not in caplog.text


def test_provider_health_tracker_recovery_reset_and_secret_redaction() -> None:
    tracker = ProviderHealthTracker(failure_threshold=2, recovery_timeout_sec=0.04)

    tracker.record_failure(
        "youtube_data_v3",
        error="GET /search?key=k1&client_id=c1&token=t1&secret=s1&client_secret=cs1&access_token=at1 Bearer b1",
        latency_ms=10.0,
    )
    err = tracker.health_snapshot()["youtube_data_v3"]["last_error"] or ""
    for leaked in ("k1", "c1", "t1", "s1", "cs1", "at1", "b1"):
        assert leaked not in err
    assert "key=[REDACTED]" in err
    assert "client_id=[REDACTED]" in err
    assert "token=[REDACTED]" in err
    assert "secret=[REDACTED]" in err
    assert "client_secret=[REDACTED]" in err
    assert "access_token=[REDACTED]" in err
    assert "Bearer [REDACTED]" in err

    # Second failure opens circuit
    tracker.record_failure("youtube_data_v3", error="timeout")
    assert tracker.health_snapshot()["youtube_data_v3"]["circuit_state"] == "open"
    assert tracker.allow_request("youtube_data_v3") is False

    # After cooldown -> half_open; failure in half_open re-opens circuit
    time.sleep(0.05)
    assert tracker.allow_request("youtube_data_v3") is True
    assert tracker.health_snapshot()["youtube_data_v3"]["circuit_state"] == "half_open"
    tracker.record_failure("youtube_data_v3", error="probe failed")
    assert tracker.health_snapshot()["youtube_data_v3"]["circuit_state"] == "open"

    # After second cooldown -> half_open; success closes circuit
    time.sleep(0.05)
    assert tracker.allow_request("youtube_data_v3") is True
    tracker.record_success("youtube_data_v3", latency_ms=12.0)
    snap = tracker.health_snapshot()["youtube_data_v3"]
    assert snap["circuit_state"] == "closed"
    assert snap["consecutive_failures"] == 0

    # Reset clears tracked state
    tracker.reset("youtube_data_v3")
    assert "youtube_data_v3" not in tracker.health_snapshot()


def test_router_isolates_failing_and_slow_providers() -> None:
    class _BrokenProvider(BaseMusicProvider):
        @property
        def capabilities(self) -> ProviderCapabilities:
            return ProviderCapabilities(
                provider_id="jamendo",
                display_name="Broken Jamendo",
                is_official_api=True,
                configured=True,
                search=True,
                artist_metadata=False,
                album_metadata=False,
                track_metadata=True,
                playback_reference=True,
                embedded_playback=False,
                direct_playback=True,
                playlist_support=False,
                auth_required=False,
                license_notes="test",
            )

        def search(self, query: str, limit: int = 10, **kwargs: Any) -> List[ProviderTrack]:
            raise RuntimeError("Upstream 500 token=super_secret_tok")

    class _HealthyLocal(BaseMusicProvider):
        @property
        def capabilities(self) -> ProviderCapabilities:
            return ProviderCapabilities(
                provider_id="local_catalog",
                display_name="Healthy Local",
                is_official_api=True,
                configured=True,
                search=True,
                artist_metadata=True,
                album_metadata=True,
                track_metadata=True,
                playback_reference=True,
                embedded_playback=False,
                direct_playback=True,
                playlist_support=False,
                auth_required=False,
                license_notes="test",
            )

        def search(self, query: str, limit: int = 10, **kwargs: Any) -> List[ProviderTrack]:
            return [
                ProviderTrack(
                    provider_id="local_catalog",
                    external_id="loc-ok",
                    track_name="Resilient Track",
                    artist_name="Local Artist",
                    availability_state="verified_playable",
                    playback_mode="direct_audio",
                    direct_audio_url="https://example.com/ok.mp3",
                )
            ]

    tracker = ProviderHealthTracker(failure_threshold=1, recovery_timeout_sec=60.0)
    router = AdaptiveQueryRouter(
        registry=ProviderRegistry([_BrokenProvider(), _HealthyLocal()]),
        health_tracker=tracker,
        max_transient_retries=0,
    )
    results = router.search("indie rock", timeout_sec=1.0)
    assert len(results) == 1
    assert results[0].external_id == "loc-ok"
    snap = tracker.health_snapshot()["jamendo"]
    assert snap["circuit_state"] == "open"
    assert "super_secret_tok" not in (snap["last_error"] or "")
    assert "token=[REDACTED]" in (snap["last_error"] or "")


def test_version_preserving_deduplication_all_seven_versions() -> None:
    identities = {
        normalize_recording_identity("Artist", "Song", version=ver)
        for ver in VALID_RECORDING_VERSIONS
    }
    assert len(identities) == 7

    # Identical original recordings across providers merge to highest priority (local_catalog)
    tracks = [
        ProviderTrack(
            provider_id="ytmusic_discovery",
            external_id="yt-orig-1",
            track_name="Song (Official Video)",
            artist_name="Artist",
            recording_version="original",
            availability_state="embedded_playback_candidate",
            playback_mode="youtube_embed",
            embed_url="https://www.youtube-nocookie.com/embed/yt-orig-1",
        ),
        ProviderTrack(
            provider_id="local_catalog",
            external_id="loc-orig-1",
            track_name="Song",
            artist_name="Artist",
            recording_version="original",
            availability_state="verified_playable",
            playback_mode="direct_audio",
            direct_audio_url="https://example.com/song.mp3",
        ),
    ]
    for idx, ver in enumerate(sorted(VALID_RECORDING_VERSIONS - {"original"})):
        tracks.append(
            ProviderTrack(
                provider_id="ytmusic_discovery",
                external_id=f"yt-{ver}-{idx}",
                track_name=f"Song ({ver.title()})",
                artist_name="Artist",
                recording_version=ver,
                availability_state="embedded_playback_candidate",
                playback_mode="youtube_embed",
                embed_url=f"https://www.youtube-nocookie.com/embed/yt-{ver}-{idx}",
            )
        )

    tracks.sort(key=ProviderRegistry._track_priority, reverse=True)
    deduped = ProviderRegistry._deduplicate_tracks(tracks)
    assert len(deduped) == 7
    by_ver = {t.recording_version: t for t in deduped}
    assert set(by_ver.keys()) == VALID_RECORDING_VERSIONS
    assert by_ver["original"].provider_id == "local_catalog"
