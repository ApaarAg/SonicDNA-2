"""
M11.4 Workstream A tests: 12-category real-song classification, YouTubeDataV3Provider,
real-song-first YTMusicDiscoveryProvider, and regional trending pipeline.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import httpx

from music_providers import (
    VALID_POPULARITY_TIERS,
    VALID_SONG_CATEGORIES,
    AdaptiveQueryRouter,
    LocalCatalogProvider,
    ProviderRegistry,
    ProviderTrack,
    YouTubeDataV3Provider,
    YouTubeEmbedPlaybackAdapter,
    YTMusicDiscoveryProvider,
    classify_song_category,
    get_default_registry,
    get_trending_tracks,
)


def test_classify_song_category_all_12_categories():
    cases = [
        (
            "Blinding Lights",
            {"vocal_status": "vocal", "chart_position": 3, "popularity_tier": "currently_trending"},
            "mainstream_vocal_song",
        ),
        (
            "Night Changes",
            {"vocal_status": "vocal", "popularity_tier": "established_popular"},
            "popular_vocal_song",
        ),
        (
            "Hotel California",
            {"vocal_status": "vocal", "release_year": 1976},
            "classic_vocal_song",
        ),
        (
            "Indie Coffeehouse",
            {"vocal_status": "vocal", "provider_id": "jamendo", "is_independent": True},
            "independent_vocal_song",
        ),
        (
            "Clair de Lune",
            {"genre": "Classical", "tags": ["piano solo"], "vocal_status": "instrumental"},
            "instrumental_song",
        ),
        (
            "Drake Type Beat - Midnight (Instrumental)",
            {"vocal_status": "instrumental"},
            "instrumental_beat",
        ),
        (
            "Tum Hi Ho (Karaoke Version)",
            {"vocal_status": "instrumental"},
            "karaoke",
        ),
        (
            "Autumn Leaves Guitar Backing Track",
            {"vocal_status": "instrumental"},
            "backing_track",
        ),
        (
            "Creep (Acoustic Cover)",
            {"vocal_status": "vocal", "recording_version": "cover"},
            "cover",
        ),
        (
            "Levitating (Club Remix)",
            {"vocal_status": "vocal", "recording_version": "remix"},
            "remix",
        ),
        (
            "Fix You (Live at Sao Paulo)",
            {"vocal_status": "vocal", "recording_version": "live"},
            "live_performance",
        ),
        (
            "Untitled Track 04",
            {},
            "unknown",
        ),
    ]

    seen = set()
    for title, kwargs, expected in cases:
        res = classify_song_category(title, **kwargs)
        assert res["song_category"] == expected, f"Expected {expected} for {title!r}, got {res}"
        assert res["song_category"] in VALID_SONG_CATEGORIES
        assert isinstance(res["category_confidence"], float)
        assert isinstance(res["category_evidence"], list)
        seen.add(res["song_category"])

    assert seen == VALID_SONG_CATEGORIES


def test_classify_song_category_instrumental_vs_beat_karaoke_backing():
    beat = classify_song_category("Sad Trap Beat 140 BPM (Free Beat)", tags=["type beat"])
    assert beat["song_category"] == "instrumental_beat"

    loop = classify_song_category("Lo-Fi Guitar (Loop)", tags=["sample pack"])
    assert loop["song_category"] == "instrumental_beat"

    karaoke = classify_song_category("Shape of You - Sing Along Karaoke")
    assert karaoke["song_category"] == "karaoke"

    backing = classify_song_category("Blues in A Minus One (Drumless Backing Track)")
    assert backing["song_category"] == "backing_track"

    genuine = classify_song_category(
        "Nuvole Bianche",
        artist="Ludovico Einaudi",
        genre="Classical",
        tags=["solo piano", "instrumental"],
    )
    assert genuine["song_category"] == "instrumental_song"


def test_classify_song_category_never_assumes_instrumental_or_vocal():
    # Absent lyrics must NOT be treated as instrumental
    no_lyrics = classify_song_category("Midnight Echoes", lyrics=None)
    assert no_lyrics["song_category"] == "unknown"
    assert no_lyrics["category_confidence"] == 0.0

    empty_lyrics = classify_song_category("Midnight Echoes", lyrics="")
    assert empty_lyrics["song_category"] == "unknown"

    # Artist name in title or artist field must NOT imply vocal
    artist_in_title = classify_song_category("Arijit Singh - Unknown Piece", artist="Arijit Singh")
    assert artist_in_title["song_category"] == "unknown"


def test_provider_track_new_fields_and_defaults():
    track = ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="vid1234",
        track_name="Test Song",
        artist_name="Test Artist",
    )
    d = track.to_dict()
    assert d["song_category"] == "unknown"
    assert d["category_confidence"] == 0.0
    assert d["release_year"] is None
    assert d["chart_position"] is None
    assert d["popularity_score"] is None
    assert d["popularity_tier"] == "standard"

    bad = ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="vid9999",
        track_name="Test",
        artist_name="Artist",
        song_category="invalid_cat",
        popularity_tier="invalid_tier",
        category_confidence=2.5,
    )
    assert bad.song_category == "unknown"
    assert bad.popularity_tier == "standard"
    assert bad.category_confidence == 1.0
    assert bad.popularity_tier in VALID_POPULARITY_TIERS


def test_youtube_data_v3_missing_key_and_registry(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_DATA_API_KEY", raising=False)

    provider = YouTubeDataV3Provider()
    caps = provider.capabilities
    assert caps.provider_id == "youtube_data_v3"
    assert caps.is_official_api is True
    assert caps.configured is False
    assert caps.direct_playback is False
    assert caps.embedded_playback is False
    assert provider.search("arijit singh") == []

    monkeypatch.setenv("YOUTUBE_DATA_API_KEY", "test_v3_key")
    provider_from_alt_env = YouTubeDataV3Provider()
    assert provider_from_alt_env.capabilities.configured is True

    reg = get_default_registry()
    reg_caps = {c.provider_id: c for c in reg.list_capabilities()}
    assert "youtube_data_v3" in reg_caps
    assert "ytmusic_discovery" in reg_caps


def test_youtube_data_v3_mocked_http_orders_and_tiers():
    captured_requests = []
    recent_iso = (datetime.now(UTC) - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    older_iso = "2018-05-10T12:00:00Z"
    classic_iso = "1995-03-01T12:00:00Z"

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(dict(request.url.params))
        order = request.url.params.get("order")
        if order == "date":
            items = [
                {
                    "id": {"videoId": "v3Recent01"},
                    "snippet": {
                        "title": "New Song (Official Video)",
                        "channelTitle": "Indie Artist",
                        "publishedAt": recent_iso,
                        "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/v3Recent01/hqdefault.jpg"}},
                    },
                }
            ]
        else:
            items = [
                {
                    "id": {"videoId": "v3OldPop01"},
                    "snippet": {
                        "title": "Mega Hit",
                        "channelTitle": "Star Artist",
                        "publishedAt": older_iso,
                        "thumbnails": {"default": {"url": "https://i.ytimg.com/vi/v3OldPop01/default.jpg"}},
                    },
                },
                {
                    "id": {"videoId": "v3Classic1"},
                    "snippet": {
                        "title": "90s Classic",
                        "channelTitle": "Legend Artist",
                        "publishedAt": classic_iso,
                    },
                },
            ]
        return httpx.Response(200, text=json.dumps({"items": items}))

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = YouTubeDataV3Provider(
        api_key="fake_key_123",
        http_client=client,
        embed_adapter=YouTubeEmbedPlaybackAdapter(),
    )

    recent_tracks = provider.search(
        "hindi",
        limit=5,
        order="date",
        published_after="2026-12-01T00:00:00Z",
        region_code="IN",
    )
    assert len(recent_tracks) == 1
    assert recent_tracks[0].provider_id == "youtube_data_v3"
    assert recent_tracks[0].direct_audio_url is None
    assert recent_tracks[0].popularity_tier == "recently_popular"

    viewcount_tracks = provider.search("hindi", limit=5, order="viewCount", region_code="IN")
    assert len(viewcount_tracks) == 2
    # Lifetime viewCount must NEVER be tagged as currently_trending
    assert viewcount_tracks[0].popularity_tier == "established_popular"
    assert viewcount_tracks[1].popularity_tier == "classic"
    assert all(t.popularity_tier != "currently_trending" for t in viewcount_tracks)

    assert len(captured_requests) == 2
    for params in captured_requests:
        assert params["part"] == "snippet"
        assert params["type"] == "video"
        assert params["videoCategoryId"] == "10"
        assert params["videoEmbeddable"] == "true"
        assert params["regionCode"] == "IN"
    assert captured_requests[0]["order"] == "date"
    assert captured_requests[0]["publishedAfter"] == "2026-12-01T00:00:00Z"
    assert captured_requests[1]["order"] == "viewCount"


def test_ytmusic_search_defaults_to_songs_filter():
    mock_client = MagicMock()
    mock_client.search.return_value = [
        {"videoId": "ytSong001", "title": "Kesariya", "artists": [{"name": "Arijit Singh"}]}
    ]
    provider = YTMusicDiscoveryProvider(client=mock_client)
    results = provider.search("Kesariya", limit=5)
    assert len(results) == 1
    mock_client.search.assert_called_once_with("Kesariya", filter="songs", limit=5)


def test_get_trending_tracks_in_region_and_buckets():
    mock_yt = MagicMock()
    mock_yt.get_charts.return_value = {
        "country": "IN",
        "songs": {
            "items": [
                {
                    "videoId": "chartSong1",
                    "title": "Aaj Ki Raat",
                    "artists": [{"name": "Madhubanti Bagchi"}],
                    "rank": 1,
                },
                {
                    "videoId": "chartBeat2",
                    "title": "Punjabi Type Beat (Free Beat)",
                    "artists": [{"name": "BeatMaker"}],
                    "rank": 2,
                },
            ]
        },
        "trending": {"items": []},
        "videos": {"items": []},
    }

    recent_iso = (datetime.now(UTC) - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def v3_handler(request: httpx.Request) -> httpx.Response:
        order = request.url.params.get("order")
        if order == "date":
            items = [
                {
                    "id": {"videoId": "v3New0001"},
                    "snippet": {
                        "title": "Fresh Release (Official Audio)",
                        "channelTitle": "New Singer",
                        "publishedAt": recent_iso,
                    },
                }
            ]
        else:
            items = [
                {
                    "id": {"videoId": "v3Est0001"},
                    "snippet": {
                        "title": "All Time Favorite",
                        "channelTitle": "Popular Singer",
                        "publishedAt": "2019-01-15T00:00:00Z",
                    },
                },
                {
                    "id": {"videoId": "v3Cls0001"},
                    "snippet": {
                        "title": "Golden Era Melody",
                        "channelTitle": "Classic Singer",
                        "publishedAt": "1992-08-10T00:00:00Z",
                    },
                },
            ]
        return httpx.Response(200, text=json.dumps({"items": items}))

    v3_client = httpx.Client(transport=httpx.MockTransport(v3_handler))
    reg = ProviderRegistry([
        LocalCatalogProvider(),
        YTMusicDiscoveryProvider(client=mock_yt),
        YouTubeDataV3Provider(api_key="key_ok", http_client=v3_client),
    ])
    router = AdaptiveQueryRouter(registry=reg)

    res = get_trending_tracks(region="IN", limit=10, router=router)
    assert res["region"] == "IN"
    assert set(res["sources"]) == {"ytmusic_discovery", "youtube_data_v3"}
    assert res["total"] == len(res["tracks"])
    assert len(res["buckets"]["currently_trending"]) >= 1
    assert len(res["buckets"]["recently_popular"]) >= 1
    assert len(res["buckets"]["established_popular"]) >= 1
    assert len(res["buckets"]["classic"]) >= 1

    # Real chart song should outrank beat derivative
    scores_by_id = {t["external_id"]: t["trending_score"] for t in res["tracks"]}
    assert scores_by_id["chartSong1"] > scores_by_id["chartBeat2"]
    mock_yt.get_charts.assert_called_once_with(country="IN")


def test_get_trending_tracks_graceful_fallback():
    failing_yt = MagicMock()
    failing_yt.get_charts.side_effect = RuntimeError("ytmusic down")

    reg = ProviderRegistry([
        LocalCatalogProvider(),
        YTMusicDiscoveryProvider(client=failing_yt),
        YouTubeDataV3Provider(api_key=""),  # unconfigured
    ])
    router = AdaptiveQueryRouter(registry=reg)
    res = get_trending_tracks(region="IN", limit=5, router=router)
    assert res["region"] == "IN"
    assert isinstance(res["tracks"], list)
    assert "ytmusic_discovery" not in res["sources"]
    assert "youtube_data_v3" not in res["sources"]
