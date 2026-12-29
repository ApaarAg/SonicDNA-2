"""
M11.11 Tests: Gemini API Reliability, Bounded Retries with Jitter & Retry-After,
Intelligent Model Fallback Routing, Request-ID Capture, and Deterministic Fallback.

All tests in this module are strictly deterministic OFFLINE simulations — never
confused with live Google API verification (`test_m10_gemini_live.py`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import gemini_adapter as ga  # noqa: E402
from gemini_adapter import GeminiProviderAdapter, NaturalLanguageMusicIntent  # noqa: E402


class _FakeAPIError(Exception):
    def __init__(self, message: str, status_code: int, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = SimpleNamespace(status_code=status_code, headers=headers or {})


class _FakeModelsAPI:
    def __init__(self, handler, available_models: list[str] | None = None):
        self._handler = handler
        self._available = available_models or [
            "models/gemini-3.5-flash-lite",
            "models/gemini-3.5-flash",
            "models/gemini-2.5-flash-lite",
            "models/gemini-2.5-flash",
        ]
        self.calls: list[str] = []

    def list(self):
        return [
            SimpleNamespace(name=n, supported_actions=["generateContent"])
            for n in self._available
        ]

    def generate_content(self, *, model, contents, config=None):
        self.calls.append(model)
        return self._handler(model, len(self.calls))


def _ok_ping():
    return SimpleNamespace(
        text='{"ok": true, "status": "ping"}',
        usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5),
    )


def _ok_intent_json():
    return SimpleNamespace(
        text='{"mood": "melancholic", "genres": ["indie"], "language": "Tamil", "activity": "commute", "energy_target": 0.4, "discovery_mode": "mood_discovery", "sanitized_focus": "tamil indie night drive", "search_queries": ["tamil indie night drive"]}',
        usage_metadata=SimpleNamespace(prompt_token_count=20, candidates_token_count=15),
    )


class TestM1111RetryAndBackoff:
    @pytest.mark.parametrize("status_code", [429, 500, 502, 503, 504])
    def test_retries_transient_http_errors_and_recovers(self, status_code: int):
        state = {"n": 0}

        def _handler(model, _call_idx):
            state["n"] += 1
            if state["n"] <= 2:
                raise _FakeAPIError(
                    f"HTTP {status_code} transient",
                    status_code,
                    headers={"x-goog-request-id": f"req-{status_code}-{state['n']}"},
                )
            return _ok_intent_json()

        client = SimpleNamespace(models=_FakeModelsAPI(_handler))
        adapter = GeminiProviderAdapter(
            api_key="test-key-offline",
            model="gemini-3.5-flash-lite",
            max_retries=2,
            retry_backoff_seconds=0.0,
            client=client,
        )
        intent = adapter.parse_nl_music_request("tamil indie night drive")
        assert isinstance(intent, NaturalLanguageMusicIntent)
        assert state["n"] == 3
        assert adapter.last_responding_model == "gemini-3.5-flash-lite"
        assert adapter.last_request_id == f"req-{status_code}-2"

    @pytest.mark.parametrize("status_code", [400, 401, 403])
    def test_does_not_retry_or_fallback_on_permanent_errors(self, status_code: int):
        models_api = _FakeModelsAPI(
            lambda model, idx: (_ for _ in ()).throw(_FakeAPIError(f"HTTP {status_code} permanent", status_code))
        )
        client = SimpleNamespace(models=models_api)
        adapter = GeminiProviderAdapter(
            api_key="test-key-offline",
            model="gemini-3.5-flash-lite",
            max_retries=2,
            retry_backoff_seconds=0.0,
            client=client,
        )
        intent = adapter.parse_nl_music_request("melancholic tamil songs")
        assert isinstance(intent, NaturalLanguageMusicIntent)
        assert len(models_api.calls) == 1
        assert adapter.model == "gemini-3.5-flash-lite"

    def test_retry_after_header_parsed_and_clamped(self):
        err_3s = _FakeAPIError("429", 429, headers={"Retry-After": "3"})
        err_huge = _FakeAPIError("429", 429, headers={"Retry-After": "120"})
        assert ga._extract_retry_after_seconds(err_3s) == 3.0
        assert ga._extract_retry_after_seconds(err_huge) == 5.0
        adapter = GeminiProviderAdapter(api_key="k", retry_backoff_seconds=0.2, client=SimpleNamespace(models=_FakeModelsAPI(lambda *_: _ok_ping())))
        assert adapter._compute_backoff_seconds(0, err_3s) == 3.0
        d = adapter._compute_backoff_seconds(1, None)
        assert 0.4 <= d <= 0.55


class TestM1111ModelFallbackRouter:
    def test_primary_exhausted_503_switches_to_available_fallback(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "gemini-3.5-flash,gemini-2.5-flash-lite")
        models_api = _FakeModelsAPI(
            lambda model, idx: (
                (_ for _ in ()).throw(_FakeAPIError("503 Service Unavailable", 503))
                if model == "gemini-3.5-flash-lite"
                else _ok_ping()
            ),
            available_models=[
                "models/gemini-3.5-flash-lite",
                "models/gemini-2.5-flash-lite",
                "models/gemini-2.5-flash",
            ],
        )
        client = SimpleNamespace(models=models_api)
        adapter = GeminiProviderAdapter(
            api_key="test-key-offline",
            model="gemini-3.5-flash-lite",
            max_retries=2,
            retry_backoff_seconds=0.0,
            client=client,
        )
        res = adapter.verify_live_connectivity()
        assert res["ok"] is True
        assert res["status"] == "verified"
        assert res["configured_model"] == "gemini-3.5-flash-lite"
        assert res["model"] == "gemini-2.5-flash-lite"
        assert res["fallback_used"] is True
        # Retried primary 3 times (initial + 2 retries) before switching
        assert models_api.calls[:3] == ["gemini-3.5-flash-lite"] * 3
        assert models_api.calls[3] == "gemini-2.5-flash-lite"
        assert adapter.last_responding_model == "gemini-2.5-flash-lite"

    def test_all_models_fail_falls_back_deterministically_preserving_language_and_mood(self):
        models_api = _FakeModelsAPI(
            lambda model, idx: (_ for _ in ()).throw(_FakeAPIError("503 Service Unavailable", 503))
        )
        client = SimpleNamespace(models=models_api)
        adapter = GeminiProviderAdapter(
            api_key="test-key-offline",
            model="gemini-3.5-flash-lite",
            max_retries=1,
            retry_backoff_seconds=0.0,
            client=client,
        )
        intent = adapter.parse_nl_music_request("sad Tamil indie songs for late night drive")
        assert isinstance(intent, NaturalLanguageMusicIntent)
        assert intent.language == "Tamil"
        assert intent.mood is not None and intent.mood.strip() != ""
        assert adapter.auth_status == "error"
        assert adapter.get_usage_logs()[-1].status.startswith("fallback:")
        assert "test-key-offline" not in repr(adapter.get_usage_logs())
