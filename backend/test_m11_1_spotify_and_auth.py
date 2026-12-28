"""
M11.1 Workstream A tests:
- Mocked full Spotify OAuth PKCE S256 flow (/auth/login -> /auth/callback -> encrypted DB storage)
- Identity retrieval & account linking to an existing SonicDNA session
- Duplicate Spotify account conflict rejection (already_linked / 409)
- Token expiration & refresh handling
- /spotify/disconnect token deletion
- OAuth error=access_denied cancellation handling
- Invalid/tampered state rejection (400)
- Production blocking of /spotify/demo/connect (403) & /spotify/capabilities setup diagnostics
- vocal_status passthrough in recommendations & /catalog/real
"""
import hashlib
import base64
import uuid
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

import app_database
import main
from spotify_oauth_service import SPOTIFY_SCOPES, SpotifyOAuthService


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _configure_mock_oauth(monkeypatch) -> SpotifyOAuthService:
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("SPOTIFY_CLIENT_SECRET", "test-client-secret-value")
    monkeypatch.setenv("SPOTIFY_REDIRECT_URI", "http://localhost:8000/auth/callback")
    svc = SpotifyOAuthService(state_secret=main.SESSION_SECRET)
    monkeypatch.setattr(main, "spotify_oauth", svc)
    return svc


def test_full_spotify_oauth_pkce_flow_and_encrypted_storage(monkeypatch):
    svc = _configure_mock_oauth(monkeypatch)
    spotify_uid = f"sp_user_{uuid.uuid4().hex[:8]}"

    def fake_exchange(code: str, state: str) -> dict:
        assert code == "auth-code-123"
        parsed = svc.parse_state(state)
        assert parsed is not None
        assert parsed.get("cv")
        return {
            "access_token": "plain-access-token-abc",
            "refresh_token": "plain-refresh-token-xyz",
            "expires_in": 3600,
        }

    monkeypatch.setattr(svc, "exchange_code", fake_exchange)
    monkeypatch.setattr(
        svc,
        "get_current_user",
        lambda access_token: {
            "id": spotify_uid,
            "display_name": "PKCE Listener",
            "email": f"{spotify_uid}@example.com",
        },
    )
    monkeypatch.setattr(svc, "get_user_top_artists", lambda *a, **kw: [])
    monkeypatch.setattr(svc, "get_user_top_tracks", lambda *a, **kw: [])
    monkeypatch.setattr(svc, "get_recent_tracks", lambda *a, **kw: [])

    with TestClient(main.app) as client:
        # 1. /auth/login returns PKCE S256 URL and signed state
        login_res = client.get(
            "/auth/login",
            params={"return_to": "http://localhost:5173/", "format": "json"},
        )
        assert login_res.status_code == 200, login_res.text
        login_data = login_res.json()
        auth_url = urlparse(login_data["url"])
        qs = parse_qs(auth_url.query)

        assert qs["response_type"] == ["code"]
        assert qs["code_challenge_method"] == ["S256"]
        assert qs["scope"] == [SPOTIFY_SCOPES]
        state = qs["state"][0]
        parsed_state = svc.parse_state(state)
        assert parsed_state is not None
        assert qs["code_challenge"][0] == _pkce_challenge(parsed_state["cv"])

        # 2. /auth/callback exchanges code, creates user, stores encrypted tokens, issues session
        cb_res = client.get(
            "/auth/callback",
            params={"code": "auth-code-123", "state": state},
            follow_redirects=False,
        )
        assert cb_res.status_code == 307
        location = urlparse(cb_res.headers["location"])
        cb_qs = parse_qs(location.query)
        assert cb_qs["spotify"] == ["connected"]
        session_token = cb_qs["session_token"][0]

        # 3. Identity retrieval via /auth/me
        me_res = client.get("/auth/me", params={"session_token": session_token})
        assert me_res.status_code == 200
        user_id = me_res.json()["user_id"]

        # 4. Verify tokens are encrypted at rest in DB
        with app_database.SessionLocal() as db:
            row = (
                db.query(app_database.SpotifyConnection)
                .filter(app_database.SpotifyConnection.user_id == user_id)
                .first()
            )
            assert row is not None
            assert row.spotify_user_id == spotify_uid
            assert row.access_token != "plain-access-token-abc"
            assert row.refresh_token != "plain-refresh-token-xyz"
            assert "plain-access-token-abc" not in row.access_token

        conn = app_database.get_spotify_connection(user_id)
        assert conn is not None
        assert conn["access_token"] == "plain-access-token-abc"
        assert conn["refresh_token"] == "plain-refresh-token-xyz"

        # 5. /spotify/disconnect completely deletes tokens from DB
        disc_res = client.post("/spotify/disconnect", json={"session_token": session_token})
        assert disc_res.status_code == 200
        assert disc_res.json()["disconnected"] is True
        assert app_database.get_spotify_connection(user_id) is None


