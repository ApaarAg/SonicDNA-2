"""M7 comprehensive security, catalog integrity, personalization, and Postgres guard tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))

import app_database  # noqa: E402
import independent_catalog  # noqa: E402
import main  # noqa: E402
import preference_schema  # noqa: E402


def _make_user(client: TestClient, tag: str) -> tuple[str, str]:
    resp = client.post("/user/session", json={"display_name": f"M7-{tag}"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200, me.text
    uid = me.json().get("user_id")
    assert uid, f"Missing user_id in /auth/me response: {me.json()}"
    return token, str(uid)


def test_secondary_routers_block_unauth_and_cross_user_idor():
    client = TestClient(main.app)
    token_a, uid_a = _make_user(client, "A")
    token_b, uid_b = _make_user(client, "B")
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
        unauth = client.get(path)
        assert unauth.status_code in (401, 403), f"{path} unauth returned {unauth.status_code}"
        cross = client.get(path, headers=headers_b)
        assert cross.status_code == 403, f"{path} cross-user returned {cross.status_code}"

    # Admin-only endpoints fail closed / reject non-admin callers
    for admin_path in ("/leaderboard/recalculate", "/atlas/rebuild-flows"):
        res = client.post(admin_path, json={})
        assert res.status_code in (401, 403), f"{admin_path} returned {res.status_code}"

    # Public aggregate endpoints remain accessible (M11.8: /spotify/capabilities removed -> 404)
    for pub_path in (
        "/social/stats",
        "/leaderboard/stats",
        "/atlas/countries",
        "/atlas/stats",
    ):
        res = client.get(pub_path)
        assert res.status_code == 200, f"{pub_path} returned {res.status_code}"
    assert client.get("/spotify/capabilities").status_code == 404

    # Valid owner can read own evolution history
    owner_res = client.get(f"/evolution/history/{uid_a}", headers={"Authorization": f"Bearer {token_a}"})
    assert owner_res.status_code == 200


def test_feedback_events_does_not_log_raw_session_token(tmp_path, monkeypatch):
    log_file = tmp_path / "feedback_events.jsonl"
    monkeypatch.setattr(main, "_feedback_events_path", lambda: log_file)

    client = TestClient(main.app)
    token, uid = _make_user(client, "FB")
    res = client.post(
        "/feedback/events",
        json={
            "session_token": token,
            "user_id": uid,
            "events": [
                {
                    "event_type": "skip",
                    "track_id": "ind_001",
                    "track_name": "Sample",
                    "artist": "Artist",
                    "position": 1,
                }
            ],
        },
    )
    assert res.status_code == 200, res.text
    raw_log = log_file.read_text(encoding="utf-8")
    assert token not in raw_log, "Raw session_token leaked into feedback JSONL log!"


def test_token_security_does_not_couple_groq_key():
    src = (Path(__file__).resolve().parent / "token_security.py").read_text(encoding="utf-8")
    assert "GROQ_API_KEY" not in src


def test_require_postgres_flag_disallows_sqlite_fallback(monkeypatch):
    monkeypatch.setenv("SONICDNA_REQUIRE_POSTGRES", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_DATABASE_URL", raising=False)
    try:
        app_database.resolve_database_url()
        raise AssertionError("Expected RuntimeError when SONICDNA_REQUIRE_POSTGRES=1 and DATABASE_URL unset")
    except RuntimeError:
        pass


def test_catalog_v2_integrity_provenance_and_zero_spotify():
    report = independent_catalog.validate_catalog_integrity()
    assert report["valid"] is True, report
    assert len(report["duplicates"]) == 0
    assert len(report["missing_assets"]) == 0
    stats = report["stats"]
    assert stats["total_tracks"] == 260
    assert stats["availability"]["playable"] == 260
    assert len(stats["regions"]) == 13
    for region, count in stats["regions"].items():
        assert count == 20, f"Region {region} expected 20 tracks, got {count}"


def test_continuous_personalization_dedup_decay_context_and_skip_neutrality():
    profile = preference_schema.build_profile_v2(preference_schema.create_empty_dimensions())
    high_energy = {"energy": 0.95, "tempo_preference": 0.90, "acoustic_vs_electronic": 0.92}

    # Skip must be neutral
    after_skip = preference_schema.apply_explicit_feedback_signal(
        profile, "skip", high_energy, event_id="ev-skip-1"
    )
    assert after_skip.dimensions["energy"].value == profile.dimensions["energy"].value
    assert after_skip.implicit_signals["skip"] == 1

    # Explicit like shifts energy up; duplicate event_id is ignored
    after_like_1 = preference_schema.apply_explicit_feedback_signal(
        after_skip, "like", high_energy, event_id="ev-like-1"
    )
    assert after_like_1.dimensions["energy"].value > profile.dimensions["energy"].value
    after_like_dup = preference_schema.apply_explicit_feedback_signal(
        after_like_1, "like", high_energy, event_id="ev-like-1"
    )
    assert after_like_dup.dimensions["energy"].value == after_like_1.dimensions["energy"].value

    # Context isolation keeps global energy unchanged while updating context profile
    before_global = after_like_1.dimensions["energy"].value
    after_ctx = preference_schema.apply_explicit_feedback_signal(
        after_like_1,
        "dislike",
        high_energy,
        context_tag="focus_study",
        isolate_context=True,
        event_id="ev-ctx-1",
    )
    assert after_ctx.dimensions["energy"].value == before_global
    assert "focus_study" in after_ctx.context_profiles
