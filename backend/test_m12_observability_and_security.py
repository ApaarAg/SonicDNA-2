import json
import logging
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

import app_database
import main


def _set_valid_prod_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SONICDNA_ENV", "production")
    monkeypatch.setenv("SESSION_TOKEN_SECRET", "s" * 48)
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "a" * 32)
    monkeypatch.setenv("SPOTIFY_TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setenv("FRONTEND_URL", "https://app.sonicdna.example.com")
    monkeypatch.delenv("SONICDNA_FRONTEND_URL", raising=False)
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", "https://app.sonicdna.example.com")
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_REDIRECT_URI", raising=False)


def test_request_id_generation_preservation_and_structured_log_redaction(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.INFO, logger="sonicdna.http")
    with TestClient(main.app) as client:
        # 1. Missing X-Request-ID -> generated uuid4 hex
        res_auto = client.get("/health")
        assert res_auto.status_code == 200
        auto_id = res_auto.headers.get("X-Request-ID")
        assert auto_id is not None
        assert len(auto_id) == 32
        int(auto_id, 16)

        # 2. Valid X-Request-ID -> preserved
        custom_id = "req-abc_123.xyz"
        res_custom = client.get("/health", headers={"X-Request-ID": custom_id})
        assert res_custom.status_code == 200
        assert res_custom.headers.get("X-Request-ID") == custom_id

        # 3. Malicious / invalid X-Request-ID -> replaced with fresh uuid4 hex
        res_bad = client.get("/health", headers={"X-Request-ID": "bad\nid with spaces!!"})
        assert res_bad.status_code == 200
        bad_id = res_bad.headers.get("X-Request-ID")
        assert bad_id is not None and bad_id != "bad\nid with spaces!!" and len(bad_id) == 32

        # 4. 4xx error includes error_category and redacts secrets/emails in logs
        secret_token = "tok_super_secret_12345"
        res_404 = client.get(
            f"/nonexistent/session_token={secret_token}&email=alice@example.com",
            headers={
                "X-Request-ID": "err-req-404",
                "Authorization": f"Bearer {secret_token}",
            },
        )
        assert res_404.status_code == 404
        assert res_404.headers.get("X-Request-ID") == "err-req-404"

    records = [json.loads(rec.message) for rec in caplog.records if rec.name == "sonicdna.http"]
    assert len(records) >= 4
    for rec in records:
        assert rec["event"] == "http_request"
        assert "request_id" in rec
        assert "duration_ms" in rec and isinstance(rec["duration_ms"], (int, float))

    err_records = [r for r in records if r.get("request_id") == "err-req-404"]
    assert len(err_records) == 1
    err_rec = err_records[0]
    assert err_rec["status_code"] == 404
    assert err_rec["error_category"] == "client_error"
    serialized = json.dumps(err_rec)
    assert secret_token not in serialized
    assert "alice@example.com" not in serialized


def test_health_and_health_live_exclude_legacy_provider_flags():
    with TestClient(main.app) as client:
        for path in ("/health", "/health/live"):
            res = client.get(path)
            assert res.status_code == 200
            body = res.json()
            assert body["status"] == "ok"
            assert "timestamp" in body
            assert "database_dialect" in body
            assert isinstance(body["services"]["genome_engine"], bool)
            assert isinstance(body["services"]["database"], bool)
            assert "groq_client" not in body["services"]
            assert "openrouter_question_provider" not in body["services"]
            assert "groq_key_set" not in body["config"]
            assert "openrouter_key_set" not in body["config"]
            assert "openrouter_quiz_model" not in body["config"]


def test_ready_and_health_ready_db_ping_and_gemini_fallback(monkeypatch: pytest.MonkeyPatch):
    _set_valid_prod_env(monkeypatch)
    monkeypatch.setattr(
        main,
        "get_database_status",
        lambda: {
            "connected": True,
            "dialect": "postgresql",
            "fallback_active": False,
            "persistent_storage": True,
            "environment": "production",
        },
    )
    fake_gemini = MagicMock()
    fake_gemini.get_status.return_value = {
        "provider": "gemini",
        "configured": True,
        "auth_status": "error",
        "last_error_code": "503_UNAVAILABLE",
    }
    monkeypatch.setattr(main, "gemini_service", fake_gemini)

    with TestClient(main.app) as client:
        # 1. DB healthy + Gemini outage -> 200 ready with Gemini marked degraded & deterministic fallback
        for path in ("/ready", "/health/ready"):
            res = client.get(path)
            assert res.status_code == 200
            body = res.json()
            assert body["status"] == "ready"
            assert body["dependencies"]["database"]["status"] == "ok"
            assert body["dependencies"]["database"]["connected"] is True
            assert isinstance(body["dependencies"]["database"]["latency_ms"], (int, float))
            assert body["dependencies"]["gemini"]["configured"] is True
            assert body["dependencies"]["gemini"]["status"] == "degraded"
            assert body["dependencies"]["gemini"]["fallback"] == "deterministic"
            raw_text = json.dumps(body)
            assert "postgresql://" not in raw_text

        # 2. DB failure in production -> 503 degraded
        def _broken_session():
            raise RuntimeError("connection refused")

        monkeypatch.setattr(main, "SessionLocal", _broken_session)
        monkeypatch.delattr(app_database, "check_database_health", raising=False)
        res_down = client.get("/ready")
        assert res_down.status_code == 503
        down_body = res_down.json()
        assert down_body["status"] == "degraded"
        assert down_body["dependencies"]["database"]["status"] == "degraded"
        assert down_body["dependencies"]["database"]["connected"] is False


def test_validate_deployment_environment_strict_production_secrets(monkeypatch: pytest.MonkeyPatch):
    _set_valid_prod_env(monkeypatch)
    monkeypatch.setattr(
        main,
        "get_database_status",
        lambda: {
            "connected": True,
            "dialect": "postgresql",
            "fallback_active": False,
            "persistent_storage": True,
            "environment": "production",
        },
    )

    # Valid production config without Spotify -> 0 errors
    report_ok = main.validate_deployment_environment()
    assert report_ok["production"] is True
    assert report_ok["errors"] == []

    # Missing/weak SONICDNA_ADMIN_TOKEN -> error
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "short")
    report_bad_admin = main.validate_deployment_environment()
    assert any("SONICDNA_ADMIN_TOKEN" in e for e in report_bad_admin["errors"])
    monkeypatch.setenv("SONICDNA_ADMIN_TOKEN", "a" * 32)

    # Invalid SPOTIFY_TOKEN_ENCRYPTION_KEY -> error
    monkeypatch.setenv("SPOTIFY_TOKEN_ENCRYPTION_KEY", "not-a-valid-fernet-key")
    report_bad_fernet = main.validate_deployment_environment()
    assert any("SPOTIFY_TOKEN_ENCRYPTION_KEY" in e for e in report_bad_fernet["errors"])
    monkeypatch.setenv("SPOTIFY_TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))

    # Wildcard CORS -> error
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", "*")
    report_bad_cors = main.validate_deployment_environment()
    assert any("CORS_ALLOW_ORIGINS" in e for e in report_bad_cors["errors"])
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", "https://app.sonicdna.example.com")

    # SPOTIFY_CLIENT_ID set without SPOTIFY_REDIRECT_URI -> error
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "prod-spotify-client-id")
    report_missing_redirect = main.validate_deployment_environment()
    assert any("SPOTIFY_REDIRECT_URI" in e for e in report_missing_redirect["errors"])


