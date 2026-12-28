"""
test_m11_3_recs_and_playback.py — Regression & Unit Tests for M11.3:
  1. 6-stage source-independent recommendation ensemble
  2. Confidence-weighted multi-signal user feedback (with per-user isolation & decay)
  3. nl_discovery adaptive routing integration
  4. Playback availability & fallback (`select_playback_route`)
  5. Offline synthetic evaluation harness (`eval_m11_3_recs`)
"""

from __future__ import annotations

import datetime
import types
import uuid

import eval_m11_3_recs
import nl_discovery
from app_database import SessionLocal
from playback_service import select_playback_route
from recommendations import (
    clear_user_feedback_store,
    deliver_recommendations,
    discover_candidates,
    filter_playback_eligibility,
    get_user_feedback_adjustments,
    normalize_candidates,
    record_user_feedback_signal,
    score_musical_relevance,
    select_diverse_candidates,
)


def test_6_stage_pipeline_is_strictly_provider_independent():
    profile = {
        "energy": 0.30,
        "emotional_valence": 0.45,
        "acoustic_vs_electronic": 0.25,
        "vocal_vs_instrumental": 0.15,
    }
    base_dims = {
        "energy": 0.32,
        "emotional_valence": 0.46,
        "acoustic_vs_electronic": 0.24,
        "vocal_vs_instrumental": 0.16,
    }

    # Identical musical track across 3 different providers
    raw = [
        {
            "track_id": "loc:same",
            "track_name": "Shared Melody",
            "artist_name": "Artist One",
            "provider_id": "local_catalog",
            "source_id": "local_catalog",
            "genre": "ambient",
            "vocal_status": "instrumental",
            "tempo_bpm": 80,
            "license_id": "CC-BY-4.0",
            "local_audio_url": "/real-audio/shared.mp3",
            "dimensions_16d": dict(base_dims),
        },
        {
            "track_id": "jam:same",
            "track_name": "Shared Melody Copy 2",
            "artist_name": "Artist Two",
            "provider_id": "jamendo",
            "source_id": "jamendo",
            "genre": "ambient",
            "vocal_status": "instrumental",
            "tempo_bpm": 80,
            "license_id": "CC-BY-4.0",
            "audio_url": "https://mp3d.jamendo.com/download/track/1234/mp32/",
            "dimensions_16d": dict(base_dims),
        },
        {
            "track_id": "ytm:same",
            "track_name": "Shared Melody Copy 3",
            "artist_name": "Artist Three",
            "provider_id": "ytmusic_discovery",
            "source_id": "ytmusic_discovery",
            "genre": "ambient",
            "vocal_status": "instrumental",
            "tempo_bpm": 80,
            "embed_url": "https://www.youtube-nocookie.com/embed/abc123456",
            "dimensions_16d": dict(base_dims),
        },
    ]

    discovered = discover_candidates(raw)
    normalized = normalize_candidates(discovered)
    scored = score_musical_relevance(
        normalized,
        profile,
        mood="calm",
        genres=["ambient"],
        energy_target=0.32,
        tempo_target=80,
        vocal_preference="instrumental",
    )

    assert len(scored) == 3
    scores = {t["provider_id"]: (t["musical_score"], t["alignment_16d"], t["match_score"]) for t in scored}
    assert scores["local_catalog"] == scores["jamendo"] == scores["ytmusic_discovery"]

    eligible = filter_playback_eligibility(scored, require_playable=True, vocal_preference="instrumental", strict_vocal_filter=True)
    diverse = select_diverse_candidates(eligible, limit=5, vocal_preference="instrumental")
    delivered = deliver_recommendations(diverse, limit=5, profile_dims=profile)

    assert delivered["track_count"] == 3
    assert delivered["shortfall"] is True
    assert set(delivered["route_distribution"].keys()) == {"local_audio", "jamendo_stream", "youtube_embed"}


