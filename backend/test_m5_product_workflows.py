import uuid
from fastapi.testclient import TestClient

import main
from app_database import get_or_create_user


def test_workflow_1_register_login_reset_logout_and_auth_guards():
    email = f"wf1_{uuid.uuid4().hex[:10]}@example.com"
    pw_1 = "FirstPass123!"
    pw_2 = "SecondPass456!"

    with TestClient(main.app) as client:
        # Start anonymous session
        sess = client.post("/user/session", json={})
        assert sess.status_code == 200
        anon_token = sess.json()["session_token"]

        # Elevate anonymous session via /auth/register
        reg = client.post(
            "/auth/register",
            json={
                "email": email,
                "password": pw_1,
                "display_name": "Wave2 Listener",
                "session_token": anon_token,
            },
        )
        assert reg.status_code == 200
        reg_data = reg.json()
        assert reg_data["registered"] is True
        reg_token = reg_data["session_token"]

        assert reg_data["email"] == email

        # /auth/me reflects registered display_name and non-anonymous state
        me = client.get("/auth/me", params={"session_token": reg_token})
        assert me.status_code == 200
        me_data = me.json()
        assert me_data["display_name"] == "Wave2 Listener"
        assert me_data["is_anonymous"] is False
        assert me_data["has_password"] is True

        # Logout
        logout = client.post("/auth/logout")
        assert logout.status_code == 200
        assert logout.json()["logged_out"] is True

        # Wrong password -> 401
        bad_login = client.post("/auth/login", json={"email": email, "password": "WrongPassword!"})
        assert bad_login.status_code == 401

        # Right password -> 200 and new session_token
        good_login = client.post("/auth/login", json={"email": email, "password": pw_1})
        assert good_login.status_code == 200
        assert good_login.json()["logged_in"] is True
        assert good_login.json()["session_token"]

        # Reset request: invalid email -> 400
        bad_reset_req = client.post("/auth/reset-request", json={"email": "not-an-email"})
        assert bad_reset_req.status_code == 400

        # Reset request: valid email -> 200 + dev_token
        reset_req = client.post("/auth/reset-request", json={"email": email})
        assert reset_req.status_code == 200
        dev_token = reset_req.json().get("dev_token")
        assert dev_token

        # Complete reset -> 200
        reset_res = client.post("/auth/reset", json={"token": dev_token, "new_password": pw_2})
        assert reset_res.status_code == 200
        assert reset_res.json()["password_reset"] is True

        # Token reuse must be rejected -> 400
        reuse_res = client.post("/auth/reset", json={"token": dev_token, "new_password": "ThirdPass789!"})
        assert reuse_res.status_code == 400

        # New password works on login; old password fails
        assert client.post("/auth/login", json={"email": email, "password": pw_1}).status_code == 401
        assert client.post("/auth/login", json={"email": email, "password": pw_2}).status_code == 200

        # Passwordless existing user (legacy/OAuth account with password_hash=None)
        legacy_email = f"legacy_{uuid.uuid4().hex[:10]}@example.com"
        get_or_create_user(legacy_email, "Legacy OAuth User")

        # Unauthenticated registration attempt with legacy email -> 409 Conflict
        takeover_unauth = client.post(
            "/auth/register",
            json={"email": legacy_email, "password": pw_1, "display_name": "Attacker"},
        )
        assert takeover_unauth.status_code == 409

        # Foreign-session registration attempt with legacy email -> 409 Conflict
        foreign_sess = client.post("/user/session", json={}).json()["session_token"]
        takeover_foreign = client.post(
            "/auth/register",
            json={
                "email": legacy_email,
                "password": pw_1,
                "display_name": "Foreign",
                "session_token": foreign_sess,
            },
        )
        assert takeover_foreign.status_code == 409


