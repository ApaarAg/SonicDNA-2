"""Tests for M11.5 personalized adaptive assessment, personalized /music/feed, and UI contracts."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import tempfile
import uuid

import adaptive_assessment as aa
import main
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND_HTML = REPO_ROOT / "frontend" / "index.html"


@pytest.fixture()
def client():
    return TestClient(main.app)


def _create_anon_session(client: TestClient) -> tuple[str, str]:
    resp = client.post("/user/session", json={"display_name": f"m11_5_{uuid.uuid4().hex[:8]}"})
    assert resp.status_code == 200
    token = resp.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200
    return token, me.json()["user_id"]


# ──────────────────────────────────────────────────────────────────────────────
# 1. AssessmentState & create_assessment_state backward compatibility + seeds
# ──────────────────────────────────────────────────────────────────────────────


def test_create_assessment_state_defaults_backward_compatible():
    state = aa.create_assessment_state(session_id="s_default")
    assert state.session_id == "s_default"
    assert state.seed_artists == []
    assert state.preferred_languages == []
    assert state.preferred_regions == []
    assert state.mood_focus is None


def test_create_assessment_state_with_context_seeds_normalizes_and_dedups():
    state = aa.create_assessment_state(
        session_id="s_seeded",
        audio_source="synthetic_controlled",
        seed_artists=["  Radiohead ", "radiohead", "Arijit Singh", ""],
        preferred_languages=["Hindi", "hindi", " English "],
        preferred_regions=["south_asia", "South_Asia", "europe"],
        mood_focus="  late night focus  ",
    )
    assert state.seed_artists == ["Radiohead", "Arijit Singh"]
    assert state.preferred_languages == ["Hindi", "English"]
    assert state.preferred_regions == ["south_asia", "europe"]
    assert state.mood_focus == "late night focus"


# ──────────────────────────────────────────────────────────────────────────────
# 2. Adaptive question ordering & pair selection
# ──────────────────────────────────────────────────────────────────────────────


def test_adaptive_question_ordering_differs_between_vocal_cultural_and_instrumental():
    # User A: vocal-forward + cultural openness + Hindi language preference
    state_vocal = aa.create_assessment_state(
        session_id="vocal_cult",
        preferred_languages=["Hindi", "Japanese"],
        seed_artists=["Arijit Singh"],
    )
    aa.process_question_answer(
        state_vocal,
        question_id="core_vocal_instrumental",
        option_id="lyric_front",
    )
    aa.process_question_answer(
        state_vocal,
        question_id="cult_regional_openness",
        option_id="global_crate_digger",
    )

    # User B: strongly instrumental + calm focus mood
    state_inst = aa.create_assessment_state(
        session_id="inst_focus",
        mood_focus="focus study",
    )
    aa.process_question_answer(
        state_inst,
        question_id="core_vocal_instrumental",
        option_id="pure_inst",
    )

    q_vocal = aa.select_next_question(state_vocal)
    q_inst = aa.select_next_question(state_inst)
    assert q_vocal is not None
    assert q_inst is not None
    assert q_vocal.question_id != q_inst.question_id
    # Vocal/cultural-open user should get a vocal/cultural/language probe, not an instrumental branch
    assert q_vocal.category != "instrumental_branch"
    assert q_vocal.question_id in (
        "vocal_language_openness",
        "cult_cross_border_depth",
        "vocal_texture_character",
        "vocal_lyrical_depth",
        "vocal_production_density",
        "vocal_groove_vs_ballad",
    )
    # Instrumental/focus user should get focus or instrumental probe
    assert q_inst.question_id in (
        "ctx_focus_study",
        "inst_acoustic_vs_synth",
        "inst_ambient_vs_rhythmic",
        "inst_sparse_vs_complex",
        "inst_timbre_edge",
        "inst_harmonic_surprise",
    )


def test_select_next_pair_works_with_context_seeds():
    state = aa.create_assessment_state(
        session_id="pair_ctx",
        preferred_languages=["Hindi"],
        preferred_regions=["south_asia"],
        seed_artists=["A.R. Rahman"],
        mood_focus="calm night",
    )
    pair = aa.select_next_pair(state)
    assert pair.clip_a.clip_id != pair.clip_b.clip_id
    assert len(pair.target_dimensions) >= 1


# ──────────────────────────────────────────────────────────────────────────────
# 3. get_personalized_assessment_insights
# ──────────────────────────────────────────────────────────────────────────────


def test_get_personalized_assessment_insights_reflects_responses():
    state = aa.create_assessment_state(
        session_id="insights_test",
        seed_artists=["Khruangbin", "Nils Frahm"],
        preferred_languages=["English", "Japanese"],
        mood_focus="late night",
    )
    aa.process_question_answer(state, "core_vocal_instrumental", option_id="pure_inst")
    aa.process_question_answer(state, "disc_familiarity_comfort", option_id="uncharted")
    aa.process_question_answer(state, "cult_regional_openness", option_id="global_crate_digger")

    insights = aa.get_personalized_assessment_insights(state)
    assert insights["seed_artists"] == ["Khruangbin", "Nils Frahm"]
    assert insights["preferred_languages"] == ["English", "Japanese"]
    assert "instrumental" in insights["vocal_preference_summary"].lower()
    assert len(insights["top_dimensions"]) >= 3
    assert len(insights["hidden_gem_traits"]) >= 1
    assert "Khruangbin" in insights["discovery_prompt"]
    assert "English" in insights["discovery_prompt"]


# ──────────────────────────────────────────────────────────────────────────────
# 4. API: /assessment/start, /assessment/complete, and /music/feed?mode=for_you
# ──────────────────────────────────────────────────────────────────────────────


def test_assessment_start_complete_and_personalized_for_you_feed(client, monkeypatch):
    session_token, user_id = _create_anon_session(client)

    start_resp = client.post(
        "/assessment/start",
        json={
            "session_token": session_token,
            "user_id": user_id,
            "region": "south_asia",
            "audio_source": "synthetic_controlled",
            "seed_artists": ["Arijit Singh", "Prateek Kuhad"],
            "preferred_languages": ["Hindi", "English"],
            "preferred_regions": ["south_asia"],
            "mood_focus": "melancholic",
        },
    )
    assert start_resp.status_code == 200
    start_body = start_resp.json()
    assessment_id = start_body["assessment_id"]
    assert start_body["personalized_insights"]["seed_artists"] == ["Arijit Singh", "Prateek Kuhad"]
    assert start_body["personalized_insights"]["preferred_languages"] == ["Hindi", "English"]

    state_resp = client.get(
        f"/assessment/state/{assessment_id}",
        params={"session_token": session_token},
    )
    assert state_resp.status_code == 200
    assert state_resp.json()["personalized_insights"]["preferred_languages"] == ["Hindi", "English"]

    complete_resp = client.post(
        "/assessment/complete",
        json={
            "session_token": session_token,
            "assessment_id": assessment_id,
            "force_complete": True,
            "region": "south_asia",
        },
    )
    assert complete_resp.status_code == 200
    comp_body = complete_resp.json()
    assert "personalized_insights" in comp_body
    assert comp_body["personalized_insights"]["seed_artists"] == ["Arijit Singh", "Prateek Kuhad"]

    captured = {}

    def _fake_generate_discovery_feed(**kwargs):
        captured.update(kwargs)
        return {
            "mode": kwargs.get("mode", "for_you"),
            "region": kwargs.get("region", "IN"),
            "tracks": [
                {
                    "track_id": "fy_1",
                    "track_name": "Midnight Raga",
                    "artist_name": "Prateek Kuhad",
                    "discovery_bucket": "hidden_gem",
                    "personalization_reasons": ["Matches your Hindi & melancholic SonicDNA"],
                }
            ],
        }

    fake_rec_mod = type("FakeRecMod", (), {"generate_discovery_feed": staticmethod(_fake_generate_discovery_feed)})()
    monkeypatch.setattr(main, "_get_recommendations_module", lambda: fake_rec_mod)

    feed_resp = client.get(
        "/music/feed",
        params={"mode": "for_you", "region": "IN", "limit": 10, "session_token": session_token},
    )
    assert feed_resp.status_code == 200
    feed_body = feed_resp.json()
    assert feed_body["mode"] == "for_you"
    assert feed_body["count"] == 1
    assert captured["user_id"] == user_id
    assert isinstance(captured.get("profile_dims"), dict)
    assert len(captured["profile_dims"]) == 16
    assert captured.get("language") == "Hindi"
    assert captured.get("seed_artists") == ["Arijit Singh", "Prateek Kuhad"]


# ──────────────────────────────────────────────────────────────────────────────
# 5. Frontend HTML/JS Contracts & node --check
# ──────────────────────────────────────────────────────────────────────────────


def test_frontend_m11_5_badges_personalization_and_node_check():
    html = FRONTEND_HTML.read_text(encoding="utf-8")
    assert "latest_release" in html
    assert "LATEST" in html
    assert "hidden_gem" in html
    assert "HIDDEN GEM" in html
    assert "personalization_reasons" in html
    assert "assess-pref-languages" in html
    assert "assess-seed-artists" in html
    assert "btn-load-personalized-feed" in html
    assert "personalized-insights-summary" in html

    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node binary not available in PATH")

    scripts = re.findall(r"<script(?:\s+[^>]*)?>([\s\S]*?)</script>", html, flags=re.IGNORECASE)
    inline_scripts = [s for s in scripts if s.strip()]
    assert len(inline_scripts) >= 1

    with tempfile.TemporaryDirectory() as tmpdir:
        for idx, script_body in enumerate(inline_scripts):
            js_path = pathlib.Path(tmpdir) / f"inline_{idx}.js"
            js_path.write_text(script_body, encoding="utf-8")
            proc = subprocess.run(
                [node_bin, "--check", str(js_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"Inline script {idx} failed node --check:\n{proc.stderr}"
