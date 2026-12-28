"""
Tests for M11.6: Unified Music Intelligence Engine & Multi-Facet NL Discovery.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

import app_database
import music_providers
import nl_discovery
import recommendations


class _StubRouter:
    """Deterministic in-memory router returning real-shaped non-Spotify dicts."""

    def __init__(self, tracks: List[Dict[str, Any]]) -> None:
        self._tracks = list(tracks)
        self.queries_seen: List[str] = []

    def search(self, query: str, *, limit: int = 12, **kwargs: Any) -> List[Dict[str, Any]]:
        self.queries_seen.append(str(query))
        return [dict(t) for t in self._tracks[:limit]]


def _sample_profile() -> Dict[str, float]:
    return {
        "energy": 0.35,
        "emotional_valence": 0.32,
        "acoustic_vs_electronic": 0.22,
        "vocal_vs_instrumental": 0.80,
        "tempo_preference": 0.30,
        "atmospheric_preference": 0.78,
        "melodic_complexity": 0.74,
        "lyrical_importance": 0.76,
    }


def _make_stub_tracks() -> List[Dict[str, Any]]:
    return [
        {
            "track_id": "yt_real_arijit_1",
            "track_name": "Barish Ki Raat",
            "artist_name": "Arijit Singh",
            "genre": "Bollywood Acoustic",
            "subgenre": "Indie Folk",
            "language": "Hindi",
            "region": "IN",
            "era": "1990s",
            "release_year": 1998,
            "vocal_status": "vocal",
            "song_category": "popular_vocal_song",
            "popularity": 82,
            "discovery_bucket": "latest_release",
            "mood_tags": ["melancholic", "rain", "acoustic guitar"],
            "tempo_bpm": 78,
            "provider_id": "ytmusic_discovery",
            "source_id": "ytmusic_discovery",
            "playback_mode": "youtube_embed",
            "embed_url": "https://www.youtube.com/embed/dQw4w9WgXcQ",
            "external_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "dimensions_16d": {
                "energy": 0.34,
                "emotional_valence": 0.28,
                "acoustic_vs_electronic": 0.20,
                "vocal_vs_instrumental": 0.85,
                "tempo_preference": 0.28,
                "atmospheric_preference": 0.80,
            },
        },
        {
            "track_id": "yt_real_gem_1",
            "track_name": "Monsoon Strings",
            "artist_name": "Prateek Kuhad",
            "genre": "Indie Folk",
            "subgenre": "Acoustic",
            "language": "Hindi",
            "region": "IN",
            "era": "1990s",
            "release_year": 1996,
            "vocal_status": "vocal",
            "song_category": "independent_vocal_song",
            "popularity": 42,
            "discovery_bucket": "hidden_gem",
            "mood_tags": ["melancholic", "acoustic guitar", "rain"],
            "tempo_bpm": 74,
            "provider_id": "jamendo",
            "source_id": "jamendo",
            "playback_mode": "external_handoff",
            "external_url": "https://www.jamendo.com/track/12345",
            "dimensions_16d": {
                "energy": 0.32,
                "emotional_valence": 0.26,
                "acoustic_vs_electronic": 0.18,
                "vocal_vs_instrumental": 0.82,
                "tempo_preference": 0.26,
                "atmospheric_preference": 0.82,
            },
        },
        {
            "track_id": "yt_bad_type_beat",
            "track_name": "Sad Arijit Type Beat 90s Free",
            "artist_name": "BeatMaker Pro",
            "genre": "Hip Hop",
            "language": "Hindi",
            "vocal_status": "instrumental",
            "popularity": 75,
            "provider_id": "ytmusic_discovery",
            "source_id": "ytmusic_discovery",
            "playback_mode": "external_handoff",
            "external_url": "https://www.youtube.com/watch?v=beat123",
        },
        {
            "track_id": "yt_bad_karaoke",
            "track_name": "Tum Hi Ho Karaoke Sing Along",
            "artist_name": "Karaoke Studio",
            "genre": "Bollywood",
            "language": "Hindi",
            "vocal_status": "instrumental",
            "popularity": 70,
            "provider_id": "ytmusic_discovery",
            "source_id": "ytmusic_discovery",
            "playback_mode": "external_handoff",
            "external_url": "https://www.youtube.com/watch?v=karaoke123",
        },
        {
            "track_id": "yt_bad_backing",
            "track_name": "Acoustic Guitar Backing Track in Am",
            "artist_name": "Jam Lab",
            "genre": "Acoustic",
            "vocal_status": "instrumental",
            "popularity": 60,
            "provider_id": "ytmusic_discovery",
            "source_id": "ytmusic_discovery",
            "playback_mode": "external_handoff",
            "external_url": "https://www.youtube.com/watch?v=backing123",
        },
    ]


def test_unified_engine_singleton_and_all_six_modes() -> None:
    engine_a = recommendations.get_unified_intelligence_engine()
    engine_b = recommendations.get_unified_intelligence_engine()
    assert engine_a is engine_b
    assert isinstance(engine_a, recommendations.UnifiedMusicIntelligenceEngine)

    stub_router = _StubRouter(_make_stub_tracks())
    profile = _sample_profile()

    for mode in ("for_you", "trending", "classics", "similar", "instrumentals", "independent"):
        res = engine_a.recommend(
            mode=mode,
            profile_dims=profile,
            limit=6,
            include_external=(mode != "classics"),
            router=stub_router,
        )
        assert res["mode"] == mode
        assert res["track_count"] >= 1
        assert len(res["tracks"]) == res["track_count"]
        for tr in res["tracks"]:
            bd = tr.get("intelligence_breakdown")
            assert isinstance(bd, dict)
            for key in (
                "sonic_dna_match",
                "acoustic_similarity",
                "feedback_affinity",
                "novelty_balance",
                "context_match",
            ):
                assert key in bd
                assert 0.0 <= float(bd[key]) <= 1.0
            assert isinstance(tr.get("personalization_reasons"), list)
            assert len(tr["personalization_reasons"]) >= 1


def test_unified_engine_excludes_beats_karaoke_and_backing_tracks() -> None:
    engine = recommendations.get_unified_intelligence_engine()
    stub_router = _StubRouter(_make_stub_tracks())

    res = engine.recommend(
        mode="for_you",
        profile_dims=_sample_profile(),
        limit=10,
        include_external=True,
        router=stub_router,
    )
    returned_ids = {t.get("track_id") for t in res["tracks"]}
    assert "yt_bad_type_beat" not in returned_ids
    assert "yt_bad_karaoke" not in returned_ids
    assert "yt_bad_backing" not in returned_ids


def test_unified_engine_exclude_track_ids_anti_repetition() -> None:
    engine = recommendations.get_unified_intelligence_engine()
    stub_router = _StubRouter(_make_stub_tracks())

    first = engine.recommend(
        mode="for_you",
        profile_dims=_sample_profile(),
        limit=4,
        include_external=True,
        router=stub_router,
    )
    first_ids = [str(t.get("track_id")) for t in first["tracks"] if t.get("track_id")]
    assert len(first_ids) >= 2

    excluded = first_ids[:2]
    second = engine.recommend(
        mode="for_you",
        profile_dims=_sample_profile(),
        limit=4,
        exclude_track_ids=excluded,
        include_external=True,
        router=stub_router,
    )
    second_ids = {str(t.get("track_id")) for t in second["tracks"]}
    for ex_id in excluded:
        assert ex_id not in second_ids


def test_unified_engine_exploration_ratio_shifts_novelty_balance() -> None:
    engine = recommendations.get_unified_intelligence_engine()
    stub_router = _StubRouter(_make_stub_tracks())

    familiar_res = engine.recommend(
        mode="for_you",
        profile_dims=_sample_profile(),
        language="Hindi",
        exploration_ratio=0.05,
        limit=10,
        include_external=True,
        router=stub_router,
    )
    explore_res = engine.recommend(
        mode="for_you",
        profile_dims=_sample_profile(),
        language="Hindi",
        exploration_ratio=0.95,
        limit=10,
        include_external=True,
        router=stub_router,
    )

    fam_by_id = {t.get("track_id"): t for t in familiar_res["tracks"]}
    exp_by_id = {t.get("track_id"): t for t in explore_res["tracks"]}

    assert "yt_real_gem_1" in fam_by_id and "yt_real_gem_1" in exp_by_id
    assert "yt_real_arijit_1" in fam_by_id and "yt_real_arijit_1" in exp_by_id
    assert (
        exp_by_id["yt_real_gem_1"]["intelligence_breakdown"]["novelty_balance"]
        > fam_by_id["yt_real_gem_1"]["intelligence_breakdown"]["novelty_balance"]
    )
    assert (
        fam_by_id["yt_real_arijit_1"]["intelligence_breakdown"]["novelty_balance"]
        > exp_by_id["yt_real_arijit_1"]["intelligence_breakdown"]["novelty_balance"]
    )


def test_unified_engine_duck_typed_hooks_when_modules_present(monkeypatch: pytest.MonkeyPatch) -> None:
    import audio_feature_extractor
    import taste_evolution

    monkeypatch.setattr(
        taste_evolution,
        "get_evolving_taste_profile",
        lambda uid: {"dimensions": _sample_profile()},
        raising=False,
    )
    monkeypatch.setattr(
        audio_feature_extractor,
        "compute_acoustic_similarity",
        lambda a, b: 0.91,
        raising=False,
    )

    engine = recommendations.get_unified_intelligence_engine()
    res = engine.recommend(
        mode="for_you",
        user_id="m11_6_user",
        limit=4,
        include_external=False,
    )
    assert res["used_evolving_taste"] is True
    assert res["track_count"] >= 1
    assert res["tracks"][0]["intelligence_breakdown"]["acoustic_similarity"] == pytest.approx(0.91, abs=1e-4)


def test_extract_multi_facet_nl_intent_and_query_building() -> None:
    prompt = "melancholic 90s Hindi acoustic guitar rain-night songs like Arijit Singh with slow tempo"
    facets = nl_discovery.extract_multi_facet_nl_intent(prompt)

    assert facets["mood"] == "melancholic"
    assert facets["situation"] == "rain_night"
    assert "acoustic guitar" in facets["instruments"]
    assert facets["language"] == "Hindi"
    assert facets["era"] == "1990s"
    assert "Arijit Singh" in facets["seed_artists"]
    assert facets["tempo_preference"] == "slow"
    assert facets["vocal_preference"] == "vocal"

    queries = music_providers.build_multi_facet_search_queries(prompt, facets=facets, max_queries=4)
    assert len(queries) >= 2
    joined = " | ".join(queries).lower()
    assert "hindi" in joined
    assert "1990s" in joined
    assert "arijit singh" in joined
    assert "acoustic guitar" in joined


def test_run_nl_discovery_complex_multi_facet_retrieval(monkeypatch: pytest.MonkeyPatch) -> None:
    stub_router = _StubRouter(_make_stub_tracks())
    monkeypatch.setattr(music_providers, "get_default_router", lambda: stub_router)

    db = app_database.SessionLocal()
    try:
        res = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_6_nl_user",
            query="melancholic 90s Hindi acoustic guitar rain-night songs like Arijit Singh with slow tempo",
            limit=6,
            include_external_discovery=True,
        )
    finally:
        db.close()

    assert res["track_count"] >= 1
    assert res["facets"]["mood"] == "melancholic"
    assert res["facets"]["language"] == "Hindi"
    assert res["facets"]["era"] == "1990s"
    assert "Arijit Singh" in res["facets"]["seed_artists"]
    assert res["intent"]["facets"] == res["facets"]

    returned_ids = {t.get("track_id") for t in res["tracks"]}
    assert "yt_bad_type_beat" not in returned_ids
    assert "yt_bad_karaoke" not in returned_ids
    assert "yt_bad_backing" not in returned_ids
    assert len(stub_router.queries_seen) >= 1
