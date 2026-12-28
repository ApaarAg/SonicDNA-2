"""
M11.4 Test Suite: Default Real-Song-First Ranking Policy, Classic & Famous Song
Discovery, 6 Distinct Feed Modes, and NL Discovery Real-Song-First Upgrade.
"""

from __future__ import annotations

import types

import pytest

import nl_discovery
from app_database import SessionLocal
from preference_schema import DIMENSION_NAMES
from recommendations import (
    FEED_MODES,
    DefaultRankingPolicy,
    apply_default_ranking_policy,
    discover_classic_tracks,
    generate_discovery_feed,
    normalize_candidates,
    score_musical_relevance,
)


def _guitar_profile_dims() -> dict:
    dims = {d: 0.5 for d in DIMENSION_NAMES}
    dims.update({
        "energy": 0.65,
        "valence": 0.55,
        "acoustic_vs_electronic": 0.25,
        "organic_warmth": 0.85,
        "rhythmic_drive": 0.68,
        "melodic_complexity": 0.70,
    })
    return dims


def test_default_ranking_policy_excludes_beats_karaoke_backing_and_deprioritizes_unknown():
    raw = [
        {
            "track_id": "t_beat",
            "track_name": "Chill Guitar Type Beat (Prod. by XYZ)",
            "artist_name": "BeatMaker",
            "genre": "hip-hop",
            "vocal_status": "instrumental",
            "musical_score": 0.92,
        },
        {
            "track_id": "t_backing",
            "track_name": "Rock Guitar Backing Track in Am",
            "artist_name": "JamStudio",
            "genre": "rock",
            "vocal_status": "instrumental",
            "musical_score": 0.90,
        },
        {
            "track_id": "t_karaoke",
            "track_name": "Dreams (Karaoke Version)",
            "artist_name": "KaraokePro",
            "genre": "rock",
            "vocal_status": "instrumental",
            "musical_score": 0.89,
        },
        {
            "track_id": "t_unknown",
            "track_name": "Mystery Track",
            "artist_name": "Unknown Artist",
            "genre": "indie",
            "vocal_status": "unknown",
            "musical_score": 0.72,
            "metadata_confidence": 0.85,
        },
        {
            "track_id": "t_inst_song",
            "track_name": "Acoustic Guitar Etude",
            "artist_name": "Elena Composer",
            "genre": "acoustic",
            "vocal_status": "instrumental",
            "musical_score": 0.75,
        },
        {
            "track_id": "t_mainstream_vocal",
            "track_name": "Golden Horizon",
            "artist_name": "Popular Band",
            "genre": "rock",
            "popularity": 82,
            "vocal_status": "vocal",
            "musical_score": 0.70,
        },
        {
            "track_id": "t_indie_vocal",
            "track_name": "Silver Strings",
            "artist_name": "Indie Singer",
            "genre": "indie",
            "popularity": 40,
            "vocal_status": "vocal",
            "musical_score": 0.70,
        },
    ]

    ranked = apply_default_ranking_policy(raw)
    ids = [t["track_id"] for t in ranked]

    # Beats, backing tracks, and karaoke are excluded by default
    assert "t_beat" not in ids
    assert "t_backing" not in ids
    assert "t_karaoke" not in ids

    # Vocal songs rank ahead of unknown and instrumental_song
    assert ids.index("t_mainstream_vocal") < ids.index("t_unknown")
    assert ids.index("t_indie_vocal") < ids.index("t_unknown")
    assert ids.index("t_mainstream_vocal") < ids.index("t_inst_song")
    assert ids.index("t_indie_vocal") < ids.index("t_inst_song")

    # Unknown has lowered confidence
    unk = next(t for t in ranked if t["track_id"] == "t_unknown")
    assert unk["metadata_confidence"] <= 0.45

    # Explicit allow_beats_and_backing=True includes them again
    with_beats = apply_default_ranking_policy(raw, allow_beats_and_backing=True)
    beat_ids = {t["track_id"] for t in with_beats}
    assert {"t_beat", "t_backing", "t_karaoke"}.issubset(beat_ids)


