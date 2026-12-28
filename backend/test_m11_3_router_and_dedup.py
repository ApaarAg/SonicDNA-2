"""
Offline unit and integration tests for M11.3:
- 5-class vocal & instrumental classification (`unknown` != `instrumental`)
- Version-aware recording identity & cross-provider deduplication
- ProviderHealthTracker & circuit breaker (open/half-open/closed + secret redaction)
- AdaptiveQueryRouter (intent classification, bounded expansion, parallel timeout isolation,
  TTL cache, transient retry, capability/DRM preservation)
- JamendoProvider v3 hardening (offset, URL validation, license_ccurl, 429 handling)
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from music_providers import (  # noqa: E402
    AdaptiveQueryRouter,
    BaseMusicProvider,
    JamendoProvider,
    ProviderCapabilities,
    ProviderHealthTracker,
    ProviderRegistry,
    ProviderTrack,
    YTMusicDiscoveryProvider,
    classify_vocal_status,
    detect_recording_version,
    get_default_router,
    normalize_recording_identity,
)


def test_classify_vocal_status_five_classes_and_never_defaults_unknown_to_instrumental() -> None:
    # 1. Unknown when no cues exist — MUST NOT default to instrumental
    unknown_res = classify_vocal_status("Untitled Track 04", artist="Mystery Artist")
    assert unknown_res["vocal_status"] == "unknown"
    assert unknown_res["vocal_confidence"] == 0.0
    assert unknown_res["evidence"] == []

    # 2. Instrumental via title/tags/instrumentalness
    inst_res = classify_vocal_status(
        "Midnight Nocturne (Instrumental)",
        tags=["piano", "instrumental"],
        instrumentalness=0.92,
    )
    assert inst_res["vocal_status"] == "instrumental"
    assert inst_res["vocal_confidence"] > 0.7

    # 3. Vocal via lyrics / speechiness / explicit vocal tag
    vocal_res = classify_vocal_status(
        "Echoes in the Rain",
        lyrics="Walking down the quiet street under neon lights tonight",
        speechiness=0.42,
    )
    assert vocal_res["vocal_status"] == "vocal"
    assert vocal_res["vocal_confidence"] > 0.7

    # 4. Minimal vocal via tags/title cues
    minimal_res = classify_vocal_status(
        "Horizon (Vocal Chops)",
        tags=["wordless", "ambient"],
    )
    assert minimal_res["vocal_status"] == "minimal_vocal"
    assert minimal_res["vocal_confidence"] > 0.5

    # 5. Mixed via explicit/conflict cues
    mixed_res = classify_vocal_status(
        "Symphony (Vocal + Instrumental)",
        explicit_status="mixed",
    )
    assert mixed_res["vocal_status"] == "mixed"
    assert mixed_res["vocal_confidence"] > 0.7

    # ProviderTrack backward-compatible defaults & serialization
    t = ProviderTrack(
        provider_id="local_catalog",
        external_id="loc-1",
        track_name="Test",
        artist_name="Artist",
    )
    d = t.to_dict()
    assert d["vocal_status"] == "unknown"
    assert d["vocal_confidence"] == 0.0
    assert d["recording_version"] == "original"


def test_detect_recording_version_and_identity_normalization() -> None:
    assert detect_recording_version("Creep") == "original"
    assert detect_recording_version("Creep (Live at Reading)") == "live"
    assert detect_recording_version("Creep (Acoustic)") == "acoustic"
    assert detect_recording_version("Creep (Club Remix)") == "remix"
    assert detect_recording_version("Creep (2011 Remaster)") == "remaster"
    assert detect_recording_version("Creep (Instrumental)") == "instrumental"
    assert detect_recording_version("Creep (Piano Cover)") == "cover"

    # Cross-provider noise stripping merges identical original recordings
    id_yt = normalize_recording_identity("M83", "Midnight City (Official Video)")
    id_jam = normalize_recording_identity("M83", "Midnight City [Official Audio]")
    id_loc = normalize_recording_identity("M83", "Midnight City")
    assert id_yt == id_jam == id_loc

    # Distinct versions NEVER merge
    id_orig = normalize_recording_identity("Radiohead", "Creep")
    id_live = normalize_recording_identity("Radiohead", "Creep (Live)")
    id_acoust = normalize_recording_identity("Radiohead", "Creep (Acoustic)")
    id_remix = normalize_recording_identity("Radiohead", "Creep (Remix)")
    assert len({id_orig, id_live, id_acoust, id_remix}) == 4


def test_version_aware_cross_provider_deduplication() -> None:
    class _StaticProvider(BaseMusicProvider):
        def __init__(self, pid: str, tracks: List[ProviderTrack]) -> None:
            self._pid = pid
            self._tracks = tracks

        @property
        def capabilities(self) -> ProviderCapabilities:
            return ProviderCapabilities(
                provider_id=self._pid,
                display_name=self._pid,
                is_official_api=True,
                configured=True,
                search=True,
                artist_metadata=True,
                album_metadata=True,
                track_metadata=True,
                playback_reference=True,
                embedded_playback=(self._pid == "youtube_embed"),
                direct_playback=(self._pid in {"local_catalog", "jamendo"}),
                playlist_support=False,
                auth_required=False,
                license_notes="test",
            )

        def search(self, query: str, limit: int = 10, **kwargs: Any) -> List[ProviderTrack]:
            return list(self._tracks)[:limit]

    local_orig = ProviderTrack(
        provider_id="local_catalog",
        external_id="loc-1",
        track_name="Creep",
        artist_name="Radiohead",
        recording_version="original",
        availability_state="verified_playable",
        playback_mode="direct_audio",
        direct_audio_url="https://example.com/creep.mp3",
    )
    yt_orig_dup = ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="yt-1234",
        track_name="Creep (Official Video)",
        artist_name="Radiohead",
        recording_version="original",
        availability_state="embedded_playback_candidate",
        playback_mode="youtube_embed",
        embed_url="https://www.youtube-nocookie.com/embed/yt-1234",
    )
    yt_live = ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="yt-5678",
        track_name="Creep (Live at Glastonbury)",
        artist_name="Radiohead",
        recording_version="live",
        availability_state="embedded_playback_candidate",
        playback_mode="youtube_embed",
        embed_url="https://www.youtube-nocookie.com/embed/yt-5678",
    )
    jam_acoustic = ProviderTrack(
        provider_id="jamendo",
        external_id="jam-99",
        track_name="Creep (Acoustic)",
        artist_name="Radiohead",
        recording_version="acoustic",
        availability_state="verified_playable",
        playback_mode="direct_audio",
        direct_audio_url="https://example.com/creep-acoustic.mp3",
    )

    registry = ProviderRegistry([
        _StaticProvider("ytmusic_discovery", [yt_orig_dup, yt_live]),
        _StaticProvider("local_catalog", [local_orig]),
        _StaticProvider("jamendo", [jam_acoustic]),
    ])
    results = registry.search_all("Creep", limit=10)
    assert len(results) == 3
    by_ver = {t.recording_version: t for t in results}
    assert set(by_ver.keys()) == {"original", "live", "acoustic"}
    # Original duplicate merged in favor of local_catalog
    assert by_ver["original"].provider_id == "local_catalog"


def test_provider_health_tracker_circuit_breaker_and_redaction() -> None:
    tracker = ProviderHealthTracker(failure_threshold=2, recovery_timeout_sec=0.05)
    assert tracker.allow_request("jamendo") is True

    tracker.record_failure("jamendo", error="HTTP 500 client_id=super_secret_123 Bearer abc.def", latency_ms=42.0)
    snap = tracker.health_snapshot()["jamendo"]
    assert snap["failure_count"] == 1
    assert snap["consecutive_failures"] == 1
    assert snap["circuit_state"] == "closed"
    assert "super_secret_123" not in (snap["last_error"] or "")
    assert "abc.def" not in (snap["last_error"] or "")
    assert "[REDACTED]" in (snap["last_error"] or "")

    tracker.record_failure("jamendo", error="timeout", latency_ms=50.0)
    assert tracker.health_snapshot()["jamendo"]["circuit_state"] == "open"
    assert tracker.allow_request("jamendo") is False

    # Wait for recovery cooldown -> transitions to half_open
    time.sleep(0.06)
    assert tracker.allow_request("jamendo") is True
    assert tracker.health_snapshot()["jamendo"]["circuit_state"] == "half_open"

    # Success closes circuit
    tracker.record_success("jamendo", latency_ms=15.0)
    final_snap = tracker.health_snapshot()["jamendo"]
    assert final_snap["circuit_state"] == "closed"
    assert final_snap["consecutive_failures"] == 0
    assert final_snap["success_count"] == 1


def test_intent_classification_and_bounded_query_expansion() -> None:
    router = AdaptiveQueryRouter(registry=ProviderRegistry([]))
    assert router.classify_query_intent("songs like Midnight City") == "similar_track"
    assert router.classify_query_intent("Bohemian Rhapsody by Queen") == "exact_track"
    assert router.classify_query_intent("piano solo instrumental") == "instrumental"
    assert router.classify_query_intent("bollywood sad songs") == "regional_indian"
    assert router.classify_query_intent("creative commons indie folk") == "independent"
    assert router.classify_query_intent("Taylor Swift") == "mainstream_artist"
    assert router.classify_query_intent("chill late night") == "mood"
    assert router.classify_query_intent("quantum synthwave") == "general"

    exp_indian = router.expand_query("bollywood sad", "regional_indian")
    assert 1 <= len(exp_indian) <= 3
    assert "bollywood sad" in exp_indian

    exp_mood = router.expand_query("chill", "mood")
    assert 1 <= len(exp_mood) <= 3
    assert exp_mood[0] == "chill"

    exp_sim = router.expand_query("songs like Midnight City", "similar_track")
    assert exp_sim[0] == "Midnight City"


def test_router_parallel_timeout_isolation_cache_and_circuit_skip() -> None:
    class _SlowBrokenProvider(BaseMusicProvider):
        def __init__(self) -> None:
            self.calls = 0

        @property
        def capabilities(self) -> ProviderCapabilities:
            return ProviderCapabilities(
                provider_id="jamendo",
                display_name="Slow Jamendo",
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
            self.calls += 1
            time.sleep(0.8)
            return []

    class _FastProvider(BaseMusicProvider):
        def __init__(self) -> None:
            self.calls = 0

        @property
        def capabilities(self) -> ProviderCapabilities:
            return ProviderCapabilities(
                provider_id="local_catalog",
                display_name="Fast Local",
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
            self.calls += 1
            return [
                ProviderTrack(
                    provider_id="local_catalog",
                    external_id="fast-1",
                    track_name="Fast Instrumental",
                    artist_name="Local Artist",
                    vocal_status="instrumental",
                    availability_state="verified_playable",
                    playback_mode="direct_audio",
                    direct_audio_url="https://example.com/fast.mp3",
                )
            ]

    slow = _SlowBrokenProvider()
    fast = _FastProvider()
    tracker = ProviderHealthTracker(failure_threshold=1, recovery_timeout_sec=60.0)
    router = AdaptiveQueryRouter(
        registry=ProviderRegistry([slow, fast]),
        health_tracker=tracker,
        cache_ttl_sec=60.0,
        max_transient_retries=0,
    )

    t0 = time.monotonic()
    res1 = router.search("piano instrumental", timeout_sec=0.25)
    elapsed = time.monotonic() - t0
    assert elapsed < 0.65
    assert len(res1) == 1
    assert res1[0].external_id == "fast-1"
    # Slow provider timed out -> circuit opened
    assert tracker.health_snapshot()["jamendo"]["circuit_state"] == "open"

    # Second identical query hits TTL cache without calling fast provider again
    res2 = router.search("piano instrumental", timeout_sec=0.25)
    assert len(res2) == 1
    assert fast.calls == 1

    # Different query bypasses cache and skips open circuit for slow provider
    router.search("acoustic guitar", timeout_sec=0.25)
    assert fast.calls == 2
    assert slow.calls == 1


def test_router_preserves_ytmusic_discovery_policy() -> None:
    class _FakeYTM:
        def search(self, query: str, filter: str = "songs", limit: int = 10) -> List[Dict[str, Any]]:
            return [
                {
                    "videoId": "dQw4w9WgXcQ",
                    "title": "Never Gonna Give You Up",
                    "artists": [{"name": "Rick Astley"}],
                    "duration_seconds": 213,
                }
            ]

    yt = YTMusicDiscoveryProvider(client=_FakeYTM())
    assert yt.capabilities.direct_playback is False
    assert yt.capabilities.embedded_playback is False

    router = AdaptiveQueryRouter(registry=ProviderRegistry([yt]))
    tracks = router.search("Rick Astley", verify_embed=False)
    assert len(tracks) == 1
    assert tracks[0].provider_id == "ytmusic_discovery"
    assert tracks[0].direct_audio_url is None


def test_jamendo_hardening_offset_urls_and_429() -> None:
    seen_params: List[Dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_params.append(dict(request.url.params))
        if request.url.params.get("search") == "rate_limit":
            return httpx.Response(429, json={"headers": {"status": "failed"}})
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "j100",
                        "name": "Morning Dew (Acoustic)",
                        "artist_name": "Indie Folk",
                        "album_name": "Sunrise",
                        "duration": 185,
                        "audio": "https://cdn.jamendo.com/track/j100.mp3",
                        "license_ccurl": "https://creativecommons.org/licenses/by/4.0/",
                        "shareurl": "https://www.jamendo.com/track/j100",
                        "musicinfo": {"vocalinstrumental": "instrumental", "lang": "en"},
                    },
                    {
                        "id": "j101",
                        "name": "Bad URL Track",
                        "artist_name": "Indie Folk",
                        "audio": "not a valid url",
                        "audiodownload": "https://cdn.jamendo.com/dl/j101.mp3",
                        "audiodownload_allowed": True,
                        "license_ccurl": "https://creativecommons.org/licenses/by-sa/4.0/",
                    },
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    jamendo = JamendoProvider(client_id="test-client-id", http_client=client)

    tracks = jamendo.search("acoustic", limit=5, offset=10)
    assert len(tracks) == 2
    assert seen_params[0]["offset"] == "10"
    assert tracks[0].recording_version == "acoustic"
    assert tracks[0].vocal_status == "instrumental"
    assert tracks[0].license_notes == "https://creativecommons.org/licenses/by/4.0/"
    assert tracks[1].direct_audio_url == "https://cdn.jamendo.com/dl/j101.mp3"

    # 429 must return [] cleanly without aggressive retry loops
    before_calls = len(seen_params)
    rate_limited = jamendo.search("rate_limit", limit=5)
    assert rate_limited == []
    assert len(seen_params) == before_calls + 1


def test_get_default_router_singleton() -> None:
    r1 = get_default_router()
    r2 = get_default_router()
    assert r1 is r2
    assert isinstance(r1, AdaptiveQueryRouter)