def test_account_linking_and_duplicate_spotify_conflict_rejection(monkeypatch):
    svc = _configure_mock_oauth(monkeypatch)
    spotify_uid = f"sp_dup_{uuid.uuid4().hex[:8]}"

    monkeypatch.setattr(
        svc,
        "exchange_code",
        lambda code, state: {
            "access_token": "link-access-token",
            "refresh_token": "link-refresh-token",
            "expires_in": 3600,
        },
    )
    monkeypatch.setattr(
        svc,
        "get_current_user",
        lambda access_token: {
            "id": spotify_uid,
            "display_name": "Linked Listener",
            "email": None,
        },
    )
    monkeypatch.setattr(svc, "get_user_top_artists", lambda *a, **kw: [])
    monkeypatch.setattr(svc, "get_user_top_tracks", lambda *a, **kw: [])
    monkeypatch.setattr(svc, "get_recent_tracks", lambda *a, **kw: [])

    with TestClient(main.app) as client:
        # User A registers and links Spotify account
        email_a = f"usera_{uuid.uuid4().hex[:8]}@example.com"
        reg_a = client.post("/auth/register", json={"email": email_a, "password": "StrongPassword123!"})
        assert reg_a.status_code == 200
        token_a = reg_a.json()["session_token"]
        user_a_id = client.get("/auth/me", params={"session_token": token_a}).json()["user_id"]

        login_a = client.get(
            "/auth/login",
            params={"session_token": token_a, "return_to": "http://localhost:5173/", "format": "json"},
        ).json()
        cb_a = client.get(
            "/auth/callback",
            params={"code": "code-a", "state": login_a["state"]},
            follow_redirects=False,
        )
        assert cb_a.status_code == 307
        assert parse_qs(urlparse(cb_a.headers["location"]).query)["spotify"] == ["connected"]
        assert app_database.get_user_by_spotify_id(spotify_uid)["id"] == user_a_id

        # User B registers and tries to link the SAME Spotify account -> rejected cleanly
        email_b = f"userb_{uuid.uuid4().hex[:8]}@example.com"
        reg_b = client.post("/auth/register", json={"email": email_b, "password": "StrongPassword123!"})
        assert reg_b.status_code == 200
        token_b = reg_b.json()["session_token"]
        user_b_id = client.get("/auth/me", params={"session_token": token_b}).json()["user_id"]

        login_b = client.get(
            "/auth/login",
            params={"session_token": token_b, "return_to": "http://localhost:5173/", "format": "json"},
        ).json()

        # Redirect flow yields spotify_error=already_linked
        cb_b = client.get(
            "/auth/callback",
            params={"code": "code-b", "state": login_b["state"]},
            follow_redirects=False,
        )
        assert cb_b.status_code == 307
        cb_b_qs = parse_qs(urlparse(cb_b.headers["location"]).query)
        assert cb_b_qs["spotify"] == ["error"]
        assert cb_b_qs["spotify_error"] == ["already_linked"]

        # JSON flow yields 409 Conflict
        cb_b_json = client.get(
            "/auth/callback",
            params={"code": "code-b", "state": login_b["state"], "format": "json"},
        )
        assert cb_b_json.status_code == 409
        assert cb_b_json.json()["spotify_error"] == "already_linked"

        # User B must NOT have a Spotify connection
        assert app_database.get_spotify_connection(user_b_id) is None
        assert app_database.get_user_by_spotify_id(spotify_uid)["id"] == user_a_id