def test_vocal_guitar_rock_vs_instrumental_guitar_preference_distinction():
    guitar_profile = _guitar_profile_dims()
    # Instrumental guitar track has an exact 16D match to the guitar profile
    inst_dims = dict(guitar_profile)
    inst_dims["vocal_vs_instrumental"] = 0.12
    # Vocal guitar rock track has slightly lower 16D similarity on non-vocal dims
    vocal_dims = dict(guitar_profile)
    vocal_dims["organic_warmth"] = 0.70
    vocal_dims["acoustic_vs_electronic"] = 0.35
    vocal_dims["vocal_vs_instrumental"] = 0.85

    candidates = normalize_candidates([
        {
            "track_id": "guitar_inst_1",
            "track_name": "Acoustic Guitar Meditation",
            "artist_name": "Solo Guitarist",
            "genre": "acoustic",
            "vocal_status": "instrumental",
            "dimensions_16d": inst_dims,
        },
        {
            "track_id": "guitar_vocal_1",
            "track_name": "Electric Hearts",
            "artist_name": "Indie Rock Band",
            "genre": "rock",
            "subgenre": "indie rock",
            "vocal_status": "vocal",
            "dimensions_16d": vocal_dims,
        },
    ])

    # Case 1: "user likes guitar music" -> default vocal preference
    # Instrumental similarity must NOT override default vocal-song preference
    scored_default = score_musical_relevance(candidates, guitar_profile, genres=["rock", "indie"], vocal_preference="any")
    ranked_default = apply_default_ranking_policy(
        scored_default,
        policy=DefaultRankingPolicy(song_type_preference="vocal"),
    )
    assert ranked_default[0]["track_id"] == "guitar_vocal_1"
    assert ranked_default[1]["track_id"] == "guitar_inst_1"

    # Case 2: "user wants guitar instrumental music" -> explicit instrumental preference
    scored_inst = score_musical_relevance(candidates, guitar_profile, genres=["acoustic"], vocal_preference="instrumental")
    ranked_inst = apply_default_ranking_policy(
        scored_inst,
        policy=DefaultRankingPolicy(song_type_preference="instrumental"),
    )
    assert ranked_inst[0]["track_id"] == "guitar_inst_1"
    assert ranked_inst[1]["track_id"] == "guitar_vocal_1"


def test_discover_classic_tracks_filters_and_personalization():
    # Hindi 1990s classics
    hindi_90s = discover_classic_tracks(
        language="Hindi",
        era="1990s",
        profile_dims=_guitar_profile_dims(),
        limit=10,
        include_external=False,
    )
    assert hindi_90s["track_count"] >= 2
    for t in hindi_90s["tracks"]:
        assert str(t.get("language") or "").lower() == "hindi"
        assert t.get("era") == "1990s"
        assert t.get("song_category") == "classic_vocal_song"
        # Never fabricate playable audio URLs on metadata-only reference tracks
        assert t.get("audio_url") is None
        assert t.get("embed_url") is None

    # Indian regional classics (Tamil / Punjabi)
    indian_80s = discover_classic_tracks(
        region="india",
        era="1980s",
        limit=10,
        include_external=False,
    )
    assert indian_80s["track_count"] >= 2
    langs = {str(t.get("language") or "").lower() for t in indian_80s["tracks"]}
    assert langs & {"hindi", "tamil", "punjabi"}

    # International electronic/alternative classics
    intl_elec = discover_classic_tracks(
        region="international",
        genre="electronic",
        era="1990s",
        limit=10,
        include_external=False,
    )
    assert intl_elec["track_count"] >= 2
    artists = {t["artist_name"] for t in intl_elec["tracks"]}
    assert "Daft Punk" in artists or "Depeche Mode" in artists

    # Artist filter
    queen_res = discover_classic_tracks(artist="Queen", era="all", include_external=False)
    assert queen_res["track_count"] == 1
    assert queen_res["tracks"][0]["track_name"] == "Bohemian Rhapsody"

    # Invalid era raises ValueError
    with pytest.raises(ValueError):
        discover_classic_tracks(era="1920s", include_external=False)


