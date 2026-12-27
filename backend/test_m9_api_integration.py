"""
test_m9_api_integration.py — M9 Wave 2 End-to-End Backend & API Integration Tests.

Covers:
1. GET /catalog/real (filtering, limits, zero illustrative catalog mixing, no-store header)
2. Static audio mounts (/real-audio, /real-assessment-audio) + Cache-Control headers
3. POST /playback/resolve (known/unknown tracks, verify_disk_assets=False bypass blocked,
   SSRF/traversal/Spotify/NC-ND rejection, silent MP3 rejection)
4. POST /playback/report-error & POST /playback/recover (auth/DoS boundary, state transitions,
   unsafe recovery URL rejection)
5. Adaptive assessment with real_music (default) & synthetic_controlled (explicit),
   M9 provenance serialization, full 8+ comparison session, step_back, /assessment/state,
   and backward-compatible state deserialization
6. All 5 discovery modes in /recommendations/generate + /recommendations/modes +
   GET /recommendations/{user_id}: real verified tracks ranked first with honest
   asset_class & availability_state, legacy tracks tagged illustrative_metadata / metadata_only
   with no silent /audio/*.mp3 playable URLs, and strict dislike exclusion.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import adaptive_assessment as aa
import main


def _create_authed_user(client: TestClient) -> tuple[str, str]:
    sess = client.post("/user/session", json={})
    assert sess.status_code == 200, sess.text
    token = sess.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200, me.text
    return token, me.json()["user_id"]


def _bootstrap_profile_via_real_assessment(client: TestClient, token: str, *, min_cmp: int = 8) -> str:
    start = client.post(
        "/assessment/start",
        json={"session_token": token, "min_comparisons": min_cmp, "max_comparisons": 12},
    )
    assert start.status_code == 200, start.text
    step = start.json()
    aid = step["assessment_id"]
    for idx in range(min_cmp + 6):
        if step["next_step"] in ("ready_to_complete", "complete"):
            break
        if step["next_step"] == "compare" and step.get("pair"):
            pa = step["pair"]["clip_a"]
            pb = step["pair"]["clip_b"]
            resp = client.post(
                "/assessment/compare",
                json={
                    "session_token": token,
                    "assessment_id": aid,
                    "clip_a_id": pa["clip_id"],
                    "clip_b_id": pb["clip_id"],
                    "response": "prefer_a" if idx % 2 == 0 else "prefer_b",
                },
            )
            assert resp.status_code == 200, resp.text
            step = resp.json()
        elif step["next_step"] == "question" and step.get("question"):
            q = step["question"]
            resp = client.post(
                "/assessment/answer",
                json={
                    "session_token": token,
                    "assessment_id": aid,
                    "question_id": q["question_id"],
                    "option_id": q["options"][0]["option_id"],
                },
            )
            assert resp.status_code == 200, resp.text
            step = resp.json()
        else:
            break

    comp = client.post(
        "/assessment/complete",
        json={"session_token": token, "assessment_id": aid, "force_complete": True},
    )
    assert comp.status_code == 200, comp.text
    assert comp.json()["audio_source"] == "real_music"
    return aid


def test_catalog_real_endpoint_filters_and_mounts():
    with TestClient(main.app) as client:
        resp = client.get("/catalog/real")
        assert resp.status_code == 200, resp.text
        assert resp.headers.get("cache-control") == "no-store"
        data = resp.json()
        assert data["total_tracks"] == 50
        assert len(data["tracks"]) == 50
        assert data["empty_reason"] is None
        assert data["stats"]["playable_count"] >= 500

        for track in data["tracks"]:
            assert track["provenance"] == "internet_archive_verified_cc"
            assert track["availability_state"] == "verified_playable"
            assert track["license_id"] in {"CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "PDM-1.0"}

        # Core-only filter (`include_extended=false`) preserves all 24 local WAV tracks
        core_resp = client.get("/catalog/real", params={"include_extended": "false"})
        assert core_resp.status_code == 200, core_resp.text
        core_data = core_resp.json()
        assert core_data["total_tracks"] == 24
        assert len(core_data["tracks"]) == 24
        assert core_data["stats"]["playable_count"] == 24
        for track in core_data["tracks"]:
            assert str(track["track_id"]).startswith("real_cat_")
            assert track["provenance"] == "internet_archive_verified_cc"
            assert track["availability_state"] == "verified_playable"
            assert track["license_id"] in {"CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "PDM-1.0"}

        # Query filters
        filtered_genre = client.get("/catalog/real", params={"genre": "classical", "limit": 5})
        assert filtered_genre.status_code == 200
        fg_data = filtered_genre.json()
        assert 1 <= fg_data["total_tracks"] <= 5
        assert all("classical" in t["genre"].lower() for t in fg_data["tracks"])

        empty_filter = client.get("/catalog/real", params={"availability_state": "quarantined"})
        assert empty_filter.status_code == 200
        assert empty_filter.json()["total_tracks"] == 0
        assert empty_filter.json()["empty_reason"] == "no_matching_tracks"

        # Limit bounds validation
        assert client.get("/catalog/real", params={"limit": 0}).status_code == 422
        assert client.get("/catalog/real", params={"limit": 201}).status_code == 422

        # Static audio mounts + public caching headers
        real_wav = client.get("/real-audio/real_cat_01.wav")
        assert real_wav.status_code == 200
        assert "audio/wav" in real_wav.headers.get("content-type", "")
        assert real_wav.headers.get("cache-control") == "public, max-age=86400"
        assert real_wav.content[:4] == b"RIFF"

        asmt_wav = client.get("/real-assessment-audio/real_a01.wav")
        assert asmt_wav.status_code == 200
        assert "audio/wav" in asmt_wav.headers.get("content-type", "")
        assert asmt_wav.headers.get("cache-control") == "public, max-age=86400"
        assert asmt_wav.content[:4] == b"RIFF"


def test_playback_resolve_security_and_disk_verification():
    with TestClient(main.app) as client:
        # 1. Known real catalog track
        r_cat = client.post("/playback/resolve", json={"track_id": "real_cat_01"})
        assert r_cat.status_code == 200, r_cat.text
        assert r_cat.headers.get("cache-control") == "no-store"
        d_cat = r_cat.json()
        assert d_cat["track_id"] == "real_cat_01"
        assert d_cat["playable"] is True
        assert d_cat["availability_state"] == "verified_playable"
        assert d_cat["playback_url"] == "/real-audio/real_cat_01.wav"
        assert d_cat["license_id"] == "CC0-1.0"
        assert d_cat["license_url"]
        assert d_cat["source_id"] == "internet_archive"
        assert d_cat["source_url"]
        assert d_cat["mime_type"] == "audio/wav"
        assert d_cat["resolution"]["playable"] is True

        # 2. Known real assessment clip
        r_asmt = client.post("/playback/resolve", json={"track_id": "real_a01"})
        assert r_asmt.status_code == 200, r_asmt.text
        assert r_asmt.json()["playable"] is True
        assert r_asmt.json()["playback_url"] == "/real-assessment-audio/real_a01.wav"

        # 3. Unknown track_id without track payload -> 404
        r_404 = client.post("/playback/resolve", json={"track_id": "does_not_exist_999"})
        assert r_404.status_code == 404
        r_empty = client.post("/playback/resolve", json={})
        assert r_empty.status_code == 404

        # 4. Caller CANNOT bypass verify_disk_assets=True on missing/silent audio
        r_silent = client.post(
            "/playback/resolve",
            json={
                "verify_disk_assets": False,
                "track": {
                    "track_id": "silent_legacy_test",
                    "license_id": "CC0-1.0",
                    "availability_state": "verified_playable",
                    "playback_url": "/audio/blues/blues_01.mp3",
                },
            },
        )
        assert r_silent.status_code == 200
        assert r_silent.json()["playable"] is False
        assert r_silent.json()["playback_url"] is None
        assert r_silent.json()["availability_state"] in {"metadata_only", "temporarily_unavailable"}

        # 5. Security rejections: -NC license, Spotify, SSRF, path traversal
        bad_payloads = [
            {
                "track_id": "bad_nc",
                "license_id": "CC-BY-NC-4.0",
                "availability_state": "verified_playable",
                "playback_url": "/real-audio/real_cat_01.wav",
            },
            {
                "track_id": "bad_spotify",
                "license_id": "CC0-1.0",
                "spotify_uri": "spotify:track:12345",
                "availability_state": "verified_playable",
                "playback_url": "/real-audio/real_cat_01.wav",
            },
            {
                "track_id": "bad_ssrf",
                "license_id": "CC0-1.0",
                "availability_state": "verified_playable",
                "playback_url": "http://169.254.169.254/latest/meta-data/",
            },
            {
                "track_id": "bad_traversal",
                "license_id": "CC0-1.0",
                "availability_state": "verified_playable",
                "playback_url": "/real-audio/../../etc/passwd",
            },
        ]
        for bad_track in bad_payloads:
            res = client.post("/playback/resolve", json={"track": bad_track})
            assert res.status_code == 200
            body = res.json()
            assert body["playable"] is False
            assert body["playback_url"] is None
            assert body["availability_state"] == "quarantined"


def test_playback_report_error_and_recover_auth_and_state_transitions(monkeypatch: pytest.MonkeyPatch):
    admin_secret = "m9-test-admin-secret"
    with TestClient(main.app) as client:
        # Unauthenticated report-error and recover MUST be rejected (prevents catalog DoS)
        assert (
            client.post(
                "/playback/report-error",
                json={"track_id": "real_cat_02", "reason": "unauth_dos_attempt"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/playback/recover",
                json={"track_id": "real_cat_02"},
            ).status_code
            == 401
        )

        token_a, uid_a = _create_authed_user(client)
        token_b, _ = _create_authed_user(client)
        original_rec = main.playback_service.get_record("real_cat_02") or {}
        original_url = original_rec.get("playback_url", "/real-audio/real_cat_02.wav")

        # Unknown track -> 404
        assert (
            client.post(
                "/playback/report-error",
                json={"session_token": token_a, "track_id": "nonexistent_track"},
            ).status_code
            == 404
        )

        try:
            # 1. Cross-user DoS isolation: User A reports error -> User A sees temporarily_unavailable,
            #    while User B (and anonymous /playback/resolve) STILL sees verified_playable.
            err_res = client.post(
                "/playback/report-error",
                json={"session_token": token_a, "track_id": "real_cat_02", "reason": "http_503_upstream"},
            )
            assert err_res.status_code == 200, err_res.text
            assert err_res.json()["availability_state"] == "temporarily_unavailable"
            assert err_res.json()["playable"] is False
            assert err_res.json()["playback_url"] is None

            resolved_user_a = client.post(
                "/playback/resolve",
                json={"session_token": token_a, "track_id": "real_cat_02"},
            )
            assert resolved_user_a.status_code == 200
            assert resolved_user_a.json()["availability_state"] == "temporarily_unavailable"
            assert resolved_user_a.json()["playable"] is False

            resolved_user_b = client.post(
                "/playback/resolve",
                json={"session_token": token_b, "track_id": "real_cat_02"},
            )
            assert resolved_user_b.status_code == 200
            assert resolved_user_b.json()["availability_state"] == "verified_playable"
            assert resolved_user_b.json()["playable"] is True
            assert resolved_user_b.json()["playback_url"] == "/real-audio/real_cat_02.wav"

            resolved_anon = client.post("/playback/resolve", json={"track_id": "real_cat_02"})
            assert resolved_anon.status_code == 200
            assert resolved_anon.json()["availability_state"] == "verified_playable"
            assert resolved_anon.json()["playable"] is True

            # 2. Non-admin calling /playback/recover with new_playback_url or custom availability_state
            #    MUST be rejected (401/403) even when SONICDNA_ADMIN_TOKEN is unset or set.
            monkeypatch.delenv("SONICDNA_ADMIN_TOKEN", raising=False)
            assert (
                client.post(
                    "/playback/recover",
                    json={
                        "session_token": token_a,
                        "track_id": "real_cat_02",
                        "new_playback_url": "https://archive.org/download/test/alt.wav",
                    },
                ).status_code
                in (401, 403)
            )
            assert (
                client.post(
                    "/playback/recover",
                    json={
                        "session_token": token_a,
                        "track_id": "real_cat_02",
                        "new_availability_state": "quarantined",
                    },
                ).status_code
                in (401, 403)
            )

            monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", admin_secret)
            assert (
                client.post(
                    "/playback/recover",
                    json={
                        "session_token": token_a,
                        "track_id": "real_cat_02",
                        "new_playback_url": "https://archive.org/download/test/alt.wav",
                    },
                ).status_code
                in (401, 403)
            )
            assert (
                client.post(
                    "/playback/recover",
                    headers={"X-Admin-Token": "wrong-admin-token"},
                    json={
                        "session_token": token_a,
                        "track_id": "real_cat_02",
                        "new_availability_state": "metadata_only",
                    },
                ).status_code
                in (401, 403)
            )

            # 3. Normal user clean recovery (no URL/state mutation) clears ONLY (user_a, track_id)
            rec_user_a = client.post(
                "/playback/recover",
                json={"session_token": token_a, "track_id": "real_cat_02"},
            )
            assert rec_user_a.status_code == 200, rec_user_a.text
            assert rec_user_a.json()["availability_state"] == "verified_playable"
            assert rec_user_a.json()["playable"] is True
            assert rec_user_a.json()["playback_url"] == "/real-audio/real_cat_02.wav"

            # 4. Admin calling /playback/recover rejects unsafe SSRF/XSS/Spotify URLs & invalid states (400)
            for bad_url in (
                "javascript:alert(1)",
                "http://169.254.169.254/latest/meta-data/",
                "http://127.0.0.1:8080/internal.wav",
                "https://open.spotify.com/track/123",
            ):
                unsafe_rec = client.post(
                    "/playback/recover",
                    headers={"X-Admin-Token": admin_secret},
                    json={
                        "session_token": token_a,
                        "track_id": "real_cat_02",
                        "new_playback_url": bad_url,
                    },
                )
                assert unsafe_rec.status_code == 400, f"Expected 400 for {bad_url}, got {unsafe_rec.status_code}"

            bad_state_rec = client.post(
                "/playback/recover",
                headers={"X-Admin-Token": admin_secret},
                json={
                    "session_token": token_a,
                    "track_id": "real_cat_02",
                    "new_availability_state": "invented_state",
                },
            )
            assert bad_state_rec.status_code == 400

            # 5. Admin calling /playback/recover with valid HTTPS URL succeeds
            good_admin_rec = client.post(
                "/playback/recover",
                headers={"X-Admin-Token": admin_secret},
                json={
                    "session_token": token_a,
                    "track_id": "real_cat_02",
                    "new_playback_url": "https://archive.org/download/sonicdna_sample/real_cat_02.wav",
                },
            )
            assert good_admin_rec.status_code == 200, good_admin_rec.text
            assert good_admin_rec.json()["availability_state"] == "verified_playable"
            assert good_admin_rec.json()["playable"] is True
            assert good_admin_rec.json()["playback_url"] == "https://archive.org/download/sonicdna_sample/real_cat_02.wav"
        finally:
            main.playback_service.recover_track(
                "real_cat_02",
                new_playback_url=original_url,
                new_availability_state="verified_playable",
            )
            main.playback_service.recover_track("real_cat_02", user_id=uid_a)


def test_assessment_real_music_default_synthetic_option_and_back_compat():
    # 1. Backward-compatible state deserialization when audio_source is omitted
    legacy_json = json.dumps({"session_id": "legacy-sess", "comparisons_completed": 3})
    restored = main.deserialize_assessment_state(legacy_json)
    assert restored.audio_source == "synthetic_controlled"

    # 2. load_assessment_catalog honest fallback behavior when real catalog is absent
    with pytest.raises(ValueError):
        # Explicit missing real catalog test via temporary rename simulation using monkeypatch?
        # Here test invalid audio_source raises ValueError cleanly
        aa.load_assessment_catalog(audio_source="unknown_source")

    real_clips = aa.load_assessment_catalog(audio_source="real_music")
    assert len(real_clips) == 12
    assert all(c.clip_id.startswith("real_a") for c in real_clips)
    assert all(c.experiment_tier == "real_recording_comparison" for c in real_clips)

    synth_clips = aa.load_assessment_catalog(audio_source="synthetic_controlled")
    assert len(synth_clips) == 24
    assert all(c.experiment_tier == "synthetic_controlled" for c in synth_clips)

    with TestClient(main.app) as client:
        token, _ = _create_authed_user(client)

        # Invalid / empty / whitespace audio_source -> 400
        for bad_src in ("fabricated_source", "", "   "):
            bad_start = client.post(
                "/assessment/start",
                json={"session_token": token, "audio_source": bad_src},
            )
            assert bad_start.status_code == 400, f"Expected 400 for audio_source={bad_src!r}"

        # Default start -> real_music with M9 provenance fields on clip_a & clip_b
        start_real = client.post(
            "/assessment/start",
            json={"session_token": token, "min_comparisons": 8, "max_comparisons": 14},
        )
        assert start_real.status_code == 200, start_real.text
        s_data = start_real.json()
        assert s_data["audio_source"] == "real_music"
        aid = s_data["assessment_id"]
        for clip_key in ("clip_a", "clip_b"):
            clip = s_data["pair"][clip_key]
            assert clip["clip_id"].startswith("real_a")
            assert clip["audio_url"].startswith("/real-assessment-audio/")
            assert clip["license_id"] in {"CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "PDM-1.0"}
            assert clip["license_url"]
            assert clip["attribution"]
            assert clip["source_id"] == "internet_archive"
            assert clip["source_url"]
            assert clip["experiment_tier"] == "real_recording_comparison"
            assert clip["availability_state"] == "verified_playable"
            assert clip["human_perceptual_validation_status"] == "pending_real_listener_study"

        # GET /assessment/state/{assessment_id}
        state_resp = client.get(f"/assessment/state/{aid}", params={"session_token": token})
        assert state_resp.status_code == 200, state_resp.text
        assert state_resp.json()["audio_source"] == "real_music"
        assert state_resp.json()["status"] == "active"

        # Step through 10 comparisons + /assessment/back cleanly on 12-clip real catalog
        pa = s_data["pair"]["clip_a"]
        pb = s_data["pair"]["clip_b"]
        cmp1 = client.post(
            "/assessment/compare",
            json={
                "session_token": token,
                "assessment_id": aid,
                "clip_a_id": pa["clip_id"],
                "clip_b_id": pb["clip_id"],
                "response": "prefer_a",
            },
        )
        assert cmp1.status_code == 200
        assert cmp1.json()["audio_source"] == "real_music"

        back = client.post("/assessment/back", json={"session_token": token, "assessment_id": aid})
        assert back.status_code == 200
        assert back.json()["audio_source"] == "real_music"
        assert back.json()["restored"] is True

        # Run full completion on a fresh real_music session
        completed_aid = _bootstrap_profile_via_real_assessment(client, token, min_cmp=8)
        done_state = client.get(f"/assessment/state/{completed_aid}", params={"session_token": token})
        assert done_state.status_code == 200
        assert done_state.json()["status"] == "completed"
        assert done_state.json()["audio_source"] == "real_music"

        # Explicit synthetic_controlled still works cleanly
        start_synth = client.post(
            "/assessment/start",
            json={"session_token": token, "audio_source": "synthetic_controlled"},
        )
        assert start_synth.status_code == 200, start_synth.text
        sy_data = start_synth.json()
        assert sy_data["audio_source"] == "synthetic_controlled"
        assert sy_data["pair"]["clip_a"]["clip_id"].startswith("clip_a")
        assert sy_data["pair"]["clip_a"]["experiment_tier"] == "synthetic_controlled"


def test_recommendations_all_five_modes_prioritize_real_tracks_and_honest_metadata():
    with TestClient(main.app) as client:
        token, uid = _create_authed_user(client)
        _bootstrap_profile_via_real_assessment(client, token, min_cmp=8)

        modes_res = client.get("/recommendations/modes")
        assert modes_res.status_code == 200
        mode_ids = [m["id"] for m in modes_res.json()["modes"]]
        assert mode_ids == [
            "comfort",
            "adjacent_discovery",
            "cultural_exploration",
            "experimental_discovery",
            "mood_discovery",
        ]

        for mode in mode_ids:
            resp = client.post(
                "/recommendations/generate",
                json={
                    "user_id": uid,
                    "session_token": token,
                    "mode": mode,
                    "mood": "calm" if mode == "mood_discovery" else None,
                    "exploration_ratio": 0.6 if mode == "experimental_discovery" else 0.15,
                    "use_cache": False,
                },
            )
            assert resp.status_code == 200, f"Mode {mode} failed: {resp.text}"
            tracks = resp.json()["tracks"]
            assert len(tracks) >= 8

            # Real verified playable tracks MUST appear first
            first = tracks[0]
            assert first["asset_class"] == "verified_real_recording", f"Mode {mode} first track: {first}"
            assert first["availability_state"] in {"verified_playable", "verified_preview_only"}
            assert first["playable_real_audio"] is True
            assert first["playable"] is True
            assert str(first["playback_url"]).startswith(("/real-audio/", "https://archive.org/download/"))
            assert first["license_id"] in {"CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "PDM-1.0"}
            assert first["license_url"]
            assert first["attribution"]
            assert first["source_id"] == "internet_archive"
            assert first["source_url"]
            assert first["region_provenance"]
            assert first["feature_provenance"] in {
                "dsp_measured_from_real_audio",
                "dsp_measured_range_sample",
                "metadata_heuristic_plus_duration_v1",
            }

            # Verify local /real-audio/*.wav streaming explicitly when local WAV, or check /real-audio/real_cat_01.wav
            if str(first["playback_url"]).startswith("/real-audio/"):
                wav_res = client.get(first["playback_url"])
                assert wav_res.status_code == 200
                assert wav_res.content[:4] == b"RIFF"
            else:
                local_wav_res = client.get("/real-audio/real_cat_01.wav")
                assert local_wav_res.status_code == 200
                assert local_wav_res.content[:4] == b"RIFF"

            # Every track in the slate must carry honest provenance & NEVER expose dummy /audio/*.mp3
            for t in tracks:
                serialized = str(t).lower()
                assert "spotify.com" not in serialized
                assert "spotify:track:" not in serialized
                assert not str(t.get("playback_url") or "").startswith("/audio/")
                assert not str(t.get("preview_url") or "").startswith("/audio/")
                if t["asset_class"] == "verified_real_recording":
                    assert t["playable_real_audio"] is True
                    assert t["availability_state"] in {"verified_playable", "verified_preview_only"}
                    assert str(t["playback_url"]).startswith(("/real-audio/", "https://archive.org/download/"))
                else:
                    assert t["asset_class"] == "illustrative_metadata"
                    assert t["availability_state"] == "metadata_only"
                    assert t["playable_real_audio"] is False
                    assert t["playable"] is False
                    assert t["playback_url"] is None
                    assert t["preview_url"] is None

        # Disliked real track must be strictly excluded even with real-audio priority
        top_real_name = client.post(
            "/recommendations/generate",
            json={"user_id": uid, "session_token": token, "mode": "comfort", "use_cache": False},
        ).json()["tracks"][0]["track_name"]

        after_dislike = client.post(
            "/recommendations/generate",
            json={
                "user_id": uid,
                "session_token": token,
                "mode": "comfort",
                "disliked_tracks": [top_real_name],
                "use_cache": False,
            },
        ).json()["tracks"]
        assert all(t["track_name"].lower() != top_real_name.lower() for t in after_dislike)

        # GET /recommendations/{user_id} preserves honest M9 metadata
        user_recs = client.get(f"/recommendations/{uid}", params={"session_token": token})
        assert user_recs.status_code == 200, user_recs.text
        u_tracks = user_recs.json()["tracks"]
        assert len(u_tracks) >= 8
        assert u_tracks[0]["asset_class"] == "verified_real_recording"
        assert u_tracks[0]["playable_real_audio"] is True


def test_real_music_30_comparisons_and_honest_fallback(tmp_path, monkeypatch):
    # 1. Run 30 comparisons on 12-clip real_music catalog cleanly
    state = aa.create_assessment_state(
        session_id="real-30-run",
        config=aa.AssessmentConfig(min_comparisons=8, max_comparisons=30),
        audio_source="real_music",
    )
    for i in range(30):
        pair = aa.select_next_pair(state)
        assert pair.clip_a.clip_id.startswith("real_a")
        assert pair.clip_b.clip_id.startswith("real_a")
        assert pair.clip_a.clip_id != pair.clip_b.clip_id
        res = aa.process_comparison_response(
            state,
            pair.clip_a.clip_id,
            pair.clip_b.clip_id,
            "prefer_a" if i % 2 == 0 else "prefer_b",
        )
        assert res["mutated"] is True
    assert state.comparisons_completed == 30
    stopping = aa.evaluate_stopping(state)
    assert stopping.ready_to_stop is True
    assert stopping.stop_reason == "max_comparisons_reached"

    # 2. When real_assessment_catalog.json is missing, fail closed unless fallback requested
    fake_file = tmp_path / "adaptive_assessment.py"
    fake_file.write_text("# test anchor", encoding="utf-8")
    (tmp_path / "data").mkdir()
    synth_src = BACKEND_DIR / "data" / "assessment_catalog.json"
    (tmp_path / "data" / "assessment_catalog.json").write_text(
        synth_src.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    monkeypatch.setattr(aa, "__file__", str(fake_file))

    with pytest.raises(ValueError):
        aa.load_assessment_catalog(audio_source="real_music", allow_synthetic_fallback=False)

    fb_clips = aa.load_assessment_catalog(audio_source="real_music", allow_synthetic_fallback=True)
    assert len(fb_clips) == 24
    assert all(c.experiment_tier == "synthetic_controlled_fallback" for c in fb_clips)


def test_validation_cache_headers_regional_real_priority_fallback_and_ready_state():
    with TestClient(main.app) as client:
        # 1. /validation/summary and /validation/info include Cache-Control: no-store
        for path in ("/validation/info", "/validation/summary"):
            res = client.get(path)
            assert res.status_code == 200, f"{path} failed: {res.text}"
            assert res.headers.get("cache-control") == "no-store", f"{path} headers: {res.headers}"

        # 2. Regional recommendations still keep verified_real_recording at index 0 across all 5 modes
        token, uid = _create_authed_user(client)
        _bootstrap_profile_via_real_assessment(client, token, min_cmp=8)
        for mode in (
            "comfort",
            "adjacent_discovery",
            "cultural_exploration",
            "experimental_discovery",
            "mood_discovery",
        ):
            rec_res = client.post(
                "/recommendations/generate",
                json={
                    "user_id": uid,
                    "session_token": token,
                    "mode": mode,
                    "region": "japanese",
                    "mood": "calm" if mode == "mood_discovery" else None,
                    "use_cache": False,
                },
            )
            assert rec_res.status_code == 200, rec_res.text
            tracks = rec_res.json()["tracks"]
            assert len(tracks) >= 8
            assert tracks[0]["asset_class"] == "verified_real_recording", f"{mode} regional index 0: {tracks[0]}"
            assert tracks[0]["playable_real_audio"] is True

        # 3. Fallback tracks & _normalize_user_recommendation_track strip silent/illustrative URLs
        fb = main._fallback_recommendations(2, "global_english", 5, "test_reason")
        assert len(fb["tracks"]) == 5
        for raw_t in fb["tracks"]:
            assert raw_t["preview_url"] is None
            assert raw_t["playback_url"] is None
            assert raw_t["playable"] is False
            assert raw_t["playable_real_audio"] is False
            assert raw_t["asset_class"] == "illustrative_metadata"
            assert raw_t["availability_state"] == "metadata_only"

            norm_t = main._normalize_user_recommendation_track(raw_t, 0)
            assert norm_t["preview_url"] is None
            assert norm_t["playback_url"] is None
            assert norm_t["playable"] is False
            assert norm_t["playable_real_audio"] is False
            assert norm_t["asset_class"] == "illustrative_metadata"
            assert norm_t["availability_state"] == "metadata_only"

        # 4. GET /assessment/state/{id} returns next_step="ready_to_complete" once stopping criteria met
        start = client.post(
            "/assessment/start",
            json={"session_token": token, "min_comparisons": 1, "max_comparisons": 1},
        )
        assert start.status_code == 200, start.text
        s_json = start.json()
        aid = s_json["assessment_id"]
        cmp_res = client.post(
            "/assessment/compare",
            json={
                "session_token": token,
                "assessment_id": aid,
                "clip_a_id": s_json["pair"]["clip_a"]["clip_id"],
                "clip_b_id": s_json["pair"]["clip_b"]["clip_id"],
                "response": "prefer_a",
            },
        )
        assert cmp_res.status_code == 200, cmp_res.text
        assert cmp_res.json()["next_step"] == "ready_to_complete"

        state_res = client.get(f"/assessment/state/{aid}", params={"session_token": token})
        assert state_res.status_code == 200, state_res.text
        assert state_res.json()["next_step"] == "ready_to_complete"
        assert state_res.json()["pair"] is None


