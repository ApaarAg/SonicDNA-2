import uuid
import pytest
from fastapi.testclient import TestClient

import app_database
import main


def test_production_db_fail_closed(monkeypatch):
    monkeypatch.setenv("SONICDNA_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_DATABASE_URL", raising=False)
    monkeypatch.delenv("SONICDNA_ALLOW_SQLITE_PERSISTENCE", raising=False)

    with pytest.raises(RuntimeError, match="PostgreSQL DATABASE_URL"):
        app_database.resolve_database_url()

    monkeypatch.setenv("DATABASE_URL", "sqlite:///./should_fail_in_prod.db")
    with pytest.raises(RuntimeError, match="PostgreSQL DATABASE_URL"):
        app_database.resolve_database_url()

    monkeypatch.delenv("SESSION_TOKEN_SECRET", raising=False)
    report = main.validate_deployment_environment()
    assert report["production"] is True
    assert len(report["errors"]) > 0


def _create_session(client: TestClient) -> tuple[str, str]:
    sess_res = client.post("/user/session", json={})
    assert sess_res.status_code == 200
    token = sess_res.json()["session_token"]
    me_res = client.get("/auth/me", params={"session_token": token})
    assert me_res.status_code == 200
    return token, me_res.json()["user_id"]


def test_idor_private_endpoints_require_valid_session_token(monkeypatch):
    with TestClient(main.app) as client:
        # Create a victim user
        _, victim_uid = _create_session(client)

        # Private endpoints must reject missing/invalid session_token with 401
        private_calls = [
            ("POST", "/user/save_snapshot", {"result": {"genome_features": {"energy": 0.5}}}),
            ("POST", "/user/timeline", {}),
            ("POST", "/user/drift", {}),
            ("POST", "/share/create", {"genome_data": {"archetype": "Test"}}),
            ("POST", "/share/my", {}),
            ("POST", "/playlist/session/0", {"count": 10}),
            ("GET", f"/api/evolution/{victim_uid}", None),
            ("GET", f"/recommendations/{victim_uid}", None),
            ("POST", "/recommendations/playlist", {"name": "QA Playlist", "track_uris": []}),
            ("POST", "/leaderboard/user/location", {"city": "Tokyo", "country": "Japan"}),
            ("POST", "/user/update_email", {"email": "attacker@example.com"}),
            ("POST", "/recommendations/generate", {"user_id": victim_uid, "mood": "chill"}),
            ("DELETE", f"/recommendations/cache/{victim_uid}", None),
        ]

        for method, path, body in private_calls:
            if method == "GET":
                resp = client.get(path)
            elif method == "DELETE":
                resp = client.delete(path)
            else:
                resp = client.post(path, json=body)
            assert resp.status_code == 401, f"{method} {path} expected 401, got {resp.status_code}: {resp.text}"

        # /user/session with victim user_id and no session_token must create a brand-new user
        spoof_res = client.post("/user/session", json={"user_id": victim_uid})
        assert spoof_res.status_code == 200
        spoof_token = spoof_res.json()["session_token"]
        spoof_me = client.get("/auth/me", params={"session_token": spoof_token})
        assert spoof_me.status_code == 200
        assert spoof_me.json()["user_id"] != victim_uid

        # Admin & debug endpoints must return 401 when SONICDNA_ADMIN_TOKEN is set and header is missing
        monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "super-secret-admin-token")
        assert client.get("/admin/health").status_code == 401
        assert client.post("/admin/process_email_queue").status_code == 401
        assert client.get("/api/debug/verify-genome").status_code == 401

        # With valid X-Admin-Token header, admin/debug endpoints pass auth (not 401)
        headers = {"X-Admin-Token": "super-secret-admin-token"}
        assert client.get("/admin/health", headers=headers).status_code in (200, 403)
        assert client.post("/admin/process_email_queue", headers=headers).status_code == 200
        assert client.get("/api/debug/verify-genome", headers=headers).status_code == 200


def test_email_password_auth_flow():
    email = f"qa_{uuid.uuid4().hex[:10]}@example.com"
    password_1 = "InitialPass123!"
    password_2 = "RotatedPass456!"

    with TestClient(main.app) as client:
        reg_res = client.post(
            "/auth/register",
            json={"email": email, "password": password_1, "display_name": "QA Listener"},
        )
        assert reg_res.status_code == 200
        reg_data = reg_res.json()
        assert reg_data["registered"] is True
        assert reg_data["session_token"]

        login_res = client.post("/auth/login", json={"email": email, "password": password_1})
        assert login_res.status_code == 200
        assert login_res.json()["logged_in"] is True

        dup_res = client.post(
            "/auth/register",
            json={"email": email, "password": password_1, "display_name": "QA Listener"},
        )
        assert dup_res.status_code == 409

        reset_req_res = client.post("/auth/reset-request", json={"email": email})
        assert reset_req_res.status_code == 200
        dev_token = reset_req_res.json().get("dev_token")
        assert dev_token

        reset_res = client.post(
            "/auth/reset",
            json={"token": dev_token, "new_password": password_2},
        )
        assert reset_res.status_code == 200
        assert reset_res.json()["password_reset"] is True

        old_login = client.post("/auth/login", json={"email": email, "password": password_1})
        assert old_login.status_code == 401

        new_login = client.post("/auth/login", json={"email": email, "password": password_2})
        assert new_login.status_code == 200
        assert new_login.json()["logged_in"] is True


