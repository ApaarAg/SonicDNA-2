"""
test_m10_gemini_live.py — Live Google Gemini API Integration Test.

Gated strictly on `GEMINI_API_KEY`:
  * When `GEMINI_API_KEY` is unset (or left as an example placeholder), every
    live test reports an explicit `SKIPPED` status so offline CI never falsely
    passes live connectivity without a real secret.
  * Verifies real authentication, structured output parsing, deterministic
    catalog ranking ownership, safe failure on invalid auth/timeouts, and
    strict zero-secret exposure across responses and logs.
  * Never prints or logs `GEMINI_API_KEY` or sensitive payloads.
"""

from __future__ import annotations

import json
import os
import uuid

import pytest
from fastapi.testclient import TestClient

import main
from gemini_adapter import (
    CANONICAL_MUSICAL_DIMENSIONS,
    GeminiProviderAdapter,
    NaturalLanguageMusicIntent,
)
from real_catalog import get_playable_real_tracks

_PLACEHOLDER_VALUES = {
    "",
    "your-gemini-api-key",
    "your-production-gemini-api-key",
    "replace-me",
}


def _live_api_key() -> str:
    raw = (os.getenv("GEMINI_API_KEY") or "").strip()
    if raw.lower() in _PLACEHOLDER_VALUES:
        return ""
    return raw


def _require_live_api_key(reason: str) -> str:
    api_key = _live_api_key()
    if not api_key:
        if os.getenv("SONICDNA_RUN_LIVE_GEMINI") == "1":
            pytest.fail(
                "SONICDNA_RUN_LIVE_GEMINI=1 is set, but GEMINI_API_KEY secret is empty or placeholder."
            )
        pytest.skip(reason)
    return api_key


def test_live_gemini_connectivity_and_nl_intent(caplog: pytest.LogCaptureFixture):
    api_key = _require_live_api_key(
        "GEMINI_API_KEY secret is not configured; live Gemini connectivity skipped honestly"
    )

    expected_model = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
    adapter = GeminiProviderAdapter(api_key=api_key, model=expected_model)
    assert adapter.is_configured is True

    with caplog.at_level("INFO"):
        connectivity = adapter.verify_live_connectivity()
        if not connectivity["ok"]:
            listed: list[str] = []
            try:
                listed = [str(getattr(m, "name", "")) for m in adapter.client.models.list()][:20]
            except Exception as list_exc:
                listed = [f"models.list failed: {type(list_exc).__name__}"]
            pytest.fail(
                f"Live connectivity failed: status={connectivity.get('status')} "
                f"error_code={connectivity.get('error_code')} "
                f"configured_model={connectivity.get('configured_model')} "
                f"active_model={connectivity.get('model')} available_models={listed}"
            )
        assert connectivity["status"] == "verified"
        assert connectivity["configured_model"] == expected_model
        assert adapter.get_status()["auth_status"] == "verified"

        intent = adapter.parse_nl_music_request(
            "warm atmospheric electronic music with a gradual build, minimal vocals, "
            "moderate energy for deep focus, 45 minutes"
        )
        assert isinstance(intent, NaturalLanguageMusicIntent)
        assert intent.prompt_injection_detected is False
        assert 0.0 <= intent.energy_target <= 1.0
        assert set(intent.target_dimensions.keys()).issubset(set(CANONICAL_MUSICAL_DIMENSIONS))

        logs = adapter.get_usage_logs()
        assert logs[-1].status == "ok"
        assert logs[-1].model == adapter.model
        assert (logs[-1].prompt_tokens + logs[-1].output_tokens) > 0
        print(
            "LIVE_GEMINI_RESULT "
            + json.dumps(
                {
                    "configured_model": connectivity.get("configured_model"),
                    "active_model": adapter.model,
                    "latency_ms": connectivity.get("latency_ms"),
                    "prompt_tokens": logs[-1].prompt_tokens,
                    "output_tokens": logs[-1].output_tokens,
                    "intent_activity": intent.activity,
                    "intent_genres": intent.genres,
                }
            )
        )

    serialized = json.dumps(
        {
            "connectivity": connectivity,
            "status": adapter.get_status(),
            "usage_logs": [entry.model_dump() for entry in logs],
            "intent": intent.model_dump(),
        }
    )
    assert "api_key" not in adapter.get_status()
    assert api_key not in serialized
    assert api_key not in caplog.text


