"""
test_m11_8_ytmusic_gemini.py — Offline tests for M11.8 YouTube Music-First Discovery
and Gemini Music Intelligence / Anti-Hallucination.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_adapter import (  # noqa: E402
    GeminiProviderAdapter,
    NaturalLanguageMusicIntent,
)
from music_providers import (  # noqa: E402
    AdaptiveQueryRouter,
    PRIMARY_DISCOVERY_PROVIDER,
    ProviderRegistry,
    ProviderTrack,
    YTMusicDiscoveryProvider,
    YouTubeDataV3Provider,
    YouTubeEmbedPlaybackAdapter,
    build_language_aware_query,
    detect_track_language,
    enrich_track_language,
    is_language_mismatch,
    is_valid_youtube_video_id,
    normalize_language_label,
    score_track_relevance,
)
from nl_discovery import extract_multi_facet_nl_intent  # noqa: E402


class _FakeYTMClient:
    def __init__(self, items: List[Dict[str, Any]]) -> None:
        self._items = items
        self.queries: List[str] = []

    def search(self, query: str, filter: str = "songs", limit: int = 10) -> List[Dict[str, Any]]:
        self.queries.append(query)
        return list(self._items)[:limit]


class _FakeGeminiResponse:
    def __init__(self, text: str) -> None:
        self.text = text
        self.usage_metadata = {"prompt_token_count": 12, "candidates_token_count": 20}


class _FakeGeminiClient:
    def __init__(self, text: str = "", exc: Exception | None = None, delay: float = 0.0) -> None:
        self._text = text
        self._exc = exc
        self._delay = delay
        self.models = self

    def generate_content(self, model: str, contents: str, config: Any = None) -> _FakeGeminiResponse:
        if self._delay > 0:
            time.sleep(self._delay)
        if self._exc is not None:
            raise self._exc
        return _FakeGeminiResponse(self._text)


def test_ytmusic_is_primary_in_adaptive_query_router() -> None:
    yt_client = _FakeYTMClient([])
    ytm = YTMusicDiscoveryProvider(client=yt_client)
    ytv3 = YouTubeDataV3Provider(api_key="dummy-key")
    registry = ProviderRegistry([ytv3, ytm])
    router = AdaptiveQueryRouter(registry=registry)

    assert PRIMARY_DISCOVERY_PROVIDER == "ytmusic_discovery"
    for intent in (
        "general",
        "mainstream_artist",
        "regional_indian",
        "independent",
        "instrumental",
        "mood",
        "exact_track",
        "similar_track",
    ):
        order = router._select_providers(intent)
        assert order[0] == "ytmusic_discovery", f"Expected ytmusic_discovery first for {intent}, got {order}"
        assert "youtube_data_v3" in order


def test_language_aware_query_construction_and_normalization() -> None:
    assert normalize_language_label("kollywood") == "Tamil"
    assert normalize_language_label("mollywood") == "Malayalam"
    assert normalize_language_label("tollywood") == "Telugu"
    assert normalize_language_label("sandalwood") == "Kannada"
    assert normalize_language_label("bollywood") == "Hindi"

    assert build_language_aware_query("melancholic indie songs", language="Tamil") == "Tamil melancholic indie songs"
    assert build_language_aware_query("Tamil indie songs", language="Tamil") == "Tamil indie songs"
    assert build_language_aware_query("Kollywood 90s hits", language="Tamil") == "Kollywood 90s hits"
    assert build_language_aware_query("acoustic chill", language="Hindi") == "Hindi acoustic chill"
    assert build_language_aware_query("rain songs", language="Malayalam") == "Malayalam rain songs"


def test_language_detection_enrichment_and_arabic_mismatch_filtering() -> None:
    tamil_det = detect_track_language("முன்பே வா", artist="A.R. Rahman")
    assert tamil_det["language"] == "Tamil"
    assert tamil_det["source"] == "unicode_script"

    arabic_det = detect_track_language("أغنية عربية", artist="Arabic Singer")
    assert arabic_det["language"] == "Arabic"
    assert is_language_mismatch("Tamil", arabic_det["language"], title="أغنية عربية", allow_multilingual=False) is True
    assert is_language_mismatch("Tamil", arabic_det["language"], title="أغنية عربية", allow_multilingual=True) is False
    assert is_language_mismatch("Tamil", "Tamil", title="Munbe Vaa Tamil Song", allow_multilingual=False) is False

    # Router filters Arabic track when Tamil is requested
    fake_items = [
        {
            "videoId": "tamVid00001",
            "title": "Munbe Vaa (Tamil Song)",
            "artists": [{"name": "A.R. Rahman"}],
            "album": {"name": "Sillunu Oru Kaadhal"},
            "resultType": "song",
        },
        {
            "videoId": "araVid00002",
            "title": "يا حبيبي Arabic Song",
            "artists": [{"name": "Arabic Artist"}],
            "album": {"name": "Cairo Nights"},
            "resultType": "song",
        },
    ]
    ytm = YTMusicDiscoveryProvider(client=_FakeYTMClient(fake_items))
    router = AdaptiveQueryRouter(registry=ProviderRegistry([ytm]), cache_ttl_sec=0.0)

    filtered = router.search("melodic songs", language="Tamil", allow_multilingual=False, limit=10)
    assert [t.external_id for t in filtered] == ["tamVid00001"]
    assert filtered[0].language == "Tamil"

    unfiltered = router.search("melodic songs", language="Tamil", allow_multilingual=True, limit=10)
    assert len(unfiltered) == 2

    # Direct enrichment check
    raw_track = ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="tamVid00003",
        track_name="மலர்களே",
        artist_name="K.S. Chithra",
        language="en",
    )
    enrich_track_language(raw_track, requested_language="Tamil")
    assert raw_track.language == "Tamil"


def test_strict_youtube_video_id_validation_and_no_direct_audio() -> None:
    assert is_valid_youtube_video_id("dQw4w9WgXcQ") is True
    assert is_valid_youtube_video_id("ab_-CD12_34") is True
    assert is_valid_youtube_video_id("shortID") is False
    assert is_valid_youtube_video_id("tooLongVideoId12345") is False
    assert is_valid_youtube_video_id("bad!id#1234") is False
    assert is_valid_youtube_video_id("") is False

    adapter = YouTubeEmbedPlaybackAdapter()
    bad_res = adapter.resolve_playback("shortID", verify_embed=False, strict_video_id=True)
    assert bad_res["availability_state"] == "discovery_only"
    assert bad_res["playback_mode"] == "external_handoff"
    assert bad_res["embed_url"] is None
    assert bad_res["external_url"] is None

    ok_res = adapter.resolve_playback("dQw4w9WgXcQ", verify_embed=False, strict_video_id=True)
    assert ok_res["availability_state"] == "embedded_playback_candidate"
    assert ok_res["playback_mode"] == "youtube_embed"
    assert ok_res["embed_url"] == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"

    ytm = YTMusicDiscoveryProvider(
        client=_FakeYTMClient([
            {"videoId": "badShort1", "title": "Should Be Rejected", "artists": [{"name": "A"}]},
            {"videoId": "valid11Char", "title": "Valid Track", "artists": [{"name": "B"}], "resultType": "song"},
        ])
    )
    assert ytm.capabilities.direct_playback is False
    strict_results = ytm.search("test", strict_video_id=True)
    assert [t.external_id for t in strict_results] == ["valid11Char"]
    assert strict_results[0].direct_audio_url is None


def test_relevance_scoring_and_stable_deduplication() -> None:
    good_song = ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="goodSong001",
        track_name="Tamil Acoustic Rain Song",
        artist_name="Indie Tamil Artist",
        language="Tamil",
        song_category="independent_vocal_song",
    )
    karaoke = ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="karaoke0002",
        track_name="Tamil Rain Karaoke Backing Track",
        artist_name="Karaoke Hub",
        language="Tamil",
        song_category="karaoke",
    )
    arabic_mismatch = ProviderTrack(
        provider_id="youtube_data_v3",
        external_id="arabSong003",
        track_name="أغنية",
        artist_name="Arabic Singer",
        language="Arabic",
        song_category="popular_vocal_song",
    )
    s_good = score_track_relevance(good_song, "Tamil rain song", language="Tamil")
    s_karaoke = score_track_relevance(karaoke, "Tamil rain song", language="Tamil")
    s_arabic = score_track_relevance(arabic_mismatch, "Tamil rain song", language="Tamil")
    assert s_good > s_karaoke > s_arabic

    dup_items = [
        {
            "videoId": "sameVid0001",
            "title": "Kaathalae Kaathalae",
            "artists": [{"name": "Govind Vasantha"}],
            "resultType": "song",
        },
        {
            "videoId": "sameVid0001",
            "title": "Kaathalae Kaathalae",
            "artists": [{"name": "Govind Vasantha"}],
            "resultType": "song",
        },
        {
            "videoId": "diffVid0002",
            "title": "Kaathalae Kaathalae (Official Video)",
            "artists": [{"name": "Govind Vasantha"}],
            "resultType": "song",
        },
    ]
    router = AdaptiveQueryRouter(registry=ProviderRegistry([YTMusicDiscoveryProvider(client=_FakeYTMClient(dup_items))]))
    results = router.search("Kaathalae Kaathalae", limit=10)
    assert len(results) == 1
    assert results[0].external_id == "sameVid0001"


def test_gemini_offline_intent_extraction_tamil_film_and_indie() -> None:
    adapter = GeminiProviderAdapter(api_key="", client=None)
    intent = adapter.parse_nl_music_request(
        "Slow melancholic 90s Kollywood Tamil film music and Tamil indie artists with flute and acoustic guitar, vocals only"
    )
    assert isinstance(intent, NaturalLanguageMusicIntent)
    assert intent.language == "Tamil"
    assert intent.mood == "melancholic"
    assert intent.era == "1990s"
    assert intent.tempo == "slow"
    assert intent.allow_multilingual is False
    assert intent.allow_instrumental is False
    assert "flute" in intent.instruments
    assert "acoustic guitar" in intent.instruments
    assert len(intent.search_queries) >= 2
    assert any("film music" in q.lower() for q in intent.search_queries)
    assert any("indie" in q.lower() for q in intent.search_queries)

    # Also verify nl_discovery multi-facet extractor picks up regional alias + flags
    facets = extract_multi_facet_nl_intent(
        "Mollywood Malayalam calm songs across languages",
        base_intent={"search_queries": ["Malayalam calm songs"]},
    )
    assert facets["language"] == "Malayalam"
    assert facets["allow_multilingual"] is True
    assert facets["search_queries"] == ["Malayalam calm songs"]


def test_gemini_anti_hallucination_strips_fabricated_tracks_and_urls() -> None:
    hallucinated_payload = {
        "mood": "calm",
        "language": "Tamil",
        "discovery_mode": "cultural_exploration",
        "search_queries": [
            "Tamil film calm songs",
            "https://www.youtube.com/watch?v=FAKEVID1234",
            "video_id=FAKEVID1234",
            "Tamil indie acoustic songs",
        ],
        "tracks": [{"track_name": "Fake Track", "video_id": "FAKEVID1234"}],
        "video_id": "FAKEVID1234",
        "embed_url": "https://www.youtube-nocookie.com/embed/FAKEVID1234",
        "direct_audio_url": "https://evil.example/fake.mp3",
        "provider_availability": {"ytmusic_discovery": "verified_playable"},
        "sanitized_focus": "calm Tamil film and indie songs",
    }
    adapter = GeminiProviderAdapter(
        api_key="fake-key",
        client=_FakeGeminiClient(text=json.dumps(hallucinated_payload)),
        max_retries=0,
    )
    intent = adapter.parse_nl_music_request("calm Tamil film and indie songs")
    assert intent.language == "Tamil"
    assert intent.mood == "calm"
    # Fabricated keys must not exist on model or dumped dict
    dumped = intent.model_dump()
    for forbidden in ("tracks", "video_id", "embed_url", "direct_audio_url", "provider_availability"):
        assert forbidden not in dumped
    # URLs and video_id literals must be stripped from search_queries
    assert intent.search_queries == ["Tamil film calm songs", "Tamil indie acoustic songs"]


def test_gemini_malformed_json_and_timeout_fallback() -> None:
    # Malformed JSON falls back deterministically
    bad_json_adapter = GeminiProviderAdapter(
        api_key="fake-key",
        client=_FakeGeminiClient(text="{not valid json"),
        max_retries=0,
    )
    intent_bad = bad_json_adapter.parse_nl_music_request("energetic Hindi Bollywood workout songs")
    assert intent_bad.language == "Hindi"
    assert intent_bad.mood == "energetic"
    assert intent_bad.energy == "high"
    assert intent_bad.search_queries

    # Timeout falls back deterministically
    timeout_adapter = GeminiProviderAdapter(
        api_key="fake-key",
        client=_FakeGeminiClient(delay=0.35),
        timeout_seconds=0.05,
        max_retries=0,
    )
    intent_to = timeout_adapter.parse_nl_music_request("peaceful Malayalam indie songs with violin")
    assert intent_to.language == "Malayalam"
    assert intent_to.mood == "calm"
    assert "violin" in intent_to.instruments
    assert intent_to.search_queries