def test_api_evolution_baseline_quiz_user():
    with TestClient(main.app) as client:
        token, uid = _create_session(client)

        save_res = client.post(
            "/user/save_snapshot",
            json={
                "session_token": token,
                "region": "global_english",
                "result": {
                    "archetype": {"name": "The Midnight Drifter", "id": 0},
                    "cluster_id": 0,
                    "genome_features": {
                        "danceability": 0.72,
                        "energy": 0.65,
                        "valence": 0.55,
                        "acousticness": 0.25,
                        "instrumentalness": 0.15,
                        "speechiness": 0.05,
                        "tempo": 118.0,
                    },
                },
            },
        )
        assert save_res.status_code == 200

        evo_res = client.get(f"/api/evolution/{uid}", params={"session_token": token})
        assert evo_res.status_code == 200
        evo_data = evo_res.json()
        assert isinstance(evo_data, dict)


def test_atlas_countries_returns_valid_nodes():
    with TestClient(main.app) as client:
        res = client.get("/atlas/countries")
        assert res.status_code == 200
        data = res.json()
        assert isinstance(data, dict)
        countries = data.get("countries")
        assert isinstance(countries, list)
        assert len(countries) > 0
        first = countries[0]
        assert "country_code" in first
        assert "country_name" in first
        assert "influence_score" in first


def test_share_analytics_global_returns_200():
    with TestClient(main.app) as client:
        res = client.get("/share/analytics/global")
        assert res.status_code == 200
        data = res.json()
        assert isinstance(data, dict)


def test_uuid_str_support_across_routers():
    with TestClient(main.app) as client:
        token, uid = _create_session(client)

        client.post(
            "/user/save_snapshot",
            json={
                "session_token": token,
                "region": "global_english",
                "result": {
                    "archetype": {"name": "Neon Dreamer", "id": 1},
                    "cluster_id": 1,
                    "genome_features": {
                        "danceability": 0.8,
                        "energy": 0.75,
                        "valence": 0.6,
                        "acousticness": 0.2,
                        "instrumentalness": 0.1,
                        "speechiness": 0.05,
                        "tempo": 122.0,
                    },
                },
            },
        )

        client.post("/leaderboard/recalculate")

        headers = {"Authorization": f"Bearer {token}"}
        for path in [
            f"/evolution/history/{uid}",
            f"/identity/{uid}",
            f"/social/neighbors/{uid}",
            f"/leaderboard/me?user_id={uid}",
            f"/share-manager/my-links?user_id={uid}",
        ]:
            res = client.get(path, headers=headers)
            if path in (f"/identity/{uid}", f"/leaderboard/me?user_id={uid}"):
                assert res.status_code in (200, 404), f"GET {path} returned {res.status_code}: {res.text}"
            else:
                assert res.status_code == 200, f"GET {path} returned {res.status_code}: {res.text}"


def test_recommendations_and_flow_playlist_session_returns_at_least_10_tracks():
    with TestClient(main.app) as client:
        token, uid = _create_session(client)

        save_res = client.post(
            "/user/save_snapshot",
            json={
                "session_token": token,
                "region": "global_english",
                "result": {
                    "archetype": {"name": "The Midnight Drifter", "id": 0},
                    "cluster_id": 0,
                    "genome_features": {
                        "danceability": 0.7,
                        "energy": 0.6,
                        "valence": 0.5,
                        "acousticness": 0.3,
                        "instrumentalness": 0.1,
                        "speechiness": 0.05,
                        "tempo": 115.0,
                    },
                },
            },
        )
        assert save_res.status_code == 200

        rec_res = client.post(
            "/recommendations/generate",
            json={
                "user_id": uid,
                "session_token": token,
                "mood": "focus",
                "intent": "discovery",
                "use_cache": False,
            },
        )
        assert rec_res.status_code == 200
        assert len(rec_res.json().get("tracks", [])) > 0

        pl_res = client.post(
            "/playlist/session/0",
            json={"session_token": token, "count": 15, "region": "global_english"},
        )
        assert pl_res.status_code == 200
        tracks = pl_res.json().get("tracks", [])
        assert len(tracks) >= 10, f"Expected >= 10 tracks, got {len(tracks)}"


def test_seasonal_playlist_preserves_archetype_id_zero():
    with TestClient(main.app) as client:
        sess = client.post("/user/session", json={}).json()
        token = sess["session_token"]

        save_res = client.post(
            "/user/save_snapshot",
            json={
                "session_token": token,
                "region": "global_english",
                "result": {
                    "archetype": {"name": "The Midnight Drifter", "id": 0},
                    "cluster_id": 0,
                    "genome_features": {
                        "danceability": 0.65,
                        "energy": 0.55,
                        "valence": 0.45,
                        "acousticness": 0.35,
                        "instrumentalness": 0.2,
                        "speechiness": 0.04,
                        "tempo": 110.0,
                    },
                },
            },
        )
        assert save_res.status_code == 200

        seasonal_res = client.post(
            "/playlist/seasonal",
            json={"session_token": token},
        )
        assert seasonal_res.status_code == 200
        data = seasonal_res.json()
        assert data.get("cluster_id") == 0