def test_live_nl_discovery_deterministic_ranking_and_secret_safety(caplog: pytest.LogCaptureFixture):
    api_key = _require_live_api_key(
        "GEMINI_API_KEY secret is not configured; live NL discovery test skipped honestly"
    )

    playable_ids = {t["track_id"] for t in get_playable_real_tracks()}
    assert len(playable_ids) >= 500

    with caplog.at_level("INFO"):
        with TestClient(main.app) as client:
            assert main.gemini_service.adapter.is_configured is True

            email = f"live_gemini_{uuid.uuid4().hex[:10]}@example.com"
            reg = client.post(
                "/auth/register",
                json={
                    "email": email,
                    "password": "SonicDnaLiveTestPass!",
                    "display_name": "Live Gemini Verifier",
                },
            )
            assert reg.status_code == 200, reg.text
            token = reg.json()["session_token"]

            res = client.post(
                "/recommendations/nl",
                json={
                    "session_token": token,
                    "query": (
                        "warm atmospheric electronic music with a gradual build, minimal vocals, "
                        "moderate energy for deep focus, 40 minutes"
                    ),
                    "limit": 8,
                },
            )
            assert res.status_code == 200, res.text
            data = res.json()
            assert data["track_count"] == len(data["tracks"])
            assert data["track_count"] >= 1, (
                f"Expected >=1 tracks from NL discovery; got track_count={data['track_count']} "
                f"intent={data.get('intent')}"
            )
            for track in data["tracks"]:
                assert track["track_id"] in playable_ids
                assert track["asset_class"] == "verified_real_recording"
                assert track["playable_real_audio"] is True

            assert data["gemini_status"]["provider"] == "gemini"
            assert data["gemini_status"]["auth_status"] == "verified"
            assert "api_key" not in data["gemini_status"]

            status_resp = client.get("/ai/gemini/status")
            assert status_resp.status_code == 200, status_resp.text
            status_body = status_resp.json()
            assert status_body["configured"] is True
            assert status_body["auth_status"] == "verified"
            assert "api_key" not in status_body

    assert api_key not in res.text
    assert api_key not in status_resp.text
    assert api_key not in caplog.text


def test_live_gemini_error_timeout_and_invalid_auth_safety(caplog: pytest.LogCaptureFixture):
    api_key = _require_live_api_key(
        "GEMINI_API_KEY secret is not configured; live error/timeout safety test skipped honestly"
    )

    bogus_sentinel = "AIzaSyInvalidKeySentinelDoNotLeak0000"
    with caplog.at_level("INFO"):
        bad_adapter = GeminiProviderAdapter(api_key=bogus_sentinel, timeout_seconds=8.0, max_retries=0)
        bad_conn = bad_adapter.verify_live_connectivity()
        assert bad_conn["ok"] is False
        assert bad_conn["status"] in {"auth_error", "error"}

        fallback_intent = bad_adapter.parse_nl_music_request("calm acoustic instrumental for reading")
        assert isinstance(fallback_intent, NaturalLanguageMusicIntent)
        assert fallback_intent.mood == "calm"
        assert set(fallback_intent.target_dimensions.keys()).issubset(set(CANONICAL_MUSICAL_DIMENSIONS))

        short_timeout_adapter = GeminiProviderAdapter(
            api_key=api_key,
            timeout_seconds=0.05,
            max_retries=0,
        )
        timeout_intent = short_timeout_adapter.parse_nl_music_request("energetic electronic workout mix")
        assert isinstance(timeout_intent, NaturalLanguageMusicIntent)
        assert set(timeout_intent.target_dimensions.keys()).issubset(set(CANONICAL_MUSICAL_DIMENSIONS))

    combined = json.dumps(
        {
            "bad_conn": bad_conn,
            "bad_status": bad_adapter.get_status(),
            "bad_logs": [l.model_dump() for l in bad_adapter.get_usage_logs()],
            "timeout_status": short_timeout_adapter.get_status(),
            "timeout_logs": [l.model_dump() for l in short_timeout_adapter.get_usage_logs()],
        }
    )
    assert bogus_sentinel not in combined
    assert bogus_sentinel not in caplog.text
    assert api_key not in combined
    assert api_key not in caplog.text