def test_workflow_2_and_6_demo_mode_analysis_and_sonic_dna_persistence():
    with TestClient(main.app) as client:
        # Capabilities report
        caps = client.get("/spotify/capabilities")
        assert caps.status_code == 200
        caps_data = caps.json()
        assert "oauth_configured" in caps_data
        assert caps_data["demo_available"] is True
        preset_ids = {p["id"] for p in caps_data["presets"]}
        assert "nocturnal_ambient" in preset_ids
        assert "high_voltage" in preset_ids

        # Create authenticated user
        sess = client.post("/user/session", json={}).json()
        token = sess["session_token"]
        uid = client.get("/auth/me", params={"session_token": token}).json()["user_id"]

        # Connect demo presets and verify demo_mode & non-live labeling
        for preset in ("nocturnal_ambient", "high_voltage"):
            demo_res = client.post(
                "/spotify/demo/connect",
                json={"session_token": token, "preset": preset},
            )
            assert demo_res.status_code == 200
            demo_data = demo_res.json()
            assert demo_data["connected"] is True
            assert demo_data["connection_mode"] == "demo"
            assert demo_data["demo_mode"] is True
            assert demo_data["auth_status"] == "demo_connected"
            assert len(demo_data["top_tracks"]) > 0

        # Guardrails for demo users
        save_track = client.post(
            "/spotify/save_track",
            json={"session_token": token, "track_id": "demo-track-1"},
        )
        assert save_track.status_code == 400

        export_pl = client.post(
            "/recommendations/playlist",
            json={
                "session_token": token,
                "user_id": uid,
                "name": "Demo Export Test",
                "track_uris": ["spotify:track:demo1"],
            },
        )
        assert export_pl.status_code == 200
        export_data = export_pl.json()
        assert export_data["success"] is False
        assert export_data["demo_mode"] is True

        # Disconnect demo mode so quiz snapshot preserves exact archetype_id=0 without Spotify blend
        disc_res = client.post("/spotify/disconnect", json={"session_token": token})
        assert disc_res.status_code == 200
        assert disc_res.json()["disconnected"] is True

        # Quiz analysis + save_snapshot with region="japanese" and archetype_id=0
        analyze_res = client.post("/analyze", json={"answers": [3, 4, 3, 4, 3, 4, 3, 4]})
        assert analyze_res.status_code == 200
        analyzed = analyze_res.json()
        assert "genome_features" in analyzed
        features = dict(analyzed["genome_features"])
        if float(features.get("tempo", 0)) <= 1.0:
            features["tempo"] = 118.0

        assert analyzed["cluster_id"] == 0
        save_res = client.post(
            "/user/save_snapshot",
            json={
                "session_token": token,
                "region": "japanese",
                "result": {
                    "archetype": analyzed["archetype"],
                    "cluster_id": analyzed["cluster_id"],
                    "genome_features": features,
                },
            },
        )
        assert save_res.status_code == 200

        # Verify persisted profile & archetype_id == 0 (not coerced to truthy fallback)
        me_after = client.get("/auth/me", params={"session_token": token}).json()
        assert me_after["snapshot_count"] >= 1
        assert me_after["spotify_mode"] == "none"

        timeline_res = client.post("/user/timeline", json={"session_token": token})
        assert timeline_res.status_code == 200
        timeline = timeline_res.json().get("snapshots", [])
        assert len(timeline) >= 1
        assert timeline[0].get("archetype_id") == 0

        evo = client.get(f"/evolution/history/{uid}", params={"session_token": token})
        assert evo.status_code == 200
        snapshots = evo.json().get("snapshots", [])
        assert len(snapshots) >= 1