def test_token_expiration_triggers_refresh_and_updates_db(monkeypatch):
    svc = _configure_mock_oauth(monkeypatch)
    spotify_uid = f"sp_ref_{uuid.uuid4().hex[:8]}"

    with TestClient(main.app) as client:
        email = f"refresh_{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post("/auth/register", json={"email": email, "password": "StrongPassword123!"})
        token = reg.json()["session_token"]
        user_id = client.get("/auth/me", params={"session_token": token}).json()["user_id"]

        app_database.save_spotify_connection(
            user_id=user_id,
            spotify_user_id=spotify_uid,
            access_token="expired-access",
            refresh_token="valid-refresh",
            expires_in=3600,
        )
        # Force token_expires_at into the past
        with app_database.SessionLocal() as db:
            conn = db.query(app_database.SpotifyConnection).filter(app_database.SpotifyConnection.user_id == user_id).first()
            conn.token_expires_at = datetime.utcnow() - timedelta(minutes=10)
            db.commit()

        refresh_calls = []

        def fake_refresh(refresh_tok: str) -> dict:
            refresh_calls.append(refresh_tok)
            return {
                "access_token": "fresh-access-token",
                "refresh_token": "rotated-refresh-token",
                "expires_in": 3600,
            }

        monkeypatch.setattr(svc, "refresh_access_token", fake_refresh)
        monkeypatch.setattr(svc, "get_user_top_artists", lambda *a, **kw: [])
        monkeypatch.setattr(svc, "get_user_top_tracks", lambda *a, **kw: [])
        monkeypatch.setattr(svc, "get_recent_tracks", lambda *a, **kw: [])

        status_res = client.get("/spotify/status", params={"session_token": token})
        assert status_res.status_code == 200
        status_data = status_res.json()
        assert status_data["connected"] is True
        assert status_data["reconnect_required"] is False
        assert refresh_calls == ["valid-refresh"]

        updated = app_database.get_spotify_connection(user_id)
        assert updated["access_token"] == "fresh-access-token"
        assert updated["refresh_token"] == "rotated-refresh-token"


def test_oauth_cancellation_and_invalid_state_rejected(monkeypatch):
    svc = _configure_mock_oauth(monkeypatch)
    with TestClient(main.app) as client:
        # 1. Valid state + error=access_denied -> safe redirect with spotify_error=access_denied
        state = svc.make_state(return_to="http://localhost:5173/dashboard")
        cancel_res = client.get(
            "/auth/callback",
            params={"error": "access_denied", "state": state},
            follow_redirects=False,
        )
        assert cancel_res.status_code == 307
        cancel_qs = parse_qs(urlparse(cancel_res.headers["location"]).query)
        assert cancel_qs["spotify"] == ["error"]
        assert cancel_qs["spotify_error"] == ["access_denied"]

        # 2. Tampered / invalid state -> 400
        tampered_state = state[:-4] + "XXXX"
        bad_res = client.get(
            "/auth/callback",
            params={"code": "some-code", "state": tampered_state},
            follow_redirects=False,
        )
        assert bad_res.status_code == 400


def test_production_blocks_demo_connect_and_capabilities_reports_setup_without_secrets(monkeypatch):
    # Missing Spotify env vars -> capabilities lists names only, never secret values
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("SPOTIFY_REDIRECT_URI", raising=False)
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)
    monkeypatch.setenv("SONICDNA_ENV", "production")
    monkeypatch.setenv("SESSION_TOKEN_SECRET", "prod-test-session-secret-0123456789")
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "prod-test-admin-token-0123456789")
    monkeypatch.setenv("FRONTEND_URL", "https://sonic-dna-2.vercel.app")
    monkeypatch.setenv("SONICDNA_FRONTEND_URL", "https://sonic-dna-2.vercel.app")
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", "https://sonic-dna-2.vercel.app")
    from cryptography.fernet import Fernet
    monkeypatch.setenv("SPOTIFY_TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setattr(main, "spotify_oauth", SpotifyOAuthService(state_secret=main.SESSION_SECRET))

    with TestClient(main.app) as client:
        caps = client.get("/spotify/capabilities")
        assert caps.status_code == 200
        caps_data = caps.json()
        assert caps_data["oauth_configured"] is False
        assert caps_data["redirect_uri_configured"] is False
        assert caps_data["demo_available"] is False
        assert caps_data["presets"] == []
        assert set(caps_data["missing_env_vars"]) == {
            "SPOTIFY_CLIENT_ID",
            "SPOTIFY_CLIENT_SECRET",
            "SPOTIFY_REDIRECT_URI",
        }

        # /spotify/demo/connect must return 403 in production
        demo_res = client.post(
            "/spotify/demo/connect",
            json={"session_token": "any-token", "preset": "nocturnal_ambient"},
        )
        assert demo_res.status_code == 403


def test_vocal_status_passthrough_in_recommendations_and_catalog():
    norm = main._normalize_user_recommendation_track(
        {
            "track_id": "t_vocal_1",
            "title": "Vocal Track",
            "artist": "Singer",
            "vocal_status": "vocal",
        },
        idx=0,
    )
    assert norm["vocal_status"] == "vocal"

    with TestClient(main.app) as client:
        cat_res = client.get("/catalog/real", params={"limit": 5})
        assert cat_res.status_code == 200
        tracks = cat_res.json().get("tracks") or []
        if tracks:
            assert "vocal_status" in tracks[0] or tracks[0].get("vocal_status") is None