def test_proxy_hsts_security_headers_and_concurrent_rate_limit(monkeypatch: pytest.MonkeyPatch):
    _set_valid_prod_env(monkeypatch)
    monkeypatch.setenv("SONICDNA_TRUST_PROXY_HEADERS", "1")
    monkeypatch.setenv("SONICDNA_AUTH_RATE_LIMIT_RPM", "5")
    main._rate_limiter.reset()

    with TestClient(main.app) as client:
        # Reverse-proxy HTTPS header triggers HSTS in production
        res = client.get("/health", headers={"X-Forwarded-Proto": "https"})
        assert res.status_code == 200
        assert res.headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
        assert res.headers.get("X-Frame-Options") == "DENY"
        assert res.headers.get("X-Permitted-Cross-Domain-Policies") == "none"

        # Non-HTTPS in production does not set HSTS
        res_http = client.get("/health")
        assert "Strict-Transport-Security" not in res_http.headers

        # Concurrent rate-limit enforcement on /auth/login from same forwarded client IP
        def _hit_login(_idx: int) -> int:
            r = client.post(
                "/auth/login",
                json={"email": "nobody@example.com", "password": "wrong-password"},
                headers={"X-Forwarded-For": "203.0.113.42", "X-Forwarded-Proto": "https"},
            )
            return r.status_code

        with ThreadPoolExecutor(max_workers=6) as pool:
            statuses = list(pool.map(_hit_login, range(10)))

        assert 429 in statuses
        assert statuses.count(429) >= 5
