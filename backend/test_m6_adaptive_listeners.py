import json
from types import SimpleNamespace
from typing import Callable, Dict, List, Optional, Tuple
from fastapi.testclient import TestClient
import pytest

import main
from adaptive_assessment import (
    AssessmentConfig,
    VALIDATED_QUESTION_BANK,
    create_assessment_state,
    evaluate_stopping,
    load_assessment_catalog,
    process_comparison_response,
    process_question_answer,
    select_next_pair,
    select_next_question,
    build_assessment_profile,
)
from assessment_audio import verify_assessment_audio_catalog
from gemini_adapter import GeminiProviderAdapter, SonicDnaExplanationResponse


# ── Helpers ──────────────────────────────────────────────────────────────────


def _create_authed_user(client: TestClient) -> Tuple[str, str]:
    sess = client.post("/user/session", json={})
    assert sess.status_code == 200
    token = sess.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200
    return token, me.json()["user_id"]


def _clip_dim(clip: dict, dim: str, default: float = 0.5) -> float:
    return float((clip.get("feature_vector") or clip.get("features") or {}).get(dim, default))


def _dot_utility(clip: dict, weights: Dict[str, float]) -> float:
    score = 0.0
    for dim, target in weights.items():
        val = _clip_dim(clip, dim, 0.5)
        score -= abs(val - target)
    return score


def _run_api_listener(
    client: TestClient,
    token: str,
    pair_chooser: Callable[[dict, dict, int], str],
    question_chooser: Callable[[dict], Tuple[Optional[str], Optional[str]]],
    *,
    region: str = "global_english",
    min_comparisons: int = 8,
    max_comparisons: int = 24,
    force_complete: bool = False,
    max_steps: int = 35,
) -> Tuple[str, dict, List[Tuple[str, str]], List[str]]:
    start = client.post(
        "/assessment/start",
        json={
            "session_token": token,
            "region": region,
            "min_comparisons": min_comparisons,
            "max_comparisons": max_comparisons,
        },
    )
    assert start.status_code == 200
    step_data = start.json()
    assessment_id = step_data["assessment_id"]
    chosen_pairs: List[Tuple[str, str]] = []
    asked_qids: List[str] = []

    steps = 0
    while step_data["next_step"] != "complete" and steps < max_steps:
        steps += 1
        if step_data["next_step"] == "compare" and step_data.get("pair"):
            pair = step_data["pair"]
            clip_a = pair["clip_a"]
            clip_b = pair["clip_b"]
            chosen_pairs.append((clip_a["clip_id"], clip_b["clip_id"]))
            choice = pair_chooser(clip_a, clip_b, len(chosen_pairs))
            resp = client.post(
                "/assessment/compare",
                json={
                    "session_token": token,
                    "assessment_id": assessment_id,
                    "clip_a_id": clip_a["clip_id"],
                    "clip_b_id": clip_b["clip_id"],
                    "response": choice,
                },
            )
            assert resp.status_code == 200, resp.text
            step_data = resp.json()
        elif step_data["next_step"] == "question" and step_data.get("question"):
            q = step_data["question"]
            qid = q["question_id"]
            asked_qids.append(qid)
            opt_id, free_text = question_chooser(q)
            resp = client.post(
                "/assessment/answer",
                json={
                    "session_token": token,
                    "assessment_id": assessment_id,
                    "question_id": qid,
                    "option_id": opt_id,
                    "free_text": free_text,
                },
            )
            assert resp.status_code == 200, resp.text
            step_data = resp.json()
        else:
            break

        if force_complete and len(chosen_pairs) >= min_comparisons:
            break

    complete = client.post(
        "/assessment/complete",
        json={
            "session_token": token,
            "assessment_id": assessment_id,
            "force_complete": force_complete,
            "region": region,
        },
    )
    assert complete.status_code == 200, complete.text
    return assessment_id, complete.json(), chosen_pairs, asked_qids