def test_workflow_3_4_5_recommendations_playlists_and_returning_user():
    email = f"wf345_{uuid.uuid4().hex[:10]}@example.com"
    password = "WorkflowPass123!"

    with TestClient(main.app) as client:
        # Register + save Japanese archetype 0 snapshot
        reg = client.post(
            "/auth/register",
            json={"email": email, "password": password, "display_name": "Returning Listener"},
        )
        assert reg.status_code == 200
        token = reg.json()["session_token"]
        uid = client.get("/auth/me", params={"session_token": token}).json()["user_id"]

        snap_res = client.post(
            "/user/save_snapshot",
            json={
                "session_token": token,
                "region": "japanese",
                "result": {
                    "archetype": {"name": "The Midnight Drifter", "id": 0},
                    "cluster_id": 0,
                    "genome_features": {
                        "danceability": 0.68,
                        "energy": 0.55,
                        "valence": 0.48,
                        "acousticness": 0.35,
                        "instrumentalness": 0.22,
                        "speechiness": 0.05,
                        "tempo": 114.0,
                    },
                },
            },
        )
        assert snap_res.status_code == 200

        # Workflow 3: Generate recommendations with mood, intent, and dislikes
        rec_res = client.post(
            "/recommendations/generate",
            json={
                "user_id": uid,
                "session_token": token,
                "mood": "calm",
                "intent": "discovery",
                "discovery_ratio": 0.7,
                "exploration_ratio": 0.15,
                "disliked_tracks": ["Midnight Rain"],
                "disliked_artists": ["Banned Artist"],
                "use_cache": False,
            },
        )
        assert rec_res.status_code == 200
        rec_data = rec_res.json()
        assert rec_data["region"] == "japanese"
        tracks = rec_data["tracks"]
        assert len(tracks) >= 5

        bpms = {t["bpm"] for t in tracks if t.get("bpm") is not None}
        assert len(bpms) >= 2, f"Expected varied BPMs across tracks, got {bpms}"

        for t in tracks:
            assert t["bpm"] is not None and t["bpm"] > 0
            assert t["match_score"] is not None and 0 <= t["match_score"] <= 100
            assert isinstance(t["reason"], str) and len(t["reason"].strip()) > 0
            assert t["track_name"].lower() != "midnight rain"
            assert "banned artist" not in t["artist_name"].lower()
            preview = t.get("preview_url") or ""
            if preview.startswith("/audio/"):
                audio_resp = client.get(preview)
                assert audio_resp.status_code == 200, f"Preview {preview} returned {audio_resp.status_code}"
            elif preview:
                assert preview.startswith("http")

        # Workflow 4: Generate playlists persisted with genome_snapshot_id
        pl_sess = client.post(
            "/playlist/session/0",
            params={"playlist_size": 12},
            json={"session_token": token, "session_type": "focus"},
        )
        assert pl_sess.status_code == 200
        assert len(pl_sess.json()["tracks"]) == 12

        pl_disc = client.post(
            "/playlist/discovery",
            json={"session_token": token},
        )
        assert pl_disc.status_code == 200
        assert len(pl_disc.json()["tracks"]) >= 10

        # Negative auth checks (unauthenticated and cross-user)
        assert client.get("/playlist/my").status_code == 401
        other_sess = client.post("/user/session", json={}).json()
        other_token = other_sess["session_token"]
        cross_rec = client.post(
            "/recommendations/generate",
            json={"user_id": uid, "session_token": other_token, "use_cache": False},
        )
        assert cross_rec.status_code in (401, 403)

    # Workflow 5: Returning user with fresh TestClient + fresh /auth/login
    with TestClient(main.app) as fresh_client:
        login = fresh_client.post("/auth/login", json={"email": email, "password": password})
        assert login.status_code == 200
        new_token = login.json()["session_token"]

        me = fresh_client.get("/auth/me", params={"session_token": new_token})
        assert me.status_code == 200
        assert me.json()["user_id"] == uid
        assert me.json()["snapshot_count"] >= 1

        recs_get = fresh_client.get(f"/recommendations/{uid}", params={"session_token": new_token})
        assert recs_get.status_code == 200

        my_pl = fresh_client.get("/playlist/my", params={"session_token": new_token})
        assert my_pl.status_code == 200
        my_pl_data = my_pl.json()
        assert my_pl_data["count"] >= 2
        assert any(p.get("genome_snapshot_id") for p in my_pl_data["playlists"])