def test_five_class_vocal_model_never_defaults_unknown_to_instrumental():
    raw = [
        {
            "track_id": "t_unknown",
            "track_name": "Untitled Signal",
            "artist_name": "Mystery",
            "provider_id": "ytmusic_discovery",
            "external_url": "https://music.youtube.com/watch?v=unk123456",
        },
        {
            "track_id": "t_min",
            "track_name": "Soft Chant",
            "artist_name": "Choir",
            "provider_id": "jamendo",
            "vocal_status": "minimal_vocal",
            "license_id": "CC-BY-4.0",
            "audio_url": "https://mp3d.jamendo.com/download/track/99/mp32/",
        },
        {
            "track_id": "t_inst",
            "track_name": "Piano Etude",
            "artist_name": "Pianist",
            "provider_id": "jamendo",
            "vocal_status": "instrumental",
            "license_id": "CC-BY-4.0",
            "audio_url": "https://mp3d.jamendo.com/download/track/100/mp32/",
        },
    ]

    norm = normalize_candidates(raw)
    by_id = {t["track_id"]: t for t in norm}
    assert by_id["t_unknown"]["vocal_status"] == "unknown"

    inst_eligible = filter_playback_eligibility(
        score_musical_relevance(norm, None, vocal_preference="instrumental"),
        vocal_preference="instrumental",
        strict_vocal_filter=True,
    )
    assert [t["track_id"] for t in inst_eligible] == ["t_inst"]

    min_eligible = filter_playback_eligibility(
        score_musical_relevance(norm, None, vocal_preference="minimal_vocal"),
        vocal_preference="minimal_vocal",
        strict_vocal_filter=True,
    )
    assert {t["track_id"] for t in min_eligible} == {"t_min", "t_inst"}


def test_same_artist_can_produce_both_vocal_and_instrumental_tracks():
    candidates = normalize_candidates([
        {
            "track_id": "a_voc",
            "track_name": "Song With Lyrics",
            "artist_name": "Dual Artist",
            "provider_id": "jamendo",
            "vocal_status": "vocal",
            "license_id": "CC-BY-4.0",
            "audio_url": "https://mp3d.jamendo.com/download/track/201/mp32/",
        },
        {
            "track_id": "a_inst",
            "track_name": "Song Instrumental",
            "artist_name": "Dual Artist",
            "provider_id": "jamendo",
            "vocal_status": "instrumental",
            "license_id": "CC-BY-4.0",
            "audio_url": "https://mp3d.jamendo.com/download/track/202/mp32/",
        },
    ])
    scored = score_musical_relevance(candidates, None, vocal_preference="mixed")
    selected = select_diverse_candidates(scored, limit=5, vocal_preference="mixed", max_per_artist=1)
    assert {t["track_id"] for t in selected} == {"a_voc", "a_inst"}


def test_feedback_multi_signal_decay_single_skip_and_user_isolation():
    uid_a = f"user_a_{uuid.uuid4().hex[:8]}"
    uid_b = f"user_b_{uuid.uuid4().hex[:8]}"
    clear_user_feedback_store(uid_a)
    clear_user_feedback_store(uid_b)

    now = datetime.datetime(2026, 12, 28, 12, 0, 0)
    old_ts = now - datetime.timedelta(days=60)

    # Single skip for user A -> NEVER suppresses or buries track
    record_user_feedback_signal(uid_a, signal_kind="skip", track_id="trk_skip_1", artist_name="A1", timestamp=now, persist_db=False)
    # Repeated skips (3x) -> suppresses
    for _ in range(3):
        record_user_feedback_signal(uid_a, signal_kind="skip", track_id="trk_skip_3", artist_name="A2", timestamp=now, persist_db=False)
    # Explicit dislike -> suppresses
    record_user_feedback_signal(uid_a, signal_kind="dislike", track_id="trk_dislike", artist_name="A3", timestamp=now, persist_db=False)
    # Positive signals + vocal_preference
    record_user_feedback_signal(uid_a, signal_kind="like", track_id="trk_like_recent", artist_name="A4", timestamp=now, persist_db=False)
    record_user_feedback_signal(uid_a, signal_kind="like", track_id="trk_like_old", artist_name="A5", timestamp=old_ts, persist_db=False)
    record_user_feedback_signal(uid_a, signal_kind="replay", track_id="trk_replay", artist_name="A6", timestamp=now, persist_db=False)
    record_user_feedback_signal(uid_a, signal_kind="completed_listen", track_id="trk_comp", artist_name="A7", timestamp=now, persist_db=False)
    record_user_feedback_signal(uid_a, signal_kind="playlist_add", track_id="trk_pl", artist_name="A8", timestamp=now, persist_db=False)
    record_user_feedback_signal(uid_a, signal_kind="manual_search", track_id="trk_search", artist_name="A9", timestamp=now, persist_db=False)
    record_user_feedback_signal(uid_a, signal_kind="vocal_preference", vocal_preference="instrumental", timestamp=now, persist_db=False)

    # User B has completely separate state
    record_user_feedback_signal(uid_b, signal_kind="dislike", track_id="trk_like_recent", artist_name="A4", timestamp=now, persist_db=False)

    adj_a = get_user_feedback_adjustments(
        uid_a,
        ["trk_skip_1", "trk_skip_3", "trk_dislike", "trk_like_recent", "trk_like_old", "trk_replay", "trk_comp", "trk_pl", "trk_search"],
        now=now,
    )
    adj_b = get_user_feedback_adjustments(uid_b, ["trk_like_recent", "trk_skip_1"], now=now)

    assert adj_a["vocal_preference"] == "instrumental"
    assert adj_b["vocal_preference"] is None

    ta = adj_a["track_adjustments"]
    assert ta["trk_skip_1"]["suppressed"] is False
    assert ta["trk_skip_1"]["score_delta"] >= -0.02
    assert ta["trk_skip_3"]["suppressed"] is True
    assert ta["trk_dislike"]["suppressed"] is True
    assert ta["trk_like_recent"]["score_delta"] > ta["trk_like_old"]["score_delta"] > 0
    assert ta["trk_replay"]["score_delta"] > 0
    assert ta["trk_comp"]["score_delta"] > 0
    assert ta["trk_pl"]["score_delta"] > 0
    assert ta["trk_search"]["score_delta"] > 0

    # Isolation check: user B's dislike does not leak to user A, and user A's vocal_pref does not leak to B
    assert ta["trk_like_recent"]["suppressed"] is False
    assert adj_b["track_adjustments"]["trk_like_recent"]["suppressed"] is True
    assert "trk_skip_1" not in adj_b["track_adjustments"]