_QUESTION_OPTIONS_BY_ID = {
    q.question_id: {opt.option_id: opt for opt in q.options}
    for q in VALIDATED_QUESTION_BANK
}


def _default_question_chooser(q: dict, target_prefs: Dict[str, float]) -> Tuple[Optional[str], Optional[str]]:
    options = q.get("options") or []
    if not options:
        return None, "I prefer balanced sound."
    qid = q.get("question_id", "")
    bank_opts = _QUESTION_OPTIONS_BY_ID.get(qid, {})

    best_opt = options[0]["option_id"]
    best_score = -1e9
    for opt in options:
        oid = opt["option_id"]
        bank_opt = bank_opts.get(oid)
        stated = (
            dict(bank_opt.stated_claim)
            if bank_opt and bank_opt.stated_claim
            else dict(opt.get("stated_claim") or {})
        )
        deltas = (
            dict(bank_opt.dimension_deltas)
            if bank_opt and bank_opt.dimension_deltas
            else dict(opt.get("dimension_deltas") or opt.get("deltas") or {})
        )

        implied: Dict[str, float] = {}
        for dim, delta in deltas.items():
            implied[dim] = max(0.0, min(1.0, 0.5 + float(delta)))
        for dim, val in stated.items():
            implied[dim] = float(val)

        score = 0.0
        matched = 0
        for dim, val in implied.items():
            if dim in target_prefs:
                score -= abs(val - target_prefs[dim])
                matched += 1
        if matched == 0:
            continue
        if score > best_score:
            best_score = score
            best_opt = oid
    return best_opt, None


# ── Listener 1: Strongly Consistent Listener ────────────────────────────────


def test_listener_01_strongly_consistent_converges_early_with_high_confidence():
    target = {
        "energy": 0.85,
        "tempo_preference": 0.80,
        "acoustic_vs_electronic": 0.15,
        "vocal_vs_instrumental": 0.75,
        "novelty_tolerance": 0.60,
    }
    catalog = load_assessment_catalog()
    state = create_assessment_state("consistent-1", AssessmentConfig(min_comparisons=8, max_comparisons=20))

    for i in range(19):
        pair = select_next_pair(state, catalog)
        ca = pair.clip_a.model_dump()
        cb = pair.clip_b.model_dump()
        resp = "prefer_a" if _dot_utility(ca, target) >= _dot_utility(cb, target) else "prefer_b"
        process_comparison_response(state, pair.clip_a.clip_id, pair.clip_b.clip_id, resp)
        if i % 2 == 1:
            q = select_next_question(state)
            if q is not None:
                opt_id, _ = _default_question_chooser(q.model_dump(), target)
                if opt_id:
                    process_question_answer(state, q.question_id, option_id=opt_id)
        stopping = evaluate_stopping(state)
        if stopping.ready_to_stop:
            break

    assert 8 <= state.comparisons_completed < 20
    assert stopping.mean_confidence >= 0.70


# ── Listener 2: Contradictory Listener ──────────────────────────────────────


def test_listener_02_contradictory_listener_triggers_probes_and_exposes_contradictions():
    # Audio choices strongly prefer high-energy electronic (acoustic_vs_electronic=0.95, energy=0.90),
    # while question answers claim acoustic/calm/vocal preferences (acoustic_vs_electronic=0.05, energy=0.10).
    audio_target = {"energy": 0.90, "acoustic_vs_electronic": 0.95, "vocal_vs_instrumental": 0.20}
    stated_target = {"energy": 0.10, "acoustic_vs_electronic": 0.05, "vocal_vs_instrumental": 0.90}

    with TestClient(main.app) as client:
        token, _ = _create_authed_user(client)
        _, completed, _, asked_qids = _run_api_listener(
            client,
            token,
            pair_chooser=lambda a, b, _i: "prefer_a" if _dot_utility(a, audio_target) >= _dot_utility(b, audio_target) else "prefer_b",
            question_chooser=lambda q: _default_question_chooser(q, stated_target),
            min_comparisons=8,
            max_comparisons=16,
        )
        contradictions = completed.get("contradictions") or []
        assert len(contradictions) >= 1, "Contradictory listener must surface contradictions on final profile"
        assert any(qid.startswith("probe_contra_") for qid in asked_qids), (
            f"Expected at least one contradiction probe question, got {asked_qids}"
        )


