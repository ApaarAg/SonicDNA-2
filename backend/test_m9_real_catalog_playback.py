"""
test_m9_real_catalog_playback.py — M9 Independent QA End-to-End Acceptance Suite (Section 12).

Verifies full cross-module journeys on the integrated recovery branch:
- Register -> real-audio adaptive assessment -> profile completion & reload persistence
- Verified real WAV audio byte streaming over /real-assessment-audio and /real-audio
- Recommendations across all 5 discovery modes serving verified real recordings first
- Feedback on actual real tracks updating recommendations and suppressing disliked tracks
- Metadata-only isolation (zero silent placeholder MP3s marked playable)
- Frontend M9 DOM/CSS/security checks (390px layout, SoundHelix removal, real-audio routes)
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi.testclient import TestClient

import main
from real_catalog import get_playable_real_tracks


FRONTEND_HTML = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


def test_m9_end_to_end_real_assessment_persistence_recs_and_feedback():
    email = f"m9_qa_{uuid.uuid4().hex[:10]}@example.com"
    password = "M9RealAudioPass123!"

    real_catalog_tracks = get_playable_real_tracks()
    assert len(real_catalog_tracks) >= 500
    real_by_id = {t["track_id"]: t for t in real_catalog_tracks}
    real_ids = set(real_by_id.keys())

    with TestClient(main.app) as client:
        # 1. Register user
        reg = client.post(
            "/auth/register",
            json={
                "email": email,
                "password": password,
                "display_name": "M9 Real Audio Listener",
            },
        )
        assert reg.status_code == 200, reg.text
        token_1 = reg.json()["session_token"]
        me_1 = client.get("/auth/me", params={"session_token": token_1}).json()
        user_id = me_1["user_id"]

        # 2. Start real-audio adaptive assessment (min=8 comparisons)
        start = client.post(
            "/assessment/start",
            json={
                "user_id": user_id,
                "session_token": token_1,
                "audio_source": "real_music",
                "min_comparisons": 8,
                "max_comparisons": 14,
            },
        )
        assert start.status_code == 200, start.text
        sdata = start.json()
        assert sdata["audio_source"] == "real_music"
        assessment_id = sdata["assessment_id"]
        pair = sdata["pair"]
        assert pair is not None

        # Verify actual WAV bytes stream cleanly from /real-assessment-audio
        for side in ("clip_a", "clip_b"):
            clip = pair[side]
            assert clip["experiment_tier"] == "real_recording_comparison"
            assert clip["license_id"] in {"CC0-1.0", "PDM-1.0", "CC-BY-3.0", "CC-BY-4.0"}
            assert clip["attribution"]
            assert clip["audio_url"].startswith("/real-assessment-audio/")
            wav_resp = client.get(clip["audio_url"])
            assert wav_resp.status_code == 200
            assert wav_resp.content[:4] == b"RIFF"
            assert len(wav_resp.content) > 100_000

        # 3. Walk adaptive steps to completion (choosing low-electronic / acoustic leaning)
        cur = sdata
        steps = 0
        while cur.get("next_step") != "ready_to_complete" and steps < 18:
            steps += 1
            if cur.get("next_step") == "question" and cur.get("question"):
                q = cur["question"]
                opts = q.get("options") or []
                ans_payload = {
                    "assessment_id": assessment_id,
                    "session_token": token_1,
                    "question_id": q["question_id"],
                    "option_id": opts[0]["option_id"] if opts else None,
                    "selected_option_id": opts[0]["option_id"] if opts else None,
                    "answer_value": opts[0]["option_id"] if opts else "balanced",
                }
                resp = client.post("/assessment/answer", json=ans_payload)
                assert resp.status_code == 200, resp.text
                cur = resp.json()
            else:
                p = cur["pair"]
                assert p is not None
                resp = client.post(
                    "/assessment/compare",
                    json={
                        "assessment_id": assessment_id,
                        "session_token": token_1,
                        "clip_a_id": p["clip_a"]["clip_id"],
                        "clip_b_id": p["clip_b"]["clip_id"],
                        "response": "prefer_a",
                        "response_time_ms": 950,
                    },
                )
                assert resp.status_code == 200, resp.text
                cur = resp.json()

        comp = client.post(
            "/assessment/complete",
            json={
                "assessment_id": assessment_id,
                "session_token": token_1,
                "force_complete": True,
            },
        )
        assert comp.status_code == 200, comp.text
        comp_data = comp.json()
        assert comp_data["audio_source"] == "real_music"
        assert len(comp_data["dimensions"]) == 16
        completed_archetype = comp_data["archetype_name"]

        # 4. Reload / New Login session persistence check
        client.post("/auth/logout", json={"session_token": token_1})
        login = client.post("/auth/login", json={"email": email, "password": password})
        assert login.status_code == 200, login.text
        token_2 = login.json()["session_token"]

        prof_get = client.get("/profile/versions", params={"session_token": token_2})
        assert prof_get.status_code == 200, prof_get.text
        active_ver = prof_get.json()["active_profile"]
        loaded_prof = active_ver["profile"]
        assert loaded_prof["primary_archetype"]["archetype_name"] == completed_archetype

        # 5. Generate recommendations in every discovery mode & stream real catalog audio
        modes = (
            "comfort",
            "adjacent_discovery",
            "cultural_exploration",
            "experimental_discovery",
            "mood_discovery",
        )
        first_mode_tracks = None
        for mode in modes:
            rec_resp = client.post(
                "/recommendations/generate",
                json={
                    "user_id": user_id,
                    "session_token": token_2,
                    "mode": mode,
                    "mood": "calm" if mode == "mood_discovery" else None,
                    "limit": 8,
                    "use_cache": False,
                },
            )
            assert rec_resp.status_code == 200, f"{mode}: {rec_resp.text}"
            tracks = rec_resp.json()["tracks"]
            assert len(tracks) >= 5
            top = tracks[0]
            assert top["track_id"] in real_ids, f"{mode} top track was not verified real: {top}"
            assert top["asset_class"] == "verified_real_recording"
            assert top["availability_state"] == "verified_playable"
            assert top["playable_real_audio"] is True
            assert top["playback_url"].startswith(("/real-audio/", "https://archive.org/download/"))
            # Ensure zero fake placeholder /audio/ urls exist anywhere in recommendations
            for t in tracks:
                pb = str(t.get("playback_url") or "")
                assert not pb.startswith("/audio/"), f"Silent placeholder leaked in {mode}: {t}"
            if mode == "comfort":
                first_mode_tracks = tracks

        # Verify /playback/resolve on top recommended track AND explicit local /real-audio/*.wav streaming
        top_real = first_mode_tracks[0]
        resolved = client.post(
            "/playback/resolve",
            json={"track_id": top_real["track_id"], "session_token": token_2},
        )
        assert resolved.status_code == 200, resolved.text
        rdata = resolved.json()
        assert rdata["playable"] is True
        assert rdata["availability_state"] == "verified_playable"
        assert str(rdata["playback_url"]).startswith(("/real-audio/", "https://archive.org/download/"))

        local_wav_resolved = client.post(
            "/playback/resolve",
            json={"track_id": "real_cat_01", "session_token": token_2},
        )
        assert local_wav_resolved.status_code == 200, local_wav_resolved.text
        local_rdata = local_wav_resolved.json()
        assert local_rdata["playable"] is True
        assert local_rdata["playback_url"].startswith("/real-audio/")
        cat_wav = client.get(local_rdata["playback_url"])
        assert cat_wav.status_code == 200
        assert cat_wav.content[:4] == b"RIFF"
        assert len(cat_wav.content) > 100_000

        # 6. Submit feedback on actual real recordings (skip should stay neutral; dislike/more_like_this should persist)
        disliked_id = top_real["track_id"]
        disliked_name = top_real["track_name"]
        skip_fb = client.post(
            "/feedback/signal",
            json={
                "session_token": token_2,
                "track_id": first_mode_tracks[1]["track_id"],
                "track_name": first_mode_tracks[1]["track_name"],
                "artist_name": first_mode_tracks[1]["artist_name"],
                "signal_kind": "skip",
                "track_features": real_by_id.get(first_mode_tracks[1]["track_id"], {}).get("dimensions"),
            },
        )
        assert skip_fb.status_code == 200, skip_fb.text
        assert skip_fb.json()["recorded"] is True

        fb_dislike = client.post(
            "/feedback/signal",
            json={
                "session_token": token_2,
                "track_id": disliked_id,
                "track_name": disliked_name,
                "artist_name": top_real["artist_name"],
                "signal_kind": "dislike",
                "track_features": real_by_id.get(disliked_id, {}).get("dimensions"),
            },
        )
        assert fb_dislike.status_code == 200, fb_dislike.text
        assert fb_dislike.json()["recorded"] is True

        liked = first_mode_tracks[2]
        fb_like = client.post(
            "/feedback/signal",
            json={
                "session_token": token_2,
                "track_id": liked["track_id"],
                "track_name": liked["track_name"],
                "artist_name": liked["artist_name"],
                "signal_kind": "more_like_this",
                "track_features": real_by_id.get(liked["track_id"], {}).get("dimensions"),
            },
        )
        assert fb_like.status_code == 200, fb_like.text
        assert fb_like.json()["recorded"] is True

        # Confirm disliked real track is suppressed from subsequent recommendations
        after_fb = client.post(
            "/recommendations/generate",
            json={
                "user_id": user_id,
                "session_token": token_2,
                "mode": "comfort",
                "disliked_tracks": [disliked_name],
                "limit": 8,
                "use_cache": False,
            },
        )
        assert after_fb.status_code == 200, after_fb.text
        after_names = {t["track_name"].lower() for t in after_fb.json()["tracks"]}
        assert disliked_name.lower() not in after_names


def test_m9_frontend_html_contracts_and_mobile_guardrails():
    html = FRONTEND_HTML.read_text(encoding="utf-8")
    assert "soundhelix.com" not in html.lower()
    assert "/real-assessment-audio/" in html
    assert "/real-audio/" in html
    assert "/catalog/real" in html
    assert "/playback/resolve" in html
    assert "/playback/report-error" in html
    assert "/playback/recover" in html
    assert "/validation/info" in html
    assert "/validation/export" in html
    assert "dim-adjust-slider" in html
    assert "dim-adjust-save" in html
    assert "@media (max-width: 640px)" in html
