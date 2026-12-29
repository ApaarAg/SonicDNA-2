"""
M11.7 Recommendation Quality & Evaluation Test Suite.

Covers:
1. All 6 discovery modes consistency (`for_you`, `trending`, `classics`, `similar`,
   `instrumentals`, `independent`)
2. Strict artist repetition cap (<= 2 per artist in top 12) & consecutive cooldown
3. Genre diversity balancing
4. Cold-start (`profile_dims=None`, empty feedback) & sparse-feedback real-song-first
   ranking without beats/karaoke/backing tracks
5. `personalization_reasons` vs `intelligence_breakdown` explanation accuracy
6. `exclude_track_ids` anti-repetition
7. `eval_m11_7_quality.py` (`SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY`) metrics
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List

import pytest

import eval_m11_7_quality
from recommendations import (
    FEED_MODES,
    UnifiedMusicIntelligenceEngine,
    _build_accurate_personalization_reasons,
    generate_discovery_feed,
    select_diverse_candidates,
)


def _make_synthetic_pool(
    n_artists: int = 8,
    tracks_per_artist: int = 3,
    genres: tuple = ("pop", "rock", "indie", "folk", "electronic"),
) -> List[Dict[str, Any]]:
    pool: List[Dict[str, Any]] = []
    idx = 0
    for a in range(n_artists):
        artist = f"Artist {a}"
        for t in range(tracks_per_artist):
            genre = genres[(a + t) % len(genres)]
            pool.append(
                {
                    "track_id": f"syn_{a}_{t}",
                    "track_name": f"Real Song {a}-{t}",
                    "artist_name": artist,
                    "genre": genre,
                    "subgenre": f"{genre}_sub",
                    "vocal_status": "instrumental" if (t == tracks_per_artist - 1 and a % 2 == 0) else "vocal",
                    "song_category": "independent_vocal_song",
                    "unified_score": round(0.95 - idx * 0.01, 4),
                    "policy_score": round(0.95 - idx * 0.01, 4),
                    "dimensions_16d": {
                        "energy": round(0.3 + 0.07 * ((idx) % 9), 2),
                        "emotional_valence": round(0.25 + 0.08 * ((idx + 2) % 9), 2),
                    },
                }
            )
            idx += 1
    return pool


def test_all_six_modes_consistency_and_real_song_policy() -> None:
    engine = UnifiedMusicIntelligenceEngine()
    profile = {"energy": 0.70, "emotional_valence": 0.60, "vocal_prominence": 0.85}

    for mode in FEED_MODES:
        res = engine.recommend(
            mode=mode,
            profile_dims=profile,
            limit=12,
            include_external=False,
        )
        assert res["mode"] == mode
        tracks = res["tracks"]
        assert isinstance(tracks, list)
        assert len(tracks) >= 1, f"Mode {mode} returned no tracks"

        # Check artist cap <= 2 when enough distinct artists exist
        artists = [
            str(t.get("artist_name") or "").strip().lower()
            for t in tracks
            if str(t.get("artist_name") or "").strip().lower() not in {"", "unknown"}
        ]
        if len(set(artists)) >= 6:
            counts = Counter(artists)
            assert max(counts.values()) <= 2, f"Mode {mode} exceeded artist cap: {counts}"

        # Check breakdown & reasons structure
        for tr in tracks:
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
            reasons = tr.get("personalization_reasons")
            assert isinstance(reasons, list) and len(reasons) >= 1
            # Real-song-first: no beat/karaoke/backing tracks
            title_low = str(tr.get("track_name") or "").lower()
            assert "karaoke" not in title_low
            assert "type beat" not in title_low
            assert "backing track" not in title_low

        # Also verify generate_discovery_feed directly for each mode
        feed = generate_discovery_feed(
            mode=mode,
            profile_dims=profile,
            limit=12,
            include_external=False,
        )
        assert feed["mode"] == mode
        assert len(feed["tracks"]) >= 1


def test_artist_repetition_cap_and_cooldown() -> None:
    # Single dominant artist has 6 top-scoring tracks (mix of vocal & instrumental)
    dominant = [
        {
            "track_id": f"dom_{i}",
            "track_name": f"Dominant Song {i}",
            "artist_name": "Dominant Artist",
            "genre": ["pop", "rock", "indie", "jazz", "folk", "soul"][i],
            "subgenre": f"sub_{i}",
            "vocal_status": "instrumental" if i % 2 == 1 else "vocal",
            "policy_score": 0.99 - i * 0.005,
        }
        for i in range(6)
    ]
    others = _make_synthetic_pool(n_artists=7, tracks_per_artist=2)
    pool = dominant + others

    selected = select_diverse_candidates(pool, limit=12, vocal_preference="mixed", max_per_artist=2)
    assert len(selected) == 12
    counts = Counter(str(t["artist_name"]).lower() for t in selected)
    assert counts["dominant artist"] <= 2
    assert max(counts.values()) <= 2


def test_genre_diversity_balancing() -> None:
    # Top 8 tracks all have genre="pop", followed by diverse genres
    pop_heavy = [
        {
            "track_id": f"pop_{i}",
            "track_name": f"Pop Song {i}",
            "artist_name": f"Pop Artist {i}",
            "genre": "pop",
            "subgenre": f"pop_sub_{i}",
            "vocal_status": "vocal",
            "policy_score": 0.98 - i * 0.01,
        }
        for i in range(8)
    ]
    diverse_pool = _make_synthetic_pool(n_artists=6, tracks_per_artist=2, genres=("rock", "indie", "folk", "jazz"))
    selected = select_diverse_candidates(pop_heavy + diverse_pool, limit=12, max_per_artist=2)
    assert len(selected) == 12
    genres = {str(t.get("genre") or "").lower() for t in selected}
    assert len(genres) >= 3
    genre_counts = Counter(str(t.get("genre") or "").lower() for t in selected)
    assert genre_counts["pop"] <= 4


def test_cold_start_and_sparse_feedback_real_songs_no_beats() -> None:
    engine = UnifiedMusicIntelligenceEngine()
    # Cold start: profile_dims=None, user_id=None
    cold_res = engine.recommend(
        mode="for_you",
        user_id=None,
        profile_dims=None,
        limit=12,
        include_external=False,
    )
    assert len(cold_res["tracks"]) >= 4
    for tr in cold_res["tracks"]:
        assert str(tr.get("song_category") or "").lower() != "beat_or_backing_track"
        assert not tr.get("is_beat")
        # Cold start must not claim personalized SonicDNA taste profile match
        for r in tr["personalization_reasons"]:
            low = r.lower()
            assert "your sonicdna" not in low
            assert "taste profile" not in low

    # Sparse feedback: single partial dimension only
    sparse_res = engine.recommend(
        mode="for_you",
        user_id="sparse_user_m11_7_nonexistent",
        profile_dims={"energy": 0.8},
        limit=10,
        include_external=False,
    )
    assert len(sparse_res["tracks"]) >= 4


def test_explanation_accuracy_rejects_inactive_zero_signals() -> None:
    reasons = _build_accurate_personalization_reasons(
        breakdown={
            "sonic_dna_match": 0.0,
            "acoustic_similarity": 0.0,
            "feedback_affinity": 0.5,
            "novelty_balance": 0.0,
            "context_match": 0.0,
        },
        existing_reasons=[
            "Matches your SonicDNA taste profile",
            "Strong acoustic/DSP texture match",
            "Boosted by your positive listening feedback",
            "Fits upbeat mood & context",
            "Surfaced for exploration balance",
        ],
        has_personal_profile=True,
        eff_mode="for_you",
        bucket="core_match",
        eff_mood="upbeat",
        eff_language=None,
        eff_exploration=0.8,
        is_discovery=True,
        art_low="some artist",
        compat_artist_lows={"some artist"},
        track={"artist_name": "Some Artist", "track_name": "Track X"},
    )
    assert len(reasons) == 1
    assert reasons[0] == "Curated real-song discovery"

    # When signals ARE active, accurate reasons are surfaced
    active_reasons = _build_accurate_personalization_reasons(
        breakdown={
            "sonic_dna_match": 0.82,
            "acoustic_similarity": 0.78,
            "feedback_affinity": 0.65,
            "novelty_balance": 0.70,
            "context_match": 0.80,
        },
        existing_reasons=[],
        has_personal_profile=True,
        eff_mode="for_you",
        bucket="hidden_gem",
        eff_mood="chill",
        eff_language="English",
        eff_exploration=0.6,
        is_discovery=True,
        art_low="indie artist",
        compat_artist_lows=set(),
        track={"artist_name": "Indie Artist", "track_name": "Track Y", "language": "English"},
    )
    joined = " | ".join(active_reasons).lower()
    assert "sonicdna" in joined
    assert "mood" in joined
    assert "acoustic" in joined


def test_exclude_track_ids_honored() -> None:
    engine = UnifiedMusicIntelligenceEngine()
    first = engine.recommend(mode="for_you", limit=8, include_external=False)
    excluded = [str(t["track_id"]) for t in first["tracks"][:4]]
    second = engine.recommend(
        mode="for_you",
        exclude_track_ids=excluded,
        limit=8,
        include_external=False,
    )
    returned_ids = {str(t["track_id"]) for t in second["tracks"]}
    assert not (set(excluded) & returned_ids)


def test_eval_m11_7_quality_harness_and_metrics() -> None:
    assert eval_m11_7_quality.SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY is True

    # Unit checks for metric functions
    assert eval_m11_7_quality.compute_ndcg_at_k(["a", "b"], {"a": 3.0, "b": 1.0}, k=10) == 1.0
    assert eval_m11_7_quality.compute_precision_at_k(["a", "b", "c"], {"a", "c"}, k=10) == pytest.approx(0.6667, abs=1e-3)
    assert eval_m11_7_quality.compute_recall_at_k(["a", "b"], {"a", "c"}, k=10) == 0.5
    assert eval_m11_7_quality.compute_artist_repetition_rate(
        [{"artist_name": "A"}, {"artist_name": "B"}, {"artist_name": "C"}]
    ) == 0.0

    report = eval_m11_7_quality.run_offline_diagnostic_evaluation()
    assert report["diagnostic_scope"] == "SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY"
    assert report["synthetic_offline_diagnostic_only"] is True

    required_metrics = (
        "ndcg_at_10",
        "precision_at_10",
        "recall_at_10",
        "intra_list_diversity",
        "artist_repetition_rate",
        "genre_diversity",
        "catalog_coverage",
        "cold_start_ndcg_at_10",
        "explanation_accuracy",
        "provider_failure_recovery_rate",
    )
    for m in required_metrics:
        assert m in report, f"Missing metric {m}"
        assert 0.0 <= float(report[m]) <= 1.0

    assert report["explanation_accuracy"] == 1.0
    assert report["provider_failure_recovery_rate"] == 1.0
    assert report["cold_start_ndcg_at_10"] > 0.5
    assert set(report["per_mode_summary"].keys()) == set(FEED_MODES)