# ── Listener 3: Genre-Restricted Listener ───────────────────────────────────


def test_listener_03_genre_restricted_listener_narrow_affinities():
    target = {"acoustic_vs_electronic": 0.85, "energy": 0.35, "novelty_tolerance": 0.25, "familiarity_preference": 0.85}
    with TestClient(main.app) as client:
        token, uid = _create_authed_user(client)
        _, completed, _, _ = _run_api_listener(
            client,
            token,
            pair_chooser=lambda a, b, _i: "prefer_a" if _dot_utility(a, target) >= _dot_utility(b, target) else "prefer_b",
            question_chooser=lambda q: _default_question_chooser(q, target),
            min_comparisons=8,
            max_comparisons=12,
        )
        dims = completed["dimensions"]
        assert dims["familiarity_preference"]["value"] > 0.50
        rec = client.post(
            "/recommendations/generate",
            json={"user_id": uid, "session_token": token, "mode": "comfort", "use_cache": False},
        )
        assert rec.status_code == 200
        assert len(rec.json()["tracks"]) >= 8


# ── Listener 4: Highly Exploratory Listener ─────────────────────────────────


def test_listener_04_highly_exploratory_listener_high_novelty_and_experimental_recs():
    target = {
        "novelty_tolerance": 0.95,
        "familiarity_preference": 0.10,
        "rhythmic_complexity": 0.85,
        "melodic_complexity": 0.85,
    }
    with TestClient(main.app) as client:
        token, uid = _create_authed_user(client)
        _, completed, _, _ = _run_api_listener(
            client,
            token,
            pair_chooser=lambda a, b, _i: "prefer_a" if _dot_utility(a, target) >= _dot_utility(b, target) else "prefer_b",
            question_chooser=lambda q: _default_question_chooser(q, target),
            min_comparisons=8,
            max_comparisons=12,
        )
        dims = completed["dimensions"]
        assert dims["novelty_tolerance"]["value"] > 0.55

        exp_rec = client.post(
            "/recommendations/generate",
            json={
                "user_id": uid,
                "session_token": token,
                "mode": "experimental_discovery",
                "exploration_ratio": 0.65,
                "use_cache": False,
            },
        )
        com_rec = client.post(
            "/recommendations/generate",
            json={
                "user_id": uid,
                "session_token": token,
                "mode": "comfort",
                "exploration_ratio": 0.10,
                "use_cache": False,
            },
        )
        assert exp_rec.status_code == 200 and com_rec.status_code == 200
        exp_order = [t["track_name"] for t in exp_rec.json()["tracks"]]
        com_order = [t["track_name"] for t in com_rec.json()["tracks"]]
        assert exp_order != com_order


# ── Listener 5: Instrumental-Only Listener ──────────────────────────────────


def test_listener_05_instrumental_only_listener_low_vocal_and_instrumental_branch():
    target = {"vocal_vs_instrumental": 0.05, "lyrical_importance": 0.05, "instrumentalness": 0.95}
    with TestClient(main.app) as client:
        token, _ = _create_authed_user(client)
        _, completed, _, asked_qids = _run_api_listener(
            client,
            token,
            pair_chooser=lambda a, b, _i: "prefer_a" if _clip_dim(a, "vocal_vs_instrumental") <= _clip_dim(b, "vocal_vs_instrumental") else "prefer_b",
            question_chooser=lambda q: _default_question_chooser(q, target),
            min_comparisons=8,
            max_comparisons=14,
        )
        dims = completed["dimensions"]
        assert dims["vocal_vs_instrumental"]["value"] < 0.35
        # Ensure instrumental branch was triggered and vocal-only branch was avoided
        assert not any(qid.startswith("vocal_") for qid in asked_qids), f"Unexpected vocal question in {asked_qids}"
        assert any(qid.startswith("inst_") for qid in asked_qids), f"Expected inst_* branch question in {asked_qids}"


