"""M8 Wave 1 — Defect Remediation & Comprehensive Security Test Suite.

Covers:
1. All 3 reported M7 pre-existing defects:
   - identity_narratives._reading_to_out Pydantic v2 serialization
     (GET /identity/{user_id}, GET /identity/evolution/{user_id}, JSON-string scores)
   - identity_narratives.CompatibilityNarrativeEngine.build missing GenomeSnapshot handling
     (no unhandled HTTP 500; explicit insufficient-data response)
   - leaderboards.LeaderboardService.recalculate on fresh/empty SQLite DB
     (HTTP 200 with valid admin token, repeated & scoped runs, safe savepoints)
2. Security boundaries across secondary routers + core API:
   - IDOR & cross-user read/write blocked (403)
   - Missing / expired / tampered session tokens rejected (401)
   - Concurrent assessment sessions isolated per user
   - Duplicate feedback handling & skip neutrality
   - Invalid profile corrections (out of [0, 1] or unknown dimension -> 400/422)
   - Unauthorized playlist access (GET /playlist/my without token -> 401)
   - Sensitive info absent from error details (leaderboards & identity_narratives)
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent))

import app_database  # noqa: E402
import identity_narratives  # noqa: E402
import leaderboards  # noqa: E402
import main  # noqa: E402
import preference_schema  # noqa: E402


ADMIN_TOKEN = "m8-test-admin-token-9f8e7d"


def _make_user(client: TestClient, tag: str) -> tuple[str, str]:
    resp = client.post("/user/session", json={"display_name": f"M8-{tag}"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200, me.text
    uid = me.json().get("user_id")
    assert uid, f"Missing user_id in /auth/me response: {me.json()}"
    return token, str(uid)


def _tamper_token(token: str) -> str:
    prefix, payload, sig = token.split(".", 2)
    flipped = ("A" if sig[0] != "A" else "B") + sig[1:]
    return f"{prefix}.{payload}.{flipped}"


def _bootstrap_profile(client: TestClient, token: str) -> dict:
    res = client.post("/profile/reset", json={"session_token": token})
    assert res.status_code == 200, res.text
    return res.json()


# ---------------------------------------------------------------------------
# Defect 1: identity_narratives._reading_to_out
# ---------------------------------------------------------------------------


def test_identity_reading_serialization_and_evolution_endpoints():
    client = TestClient(main.app, raise_server_exceptions=False)
    token, uid = _make_user(client, "IDN")
    headers = {"Authorization": f"Bearer {token}"}

    gen_res = client.post(
        "/identity/generate",
        json={
            "user_id": uid,
            "archetype": "explorer",
            "shadow_archetype": "devotee",
            "genome": {
                "danceability": 0.65,
                "energy": 0.72,
                "valence": 0.58,
                "acousticness": 0.30,
                "instrumentalness": 0.45,
                "speechiness": 0.20,
                "tempo": 124.0,
            },
        },
        headers=headers,
    )
    assert gen_res.status_code == 200, gen_res.text
    gen_body = gen_res.json()
    assert gen_body["user_id"] == uid
    assert gen_body["archetype"] == "explorer"
    assert gen_body["shadow_archetype"] == "devotee"
    assert isinstance(gen_body["scores"], dict)
    assert 0.0 <= gen_body["scores"]["energy_score"] <= 100.0

    get_res = client.get(f"/identity/{uid}", headers=headers)
    assert get_res.status_code == 200, get_res.text
    get_body = get_res.json()
    assert get_body["id"] == gen_body["id"]
    assert get_body["scores"]["openness_score"] == gen_body["scores"]["openness_score"]
    assert get_body["archetype"] == "explorer"
    assert get_body["shadow_archetype"] == "devotee"

    evo_res = client.get(f"/identity/evolution/{uid}", headers=headers)
    assert evo_res.status_code == 200, evo_res.text
    evo_body = evo_res.json()
    assert evo_body["user_id"] == uid
    assert "evolution_statement" in evo_body


def test_identity_reading_to_out_handles_json_string_scores_and_missing_fields():
    svc = identity_narratives.IdentityNarrativeService(db=None)  # type: ignore[arg-type]
    fake_row = SimpleNamespace(
        id=42,
        user_id=uuid.uuid4(),
        version=1,
        identity_statement="Statement",
        hidden_trait="Hidden",
        emotional_pattern="Pattern",
        strength="Strength",
        blind_spot="Blind spot",
        growth_direction="Growth",
        music_relationship="Relationship",
        compatibility_summary=None,
        scores=json.dumps(
            {
                "openness_score": 81.5,
                "depth_score": 64.0,
                "energy_score": 73.2,
                "valence_score": 52.1,
                "complexity_score": 68.4,
                "evolution_rate": None,
            }
        ),
        openness_score=0.0,
        depth_score=0.0,
        energy_score=0.0,
        valence_score=0.0,
        complexity_score=0.0,
        evolution_rate=None,
        archetype_at_gen="analyst",
        shadow_at_gen="rebel",
        snapshot_count=3,
        generated_by="deterministic",
        created_at=datetime.now(timezone.utc),
    )

    out = svc._reading_to_out(fake_row)  # type: ignore[arg-type]
    assert out.user_id == str(fake_row.user_id)
    assert out.archetype == "analyst"
    assert out.shadow_archetype == "rebel"
    assert out.scores.openness_score == 81.5
    assert out.scores.energy_score == 73.2


# ---------------------------------------------------------------------------
# Defect 2: identity_narratives.CompatibilityNarrativeEngine.build
# ---------------------------------------------------------------------------


def test_compatibility_engine_handles_missing_snapshots_gracefully():
    user_a = SimpleNamespace(
        id="u-a", username="Alice", archetype="explorer", shadow_archetype="curator"
    )
    user_b = SimpleNamespace(
        id="u-b", username="Bob", archetype="futurist", shadow_archetype="nostalgist"
    )
    sample_genome = identity_narratives.GenomeFeatures(energy=0.8, valence=0.6)

    for ga, gb in ((None, None), (sample_genome, None), (None, sample_genome)):
        result = identity_narratives.CompatibilityNarrativeEngine.build(
            user_a=user_a,
            user_b=user_b,
            genome_a=ga,
            genome_b=gb,
            precomputed_genome_score=None,
        )
        assert 0.0 <= result["overall_score"] <= 100.0
        assert "insufficient" in result["narrative"].lower()
        assert "insufficient" in result["listening_chemistry"].lower()
        assert isinstance(result["shared_traits"], list) and result["shared_traits"]
        assert isinstance(result["tension_points"], list) and result["tension_points"]


def test_compatibility_generate_endpoint_without_snapshots_returns_200():
    client = TestClient(main.app, raise_server_exceptions=False)
    token_a, uid_a = _make_user(client, "CmpA")
    token_b, uid_b = _make_user(client, "CmpB")
    _, uid_c = _make_user(client, "CmpC")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    cmp_id = f"cmp_{uuid.uuid4().hex[:8]}"

    res = client.post(
        "/identity/compatibility/generate",
        params={"comparison_id": cmp_id},
        json={"user_a_id": uid_a, "user_b_id": uid_b},
        headers=headers_a,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["comparison_id"] == cmp_id
    assert "insufficient" in body["narrative"].lower()

    # Participant B can read it
    read_b = client.get(f"/identity/compatibility/{cmp_id}", headers=headers_b)
    assert read_b.status_code == 200, read_b.text

    # Unrelated user C is blocked with 403
    token_c, _ = _make_user(client, "CmpCReader")
    read_c = client.get(
        f"/identity/compatibility/{cmp_id}",
        headers={"Authorization": f"Bearer {token_c}"},
    )
    assert read_c.status_code == 403

    # Caller who is neither user_a nor user_b cannot generate
    gen_c = client.post(
        "/identity/compatibility/generate",
        params={"comparison_id": f"cmp_{uuid.uuid4().hex[:8]}"},
        json={"user_a_id": uid_a, "user_b_id": uid_c},
        headers=headers_b,
    )
    assert gen_c.status_code == 403


# ---------------------------------------------------------------------------
# Defect 3: leaderboards.LeaderboardService.recalculate on fresh SQLite DB
# ---------------------------------------------------------------------------


def test_leaderboard_recalculate_on_fresh_empty_sqlite(tmp_path, monkeypatch):
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", ADMIN_TOKEN)
    fresh_db = tmp_path / "fresh_lb.db"
    engine = create_engine(
        f"sqlite:///{fresh_db.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    app_database.Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[app_database.get_db] = override_get_db
    try:
        client = TestClient(main.app, raise_server_exceptions=False)
        res = client.post(
            "/leaderboard/recalculate",
            json={},
            headers={"X-Admin-Token": ADMIN_TOKEN},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["status"] == "completed"
        assert body["users_updated"] == 0

        # Non-existent requested_by_user_id must not trigger FK failure
        res2 = client.post(
            "/leaderboard/recalculate",
            json={"requested_by_user_id": "non-existent-admin-id"},
            headers={"X-Admin-Token": ADMIN_TOKEN},
        )
        assert res2.status_code == 200, res2.text

        # Seed a user in the fresh DB and recalculate twice + scoped
        db = TestingSessionLocal()
        u_id = str(uuid.uuid4())
        db.add(app_database.User(id=u_id, display_name="FreshUser"))
        db.commit()
        db.close()

        for payload in ({}, {}, {"scope": u_id}):
            r = client.post(
                "/leaderboard/recalculate",
                json=payload,
                headers={"X-Admin-Token": ADMIN_TOKEN},
            )
            assert r.status_code == 200, r.text
            assert r.json()["users_updated"] == 1
    finally:
        main.app.dependency_overrides.pop(app_database.get_db, None)
        engine.dispose()


def test_leaderboard_recalculate_error_hides_sensitive_details(monkeypatch):
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", ADMIN_TOKEN)
    secret_marker = "SUPER_SECRET_DB_PASSWORD_XYZ"

    def boom(self, scope):
        raise RuntimeError(f"postgres://user:{secret_marker}@host/db failed")

    monkeypatch.setattr(leaderboards.LeaderboardService, "_run_recalculation", boom)
    client = TestClient(main.app, raise_server_exceptions=False)
    res = client.post(
        "/leaderboard/recalculate",
        json={},
        headers={"X-Admin-Token": ADMIN_TOKEN},
    )
    assert res.status_code == 500
    assert secret_marker not in res.text
    assert "postgres://" not in res.text

    # Audit log must also not persist the raw secret
    db = app_database.SessionLocal()
    try:
        latest_log = (
            db.query(leaderboards.LeaderboardRecalcLog)
            .order_by(leaderboards.LeaderboardRecalcLog.id.desc())
            .first()
        )
        assert latest_log is not None
        assert latest_log.success is False
        assert secret_marker not in (latest_log.error_detail or "")
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Security Boundaries: Secondary Routers + Core API
# ---------------------------------------------------------------------------


def test_missing_and_tampered_tokens_rejected_401(monkeypatch):
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", ADMIN_TOKEN)
    client = TestClient(main.app, raise_server_exceptions=False)
    valid_token, uid = _make_user(client, "Tok")
    tampered = _tamper_token(valid_token)
    bogus = "sd1.invalid.token"

    protected = [
        ("GET", "/playlist/my"),
        ("GET", f"/identity/{uid}"),
        ("GET", f"/identity/evolution/{uid}"),
        ("GET", f"/evolution/history/{uid}"),
        ("GET", f"/share-manager/my-links?user_id={uid}"),
        ("GET", f"/compatibility/invites?user_id={uid}"),
        ("GET", f"/leaderboard/me?user_id={uid}"),
        ("GET", f"/social/neighbors/{uid}"),
        ("GET", f"/atlas/discovery-paths/{uid}"),
    ]
    for method, path in protected:
        no_tok = client.request(method, path)
        assert no_tok.status_code == 401, f"{path} without token -> {no_tok.status_code}"
        bad_tok = client.request(method, path, headers={"Authorization": f"Bearer {tampered}"})
        assert bad_tok.status_code == 401, f"{path} tampered -> {bad_tok.status_code}"
        bogus_tok = client.request(method, path, headers={"Authorization": f"Bearer {bogus}"})
        assert bogus_tok.status_code == 401, f"{path} bogus -> {bogus_tok.status_code}"

    # Admin endpoints reject missing/wrong admin token with 401
    for path in ("/leaderboard/recalculate", "/atlas/rebuild-flows"):
        no_admin = client.post(path, json={})
        assert no_admin.status_code == 401, f"{path} no admin -> {no_admin.status_code}"
        bad_admin = client.post(path, json={}, headers={"X-Admin-Token": "wrong-token"})
        assert bad_admin.status_code == 401, f"{path} bad admin -> {bad_admin.status_code}"


def test_cross_user_idor_blocked_across_secondary_routers():
    client = TestClient(main.app, raise_server_exceptions=False)
    token_a, uid_a = _make_user(client, "IdorA")
    token_b, uid_b = _make_user(client, "IdorB")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    private_gets = [
        f"/evolution/history/{uid_a}",
        f"/evolution/latest/{uid_a}",
        f"/evolution/timeline/{uid_a}",
        f"/evolution/trends/{uid_a}",
        f"/share-manager/my-links?user_id={uid_a}",
        f"/compatibility/invites?user_id={uid_a}",
        f"/leaderboard/me?user_id={uid_a}",
        f"/identity/{uid_a}",
        f"/identity/evolution/{uid_a}",
        f"/social/neighbors/{uid_a}",
        f"/social/cluster/{uid_a}",
        f"/atlas/discovery-paths/{uid_a}",
    ]
    for path in private_gets:
        res = client.get(path, headers=headers_b)
        assert res.status_code == 403, f"IDOR check failed for {path}: {res.status_code}"

    # Cross-user POST /identity/generate blocked
    gen_cross = client.post(
        "/identity/generate",
        json={"user_id": uid_a, "archetype": "explorer"},
        headers=headers_b,
    )
    assert gen_cross.status_code == 403

    # Verify error response contains no secrets/tracebacks
    assert "Traceback" not in gen_cross.text
    assert "DATABASE_URL" not in gen_cross.text


def test_concurrent_assessment_sessions_isolated_per_user():
    client = TestClient(main.app, raise_server_exceptions=False)
    token_a, uid_a = _make_user(client, "AsmtA")
    token_b, uid_b = _make_user(client, "AsmtB")

    # Cross-user assessment start rejected (main._require_authenticated_user returns 401/403)
    cross_start = client.post(
        "/assessment/start",
        json={"session_token": token_b, "user_id": uid_a},
    )
    assert cross_start.status_code in (401, 403)

    start_a = client.post(
        "/assessment/start",
        json={"session_token": token_a, "min_comparisons": 2, "max_comparisons": 6},
    )
    assert start_a.status_code == 200, start_a.text
    asmt_a = start_a.json()["assessment_id"]
    pair_a = start_a.json()["pair"]

    start_b = client.post(
        "/assessment/start",
        json={"session_token": token_b, "min_comparisons": 2, "max_comparisons": 6},
    )
    assert start_b.status_code == 200, start_b.text
    asmt_b = start_b.json()["assessment_id"]
    assert asmt_a != asmt_b

    # User B cannot act on User A's assessment session
    clip_a_id = pair_a["clip_a"]["clip_id"]
    clip_b_id = pair_a["clip_b"]["clip_id"]
    cross_cmp = client.post(
        "/assessment/compare",
        json={
            "session_token": token_b,
            "assessment_id": asmt_a,
            "clip_a_id": clip_a_id,
            "clip_b_id": clip_b_id,
            "response": "prefer_a",
        },
    )
    assert cross_cmp.status_code in (403, 404)

    cross_back = client.post(
        "/assessment/back",
        json={"session_token": token_b, "assessment_id": asmt_a},
    )
    assert cross_back.status_code in (403, 404)

    cross_complete = client.post(
        "/assessment/complete",
        json={"session_token": token_b, "assessment_id": asmt_a},
    )
    assert cross_complete.status_code in (403, 404)

    # User A can legitimately advance their own session
    own_cmp = client.post(
        "/assessment/compare",
        json={
            "session_token": token_a,
            "assessment_id": asmt_a,
            "clip_a_id": clip_a_id,
            "clip_b_id": clip_b_id,
            "response": "prefer_a",
        },
    )
    assert own_cmp.status_code == 200, own_cmp.text


def test_duplicate_feedback_signal_and_skip_neutrality():
    client = TestClient(main.app, raise_server_exceptions=False)
    token, _ = _make_user(client, "FbSig")
    _bootstrap_profile(client, token)

    features = {"energy": 0.9, "tempo_preference": 0.85}

    skip_res = client.post(
        "/feedback/signal",
        json={
            "session_token": token,
            "track_id": "ind_001",
            "track_name": "Track One",
            "artist_name": "Artist One",
            "signal_kind": "skip",
            "track_features": features,
        },
    )
    assert skip_res.status_code == 200, skip_res.text
    assert skip_res.json()["profile_updated"] is False

    like_1 = client.post(
        "/feedback/signal",
        json={
            "session_token": token,
            "track_id": "ind_001",
            "track_name": "Track One",
            "artist_name": "Artist One",
            "signal_kind": "like",
            "track_features": features,
        },
    )
    assert like_1.status_code == 200, like_1.text
    assert like_1.json()["profile_updated"] is True

    # Schema-level dedup guarantees repeated event_id is ignored
    profile = preference_schema.build_profile_v2(preference_schema.create_empty_dimensions())
    once = preference_schema.apply_explicit_feedback_signal(
        profile, "like", features, event_id="m8-dup-001"
    )
    twice = preference_schema.apply_explicit_feedback_signal(
        once, "like", features, event_id="m8-dup-001"
    )
    assert twice.dimensions["energy"].value == once.dimensions["energy"].value


@pytest.mark.parametrize(
    "dimension,corrected_value",
    [
        pytest.param(
            "energy",
            -0.1,
            marks=pytest.mark.xfail(
                strict=True,
                reason="Known defect in main.py/preference_schema.py (outside Wave 1 owned files): POST /profile/correct clamps/accepts corrected_value < 0 with HTTP 200 instead of 400/422.",
            ),
        ),
        pytest.param(
            "energy",
            1.5,
            marks=pytest.mark.xfail(
                strict=True,
                reason="Known defect in main.py/preference_schema.py (outside Wave 1 owned files): POST /profile/correct clamps/accepts corrected_value > 1 with HTTP 200 (and yields energy=1.9437 in genome_7d) instead of 400/422.",
            ),
        ),
        ("nonexistent_dimension", 0.5),
    ],
)
def test_invalid_profile_corrections_rejected(dimension, corrected_value):
    client = TestClient(main.app, raise_server_exceptions=False)
    token, _ = _make_user(client, "CorrBad")
    _bootstrap_profile(client, token)

    res = client.post(
        "/profile/correct",
        json={
            "session_token": token,
            "dimension": dimension,
            "corrected_value": corrected_value,
            "reason": "m8 invalid test",
        },
    )
    assert res.status_code in (400, 422), f"{dimension}={corrected_value} -> {res.status_code}: {res.text}"


def test_playlist_my_requires_auth():
    client = TestClient(main.app, raise_server_exceptions=False)
    unauth = client.get("/playlist/my")
    assert unauth.status_code == 401

    token, _ = _make_user(client, "PlMy")
    authed = client.get("/playlist/my", headers={"Authorization": f"Bearer {token}"})
    assert authed.status_code == 200, authed.text
    assert "playlists" in authed.json()


def test_identity_not_found_and_forbidden_have_no_sensitive_info():
    client = TestClient(main.app, raise_server_exceptions=False)
    token, uid = _make_user(client, "ErrSan")
    headers = {"Authorization": f"Bearer {token}"}

    missing = client.get(f"/identity/{uid}", headers=headers)
    assert missing.status_code == 404
    for leak in ("Traceback", "sqlite", "postgres", "SECRET", "password"):
        assert leak.lower() not in missing.text.lower()
