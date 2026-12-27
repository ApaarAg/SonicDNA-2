"""
test_m10_gemini_live.py — Live Google Gemini API Integration Test.

Gated strictly on `GEMINI_API_KEY`:
  * When `GEMINI_API_KEY` is unset (or left as an example placeholder), this test
    reports an explicit `SKIPPED` status so offline CI never falsely passes live
    connectivity without a real secret.
  * Never prints or logs `GEMINI_API_KEY` or sensitive payloads.
"""

from __future__ import annotations

import os

import pytest

from gemini_adapter import (
    CANONICAL_MUSICAL_DIMENSIONS,
    GeminiProviderAdapter,
    NaturalLanguageMusicIntent,
)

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


def test_live_gemini_connectivity_and_nl_intent():
    api_key = _live_api_key()
    if not api_key:
        pytest.skip("GEMINI_API_KEY secret is not configured; live Gemini connectivity skipped honestly")

    adapter = GeminiProviderAdapter(api_key=api_key)
    assert adapter.is_configured is True

    connectivity = adapter.verify_live_connectivity()
    assert connectivity["ok"] is True, f"Live connectivity failed with status={connectivity.get('status')} error_code={connectivity.get('error_code')}"
    assert connectivity["status"] == "verified"
    assert adapter.get_status()["auth_status"] == "verified"

    intent = adapter.parse_nl_music_request(
        "warm atmospheric electronic music with a gradual build, minimal vocals, "
        "moderate energy for deep focus, 40 minutes"
    )
    assert isinstance(intent, NaturalLanguageMusicIntent)
    assert intent.prompt_injection_detected is False
    assert 0.0 <= intent.energy_target <= 1.0
    assert set(intent.target_dimensions.keys()).issubset(set(CANONICAL_MUSICAL_DIMENSIONS))
    assert adapter.get_usage_logs()[-1].status == "ok"