# ── Listener 6: Multilingual / Global-Fusion Listener ───────────────────────


def test_listener_06_multilingual_global_fusion_listener():
    fusion_target = {"cultural_openness": 0.95, "language_preference": 0.95, "rhythmic_complexity": 0.80}
    english_target = {"cultural_openness": 0.10, "language_preference": 0.10, "familiarity_preference": 0.90}

    with TestClient(main.app) as client:
        tok_fusion, _ = _create_authed_user(client)
        _, comp_fusion, pairs_fusion, q_fusion = _run_api_listener(
            client,
            tok_fusion,
            pair_chooser=lambda a, b, _i: "prefer_a" if _dot_utility(a, fusion_target) >= _dot_utility(b, fusion_target) else "prefer_b",
            question_chooser=lambda q: _default_question_chooser(q, fusion_target),
            region="japanese",
            min_comparisons=8,
            max_comparisons=12,
        )

        tok_eng, _ = _create_authed_user(client)
        _, comp_eng, pairs_eng, q_eng = _run_api_listener(
            client,
            tok_eng,
            pair_chooser=lambda a, b, _i: "prefer_a" if _dot_utility(a, english_target) >= _dot_utility(b, english_target) else "prefer_b",
            question_chooser=lambda q: _default_question_chooser(q, english_target),
            region="global_english",
            min_comparisons=8,
            max_comparisons=12,
        )

        dims_fusion = comp_fusion["dimensions"]
        dims_eng = comp_eng["dimensions"]
        assert dims_fusion["cultural_openness"]["value"] > dims_eng["cultural_openness"]["value"]
        assert dims_fusion["language_preference"]["value"] > dims_eng["language_preference"]["value"]
        # Different listeners receive different clip sequences / question paths
        assert pairs_fusion != pairs_eng or q_fusion != q_eng


# ── Listener 7: Frequent Skipper ────────────────────────────────────────────


def test_listener_07_frequent_skipper_does_not_penalize_means_and_stays_uncertain():
    catalog = load_assessment_catalog()
    state_skip = create_assessment_state("skipper", AssessmentConfig(min_comparisons=8, max_comparisons=20))
    baseline_means = {k: v.value for k, v in state_skip.dimensions.items()}

    for i in range(6):
        pair = select_next_pair(state_skip, catalog)
        res = process_comparison_response(state_skip, pair.clip_a.clip_id, pair.clip_b.clip_id, "skip")
        assert res["skipped"] is True

    assert state_skip.skipped_count == 6
    assert state_skip.comparisons_completed == 0
    for dim, est in state_skip.dimensions.items():
        assert est.value == pytest.approx(baseline_means[dim], abs=1e-6)
        assert est.uncertainty >= 0.15

    stopping = evaluate_stopping(state_skip)
    assert stopping.ready_to_stop is False


# ── Listener 8: User Who Alters Answers (/assessment/back) ──────────────────