def test_six_discovery_feed_modes_produce_distinct_pools():
    profile = _guitar_profile_dims()
    seed_dims = dict(profile)
    seed_dims.update({
        "acoustic_vs_electronic": 0.90,
        "danceability": 0.88,
        "energy": 0.85,
        "organic_warmth": 0.25,
    })
    seed = [
        {
            "track_id": "seed:1",
            "track_name": "Seed Electronic Track",
            "artist_name": "Seed Artist",
            "genre": "electronic",
            "vocal_status": "vocal",
            "dimensions_16d": seed_dims,
        }
    ]

    pools = {}
    for mode in FEED_MODES:
        res = generate_discovery_feed(
            mode=mode,
            user_id="m11_4_feed_user",
            profile_dims=profile,
            seed_tracks=seed if mode == "similar" else (),
            limit=8,
            include_external=False,
        )
        assert res["mode"] == mode
        assert res["track_count"] >= 1
        pools[mode] = [t["track_id"] for t in res["tracks"]]

    # Instrumentals mode returns instrumental tracks
    inst_res = generate_discovery_feed(
        mode="instrumentals",
        profile_dims=profile,
        limit=8,
        include_external=False,
    )
    assert all(t.get("vocal_status") == "instrumental" for t in inst_res["tracks"])

    # Independent mode does not include curated classics
    assert not any(tid.startswith("classic:") for tid in pools["independent"])
    # Classics mode only returns classics
    assert all(tid.startswith("classic:") for tid in pools["classics"])
    # Similar mode excludes the seed track itself
    assert "seed:1" not in pools["similar"]

    # Ensure all 6 modes produce distinct pools
    unique_pools = {tuple(v) for v in pools.values()}
    assert len(unique_pools) == 6

    with pytest.raises(ValueError):
        generate_discovery_feed(mode="nonexistent_mode", include_external=False)


def test_nl_discovery_real_song_first_and_beat_exclusion(monkeypatch):
    class _StubRouter:
        def search(self, query, **kwargs):
            return [
                {
                    "track_id": "ytm:real_guitar_song",
                    "track_name": "Midnight Highway",
                    "artist_name": "The Real Band",
                    "genre": "rock",
                    "provider_id": "ytmusic_discovery",
                    "vocal_status": "vocal",
                    "popularity": 78,
                    "embed_url": "https://www.youtube-nocookie.com/embed/realguitar1",
                },
                {
                    "track_id": "ytm:guitar_type_beat",
                    "track_name": "Sad Guitar Type Beat (Free Beat)",
                    "artist_name": "BeatProducer",
                    "genre": "hip-hop",
                    "provider_id": "ytmusic_discovery",
                    "vocal_status": "instrumental",
                    "embed_url": "https://www.youtube-nocookie.com/embed/beat123456",
                },
                {
                    "track_id": "ytm:guitar_karaoke",
                    "track_name": "Midnight Highway (Karaoke Backing Track)",
                    "artist_name": "KaraokeChannel",
                    "genre": "rock",
                    "provider_id": "ytmusic_discovery",
                    "vocal_status": "instrumental",
                    "embed_url": "https://www.youtube-nocookie.com/embed/karaoke123",
                },
            ]

    stub_mod = types.SimpleNamespace(get_default_router=lambda: _StubRouter())
    monkeypatch.setattr(nl_discovery, "music_providers", stub_mod)

    with SessionLocal() as db:
        # 1. Default nl_discovery blends external real vocal songs & excludes beats/karaoke
        res_default = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_4_nl_user",
            query="I like guitar music",
            limit=10,
        )
        assert res_default["include_external_discovery"] is True
        ids_default = [t["track_id"] for t in res_default["tracks"]]
        assert "ytm:real_guitar_song" in ids_default
        assert "ytm:guitar_type_beat" not in ids_default
        assert "ytm:guitar_karaoke" not in ids_default

        # 2. include_external_discovery=False preserves strict_real_only=True
        res_strict = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_4_nl_user",
            query="I like guitar music",
            limit=8,
            include_external_discovery=False,
        )
        assert res_strict["include_external_discovery"] is False
        assert all(t.get("source") != "external_discovery" for t in res_strict["tracks"])
        assert all(
            t.get("song_category") not in {"instrumental_beat", "backing_track", "karaoke"}
            for t in res_strict["tracks"]
        )