def test_select_playback_route_priority_and_version_safety():
    # 1. local_catalog -> local_audio
    r_local = select_playback_route({
        "track_id": "loc:1",
        "provider_id": "local_catalog",
        "local_audio_url": "/real-audio/sample.mp3",
        "license_id": "CC-BY-4.0",
    })
    assert r_local["route"] == "local_audio"
    assert r_local["playable"] is True

    # 2. jamendo -> jamendo_stream
    r_jam = select_playback_route({
        "track_id": "jam:1",
        "provider_id": "jamendo",
        "audio_url": "https://mp3d.jamendo.com/download/track/100/mp32/",
        "license_id": "CC-BY-4.0",
    })
    assert r_jam["route"] == "jamendo_stream"
    assert r_jam["playable"] is True

    # 3. youtube_embed (domain-pinned to youtube-nocookie.com)
    r_yt = select_playback_route({
        "track_id": "ytm:1",
        "provider_id": "ytmusic_discovery",
        "embed_url": "https://www.youtube.com/embed/dC9QIUKviJU",
        "external_url": "https://music.youtube.com/watch?v=dC9QIUKviJU",
    })
    assert r_yt["route"] == "youtube_embed"
    assert r_yt["playable"] is True
    assert r_yt["embed_url"] == "https://www.youtube-nocookie.com/embed/dC9QIUKviJU"

    # Evil embed domain rejected -> falls back to external_handoff if music.youtube.com present
    r_evil = select_playback_route({
        "track_id": "ytm:evil",
        "provider_id": "ytmusic_discovery",
        "embed_url": "https://evil.example.com/embed/dC9QIUKviJU",
        "external_url": "https://music.youtube.com/watch?v=dC9QIUKviJU",
    })
    assert r_evil["route"] == "external_handoff"
    assert r_evil["playable"] is False
    assert r_evil["embed_url"] is None

    # 4. verify_embed=True with embed_verified=False falls back to external_handoff
    r_unverified = select_playback_route({
        "track_id": "ytm:unver",
        "embed_url": "https://www.youtube-nocookie.com/embed/dC9QIUKviJU",
        "external_url": "https://music.youtube.com/watch?v=dC9QIUKviJU",
        "embed_verified": False,
    }, verify_embed=True)
    assert r_unverified["route"] == "external_handoff"
    assert r_unverified["playable"] is False

    # 5. Recording version mismatch NEVER silently substitutes live for original
    r_mismatch = select_playback_route({
        "track_id": "loc:live",
        "track_name": "Ocean Waves (Live at Red Rocks)",
        "requested_version": "original",
        "provider_id": "local_catalog",
        "local_audio_url": "/real-audio/live.mp3",
        "license_id": "CC-BY-4.0",
    })
    assert r_mismatch["route"] == "unavailable"
    assert r_mismatch["playable"] is False
    assert "recording_version_mismatch" in (r_mismatch["error_reason"] or "")

    # 6. Unavailable when no route exists
    r_none = select_playback_route({"track_id": "none:1"})
    assert r_none["route"] == "unavailable"
    assert r_none["playable"] is False