def test_listener_08_user_alters_answers_via_assessment_back():
    with TestClient(main.app) as client:
        token, _ = _create_authed_user(client)
        start = client.post(
            "/assessment/start",
            json={"session_token": token, "min_comparisons": 8, "max_comparisons": 20},
        ).json()
        aid = start["assessment_id"]
        pair = start["pair"]

        first_cmp = client.post(
            "/assessment/compare",
            json={
                "session_token": token,
                "assessment_id": aid,
                "clip_a_id": pair["clip_a"]["clip_id"],
                "clip_b_id": pair["clip_b"]["clip_id"],
                "response": "prefer_a",
            },
        )
        assert first_cmp.status_code == 200
        dims_after_a = first_cmp.json()["dimensions"]

        back_res = client.post(
            "/assessment/back",
            json={"session_token": token, "assessment_id": aid},
        )
        assert back_res.status_code == 200
        back_data = back_res.json()
        assert back_data["preserved_answer"] is not None

        # Switch answer to prefer_b and verify posterior updates differently
        second_cmp = client.post(
            "/assessment/compare",
            json={
                "session_token": token,
                "assessment_id": aid,
                "clip_a_id": pair["clip_a"]["clip_id"],
                "clip_b_id": pair["clip_b"]["clip_id"],
                "response": "prefer_b",
            },
        )
        assert second_cmp.status_code == 200
        dims_after_b = second_cmp.json()["dimensions"]
        assert dims_after_a != dims_after_b


# ── Listener 9: Incomplete Early-Exit Listener ──────────────────────────────


def test_listener_09_incomplete_early_exit_retains_low_confidence_high_uncertainty():
    with TestClient(main.app) as client:
        token, _ = _create_authed_user(client)
        _, early_completed, _, _ = _run_api_listener(
            client,
            token,
            pair_chooser=lambda _a, _b, _i: "prefer_a",
            question_chooser=lambda q: _default_question_chooser(q, {"energy": 0.7}),
            min_comparisons=4,
            max_comparisons=20,
            force_complete=True,
        )
        dims = early_completed["dimensions"]
        mean_conf = sum(d["confidence"] for d in dims.values()) / len(dims)
        mean_unc = sum(d["uncertainty"] for d in dims.values()) / len(dims)
        assert mean_conf < 0.75
        assert mean_unc > 0.05


# ── Listener 10: Returning User with Evolving Preferences ───────────────────


def test_listener_10_returning_user_versions_correction_feedback_and_reset():
    with TestClient(main.app) as client:
        token, uid = _create_authed_user(client)
        _run_api_listener(
            client,
            token,
            pair_chooser=lambda _a, _b, i: "prefer_a" if i % 2 == 0 else "prefer_b",
            question_chooser=lambda q: _default_question_chooser(q, {"energy": 0.6}),
            min_comparisons=8,
            max_comparisons=8,
            force_complete=True,
        )

        v1 = client.get("/profile/versions", params={"session_token": token})
        assert v1.status_code == 200
        initial_count = v1.json()["count"]
        assert initial_count >= 1
        active_before_skip = v1.json()["active_profile"]["profile"]["dimensions"]

        # Skip signal must NOT mutate posterior
        skip_fb = client.post(
            "/feedback/signal",
            json={
                "session_token": token,
                "track_id": "ind_track_1",
                "track_name": "Skip Track",
                "artist_name": "Skip Artist",
                "signal_kind": "skip",
                "track_features": {"energy": 0.95, "tempo": 150.0},
            },
        )
        assert skip_fb.status_code == 200
        v_after_skip = client.get("/profile/versions", params={"session_token": token}).json()
        assert v_after_skip["count"] == initial_count
        assert v_after_skip["active_profile"]["profile"]["dimensions"] == active_before_skip

        # Explicit like/more_like_this/dislike updates ProfileVersion
        for kind in ("like", "more_like_this", "dislike"):
            fb = client.post(
                "/feedback/signal",
                json={
                    "session_token": token,
                    "track_id": f"ind_{kind}",
                    "track_name": f"Track {kind}",
                    "artist_name": f"Artist {kind}",
                    "signal_kind": kind,
                    "track_features": {"energy": 0.90 if kind != "dislike" else 0.15, "valence": 0.70},
                },
            )
            assert fb.status_code == 200

        # Explicit user correction creates a new immutable ProfileVersion
        corr = client.post(
            "/profile/correct",
            json={
                "session_token": token,
                "dimension": "energy",
                "corrected_value": 0.88,
                "reason": "Want higher energy",
            },
        )
        assert corr.status_code == 200
        v_after_corr = client.get("/profile/versions", params={"session_token": token}).json()
        assert v_after_corr["count"] > initial_count
        assert v_after_corr["active_profile"]["profile"]["dimensions"]["energy"]["value"] == pytest.approx(0.88, abs=0.05)

        # Reset returns profile to baseline
        rst = client.post("/profile/reset", json={"session_token": token})
        assert rst.status_code == 200
        v_after_reset = client.get("/profile/versions", params={"session_token": token}).json()
        assert v_after_reset["count"] > v_after_corr["count"]
        assert v_after_reset["active_profile"]["source"] == "reset"


