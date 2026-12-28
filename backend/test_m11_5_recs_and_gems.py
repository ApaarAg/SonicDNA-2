"""
M11.5 Tests: Personalized Recommendations — Compatible Famous Artists,
Latest Releases, Hidden Gems, and For-You Blending.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import nl_discovery
import recommendations as recs
from preference_schema import DIMENSION_NAMES


def _make_profile(overrides: Dict[str, float]) -> Dict[str, float]:
    dims = {d: 0.5 for d in DIMENSION_NAMES}
    dims.update(overrides)
    return dims


def _hindi_romantic_acoustic_profile() -> Dict[str, float]:
    return _make_profile({
        "energy": 0.34,
        "emotional_valence": 0.42,
        "acoustic_vs_electronic": 0.16,
        "vocal_vs_instrumental": 0.90,
        "melodic_complexity": 0.80,
        "tempo_preference": 0.36,
        "lyrical_importance": 0.88,
        "cultural_openness": 0.78,
        "language_preference": 0.85,
        "atmospheric_preference": 0.70,
        "production_density": 0.32,
    })


def _high_energy_electronic_indie_profile() -> Dict[str, float]:
    return _make_profile({
        "energy": 0.86,
        "emotional_valence": 0.66,
        "acoustic_vs_electronic": 0.90,
        "vocal_vs_instrumental": 0.68,
        "rhythmic_complexity": 0.80,
        "tempo_preference": 0.84,
        "novelty_tolerance": 0.82,
        "cultural_openness": 0.55,
        "language_preference": 0.25,
        "atmospheric_preference": 0.76,
        "production_density": 0.82,
    })


def test_distinct_profiles_yield_different_compatible_artists_and_for_you_tracks() -> None:
    hindi_prof = _hindi_romantic_acoustic_profile()
    elec_prof = _high_energy_electronic_indie_profile()

    hindi_artists = recs.select_compatible_famous_artists(
        hindi_prof,
        preferred_genres=["bollywood", "acoustic"],
        preferred_languages=["hindi"],
        limit=6,
    )
    elec_artists = recs.select_compatible_famous_artists(
        elec_prof,
        preferred_genres=["electronic", "indie"],
        preferred_languages=["english"],
        limit=6,
    )

    assert len(hindi_artists) == 6
    assert len(elec_artists) == 6
    assert set(hindi_artists) != set(elec_artists)
    assert any(a in hindi_artists for a in ("Arijit Singh", "Prateek Kuhad", "Shreya Ghoshal"))
    assert any(a in elec_artists for a in ("Daft Punk", "Fred again..", "Disclosure", "ODESZA", "Tame Impala"))

    feed_hindi = recs.generate_discovery_feed(
        mode="for_you",
        profile_dims=hindi_prof,
        preferred_genres=["bollywood", "acoustic"],
        preferred_languages=["hindi"],
        limit=10,
        include_external=False,
    )
    feed_elec = recs.generate_discovery_feed(
        mode="for_you",
        profile_dims=elec_prof,
        preferred_genres=["electronic", "indie"],
        preferred_languages=["english"],
        limit=10,
        include_external=False,
    )

    hindi_ids = [t["track_id"] for t in feed_hindi["tracks"]]
    elec_ids = [t["track_id"] for t in feed_elec["tracks"]]
    assert hindi_ids
    assert elec_ids
    assert hindi_ids != elec_ids


def test_score_hidden_gem_candidate_favors_real_compatible_gems_and_rejects_beats() -> None:
    elec_prof = _high_energy_electronic_indie_profile()

    good_gem = {
        "track_id": "jamendo:gem-1",
        "track_name": "Midnight Neon Pulse",
        "artist_name": "Indigo Signal",
        "genre": "electronic",
        "vocal_status": "vocal",
        "popularity": 42,
        "provider_id": "jamendo",
        "dimensions_16d": elec_prof,
    }
    mega_hit = {
        "track_id": "pop:mega-1",
        "track_name": "Global Mega Anthem",
        "artist_name": "Pop Giant",
        "genre": "electronic",
        "vocal_status": "vocal",
        "popularity": 98,
        "provider_id": "ytmusic_discovery",
        "dimensions_16d": elec_prof,
    }
    type_beat = {
        "track_id": "beat:trap-1",
        "track_name": "Dark Trap Type Beat (Free Beat)",
        "artist_name": "BeatMaker",
        "genre": "hip-hop",
        "vocal_status": "instrumental",
        "popularity": 35,
        "provider_id": "ytmusic_discovery",
        "dimensions_16d": elec_prof,
    }

    gem_score = recs.score_hidden_gem_candidate(good_gem, elec_prof)
    mega_score = recs.score_hidden_gem_candidate(mega_hit, elec_prof)
    beat_score = recs.score_hidden_gem_candidate(type_beat, elec_prof)

    assert gem_score > mega_score
    assert gem_score >= 0.70
    assert beat_score == 0.0


def test_for_you_blends_latest_hidden_gem_and_core_match_and_excludes_beats(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    elec_prof = _high_energy_electronic_indie_profile()

    def fake_latest(artists: List[str], limit: int = 6) -> Dict[str, Any]:
        return {
            "tracks": [
                {
                    "track_id": "yt:latest-1",
                    "track_name": "Fresh Neon Horizon",
                    "artist_name": artists[0] if artists else "Fred again..",
                    "genre": "electronic",
                    "vocal_status": "vocal",
                    "release_year": 2026,
                    "provider_id": "ytmusic_discovery",
                    "dimensions_16d": elec_prof,
                },
                {
                    "track_id": "yt:latest-beat",
                    "track_name": "Fred again.. Type Beat (Karaoke Instrumental)",
                    "artist_name": "BeatChannel",
                    "genre": "electronic",
                    "vocal_status": "instrumental",
                    "provider_id": "ytmusic_discovery",
                    "dimensions_16d": elec_prof,
                },
            ]
        }

    def fake_gems(*args: Any, **kwargs: Any) -> Dict[str, Any]:
        return {
            "tracks": [
                {
                    "track_id": "jamendo:hidden-1",
                    "track_name": "Velvet Suburbs",
                    "artist_name": "Kite & Echo",
                    "genre": "indie electronic",
                    "vocal_status": "vocal",
                    "popularity": 38,
                    "provider_id": "jamendo",
                    "dimensions_16d": elec_prof,
                },
                {
                    "track_id": "yt:gem-backing",
                    "track_name": "Indie Backing Track Minus One",
                    "artist_name": "JamStudio",
                    "genre": "indie",
                    "vocal_status": "instrumental",
                    "provider_id": "ytmusic_discovery",
                    "dimensions_16d": elec_prof,
                },
            ]
        }

    import music_providers

    monkeypatch.setattr(music_providers, "get_latest_tracks_by_artists", fake_latest, raising=False)
    monkeypatch.setattr(music_providers, "discover_hidden_gems_candidates", fake_gems, raising=False)
    monkeypatch.setattr(recs, "_query_external_providers", lambda *a, **kw: [])

    feed = recs.generate_discovery_feed(
        mode="for_you",
        profile_dims=elec_prof,
        preferred_genres=["electronic", "indie"],
        preferred_languages=["english"],
        limit=12,
        include_external=True,
    )

    tracks = feed["tracks"]
    buckets = {t.get("discovery_bucket") for t in tracks}
    assert "latest_release" in buckets
    assert "hidden_gem" in buckets
    assert "core_match" in buckets

    for t in tracks:
        assert t.get("discovery_bucket") in {"latest_release", "hidden_gem", "core_match"}
        assert isinstance(t.get("personalization_reasons"), list)
        assert len(t["personalization_reasons"]) >= 1
        assert t.get("song_category") not in {"instrumental_beat", "backing_track", "karaoke"}
        assert "type beat" not in t.get("track_name", "").lower()
        assert "backing track" not in t.get("track_name", "").lower()


def test_merge_and_score_preserves_discovery_bucket_and_reasons() -> None:
    prof = _hindi_romantic_acoustic_profile()
    candidates = [
        {
            "track_id": "ext:latest-hindi",
            "track_name": "Raat Ki Roshni",
            "artist_name": "Arijit Singh",
            "genre": "bollywood",
            "language": "Hindi",
            "vocal_status": "vocal",
            "provider_id": "ytmusic_discovery",
            "discovery_bucket": "latest_release",
            "personalization_reasons": ["Latest release from Arijit Singh"],
            "dimensions_16d": prof,
        },
        {
            "track_id": "ext:gem-hindi",
            "track_name": "Barish Ki Boondein",
            "artist_name": "Ananya Indie",
            "genre": "indie",
            "language": "Hindi",
            "vocal_status": "vocal",
            "provider_id": "jamendo",
            "discovery_bucket": "hidden_gem",
            "personalization_reasons": ["Hidden gem aligned with your SonicDNA"],
            "dimensions_16d": prof,
        },
    ]

    merged = recs.merge_and_score_provider_tracks(candidates, prof, vocal_preference="vocal", limit=6)
    assert len(merged) == 2
    by_id = {t["track_id"]: t for t in merged}
    assert by_id["ext:latest-hindi"]["discovery_bucket"] == "latest_release"
    assert by_id["ext:latest-hindi"]["personalization_reasons"] == ["Latest release from Arijit Singh"]
    assert by_id["ext:gem-hindi"]["discovery_bucket"] == "hidden_gem"
    assert by_id["ext:gem-hindi"]["personalization_reasons"] == ["Hidden gem aligned with your SonicDNA"]


def test_nl_discovery_enriches_with_personalized_buckets_and_preserves_strict_real_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    elec_prof = _high_energy_electronic_indie_profile()

    monkeypatch.setattr(
        nl_discovery,
        "_load_safe_profile_context",
        lambda uid: (
            {"archetype": "Neon Explorer", "region": "global_english", "dimensions": elec_prof},
            {"dimensions": elec_prof},
            "snap-1",
        ),
    )

    captured_reqs: List[Any] = []

    class FakeRecService:
        def __init__(self, db: Any) -> None:
            pass

        def generate(self, req: Any, allow_neutral_fallback: bool = True) -> Dict[str, Any]:
            captured_reqs.append(req)
            return {
                "tracks": [
                    {
                        "track_id": "local:1",
                        "track_name": "City Lights",
                        "artist_name": "Local Synth",
                        "genre": "electronic",
                        "vocal_status": "vocal",
                        "provider_id": "local_catalog",
                        "dimensions_16d": elec_prof,
                    }
                ],
                "shortfall": False,
                "mode": "balanced",
                "recommendation_id": "rec-1",
                "archetype": "Neon Explorer",
            }

    monkeypatch.setattr(nl_discovery, "RecommendationService", FakeRecService)
    monkeypatch.setattr(
        nl_discovery.gemini_service,
        "parse_nl_music_request",
        lambda q, profile_summary=None: SimpleNamespace(
            model_dump=lambda: {"sanitized_focus": q, "vocal_preference": "vocal"},
            sanitized_focus=q,
            vocal_preference="vocal",
            familiarity_mode="balanced",
            activity=None,
            discovery_mode="balanced",
            mood="energetic",
            genres=["electronic"],
            language=None,
            energy_target=0.85,
            target_dimensions={},
            prompt_injection_detected=False,
        ),
    )
    monkeypatch.setattr(
        nl_discovery.gemini_service,
        "explain_nl_recommendations",
        lambda focus, intent, tracks: SimpleNamespace(
            narrative="Curated electronic vocal blend.",
            exploration_theme="Neon Pulse",
        ),
    )
    monkeypatch.setattr(nl_discovery, "_fetch_external_discovery_tracks", lambda *a, **kw: [])

    import music_providers

    monkeypatch.setattr(
        music_providers,
        "get_latest_tracks_by_artists",
        lambda artists, limit=4: {
            "tracks": [
                {
                    "track_id": "yt:nl-latest",
                    "track_name": "Future Bassline",
                    "artist_name": artists[0],
                    "genre": "electronic",
                    "vocal_status": "vocal",
                    "provider_id": "ytmusic_discovery",
                    "dimensions_16d": elec_prof,
                }
            ]
        },
        raising=False,
    )
    monkeypatch.setattr(
        music_providers,
        "discover_hidden_gems_candidates",
        lambda *args, **kwargs: {
            "tracks": [
                {
                    "track_id": "jamendo:nl-gem",
                    "track_name": "Subterranean Glow",
                    "artist_name": "Echo Drift",
                    "genre": "electronic",
                    "vocal_status": "vocal",
                    "popularity": 35,
                    "provider_id": "jamendo",
                    "dimensions_16d": elec_prof,
                }
            ]
        },
        raising=False,
    )

    res_ext = nl_discovery.run_nl_discovery(
        db=None,  # type: ignore[arg-type]
        user_id="user-1",
        query="energetic electronic vocal songs for night drive",
        include_external_discovery=True,
        limit=6,
    )
    buckets = {t.get("discovery_bucket") for t in res_ext["tracks"]}
    assert "latest_release" in buckets
    assert "hidden_gem" in buckets

    res_strict = nl_discovery.run_nl_discovery(
        db=None,  # type: ignore[arg-type]
        user_id="user-1",
        query="energetic electronic vocal songs for night drive",
        include_external_discovery=False,
        limit=6,
    )
    assert res_strict["include_external_discovery"] is False
    assert captured_reqs[-1].strict_real_only is True
    assert all(t["track_id"] == "local:1" for t in res_strict["tracks"])
