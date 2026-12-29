"""
M11.8 Recommendation Pipeline Integration Tests:
Language Accuracy, Contradictory Script Rejection, Instrumental Handling,
YouTube Music-First Priority, and Canonical Deduplication.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from playlist_generator import PlaylistGenerator
from recommendations import (
    RecommendationService,
    UnifiedMusicIntelligenceEngine,
    _build_accurate_personalization_reasons,
    _classify_track_language,
    _matches_language_constraint,
    _resolve_language,
    generate_discovery_feed,
    normalize_language,
    normalize_region,
    select_diverse_candidates,
)


def _make_track(
    track_id: str,
    title: str,
    artist: str,
    *,
    language: str | None = None,
    region: str | None = None,
    genre: str = "pop",
    vocal_status: str = "vocal",
    provider_id: str = "ytmusic",
    video_id: str | None = None,
    provenance: str | None = None,
    asset_class: str | None = None,
) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "track_id": track_id,
        "id": track_id,
        "track_name": title,
        "name": title,
        "artist_name": artist,
        "artist": artist,
        "genre": genre,
        "subgenre": genre,
        "vocal_status": vocal_status,
        "song_category": "mainstream_vocal_song" if vocal_status != "instrumental" else "instrumental_composition",
        "provider_id": provider_id,
        "source": provider_id,
        "popularity": 72,
        "playable_real_audio": True,
        "availability_state": "verified_playable",
        "dimensions_16d": {
            "energy": 0.65,
            "emotional_valence": 0.60,
            "vocal_vs_instrumental": 0.1 if vocal_status == "instrumental" else 0.85,
        },
    }
    if language is not None:
        item["language"] = language
    if region is not None:
        item["region"] = region
    if video_id is not None:
        item["video_id"] = video_id
    if provenance is not None:
        item["provenance"] = provenance
    if asset_class is not None:
        item["asset_class"] = asset_class
    return item


def test_normalize_region_and_resolve_language_distinguish_indian_regions() -> None:
    expected = {
        "india_tamil": ("india_tamil", "tamil"),
        "tamil": ("india_tamil", "tamil"),
        "india_hindi": ("india_hindi", "hindi"),
        "bollywood": ("india_hindi", "hindi"),
        "india_malayalam": ("india_malayalam", "malayalam"),
        "mollywood": ("india_malayalam", "malayalam"),
        "india_telugu": ("india_telugu", "telugu"),
        "tollywood": ("india_telugu", "telugu"),
        "india_kannada": ("india_kannada", "kannada"),
        "india_bengali": ("india_bengali", "bengali"),
        "india_punjabi": ("india_punjabi", "punjabi"),
        "arab_world": ("arab_world", "arabic"),
        "arabic": ("arab_world", "arabic"),
        "global_english": ("global_english", "english"),
    }
    for raw, (exp_reg, exp_lang) in expected.items():
        assert normalize_region(raw) == exp_reg
        assert _resolve_language(region=raw) == exp_lang
    assert normalize_language("ta") == "tamil"
    assert normalize_language("ml") == "malayalam"
    assert normalize_language("ar") == "arabic"
    assert _resolve_language(region="india_tamil", language="malayalam") == "malayalam"


def test_tamil_selection_never_returns_arabic_tracks() -> None:
    svc = RecommendationService.__new__(RecommendationService)
    candidates = [
        _make_track("ta_1", "Munbe Vaa", "A.R. Rahman", language="tamil", region="india_tamil"),
        _make_track("ar_1", "Habibi Ya Nour El Ain", "Amr Diab", language="arabic", region="arab_world"),
        _make_track("ar_2", "يا حبيبي", "Arabic Artist", language=None, region="arab_world"),
        _make_track("ar_3", "Tamally Maak", "Amr Diab", language=None, region="middle_east"),
    ]
    by_region = svc.filter_constraints(candidates, region="india_tamil")
    assert [t["track_id"] for t in by_region] == ["ta_1"]

    by_lang = svc.filter_constraints(candidates, language="tamil")
    assert [t["track_id"] for t in by_lang] == ["ta_1"]


def test_hindi_and_malayalam_exclude_unrelated_regional_tracks() -> None:
    svc = RecommendationService.__new__(RecommendationService)
    candidates = [
        _make_track("hi_1", "Tum Hi Ho", "Arijit Singh", language="hindi", region="india_hindi"),
        _make_track("ta_1", "Kanne Kalaimane", "Ilaiyaraaja", language="tamil", region="india_tamil"),
        _make_track("ml_1", "Malare", "Vijay Yesudas", language="malayalam", region="india_malayalam"),
        _make_track("ar_1", "Enta Omri", "Umm Kulthum", language="arabic", region="arab_world"),
    ]
    hindi_only = svc.filter_constraints(candidates, language="hindi")
    assert [t["track_id"] for t in hindi_only] == ["hi_1"]

    malayalam_only = svc.filter_constraints(candidates, region="india_malayalam")
    assert [t["track_id"] for t in malayalam_only] == ["ml_1"]


def test_allow_multilingual_permits_mixed_languages() -> None:
    svc = RecommendationService.__new__(RecommendationService)
    candidates = [
        _make_track("ta_1", "Munbe Vaa", "A.R. Rahman", language="tamil", region="india_tamil"),
        _make_track("ar_1", "Tamally Maak", "Amr Diab", language="arabic", region="arab_world"),
        _make_track("ml_1", "Malare", "Vijay Yesudas", language="malayalam", region="india_malayalam"),
    ]
    kept = svc.filter_constraints(candidates, language="tamil", allow_multilingual=True)
    assert {t["track_id"] for t in kept} == {"ta_1", "ar_1", "ml_1"}


def test_contradictory_metadata_script_rejected() -> None:
    spoofed_arabic = _make_track(
        "spoof_ar",
        "أغنية عربية",
        "Mystery Artist",
        language="tamil",
        region="india_tamil",
    )
    info = _classify_track_language(spoofed_arabic)
    assert info["conflict"] is True
    assert info["language"] == "arabic"

    ok, reason = _matches_language_constraint(spoofed_arabic, "tamil", allow_multilingual=False)
    assert ok is False
    assert reason == "metadata_script_conflict"

    spoofed_tamil = _make_track(
        "spoof_ta",
        "தமிழ் பாடல்",
        "Tamil Singer",
        language="malayalam",
        region="india_malayalam",
    )
    ok_ml, reason_ml = _matches_language_constraint(spoofed_tamil, "malayalam", allow_multilingual=False)
    assert ok_ml is False
    assert reason_ml == "metadata_script_conflict"


def test_instrumental_handling_and_language_explanation_accuracy() -> None:
    svc = RecommendationService.__new__(RecommendationService)
    inst_track = _make_track(
        "inst_1",
        "Dawn Raga Flute",
        "Studio Ensemble",
        language="instrumental",
        vocal_status="instrumental",
        genre="classical",
    )
    ta_track = _make_track(
        "ta_1",
        "Vaseegara",
        "Bombay Jayashri",
        language="tamil",
        region="india_tamil",
    )
    unknown_track = _make_track(
        "unk_1",
        "Evening Breeze",
        "Indie Band",
        language=None,
        region=None,
    )

    kept_with_inst = svc.filter_constraints([inst_track, ta_track], language="tamil", allow_instrumental=True)
    assert {t["track_id"] for t in kept_with_inst} == {"inst_1", "ta_1"}

    kept_no_inst = svc.filter_constraints([inst_track, ta_track], language="tamil", allow_instrumental=False)
    assert [t["track_id"] for t in kept_no_inst] == ["ta_1"]

    # Explanations must NOT claim "tamil language match" for unknown or Arabic-script-conflict tracks
    unk_reasons = _build_accurate_personalization_reasons(
        breakdown={
            "sonic_dna_match": 0.7,
            "acoustic_similarity": 0.5,
            "feedback_affinity": 0.5,
            "novelty_balance": 0.5,
            "context_match": 0.8,
        },
        existing_reasons=["tamil language match"],
        has_personal_profile=True,
        eff_mode="for_you",
        bucket="core_match",
        eff_mood=None,
        eff_language="tamil",
        eff_exploration=0.3,
        is_discovery=False,
        art_low="indie band",
        compat_artist_lows=set(),
        track=unknown_track,
    )
    assert not any("language match" in r.lower() for r in unk_reasons)

    ta_reasons = _build_accurate_personalization_reasons(
        breakdown={
            "sonic_dna_match": 0.7,
            "acoustic_similarity": 0.5,
            "feedback_affinity": 0.5,
            "novelty_balance": 0.5,
            "context_match": 0.8,
        },
        existing_reasons=[],
        has_personal_profile=True,
        eff_mode="for_you",
        bucket="core_match",
        eff_mood=None,
        eff_language="tamil",
        eff_exploration=0.3,
        is_discovery=False,
        art_low="bombay jayashri",
        compat_artist_lows=set(),
        track=ta_track,
    )
    assert any("tamil language match" in r.lower() for r in ta_reasons)


def test_ytmusic_priority_and_deduplication_in_unified_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_pool: List[Dict[str, Any]] = [
        _make_track(
            "syn_1",
            "Fallback Tamil Song",
            "Local Synth",
            language="tamil",
            region="india_tamil",
            provider_id="local_fallback",
            provenance="illustrative_metadata_fallback",
            asset_class="illustrative_metadata",
        ),
        _make_track(
            "yt_1",
            "Munbe Vaa",
            "A.R. Rahman",
            language="tamil",
            region="india_tamil",
            provider_id="ytmusic",
            video_id="vid_abc123",
            asset_class="verified_real_recording",
        ),
        _make_track(
            "yt_1_dup_vid",
            "Munbe Vaa (Official Video)",
            "A.R. Rahman",
            language="tamil",
            region="india_tamil",
            provider_id="ytmusic",
            video_id="vid_abc123",
            asset_class="verified_real_recording",
        ),
        _make_track(
            "yt_1_dup_pair",
            "Munbe Vaa",
            "A.R. Rahman",
            language="tamil",
            region="india_tamil",
            provider_id="ytmusic",
            video_id="vid_other999",
            asset_class="verified_real_recording",
        ),
        _make_track(
            "ar_bad",
            "أغنية عربية",
            "Arabic Star",
            language="tamil",
            region="india_tamil",
            provider_id="ytmusic",
            video_id="vid_ar_bad",
            asset_class="verified_real_recording",
        ),
    ]

    monkeypatch.setattr(
        "recommendations.generate_discovery_feed",
        lambda **kwargs: {"mode": kwargs.get("mode", "for_you"), "tracks": list(fake_pool), "compatible_artists": []},
    )
    engine = UnifiedMusicIntelligenceEngine()
    res = engine.recommend(
        mode="for_you",
        region="india_tamil",
        language="tamil",
        limit=10,
        include_external=False,
    )
    tracks = res["tracks"]
    ids = [t["track_id"] for t in tracks]
    # Contradictory Arabic track rejected, duplicates removed, YTMusic ranked ahead of synthetic fallback
    assert "ar_bad" not in ids
    assert len([t for t in tracks if t.get("video_id") == "vid_abc123"]) == 1
    assert len([t for t in tracks if "munbe vaa" in str(t.get("track_name") or "").lower()]) == 1
    assert tracks[0]["track_id"] == "yt_1"


def test_select_diverse_candidates_dedups_video_id_and_title_artist() -> None:
    pool = [
        _make_track("id_1", "Song A", "Artist 1", video_id="vid_1"),
        _make_track("id_2", "Song A (Remix)", "Artist 1", video_id="vid_1"),
        _make_track("id_3", "Song A", "Artist 1", video_id="vid_2"),
        _make_track("id_4", "Song B", "Artist 2", video_id="vid_3"),
    ]
    selected = select_diverse_candidates(pool, limit=10, max_per_artist=2)
    assert [t["track_id"] for t in selected] == ["id_1", "id_4"]


def test_playlist_generator_propagates_region_language() -> None:
    pg = PlaylistGenerator()
    tamil_seeds = pg._curated_familiar_seed_tracks("india_tamil")
    assert tamil_seeds
    assert all(t.get("language") == "tamil" for t in tamil_seeds)
    assert all(t.get("region") == "india_tamil" for t in tamil_seeds)

    arabic_seeds = pg._curated_familiar_seed_tracks("arab_world")
    assert arabic_seeds
    assert all(t.get("language") == "arabic" for t in arabic_seeds)


def test_generate_discovery_feed_language_filter_smoke() -> None:
    feed = generate_discovery_feed(
        mode="for_you",
        region="india_tamil",
        language="tamil",
        limit=10,
        include_external=False,
    )
    assert feed["mode"] == "for_you"
    for tr in feed["tracks"]:
        info = _classify_track_language(tr)
        if info["language"] and not info["is_instrumental"]:
            assert info["language"] == "tamil"