# ── Replay Idempotency, 24 WAV Audio Assets, and GeminiAdapter ──────────────


def test_replay_idempotency_on_compare_and_answer():
    with TestClient(main.app) as client:
        token, _ = _create_authed_user(client)
        start = client.post(
            "/assessment/start",
            json={"session_token": token, "min_comparisons": 8, "max_comparisons": 20},
        ).json()
        aid = start["assessment_id"]
        pair = start["pair"]

        # 1. Compare with explicit interaction_id -> replay via is_replay=True AND duplicate interaction_id
        r1 = client.post(
            "/assessment/compare",
            json={
                "session_token": token,
                "assessment_id": aid,
                "clip_a_id": pair["clip_a"]["clip_id"],
                "clip_b_id": pair["clip_b"]["clip_id"],
                "response": "prefer_a",
                "is_replay": False,
                "interaction_id": "cmp-idemp-1",
            },
        ).json()

        r2_replay = client.post(
            "/assessment/compare",
            json={
                "session_token": token,
                "assessment_id": aid,
                "clip_a_id": pair["clip_a"]["clip_id"],
                "clip_b_id": pair["clip_b"]["clip_id"],
                "response": "prefer_b",
                "is_replay": True,
            },
        ).json()

        assert r2_replay["progress"]["comparisons_completed"] == r1["progress"]["comparisons_completed"]
        assert r2_replay["dimensions"] == r1["dimensions"]

        r2_dup = client.post(
            "/assessment/compare",
            json={
                "session_token": token,
                "assessment_id": aid,
                "clip_a_id": pair["clip_a"]["clip_id"],
                "clip_b_id": pair["clip_b"]["clip_id"],
                "response": "prefer_b",
                "is_replay": False,
                "interaction_id": "cmp-idemp-1",
            },
        ).json()

        assert r2_dup["progress"]["comparisons_completed"] == r1["progress"]["comparisons_completed"]
        assert r2_dup["dimensions"] == r1["dimensions"]

        # 2. Advance until a question is surfaced, then test duplicate interaction_id on /assessment/answer
        step = r2_dup
        steps = 0
        while step["next_step"] != "question" and steps < 10:
            steps += 1
            p = step["pair"]
            step = client.post(
                "/assessment/compare",
                json={
                    "session_token": token,
                    "assessment_id": aid,
                    "clip_a_id": p["clip_a"]["clip_id"],
                    "clip_b_id": p["clip_b"]["clip_id"],
                    "response": "prefer_a",
                },
            ).json()

        assert step["next_step"] == "question" and step.get("question")
        q = step["question"]
        opt_id = q["options"][0]["option_id"]
        alt_opt_id = q["options"][-1]["option_id"]

        ans1 = client.post(
            "/assessment/answer",
            json={
                "session_token": token,
                "assessment_id": aid,
                "question_id": q["question_id"],
                "option_id": opt_id,
                "interaction_id": "ans-idemp-1",
            },
        ).json()

        ans2_dup = client.post(
            "/assessment/answer",
            json={
                "session_token": token,
                "assessment_id": aid,
                "question_id": q["question_id"],
                "option_id": alt_opt_id,
                "interaction_id": "ans-idemp-1",
            },
        ).json()

        assert ans2_dup["progress"]["questions_answered"] == ans1["progress"]["questions_answered"]
        assert ans2_dup["dimensions"] == ans1["dimensions"]


