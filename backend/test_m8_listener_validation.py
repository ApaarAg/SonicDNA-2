"""Unit and TestClient tests for M8 real listener validation module.

All fixtures below are explicitly synthetic and written exclusively to isolated
`tmp_path` storage. No real-participant rows are written to disk.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import io
import json
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))

import listener_validation as lv  # noqa: E402


def _make_test_app(
    tmp_path: Path,
    salt: str = "synthetic-test-salt",
) -> tuple[TestClient, lv.ListenerValidationService, Path]:
    storage_path = tmp_path / "synthetic_listener_validation.jsonl"
    service = lv.ListenerValidationService(storage_path=storage_path, salt=salt)
    app = FastAPI()
    app.include_router(lv.create_validation_router(service))
    return TestClient(app), service, storage_path


def test_empty_store_reports_honest_awaiting_real_participants(tmp_path: Path):
    client, service, storage_path = _make_test_app(tmp_path)

    resp = client.get("/validation/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["status"] == "awaiting_real_participants"
    assert data["participant_count"] == 0
    assert data["synthetic_participants_allowed"] is False
    assert data["consent_version"] == lv.DEFAULT_STUDY_CONSENT_VERSION
    assert data["rating_count"] == 0
    assert data["paired_participant_count"] == 0
    assert data["mean_ratings"] is None
    assert data["round_means"] is None
    assert data["round_1_to_2_delta"] is None
    assert data["blinded_strategy_means"] == {}
    assert data["blinded_strategy_win_counts"] == {}
    assert data["blinded_codes"] == ["A", "B", "C"]

    # Reading participants/export/info on an empty store must not create files.
    p_resp = client.get("/validation/participants")
    assert p_resp.status_code == 200
    assert p_resp.json()["participants"] == []
    assert p_resp.json()["participant_count"] == 0

    e_resp = client.get("/validation/export")
    assert e_resp.status_code == 200
    assert e_resp.json()["real_participant_count"] == 0
    assert e_resp.json()["synthetic_count"] == 0

    assert not storage_path.exists()
    assert not service.db_path.exists()


def test_consent_enforcement_rejects_opt_out_and_unenrolled_ratings(tmp_path: Path):
    client, service, storage_path = _make_test_app(tmp_path)

    # Explicit False must be rejected with HTTP 400
    resp_false = client.post(
        "/validation/enroll",
        json={
            "participant_seed": "synthetic-opt-out-001",
            "consent_given": False,
            "familiarity": 3,
            "novelty_openness": 4,
            "primary_context": "focus",
            "mood": "calm",
        },
    )
    assert resp_false.status_code == 400, resp_false.text
    assert "consent" in resp_false.json()["detail"].lower()
    assert not storage_path.exists()

    # Service layer also rejects consent_given=False directly
    with pytest.raises(PermissionError):
        service.enroll(
            {
                "participant_seed": "synthetic-opt-out-002",
                "consent_given": False,
                "familiarity": 2,
                "novelty_openness": 3,
                "primary_context": "commute",
                "mood": "neutral",
            }
        )

    # Rating before consenting/enrolling must be rejected with HTTP 400
    resp_unauth = client.post(
        "/validation/rate-slate",
        json={
            "participant_seed": "synthetic-never-enrolled",
            "round_number": 1,
            "strategy_blind_code": "A",
            "satisfaction": 4,
            "track_relevance": 4,
            "discovery_satisfaction": 3,
            "familiarity_rating": 3,
            "novelty_rating": 3,
            "context_fit": 4,
        },
    )
    assert resp_unauth.status_code == 400, resp_unauth.text
    assert "enroll" in resp_unauth.json()["detail"].lower()
    assert not storage_path.exists()


def test_pii_stripping_and_sha256_anonymization(tmp_path: Path):
    salt = "unit-test-privacy-salt"
    client, service, storage_path = _make_test_app(tmp_path, salt=salt)
    seed = "synthetic-participant-alpha"
    expected_id = hashlib.sha256((salt + seed).encode("utf-8")).hexdigest()[:16]

    enroll_resp = client.post(
        "/validation/enroll",
        json={
            "participant_seed": seed,
            "consent_given": True,
            "familiarity": 4,
            "novelty_openness": 3,
            "primary_context": "workout",
            "mood": "energetic",
            "email": "leak@example.com",
            "name": "Alice Secret",
            "phone": "+1-555-0199",
            "ip": "203.0.113.42",
        },
    )
    assert enroll_resp.status_code == 200, enroll_resp.text
    body = enroll_resp.json()
    assert body["participant_id"] == expected_id
    assert body["consent_given"] is True

    rate_resp = client.post(
        "/validation/rate-slate",
        json={
            "participant_seed": seed,
            "round_number": 1,
            "strategy_name": "m7_v2",
            "satisfaction": 5,
            "track_relevance": 4,
            "discovery_satisfaction": 5,
            "familiarity_rating": 3,
            "novelty_rating": 5,
            "context_fit": 4,
            "assessment_feedback": 5,
            "email": "second-leak@example.com",
            "name": "Alice Again",
            "phone": "555-9999",
            "ip": "198.51.100.7",
        },
    )
    assert rate_resp.status_code == 200, rate_resp.text

    # Neither raw responses nor persisted JSONL may contain PII keys or values
    raw_disk = storage_path.read_text(encoding="utf-8")
    combined = raw_disk + json.dumps(body) + json.dumps(rate_resp.json())
    for forbidden in (
        "leak@example.com",
        "second-leak@example.com",
        "Alice Secret",
        "Alice Again",
        "+1-555-0199",
        "555-9999",
        "203.0.113.42",
        "198.51.100.7",
        seed,
    ):
        assert forbidden not in combined

    for line in raw_disk.splitlines():
        record = json.loads(line)
        for pii_key in ("email", "name", "phone", "ip"):
            assert pii_key not in record

    # Direct recursive PII stripping helper check
    stripped = lv.strip_pii(
        {
            "ok": 1,
            "email": "a@b.com",
            "nested": {"phone": "123", "IP": "1.2.3.4", "keep": True},
        }
    )
    assert stripped == {"ok": 1, "nested": {"keep": True}}
    assert service.anonymize_participant_id(seed) == expected_id


def test_blinded_strategy_mapping_and_no_algorithm_name_leak(tmp_path: Path):
    client, service, storage_path = _make_test_app(tmp_path)

    enroll = client.post(
        "/validation/enroll",
        json={
            "participant_seed": "synthetic-blind-01",
            "consent_given": True,
            "familiarity": 2,
            "novelty_openness": 5,
            "primary_context": "discovery",
            "mood": "uplifting",
        },
    )
    assert enroll.status_code == 200
    assert sorted(enroll.json()["strategy_order"]) == ["A", "B", "C"]

    # Reject providing neither or both strategy identifiers
    neither = client.post(
        "/validation/rate-slate",
        json={
            "participant_seed": "synthetic-blind-01",
            "round_number": 1,
            "satisfaction": 3,
            "track_relevance": 3,
            "discovery_satisfaction": 3,
            "familiarity_rating": 3,
            "novelty_rating": 3,
            "context_fit": 3,
        },
    )
    assert neither.status_code == 400

    both = client.post(
        "/validation/rate-slate",
        json={
            "participant_seed": "synthetic-blind-01",
            "round_number": 1,
            "strategy_blind_code": "A",
            "strategy_name": "baseline_popularity",
            "satisfaction": 3,
            "track_relevance": 3,
            "discovery_satisfaction": 3,
            "familiarity_rating": 3,
            "novelty_rating": 3,
            "context_fit": 3,
        },
    )
    assert both.status_code == 400

    expected_map = {
        "baseline_popularity": "A",
        "m6_v1": "B",
        "m7_v2": "C",
    }
    for algo_name, blind_code in expected_map.items():
        resp = client.post(
            "/validation/rate-slate",
            json={
                "participant_seed": "synthetic-blind-01",
                "round_number": 1,
                "strategy_name": algo_name,
                "satisfaction": 4,
                "track_relevance": 4,
                "discovery_satisfaction": 4,
                "familiarity_rating": 4,
                "novelty_rating": 4,
                "context_fit": 4,
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["strategy_blind_code"] == blind_code
        assert "strategy_name" not in body
        assert algo_name not in json.dumps(body)
        assert service.resolve_blind_code_internal(blind_code) == algo_name

    summary = client.get("/validation/summary").json()
    raw_disk = storage_path.read_text(encoding="utf-8")
    for algo_name in expected_map:
        assert algo_name not in json.dumps(summary)
        assert algo_name not in raw_disk


def test_paired_round1_round2_deltas_and_blinded_win_counts(tmp_path: Path):
    client, _service, storage_path = _make_test_app(tmp_path)

    def _enroll(seed: str) -> None:
        r = client.post(
            "/validation/enroll",
            json={
                "participant_seed": seed,
                "consent_given": True,
                "familiarity": 3,
                "novelty_openness": 4,
                "primary_context": "focus",
                "mood": "calm",
            },
        )
        assert r.status_code == 200, r.text

    def _rate(
        seed: str,
        rnd: int,
        code: str,
        score: int,
        feedback: int | None = None,
    ) -> None:
        payload: dict = {
            "participant_seed": seed,
            "round_number": rnd,
            "strategy_blind_code": code,
            "satisfaction": score,
            "track_relevance": score,
            "discovery_satisfaction": score,
            "familiarity_rating": score,
            "novelty_rating": score,
            "context_fit": score,
        }
        if feedback is not None:
            payload["assessment_feedback"] = feedback
        r = client.post("/validation/rate-slate", json=payload)
        assert r.status_code == 200, r.text

    # Participant 1 (paired):
    #   R1: A=2, B=3, C=4 (winner: C, mean=3.0)
    #   R2: A=3, B=4, C=5 (winner: C, mean=4.0) -> delta = +1.0
    _enroll("synthetic-p1")
    _rate("synthetic-p1", 1, "A", 2)
    _rate("synthetic-p1", 1, "B", 3)
    _rate("synthetic-p1", 1, "C", 4, feedback=4)
    _rate("synthetic-p1", 2, "A", 3)
    _rate("synthetic-p1", 2, "B", 4)
    _rate("synthetic-p1", 2, "C", 5, feedback=5)

    # Participant 2 (paired, with tie in R1 so no win awarded in R1):
    #   R1: A=3, B=3 (tie, mean=3.0)
    #   R2: A=3, B=5 (winner: B, mean=4.0) -> delta = +1.0
    _enroll("synthetic-p2")
    _rate("synthetic-p2", 1, "A", 3)
    _rate("synthetic-p2", 1, "B", 3)
    _rate("synthetic-p2", 2, "A", 3)
    _rate("synthetic-p2", 2, "B", 5)

    # Participant 3 (unpaired - only R1): must count in overall/R1 means
    # but NOT in paired_participant_count or round_1_to_2_delta.
    _enroll("synthetic-p3")
    _rate("synthetic-p3", 1, "A", 5)

    resp = client.get("/validation/summary")
    assert resp.status_code == 200, resp.text
    summary = resp.json()

    assert summary["status"] == "active"
    assert summary["participant_count"] == 3
    assert summary["rating_count"] == 11
    assert summary["paired_participant_count"] == 2

    # Paired delta across P1 (+1.0) and P2 (+1.0) is exactly +1.0
    for field in (*lv.CORE_RATING_FIELDS, "composite_score"):
        assert summary["round_1_to_2_delta"][field] == pytest.approx(1.0)

    # Round 1 scores: [2, 3, 4, 3, 3, 5] -> sum=20 / 6 = 3.3333
    assert summary["round_means"]["round_1"]["composite_score"] == pytest.approx(
        round(20 / 6, 4)
    )
    # Round 2 scores: [3, 4, 5, 3, 5] -> sum=20 / 5 = 4.0
    assert summary["round_means"]["round_2"]["composite_score"] == pytest.approx(4.0)

    # Overall mean feedback across P1's two feedback entries (4, 5) = 4.5
    assert summary["mean_ratings"]["assessment_feedback"] == pytest.approx(4.5)

    # Blinded strategy win counts: C won P1-R1 and P1-R2 (2); B won P2-R2 (1);
    # P2-R1 was a tie (0); P3-R1 only rated one strategy (0).
    assert summary["blinded_strategy_win_counts"] == {"A": 0, "B": 1, "C": 2}

    # Verify persistence across a fresh service instance pointing to the same JSONL
    reloaded = lv.ListenerValidationService(
        storage_path=storage_path, salt="synthetic-test-salt"
    )
    assert reloaded.get_summary() == summary


def test_default_data_path_has_no_fabricated_rows():
    if lv.DEFAULT_STORAGE_PATH.exists():
        lines = [
            line.strip()
            for line in lv.DEFAULT_STORAGE_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert lines == [], "Default listener validation store must not contain fabricated rows."
    if lv.DEFAULT_DB_PATH.exists():
        with sqlite3.connect(str(lv.DEFAULT_DB_PATH)) as conn:
            count = conn.execute("SELECT COUNT(*) FROM participants").fetchone()[0]
            assert count == 0, "Default SQLite validation store must not contain fabricated rows."


def test_study_info_endpoint_returns_disclosure_and_protocol(tmp_path: Path):
    client, service, storage_path = _make_test_app(tmp_path)

    resp = client.get("/validation/info")
    assert resp.status_code == 200, resp.text
    info = resp.json()

    for key in (
        "study_title",
        "consent_statement",
        "data_collected",
        "data_not_collected",
        "retention_policy",
        "deletion_instructions",
        "comparison_protocol",
    ):
        assert key in info and info[key]

    assert info["consent_version"] == lv.DEFAULT_STUDY_CONSENT_VERSION
    assert info["synthetic_participants_allowed"] is False
    assert "email" in info["data_not_collected"]
    assert info["comparison_protocol"]["audio_sources"] == [
        "real_music",
        "synthetic_controlled",
    ]
    assert info["comparison_protocol"]["preference_choices"] == [
        "prefer_a",
        "prefer_b",
        "both",
        "neither",
        "skip",
    ]
    assert not storage_path.exists()
    assert not service.db_path.exists()


def test_rate_comparison_and_assessment_complete_sqlite_persistence(tmp_path: Path):
    client, service, storage_path = _make_test_app(tmp_path)

    # Unenrolled participant_id must be rejected on both endpoints
    unauth_comp = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": "deadbeef12345678",
            "pair_id": "pair_01",
            "audio_source": "real_music",
            "intended_dimension": "energy",
            "perceptual_clarity_rating": 4,
            "preference_choice": "prefer_a",
        },
    )
    assert unauth_comp.status_code == 400

    unauth_done = client.post(
        "/validation/assessment-complete",
        json={
            "participant_id": "deadbeef12345678",
            "assessment_completed": True,
            "audio_source": "real_music",
            "comparisons_completed": 1,
            "confidence_score": 0.8,
        },
    )
    assert unauth_done.status_code == 400

    # Enroll participant
    enroll_resp = client.post(
        "/validation/enroll",
        json={
            "participant_seed": "synthetic-m9-comp-01",
            "consent_given": True,
            "familiarity": 4,
            "novelty_openness": 4,
            "primary_context": "focus",
            "mood": "calm",
            "email": "hidden@example.com",
        },
    )
    assert enroll_resp.status_code == 200, enroll_resp.text
    pid = enroll_resp.json()["participant_id"]

    # Invalid rating/source/choice rejected with 422
    bad_source = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": pid,
            "pair_id": "pair_01",
            "audio_source": "ai_generated",
            "intended_dimension": "energy",
            "perceptual_clarity_rating": 4,
            "preference_choice": "prefer_a",
        },
    )
    assert bad_source.status_code == 422

    bad_clarity = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": pid,
            "pair_id": "pair_01",
            "audio_source": "real_music",
            "intended_dimension": "energy",
            "perceptual_clarity_rating": 6,
            "preference_choice": "prefer_a",
        },
    )
    assert bad_clarity.status_code == 422

    # Valid real_music & synthetic_controlled comparisons
    comp1 = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": pid,
            "pair_id": "real_pair_01",
            "audio_source": "real_music",
            "intended_dimension": "tempo",
            "perceptual_clarity_rating": 5,
            "preference_choice": "prefer_a",
            "notes": "Clear tempo contrast in acoustic guitars.",
            "email": "leak-comp@example.com",
        },
    )
    assert comp1.status_code == 200, comp1.text
    assert comp1.json()["audio_source"] == "real_music"

    comp2 = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": pid,
            "pair_id": "synth_pair_02",
            "audio_source": "synthetic_controlled",
            "intended_dimension": "brightness",
            "perceptual_clarity_rating": 4,
            "preference_choice": "both",
        },
    )
    assert comp2.status_code == 200, comp2.text
    assert comp2.json()["preference_choice"] == "both"

    # Mark assessment completed
    done_resp = client.post(
        "/validation/assessment-complete",
        json={
            "participant_id": pid,
            "assessment_completed": True,
            "audio_source": "real_music",
            "comparisons_completed": 2,
            "confidence_score": 0.88,
        },
    )
    assert done_resp.status_code == 200, done_resp.text
    done_body = done_resp.json()
    assert done_body["assessment_completed"] is True
    assert done_body["audio_source"] == "real_music"
    assert done_body["comparisons_completed"] == 2
    assert done_body["confidence_score"] == pytest.approx(0.88)

    # Check anonymous participant summary endpoint
    parts_resp = client.get("/validation/participants")
    assert parts_resp.status_code == 200, parts_resp.text
    parts_body = parts_resp.json()
    assert parts_body["participant_count"] == 1
    assert parts_body["synthetic_participants_allowed"] is False
    p_summary = parts_body["participants"][0]
    assert set(p_summary.keys()) == {
        "participant_id",
        "enrolled_at",
        "assessment_completed",
        "comparison_rating_count",
        "slate_rating_count",
        "feedback_count",
    }
    assert p_summary["participant_id"] == pid
    assert p_summary["assessment_completed"] is True
    assert p_summary["comparison_rating_count"] == 2
    assert p_summary["slate_rating_count"] == 0
    assert p_summary["feedback_count"] == 2  # enrollment_survey + comparison_notes
    assert "hidden@example.com" not in json.dumps(parts_body)
    assert "leak-comp@example.com" not in json.dumps(parts_body)

    # Verify real SQLite persistence directly and via fresh service reload
    assert service.db_path.exists()
    with sqlite3.connect(str(service.db_path)) as conn:
        row = conn.execute(
            "SELECT assessment_completed, audio_source, comparisons_completed, confidence_score "
            "FROM participants WHERE participant_id = ?",
            (pid,),
        ).fetchone()
        assert row is not None
        assert row[0] == 1
        assert row[1] == "real_music"
        assert row[2] == 2
        assert row[3] == pytest.approx(0.88)

    reloaded = lv.ListenerValidationService(
        storage_path=storage_path, salt="synthetic-test-salt"
    )
    reloaded_parts = reloaded.get_participants()["participants"]
    assert reloaded_parts[0]["assessment_completed"] is True
    assert reloaded_parts[0]["comparison_rating_count"] == 2


def test_privacy_safe_export_json_and_csv(tmp_path: Path):
    client, _service, _storage_path = _make_test_app(tmp_path)

    for idx, seed in enumerate(("synthetic-exp-1", "synthetic-exp-2"), start=1):
        enr = client.post(
            "/validation/enroll",
            json={
                "participant_seed": seed,
                "consent_given": True,
                "familiarity": 3,
                "novelty_openness": 4,
                "primary_context": "discovery",
                "mood": "uplifting",
                "email": f"user{idx}@example.com",
                "name": f"Secret Person {idx}",
            },
        )
        assert enr.status_code == 200
        pid = enr.json()["participant_id"]

        assert (
            client.post(
                "/validation/rate-slate",
                json={
                    "participant_seed": seed,
                    "round_number": 1,
                    "strategy_name": "m7_v2",
                    "satisfaction": 5,
                    "track_relevance": 4,
                    "discovery_satisfaction": 5,
                    "familiarity_rating": 3,
                    "novelty_rating": 5,
                    "context_fit": 4,
                    "assessment_feedback": 5,
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/validation/rate-comparison",
                json={
                    "participant_id": pid,
                    "pair_id": f"pair_{idx}",
                    "audio_source": "real_music" if idx == 1 else "synthetic_controlled",
                    "intended_dimension": "acousticness",
                    "perceptual_clarity_rating": 4,
                    "preference_choice": "prefer_b",
                    "notes": f"Pair {idx} note",
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/validation/assessment-complete",
                json={
                    "participant_id": pid,
                    "assessment_completed": True,
                    "audio_source": "real_music",
                    "comparisons_completed": 1,
                    "confidence_score": 0.9,
                },
            ).status_code
            == 200
        )

    json_resp = client.get("/validation/export?format=json")
    assert json_resp.status_code == 200, json_resp.text
    exported = json_resp.json()
    assert exported["provenance"] == "opt_in_real_participants_only"
    assert exported["synthetic_count"] == 0
    assert exported["real_participant_count"] == 2
    assert len(exported["participants"]) == 2
    assert len(exported["comparison_ratings"]) == 2
    assert len(exported["slate_ratings"]) == 2
    assert len(exported["feedback"]) == 6  # 2 surveys + 2 slate feedback + 2 notes

    serialized = json.dumps(exported)
    for forbidden in (
        "user1@example.com",
        "user2@example.com",
        "Secret Person 1",
        "Secret Person 2",
        "synthetic-exp-1",
        "synthetic-exp-2",
        "m7_v2",
        "m6_v1",
        "baseline_popularity",
    ):
        assert forbidden not in serialized

    csv_resp = client.get("/validation/export?format=csv")
    assert csv_resp.status_code == 200, csv_resp.text
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "attachment" in csv_resp.headers.get("content-disposition", "")

    rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert len(rows) == 2 + 2 + 2 + 6
    assert {r["record_type"] for r in rows} == {
        "participant",
        "comparison_rating",
        "slate_rating",
        "feedback",
    }
    assert all(r["provenance"] == "opt_in_real_participants_only" for r in rows)
    assert all(r["synthetic_count"] == "0" for r in rows)
    assert all(r["real_participant_count"] == "2" for r in rows)
    for forbidden in ("user1@example.com", "Secret Person 1", "m7_v2"):
        assert forbidden not in csv_resp.text

    bad_format = client.get("/validation/export?format=xml")
    assert bad_format.status_code == 422


def _make_signed_session_token(user_id: str, secret: str) -> str:
    payload = base64.urlsafe_b64encode(user_id.encode("ascii")).decode("ascii").rstrip("=")
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest()
    ).decode("ascii").rstrip("=")
    return f"sd1.{payload}.{sig}"


def test_delete_participant_cascades_sqlite_and_enforces_ownership(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    client, service, storage_path = _make_test_app(tmp_path)
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "test-m9-admin-secret")
    monkeypatch.setattr(lv.router_auth, "_get_main_module", lambda: None)
    session_secret = lv.router_auth._get_session_secret()

    # Bare DELETE with no credentials must return 401
    assert client.delete("/validation/participant/nonexistent-id").status_code == 401
    # Authorized admin DELETE for unknown participant returns 404
    assert (
        client.delete(
            "/validation/participant/nonexistent-id",
            headers={"X-Admin-Token": "test-m9-admin-secret"},
        ).status_code
        == 404
    )

    p1_seed = "synthetic-delete-p1"
    p2_seed = "synthetic-keep-p2"
    p3_seed = "synthetic-admin-p3"
    p1_id = client.post(
        "/validation/enroll",
        json={
            "participant_seed": p1_seed,
            "consent_given": True,
            "familiarity": 3,
            "novelty_openness": 4,
            "primary_context": "focus",
            "mood": "calm",
        },
    ).json()["participant_id"]
    p2_id = client.post(
        "/validation/enroll",
        json={
            "participant_seed": p2_seed,
            "consent_given": True,
            "familiarity": 4,
            "novelty_openness": 2,
            "primary_context": "workout",
            "mood": "energetic",
        },
    ).json()["participant_id"]
    p3_id = client.post(
        "/validation/enroll",
        json={
            "participant_seed": p3_seed,
            "consent_given": True,
            "familiarity": 2,
            "novelty_openness": 5,
            "primary_context": "commute",
            "mood": "focused",
        },
    ).json()["participant_id"]

    for seed, pid in ((p1_seed, p1_id), (p2_seed, p2_id), (p3_seed, p3_id)):
        assert (
            client.post(
                "/validation/rate-slate",
                json={
                    "participant_seed": seed,
                    "round_number": 1,
                    "strategy_blind_code": "A",
                    "satisfaction": 4,
                    "track_relevance": 4,
                    "discovery_satisfaction": 4,
                    "familiarity_rating": 4,
                    "novelty_rating": 4,
                    "context_fit": 4,
                    "assessment_feedback": 4,
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/validation/rate-comparison",
                json={
                    "participant_id": pid,
                    "pair_id": "pair_del_01",
                    "audio_source": "real_music",
                    "intended_dimension": "valence",
                    "perceptual_clarity_rating": 5,
                    "preference_choice": "prefer_a",
                    "notes": "delete-cascade-check",
                },
            ).status_code
            == 200
        )

    # Bare DELETE and X-Participant-Id-only DELETE must fail with 401 and preserve data
    assert client.delete(f"/validation/participant/{p1_id}").status_code == 401
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            headers={"X-Participant-Id": p1_id},
        ).status_code
        == 401
    )
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            headers={"X-Participant-Id": p2_id},
        ).status_code
        == 401
    )

    # Wrong participant_seed must fail with 403
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            params={"participant_seed": p2_seed},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            headers={"X-Participant-Seed": p2_seed},
        ).status_code
        == 403
    )

    # Invalid / wrong-owner tokens must fail with 401 / 403
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            headers={"Authorization": "Bearer invalid.token.value"},
        ).status_code
        == 401
    )
    wrong_session_tok = _make_signed_session_token(p2_seed, session_secret)
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            headers={"Authorization": f"Bearer {wrong_session_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            headers={"X-Admin-Token": "wrong-admin-token"},
        ).status_code
        == 401
    )

    # Confirm P1 is still completely intact after all rejected attempts
    assert client.get("/validation/participants").json()["participant_count"] == 3

    # Delete P1 cleanly using matching X-Participant-Seed
    del_resp = client.delete(
        f"/validation/participant/{p1_id}",
        headers={"X-Participant-Seed": p1_seed},
    )
    assert del_resp.status_code == 200, del_resp.text
    assert del_resp.json() == {"deleted": True, "participant_id": p1_id}

    # Deleting P1 again with valid proof returns 404
    assert (
        client.delete(
            f"/validation/participant/{p1_id}",
            params={"participant_seed": p1_seed},
        ).status_code
        == 404
    )

    # Verify SQLite cascade across all 4 tables: P1 == 0, P2 & P3 intact
    with sqlite3.connect(str(service.db_path)) as conn:
        for table in (
            "participants",
            "comparison_ratings",
            "slate_ratings",
            "preference_feedback",
        ):
            p1_rows = conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE participant_id = ?",
                (p1_id,),
            ).fetchone()[0]
            p2_rows = conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE participant_id = ?",
                (p2_id,),
            ).fetchone()[0]
            assert p1_rows == 0, f"Expected 0 P1 rows in {table}"
            assert p2_rows > 0, f"Expected P2 rows preserved in {table}"

    # Verify JSONL purged P1 as well
    assert p1_id not in storage_path.read_text(encoding="utf-8")
    assert p2_id in storage_path.read_text(encoding="utf-8")

    # Delete P2 using matching authenticated session token
    p2_session_tok = _make_signed_session_token(p2_seed, session_secret)
    del_p2 = client.delete(
        f"/validation/participant/{p2_id}",
        headers={"Authorization": f"Bearer {p2_session_tok}"},
    )
    assert del_p2.status_code == 200, del_p2.text
    assert del_p2.json() == {"deleted": True, "participant_id": p2_id}

    # Verify export & participants now reflect only P3
    exported = client.get("/validation/export").json()
    assert exported["real_participant_count"] == 1
    assert [p["participant_id"] for p in exported["participants"]] == [p3_id]

    # Delete P3 using valid X-Admin-Token -> summary returns to awaiting
    del_p3 = client.delete(
        f"/validation/participant/{p3_id}",
        headers={"X-Admin-Token": "test-m9-admin-secret"},
    )
    assert del_p3.status_code == 200, del_p3.text
    assert del_p3.json() == {"deleted": True, "participant_id": p3_id}

    final_summary = client.get("/validation/summary").json()
    assert final_summary["status"] == "awaiting_real_participants"
    assert final_summary["participant_count"] == 0
    assert final_summary["synthetic_participants_allowed"] is False


def test_sqlite_rebuild_from_jsonl_replays_comparison_and_assessment(tmp_path: Path):
    client, service, storage_path = _make_test_app(tmp_path)

    pid = client.post(
        "/validation/enroll",
        json={
            "participant_seed": "synthetic-replay-01",
            "consent_given": True,
            "familiarity": 3,
            "novelty_openness": 4,
            "primary_context": "focus",
            "mood": "calm",
        },
    ).json()["participant_id"]

    assert (
        client.post(
            "/validation/rate-comparison",
            json={
                "participant_id": pid,
                "pair_id": "replay_pair_01",
                "audio_source": "real_music",
                "intended_dimension": "energy",
                "perceptual_clarity_rating": 5,
                "preference_choice": "prefer_a",
                "notes": "replayed note",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/validation/assessment-complete",
            json={
                "participant_id": pid,
                "assessment_completed": True,
                "audio_source": "real_music",
                "comparisons_completed": 1,
                "confidence_score": 0.91,
            },
        ).status_code
        == 200
    )

    # Remove SQLite file and trigger rebuild from JSONL via a fresh service
    service.db_path.unlink()
    assert not service.db_path.exists()

    rebuilt = lv.ListenerValidationService(
        storage_path=storage_path, salt="synthetic-test-salt"
    )
    # Trigger a write (second participant) to force SQLite creation + JSONL replay
    rebuilt.enroll(
        {
            "participant_seed": "synthetic-replay-02",
            "consent_given": True,
            "familiarity": 2,
            "novelty_openness": 3,
            "primary_context": "commute",
            "mood": "neutral",
        }
    )

    exported = rebuilt.export_dataset()
    assert exported["real_participant_count"] == 2
    assert len(exported["comparison_ratings"]) == 1
    assert exported["comparison_ratings"][0]["pair_id"] == "replay_pair_01"
    p1 = next(p for p in exported["participants"] if p["participant_id"] == pid)
    assert p1["assessment_completed"] is True
    assert p1["confidence_score"] == pytest.approx(0.91)
