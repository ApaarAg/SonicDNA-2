"""Unit and TestClient tests for M8 real listener validation module.

All fixtures below are explicitly synthetic and written exclusively to isolated
`tmp_path` storage. No real-participant rows are written to disk.
"""

from __future__ import annotations

import hashlib
import json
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
    client, _service, storage_path = _make_test_app(tmp_path)

    resp = client.get("/validation/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["status"] == "awaiting_real_participants"
    assert data["participant_count"] == 0
    assert data["rating_count"] == 0
    assert data["paired_participant_count"] == 0
    assert data["mean_ratings"] is None
    assert data["round_means"] is None
    assert data["round_1_to_2_delta"] is None
    assert data["blinded_strategy_means"] == {}
    assert data["blinded_strategy_win_counts"] == {}
    assert data["blinded_codes"] == ["A", "B", "C"]
    # Reading summary on an empty store must not create a file.
    assert not storage_path.exists()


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