def test_nl_discovery_prefers_adaptive_router_and_falls_back_to_registry(monkeypatch):
    router_calls = []
    registry_calls = []

    class _StubRouter:
        def search(self, query, **kwargs):
            router_calls.append((query, kwargs))
            return [
                {
                    "track_id": "jam:router1",
                    "track_name": "Router Ambient",
                    "artist_name": "Router Artist",
                    "provider_id": "jamendo",
                    "vocal_status": "instrumental",
                    "license_id": "CC-BY-4.0",
                    "audio_url": "https://mp3d.jamendo.com/download/track/555/mp32/",
                }
            ]

    class _StubRegistry:
        def search_all(self, query, **kwargs):
            registry_calls.append((query, kwargs))
            return [
                {
                    "track_id": "ytm:reg1",
                    "track_name": "Registry Ambient",
                    "artist_name": "Registry Artist",
                    "provider_id": "ytmusic_discovery",
                    "vocal_status": "instrumental",
                    "embed_url": "https://www.youtube-nocookie.com/embed/reg123456",
                }
            ]

    stub_with_router = types.SimpleNamespace(
        get_default_router=lambda: _StubRouter(),
        get_default_registry=lambda: _StubRegistry(),
    )
    monkeypatch.setattr(nl_discovery, "music_providers", stub_with_router)

    with SessionLocal() as db:
        res_router = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_3_router_user",
            query="calm instrumental ambient for study",
            limit=50,
            include_external_discovery=True,
        )
        assert len(router_calls) == 1
        assert len(registry_calls) == 0
        assert any(t["track_id"] == "jam:router1" for t in res_router["tracks"])

        # Fallback to registry when get_default_router is absent
        stub_no_router = types.SimpleNamespace(
            get_default_registry=lambda: _StubRegistry(),
        )
        monkeypatch.setattr(nl_discovery, "music_providers", stub_no_router)
        res_reg = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_3_router_user",
            query="calm instrumental ambient for study",
            limit=50,
            include_external_discovery=True,
        )
        assert len(registry_calls) == 1
        assert any(t["track_id"] == "ytm:reg1" for t in res_reg["tracks"])

        # include_external_discovery=False preserves strict_real_only=True
        res_strict = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_3_router_user",
            query="calm instrumental ambient for study",
            limit=6,
            include_external_discovery=False,
        )
        assert res_strict["include_external_discovery"] is False
        assert all(t.get("source") != "external_discovery" for t in res_strict["tracks"])


def test_offline_synthetic_evaluation_harness():
    report = eval_m11_3_recs.run_m11_3_offline_evaluation(limit=10)
    assert report["diagnostic_type"] == "synthetic_offline_evaluation"
    assert "SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY" in report["disclaimer"]

    expected_systems = {
        "m11_2_baseline",
        "ytmusic_only",
        "jamendo_only",
        "combined_discovery",
        "adaptive_routed_ensemble",
    }
    assert set(report["systems"].keys()) == expected_systems

    expected_metrics = {
        "precision_at_10",
        "ndcg_at_10",
        "diversity",
        "novelty",
        "coverage",
        "duplicate_rate",
        "vocal_instrumental_accuracy",
        "availability",
        "stability",
    }
    for sys_name, metrics in report["systems"].items():
        assert set(metrics.keys()) == expected_metrics, f"Missing metrics for {sys_name}"

    ens = report["systems"]["adaptive_routed_ensemble"]
    assert ens["duplicate_rate"] == 0.0
    assert ens["vocal_instrumental_accuracy"] >= 0.95
    assert ens["precision_at_10"] >= report["systems"]["m11_2_baseline"]["precision_at_10"]


def test_playback_route_rejects_requested_version_mismatch_on_original_dict():
    """Regression: _detect_recording_version must not inspect requested_version inside record dict."""
    import playback_service

    route = playback_service.select_playback_route(
        {
            "track_id": "t_orig_1",
            "title": "Bohemian Rhapsody",
            "requested_version": "live",
            "provider_id": "local_catalog",
            "playback_url": "/real-audio/test.mp3",
        }
    )
    assert route["playable"] is False
    assert route["route"] == "unavailable"
    assert route["recording_version"] == "original"
    assert "recording_version_mismatch" in str(route["error_reason"])