def test_all_24_wav_assessment_audio_assets_stream_valid():
    report = verify_assessment_audio_catalog()
    assert report["ok"] is True
    assert report["clip_count"] == 24

    with TestClient(main.app) as client:
        token, _ = _create_authed_user(client)
        cat_res = client.get("/assessment/audio-catalog", params={"session_token": token})
        assert cat_res.status_code == 200
        clips = cat_res.json().get("clips") or []
        assert len(clips) == 24

        for clip in clips:
            audio_url = clip.get("audio_url") or f"/assessment-audio/{clip['clip_id']}.wav"
            wav = client.get(audio_url)
            assert wav.status_code == 200, f"{audio_url} returned {wav.status_code}"
            assert "audio/wav" in wav.headers.get("content-type", "")
            assert wav.content[:4] == b"RIFF"


def test_gemini_adapter_validation_retries_logging_compliance_and_fallback(monkeypatch):
    # 1. Deterministic fallback when GEMINI_API_KEY is absent
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    offline = GeminiProviderAdapter(api_key=None, client=None)
    assert offline.is_configured is False
    fb_resp = offline.explain_sonic_dna(
        {"archetype": "Neon Dreamer", "dimensions": {"energy": {"value": 0.8}}}
    )
    assert isinstance(fb_resp, SonicDnaExplanationResponse)
    assert len(fb_resp.summary) > 10

    # 2. Reject Spotify payloads with ValueError
    with pytest.raises(ValueError, match="Spotify"):
        offline.explain_sonic_dna({"spotify_url": "https://open.spotify.com/track/123"})

    # 3. Mocked client: 429 retry -> Pydantic validation -> privacy-safe UsageLogEntry
    calls = {"n": 0}

    class _MockRateLimitError(Exception):
        status_code = 429

    class _MockModels:
        def generate_content(self, model, contents, config):
            calls["n"] += 1
            if calls["n"] == 1:
                raise _MockRateLimitError("429 Too Many Requests")
            payload = {
                "summary": "You gravitate toward high-energy electronic textures with crisp rhythmic drive.",
                "dimension_highlights": ["energy: 0.88", "acoustic_vs_electronic: 0.90"],
                "listening_style": "Focused & kinetic",
                "grounded_traits": ["energy", "acoustic_vs_electronic"],
            }
            return SimpleNamespace(
                text=json.dumps(payload),
                usage_metadata=SimpleNamespace(prompt_token_count=42, candidates_token_count=18),
            )

    mock_client = SimpleNamespace(models=_MockModels())
    online = GeminiProviderAdapter(
        api_key="test-secret-key-do-not-log",
        max_retries=2,
        retry_backoff_seconds=0.0,
        client=mock_client,
    )
    res = online.explain_sonic_dna(
        {"archetype": "Kinetic Explorer", "secret_user_note": "PRIVATE_PROMPT_SENTINEL"}
    )
    assert calls["n"] == 2
    assert isinstance(res, SonicDnaExplanationResponse)
    assert "high-energy" in res.summary
    assert res.dimension_highlights == ["energy: 0.88", "acoustic_vs_electronic: 0.90"]
    assert res.grounded_traits == ["energy", "acoustic_vs_electronic"]

    logs = online.get_usage_logs()
    assert len(logs) >= 1
    serialized_logs = json.dumps([l.model_dump() for l in logs])
    assert "PRIVATE_PROMPT_SENTINEL" not in serialized_logs
    assert "test-secret-key-do-not-log" not in serialized_logs
    assert logs[-1].prompt_tokens == 42
    assert logs[-1].output_tokens == 18
