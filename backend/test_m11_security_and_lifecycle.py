"""M11 Regression Tests: Backend Security, User Lifecycle, Validation, and Performance."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sys
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent))

import app_database  # noqa: E402
import email_client  # noqa: E402
import Email_service  # noqa: E402
import listener_validation as lv  # noqa: E402
import main  # noqa: E402
import nl_discovery  # noqa: E402
import real_catalog  # noqa: E402
import router_auth  # noqa: E402
import Share_link  # noqa: E402


def _create_anon_user(client: TestClient, display_name: str = "M11 User") -> tuple[str, str]:
    resp = client.post("/user/session", json={"display_name": display_name})
    assert resp.status_code == 200, resp.text
    token = resp.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200, me.text
    return token, str(me.json()["user_id"])


def _register_user(client: TestClient, prefix: str, password: str = "StrongPass123!") -> tuple[str, str, str]:
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post(
        "/auth/register",
        json={"email": email, "password": password, "display_name": f"User {prefix}"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["session_token"]
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200, me.text
    return token, str(me.json()["user_id"]), email


def _save_snapshot(client: TestClient, token: str, energy: float = 0.6) -> str:
    resp = client.post(
        "/user/save_snapshot",
        json={
            "session_token": token,
            "region": "global_english",
            "result": {
                "archetype": {"name": "Sonic Explorer", "id": 1},
                "cluster_id": 1,
                "genome_features": {
                    "danceability": 0.6,
                    "energy": energy,
                    "valence": 0.5,
                    "acousticness": 0.3,
                    "instrumentalness": 0.2,
                    "speechiness": 0.05,
                    "tempo": 120.0,
                },
            },
        },
    )
    assert resp.status_code == 200, resp.text
    me = client.get("/auth/me", params={"session_token": token})
    assert me.status_code == 200, me.text
    snap_id = app_database.latest_snapshot_id_for_user(str(me.json()["user_id"]))
    assert snap_id is not None
    return str(snap_id)


def _sign_legacy_sd1(user_id: str, secret: str) -> str:
    payload = base64.urlsafe_b64encode(user_id.encode("utf-8")).decode("ascii").rstrip("=")
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest()
    ).decode("ascii").rstrip("=")
    return f"sd1.{payload}.{sig}"


# ---------------------------------------------------------------------------
# P0 #1: Close Passwordless Email Account Takeover
# ---------------------------------------------------------------------------

def test_p0_passwordless_login_disabled_and_email_merge_blocked():
    with TestClient(main.app) as client:
        # Anonymous session creation still works
        anon_empty = client.post("/user/session", json={})
        assert anon_empty.status_code == 200
        assert anon_empty.json()["session_token"].startswith("sd1.")

        anon_named = client.post("/user/session", json={"display_name": "Anon Listener"})
        assert anon_named.status_code == 200
        anon_tok = anon_named.json()["session_token"]

        _, victim_id, victim_email = _register_user(client, "victim")

        # POST /user/login is strictly disabled -> 403
        login_resp = client.post("/user/login", json={"email": victim_email, "display_name": "Attacker"})
        assert login_resp.status_code == 403
        assert "disabled" in login_resp.json()["detail"].lower()

        # POST /user/session with existing email returns 409 Conflict (never merges!)
        sess_conflict = client.post("/user/session", json={"email": victim_email, "display_name": "Attacker"})
        assert sess_conflict.status_code == 409

        # POST /user/update_email with existing email returns 409 Conflict
        upd_conflict = client.post(
            "/user/update_email",
            json={"session_token": anon_tok, "email": victim_email},
        )
        assert upd_conflict.status_code == 409

        # Direct helper refuses merge
        _, attacker_id = _create_anon_user(client, "AttackerDirect")
        with pytest.raises(ValueError, match="email_already_registered"):
            app_database.attach_email_to_session_user(attacker_id, victim_email, "Attacker")

        # Missing session user refuses fallback account lookup
        with pytest.raises(ValueError, match="email_already_registered"):
            app_database.attach_email_to_session_user(f"missing-{uuid.uuid4().hex}", victim_email)
        with pytest.raises(ValueError, match="user_not_found"):
            app_database.attach_email_to_session_user(
                f"missing-{uuid.uuid4().hex}",
                f"fresh_{uuid.uuid4().hex[:8]}@example.com",
            )

        # Victim account remains intact
        victim_row = app_database.get_user_by_id(victim_id)
        assert victim_row is not None
        assert victim_row["email"] == victim_email


# ---------------------------------------------------------------------------
# P0 #2: SQLite FK Cascade, Account Deletion, and Data Export
# ---------------------------------------------------------------------------

def test_p0_sqlite_foreign_keys_enabled():
    if app_database.engine.dialect.name != "sqlite":
        pytest.skip("SQLite-only pragma check")
    with app_database.engine.connect() as conn:
        val = conn.execute(text("PRAGMA foreign_keys")).scalar()
        assert int(val) == 1


def test_p0_delete_account_and_export_lifecycle():
    password = "DeleteMe123!"
    with TestClient(main.app) as client:
        tok, uid, email = _register_user(client, "deluser", password=password)
        other_tok, other_uid = _create_anon_user(client, "OtherUser")
        _save_snapshot(client, tok, energy=0.8)

        # Create playlist, feedback, share link (completed by other user), and reset token
        pl_id = app_database.save_generated_playlist(uid, "My Export Mix", [], source_type="manual")
        app_database.record_preference_feedback(uid, "t_1", "Song 1", "Artist 1", "like", True)
        sl = Share_link.generate_share_link(uid, app_database.latest_snapshot_id_for_user(uid))
        other_snap = _save_snapshot(client, other_tok, energy=0.4)
        assert Share_link.complete_share_link(sl["share_code"], other_uid, other_snap) is True

        # Attach email to other user to confirm export strips invitee email
        other_email = f"invitee_{uuid.uuid4().hex[:8]}@example.com"
        upd_other = client.post(
            "/user/update_email",
            json={"session_token": other_tok, "email": other_email},
        )
        assert upd_other.status_code == 200

        # Seed child/secondary rows referencing genome_snapshots.id & users.id
        # (including tables without ON DELETE CASCADE) to verify FK-safe deletion order
        snap_id = app_database.latest_snapshot_id_for_user(uid)
        with app_database.SessionLocal() as db:
            db.add(app_database.PasswordResetToken(
                token=f"rst_{uuid.uuid4().hex}",
                user_id=uid,
                expires_at=datetime.utcnow() + timedelta(hours=1),
            ))
            from models.recommendation_models import RecommendationCache
            db.add(RecommendationCache(
                user_id=uid,
                genome_snapshot_id=snap_id,
                context_key="default",
                recommendations_json="[]",
                expires_at=datetime.utcnow() + timedelta(hours=1),
            ))
            import social_constellation
            db.add(social_constellation.UserSimilarity(
                user_a_id=min(uid, other_uid),
                user_b_id=max(uid, other_uid),
                genome_score=0.7,
                archetype_score=0.7,
                shadow_score=0.5,
                similarity_score=0.7,
            ))
            db.commit()

        # Export requires auth
        assert client.get("/auth/export").status_code == 401
        assert client.get("/user/export").status_code == 401

        for export_path in ("/auth/export", "/user/export"):
            exp_res = client.get(export_path, headers={"Authorization": f"Bearer {tok}"})
            assert exp_res.status_code == 200, exp_res.text
            assert "no-store" in exp_res.headers.get("cache-control", "").lower()
            bundle = exp_res.json()
            assert bundle["exported_at"]
            assert bundle["user"]["email"] == email
            assert "password_hash" not in bundle["user"]
            assert "token_version" not in bundle["user"]
            assert len(bundle["snapshots"]) == 1
            assert any(p["id"] == pl_id for p in bundle["playlists"])
            assert len(bundle["feedback_events"]) == 1
            assert len(bundle["share_links"]) == 1
            assert other_email not in json.dumps(bundle["share_links"])

        # Delete requires valid auth
        assert client.delete("/auth/me").status_code == 401
        assert client.delete("/user/me").status_code == 401

        # Password-protected user must supply correct confirm_password
        missing_pw = client.request(
            "DELETE",
            "/auth/me",
            json={"session_token": tok},
        )
        assert missing_pw.status_code == 400

        wrong_pw = client.request(
            "DELETE",
            "/auth/me",
            json={"session_token": tok, "confirm_password": "WrongPassword!"},
        )
        assert wrong_pw.status_code == 401

        # Correct password deletes cleanly
        ok_del = client.request(
            "DELETE",
            "/auth/me",
            json={"session_token": tok, "confirm_password": password},
        )
        assert ok_del.status_code == 200, ok_del.text
        assert ok_del.json() == {"deleted": True, "user_id": uid}
        assert app_database.get_user_by_id(uid) is None
        with app_database.SessionLocal() as db:
            from models.recommendation_models import RecommendationCache
            import social_constellation
            assert db.query(RecommendationCache).filter(RecommendationCache.user_id == uid).count() == 0
            assert db.query(social_constellation.UserSimilarity).filter(
                (social_constellation.UserSimilarity.user_a_id == uid)
                | (social_constellation.UserSimilarity.user_b_id == uid)
            ).count() == 0
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
        assert app_database.delete_user_account(uid) is False

        # Passwordless anonymous account deletes via /user/me alias without confirm_password
        del_other = client.delete("/user/me", headers={"Authorization": f"Bearer {other_tok}"})
        assert del_other.status_code == 200
        assert del_other.json() == {"deleted": True, "user_id": other_uid}
        assert app_database.get_user_by_id(other_uid) is None


# ---------------------------------------------------------------------------
# P1 #3: Listener Validation Production Auth & Forgery Hardening
# ---------------------------------------------------------------------------

def test_p1_listener_validation_production_guards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    for var in ("SONICDNA_ENV", "APP_ENV", "ENV", "ENVIRONMENT", "NODE_ENV"):
        monkeypatch.delenv(var, raising=False)
    for var, val in (
        ("APP_ENV", "prod"),
        ("ENV", "prod"),
        ("SONICDNA_ENV", "production"),
        ("ENVIRONMENT", "production"),
        ("NODE_ENV", "production"),
    ):
        monkeypatch.setenv(var, val)
        assert router_auth._is_production_environment() is True
        monkeypatch.delenv(var, raising=False)

    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "m11-lv-admin")

    service = lv.ListenerValidationService(storage_path=tmp_path / "lv.jsonl", salt="m11-salt")
    app = FastAPI()
    app.include_router(lv.create_validation_router(service))
    client = TestClient(app)

    enr = client.post(
        "/validation/enroll",
        json={
            "participant_seed": "real-seed-1",
            "consent_given": True,
            "familiarity": 3,
            "novelty_openness": 4,
            "primary_context": "focus",
            "mood": "calm",
        },
    )
    assert enr.status_code == 200
    assert "participant_seed" not in enr.json()
    pid = enr.json()["participant_id"]

    # Read/export gated behind admin in production
    assert client.get("/validation/participants").status_code == 401
    assert client.get("/validation/export").status_code == 401
    assert client.get("/validation/participants", headers={"X-Admin-Token": "m11-lv-admin"}).status_code == 200
    assert client.get("/validation/export", headers={"X-Admin-Token": "m11-lv-admin"}).status_code == 200

    # Forged participant_id-only writes rejected in production
    forged_comp = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": pid,
            "pair_id": "pair_1",
            "audio_source": "real_music",
            "intended_dimension": "energy",
            "perceptual_clarity_rating": 4,
            "preference_choice": "prefer_a",
        },
    )
    assert forged_comp.status_code == 401

    wrong_seed_comp = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": pid,
            "participant_seed": "wrong-seed",
            "pair_id": "pair_1",
            "audio_source": "real_music",
            "intended_dimension": "energy",
            "perceptual_clarity_rating": 4,
            "preference_choice": "prefer_a",
        },
    )
    assert wrong_seed_comp.status_code == 403

    ok_comp = client.post(
        "/validation/rate-comparison",
        json={
            "participant_id": pid,
            "participant_seed": "real-seed-1",
            "pair_id": "pair_1",
            "audio_source": "real_music",
            "intended_dimension": "energy",
            "perceptual_clarity_rating": 4,
            "preference_choice": "prefer_a",
        },
    )
    assert ok_comp.status_code == 200

    forged_done = client.post(
        "/validation/assessment-complete",
        json={"participant_id": pid, "assessment_completed": True},
    )
    assert forged_done.status_code == 401

    ok_done = client.post(
        "/validation/assessment-complete",
        json={
            "participant_id": pid,
            "participant_seed": "real-seed-1",
            "assessment_completed": True,
        },
    )
    assert ok_done.status_code == 200

    admin_done = client.post(
        "/validation/assessment-complete",
        json={"participant_id": pid, "assessment_completed": True},
        headers={"X-Admin-Token": "m11-lv-admin"},
    )
    assert admin_done.status_code == 200


# ---------------------------------------------------------------------------
# P1 #4: Close Raw user_b_id / Snapshot Ownership IDOR in Compatibility Compare
# ---------------------------------------------------------------------------

def test_p1_compatibility_compare_blocks_raw_user_b_id_and_snapshot_idor():
    with TestClient(main.app) as client:
        name_b = f"PublicB_{uuid.uuid4().hex[:6]}"
        tok_a, _ = _create_anon_user(client, "UserA")
        tok_b, uid_b = _create_anon_user(client, name_b)
        tok_c, _ = _create_anon_user(client, "UserC")

        _save_snapshot(client, tok_a, energy=0.5)
        snap_b = _save_snapshot(client, tok_b, energy=0.7)
        snap_c = _save_snapshot(client, tok_c, energy=0.9)

        # Raw user_b_id blocked -> 403
        raw_res = client.post(
            "/compatibility/compare",
            json={"session_token": tok_a, "user_b_id": uid_b},
        )
        assert raw_res.status_code == 403

        # Empty target -> 400
        empty_res = client.post("/compatibility/compare", json={"session_token": tok_a})
        assert empty_res.status_code == 400

        # Spoofed snapshot_a_id belonging to User C -> 403
        spoof_a = client.post(
            "/compatibility/compare",
            json={"session_token": tok_a, "display_name": name_b, "snapshot_a_id": snap_c},
        )
        assert spoof_a.status_code == 403

        # Valid display_name compare succeeds
        ok_display = client.post(
            "/compatibility/compare",
            json={"session_token": tok_a, "display_name": name_b},
        )
        assert ok_display.status_code == 200

        # Share link compare succeeds; completing with spoofed snapshot fails 403
        share = client.post("/share/create", json={"session_token": tok_b, "snapshot_id": snap_b})
        assert share.status_code == 200
        code = share.json()["share_code"]

        ok_share = client.post(
            "/compatibility/compare",
            json={"session_token": tok_a, "share_code": code},
        )
        assert ok_share.status_code == 200

        spoof_complete = client.post(
            f"/share/{code}/complete",
            json={"share_code": code, "session_token": tok_a, "invitee_snapshot_id": snap_c},
        )
        assert spoof_complete.status_code == 403


# ---------------------------------------------------------------------------
# P1 #5: Expiring & Revocable sd1 Session Tokens + Real Logout & Reset Revocation
# ---------------------------------------------------------------------------

def test_p1_session_token_expiry_revocation_and_legacy_compat():
    with TestClient(main.app) as client:
        tok, uid, email = _register_user(client, "tokrev", password="OldPassword1!")
        assert tok.startswith("sd1.")
        _, payload_b64, _ = tok.split(".", 2)
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        decoded = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        assert decoded["uid"] == uid.lower()
        assert decoded["ver"] == 1
        assert decoded["exp"] > int(time.time())

        # Expired JSON token rejected in both main and router_auth fallback
        expired_tok = main.make_session_token(uid, token_version=1, ttl_seconds=-10)
        assert main.resolve_session_token(expired_tok) is None
        assert router_auth._verify_signed_token_fallback(expired_tok) is None

        # Legacy raw UUID token valid while token_version == 1
        legacy_tok = _sign_legacy_sd1(uid, main.SESSION_SECRET)
        assert main.resolve_session_token(legacy_tok) == uid
        assert router_auth._verify_signed_token_fallback(legacy_tok) == uid

        # Logout revokes BOTH new JSON token and legacy token
        out = client.post("/auth/logout", json={"session_token": tok})
        assert out.status_code == 200 and out.json() == {"logged_out": True}
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
        assert main.resolve_session_token(legacy_tok) is None
        assert router_auth._verify_signed_token_fallback(legacy_tok) is None

        # Idempotent logout without token still returns 200
        assert client.post("/auth/logout").status_code == 200

        # Login issues fresh token with bumped token_version
        login = client.post("/auth/login", json={"email": email, "password": "OldPassword1!"})
        assert login.status_code == 200
        tok_v2 = login.json()["session_token"]
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok_v2}"}).status_code == 200

        # Password reset revokes tok_v2 and issues valid tok_v3
        reset_req = client.post("/auth/reset-request", json={"email": email})
        assert reset_req.status_code == 200
        dev_token = reset_req.json()["dev_token"]
        reset_res = client.post("/auth/reset", json={"token": dev_token, "new_password": "NewPassword2!"})
        assert reset_res.status_code == 200
        tok_v3 = reset_res.json()["session_token"]
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok_v2}"}).status_code == 401
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok_v3}"}).status_code == 200


# ---------------------------------------------------------------------------
# P1 #6: ENV=prod Reset Leak, Admin Fail-Closed, HTML Escape, Email Masking
# ---------------------------------------------------------------------------

def test_p1_reset_token_hidden_in_all_prod_envs_and_html_escaped(monkeypatch: pytest.MonkeyPatch):
    for var in ("SONICDNA_ENV", "APP_ENV", "ENV", "ENVIRONMENT", "NODE_ENV"):
        monkeypatch.delenv(var, raising=False)

    with TestClient(main.app) as client:
        email = f"xss_{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            "/auth/register",
            json={
                "email": email,
                "password": "SafePassword1!",
                "display_name": "<script>alert(1)</script>",
            },
        )
        assert reg.status_code == 200

        for var, val in (("ENV", "prod"), ("APP_ENV", "prod"), ("SONICDNA_ENV", "prod")):
            monkeypatch.setenv(var, val)
            res = client.post("/auth/reset-request", json={"email": email})
            assert res.status_code == 200
            body = res.json()
            assert "dev_token" not in body
            assert "dev_reset_url" not in body
            monkeypatch.delenv(var, raising=False)

        # Verify queued email HTML escaped display_name
        with app_database.SessionLocal() as db:
            row = (
                db.query(app_database.EmailQueue)
                .filter(app_database.EmailQueue.recipient_email == email)
                .order_by(app_database.EmailQueue.created_at.desc())
                .first()
            )
            assert row is not None
            assert "<script>" not in row.body_html
            assert "&lt;script&gt;alert(1)&lt;/script&gt;" in row.body_html


def test_p1_admin_token_fails_closed_even_in_non_prod(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("SONICDNA_ADMIN_TOKEN", raising=False)
    monkeypatch.delenv("SONICDNA_ENV", raising=False)
    with TestClient(main.app) as client:
        assert client.get("/admin/health").status_code == 503
        assert client.post("/admin/process_email_queue").status_code == 503
        assert client.get("/api/debug/verify-genome").status_code == 503


def test_p1_email_masking_in_logs(capsys: pytest.CaptureFixture[str]):
    assert Email_service._mask_email("alice@example.com") == "a***@example.com"
    assert email_client._mask_email("bob@domain.org") == "b***@domain.org"
    assert email_client._mask_email("invalid") == "***"

    with patch.dict("os.environ", {"EMAIL_API_KEY": "", "RESEND_API_KEY": "", "SENDGRID_API_KEY": "", "SMTP_USERNAME": "", "SMTP_PASSWORD": ""}):
        result = email_client.send_email("secret.person@example.com", "Test", "<p>Hi</p>")
    assert result["provider"] == "mock"
    out = capsys.readouterr().out
    assert "secret.person@example.com" not in out
    assert "s***@example.com" in out


# ---------------------------------------------------------------------------
# P2 #7 & #8: ShareLink Privacy/Expiry, use_sonic_dna, Social Recompute Cooldown
# ---------------------------------------------------------------------------

def test_p2_share_link_privacy_and_expiry():
    with TestClient(main.app) as client:
        _, uid_a, _ = _register_user(client, "sl_inviter")
        _, uid_b, email_b = _register_user(client, "sl_invitee")
        snap_a = app_database.save_genome_snapshot(uid_a, {"genome_features": {"energy": 0.6}})
        snap_b = app_database.save_genome_snapshot(uid_b, {"genome_features": {"energy": 0.5}})

        # Expired share link cannot be completed
        expired = Share_link.generate_share_link(uid_a, snap_a, expiry_days=-1)
        assert Share_link.complete_share_link(expired["share_code"], uid_b, snap_b) is False

        # Valid completed share link omits invitee email
        fresh = Share_link.generate_share_link(uid_a, snap_a, expiry_days=7)
        assert Share_link.complete_share_link(fresh["share_code"], uid_b, snap_b) is True
        links = Share_link.get_user_share_links(uid_a, include_expired=True)
        matched = [lnk for lnk in links if lnk["share_code"] == fresh["share_code"]]
        assert len(matched) == 1
        assert matched[0]["invitee"] is not None
        assert "email" not in matched[0]["invitee"]
        assert email_b not in json.dumps(matched[0])


def test_p2_prompt_playlist_use_sonic_dna_false_skips_profile():
    with TestClient(main.app) as client:
        tok, uid = _create_anon_user(client, "NoDnaUser")
        _save_snapshot(client, tok, energy=0.9)

        with patch.object(nl_discovery, "_load_safe_profile_context", wraps=nl_discovery._load_safe_profile_context) as spy:
            res_false = client.post(
                "/playlists/generate-from-prompt",
                json={
                    "session_token": tok,
                    "mood": "calm",
                    "max_tracks": 4,
                    "save": False,
                    "use_sonic_dna": False,
                },
            )
            assert res_false.status_code == 200, res_false.text
            assert spy.call_count == 0
            assert res_false.json()["playlist"]["genome_snapshot_id"] is None

            res_true = client.post(
                "/playlists/generate-from-prompt",
                json={
                    "session_token": tok,
                    "mood": "calm",
                    "max_tracks": 4,
                    "save": False,
                    "use_sonic_dna": True,
                },
            )
            assert res_true.status_code == 200, res_true.text
            assert spy.call_count == 1
            assert res_true.json()["playlist"]["genome_snapshot_id"] is not None


def test_p2_social_neighbors_recompute_cooldown(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "social-admin-secret")
    monkeypatch.setenv("SONICDNA_SOCIAL_RECOMPUTE_COOLDOWN_SECONDS", "60")
    main._SOCIAL_RECOMPUTE_LAST_AT.clear()
    with TestClient(main.app) as client:
        tok, uid = _create_anon_user(client, "SocialUser")
        headers = {"Authorization": f"Bearer {tok}"}

        first = client.get(f"/social/neighbors/{uid}", params={"recompute": "true"}, headers=headers)
        assert first.status_code == 200, first.text

        second = client.get(f"/social/neighbors/{uid}", params={"recompute": "true"}, headers=headers)
        assert second.status_code == 429
        assert "retry-after" in {k.lower() for k in second.headers.keys()}

        # Admin token bypasses cooldown even when recompute=true
        admin_recompute = client.get(
            f"/social/neighbors/{uid}",
            params={"recompute": "true"},
            headers={"Authorization": f"Bearer {tok}", "X-Admin-Token": "social-admin-secret"},
        )
        assert admin_recompute.status_code == 200

        no_recompute = client.get(f"/social/neighbors/{uid}", headers=headers)
        assert no_recompute.status_code == 200


# ---------------------------------------------------------------------------
# P1 Performance: real_catalog.py Stat-Keyed Cache
# ---------------------------------------------------------------------------

def test_p1_real_catalog_stat_cache_and_invalidation(tmp_path: Path):
    cat_file = tmp_path / "mini_catalog.json"
    sample_track = {
        "track_id": "m11_t1",
        "track_name": "Cached Song",
        "artist_name": "Cache Artist",
        "source_id": "ia_test",
        "provenance": "internet_archive_verified_cc",
        "attribution": "Cache Artist (CC BY 4.0)",
        "license": "CC BY 4.0",
        "license_id": "CC-BY-4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "availability_state": "verified_playable",
        "audio_url": "https://archive.org/download/sample/song.mp3",
        "region": "global_english",
        "genre": "ambient",
        "language": "Instrumental",
        "dimensions": {dim: 0.5 for dim in real_catalog.CANONICAL_DIMENSIONS},
    }
    real_catalog.save_real_catalog([sample_track], catalog_path=cat_file)
    real_catalog.clear_real_catalog_cache(cat_file)

    with patch.object(real_catalog, "validate_real_catalog_record", wraps=real_catalog.validate_real_catalog_record) as val_spy:
        first = real_catalog.load_real_catalog(catalog_path=cat_file)
        assert val_spy.call_count == 1
        assert first["tracks"][0]["track_name"] == "Cached Song"

        # Mutate returned copy — must NOT corrupt cached copy
        first["tracks"][0]["track_name"] = "CORRUPTED"
        first["tracks"][0]["dimensions"]["energy"] = 0.99

        second = real_catalog.load_real_catalog(catalog_path=cat_file)
        assert val_spy.call_count == 1  # cache hit!
        assert second["tracks"][0]["track_name"] == "Cached Song"
        assert second["tracks"][0]["dimensions"]["energy"] == 0.5

        # save_real_catalog invalidates cache
        updated_track = {**sample_track, "track_name": "Updated Song"}
        real_catalog.save_real_catalog([updated_track], catalog_path=cat_file)
        val_spy.reset_mock()

        third = real_catalog.load_real_catalog(catalog_path=cat_file)
        assert val_spy.call_count == 1
        assert third["tracks"][0]["track_name"] == "Updated Song"


# ---------------------------------------------------------------------------
# In-Memory Per-IP Rate Limiter
# ---------------------------------------------------------------------------

def test_rate_limiter_auth_and_nl_endpoints(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SONICDNA_AUTH_RATE_LIMIT_RPM", "2")
    monkeypatch.setenv("SONICDNA_NL_RATE_LIMIT_RPM", "2")
    main._rate_limiter.reset()

    with TestClient(main.app) as client:
        for _ in range(2):
            r = client.post("/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
            assert r.status_code == 401
        blocked_auth = client.post("/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
        assert blocked_auth.status_code == 429
        assert int(blocked_auth.headers.get("retry-after", "0")) >= 1

        # Reset-request also independently limited per path
        for _ in range(2):
            assert client.post("/auth/reset-request", json={"email": "nobody@example.com"}).status_code == 200
        blocked_rst = client.post("/auth/reset-request", json={"email": "nobody@example.com"})
        assert blocked_rst.status_code == 429

        # NL recommendations limited too
        for _ in range(2):
            assert client.post("/recommendations/nl", json={"query": "chill"}).status_code == 401
        blocked_nl = client.post("/recommendations/nl", json={"query": "chill"})
        assert blocked_nl.status_code == 429
        assert int(blocked_nl.headers.get("retry-after", "0")) >= 1

    main._rate_limiter.reset()


def test_nl_track_with_sonicdna_compat_uri_can_be_added_to_playlist():
    """Tracks from NL discovery carry `spotify_uri='sonicdna:track:...'` compat metadata;
    they must be accepted on POST /playlists/{id}/tracks while real Spotify URIs remain blocked.
    """
    with TestClient(main.app) as client:
        tok, _uid = _create_anon_user(client, "PlaylistAddUser")
        nl = client.post(
            "/recommendations/nl",
            json={"session_token": tok, "query": "warm electronic ambient focus", "limit": 2},
        )
        assert nl.status_code == 200, nl.text
        tracks = nl.json().get("tracks") or []
        assert tracks, "Expected verified real catalog tracks from /recommendations/nl"
        rec_track = tracks[0]
        assert str(rec_track.get("spotify_uri") or "").startswith("sonicdna:track:")

        created = client.post(
            "/playlists",
            json={"session_token": tok, "playlist_name": "NL Mix", "tracks": []},
        )
        assert created.status_code == 200, created.text
        pid = created.json()["playlist"]["id"]

        added = client.post(
            f"/playlists/{pid}/tracks",
            json={"session_token": tok, "track": rec_track},
        )
        assert added.status_code == 200, added.text
        assert len(added.json()["playlist"]["tracks"]) == 1

        spoofed = dict(rec_track)
        spoofed["spotify_uri"] = "spotify:track:1234567890"
        blocked = client.post(
            f"/playlists/{pid}/tracks",
            json={"session_token": tok, "track": spoofed},
        )
        assert blocked.status_code == 400
