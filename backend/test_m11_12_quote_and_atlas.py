"""
M11.12 Tests: Personalized Gemini Quote Engine, Accurate World Atlas Rebuild,
Playback Pre-Warm / Artwork Prefetch / Latency Telemetry, and Frontend Contracts.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as backend_main  # noqa: E402
import quote_engine  # noqa: E402

INDEX_HTML = ROOT / "frontend" / "index.html"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(backend_main.app)


@pytest.fixture(autouse=True)
def _reset_quote_history():
    quote_engine.clear_quote_history()
    yield
    quote_engine.clear_quote_history()


class TestM1112QuoteEngine:
    def test_different_users_receive_grounded_distinct_reflections(self):
        q1 = quote_engine.generate_personalized_quote(
            user_id="user-tamil-1",
            primary="The Architect of Silence",
            shadow="The Midnight Drifter",
            scores={"energy": 35, "acoustic": 82, "melody": 91},
            genres=["tamil indie"],
            languages=["Tamil"],
            moods=["reflective"],
        )
        q2 = quote_engine.generate_personalized_quote(
            user_id="user-metal-2",
            primary="The Storm Chaser",
            shadow="The Eternal Optimist",
            scores={"energy": 94, "rhythmic_complexity": 88},
            genres=["electronic"],
            languages=["English"],
            moods=["euphoric"],
        )
        assert q1["message"] != q2["message"]
        assert q1["source"] == "deterministic_fallback"
        assert q1["fallback_used"] is True
        assert q1["latency_ms"] >= 0.0
        assert any("Architect of Silence" in s for s in q1["grounded_signals"])
        assert any("Storm Chaser" in s for s in q2["grounded_signals"])

    def test_repeated_refreshes_prevent_duplicate_quotes(self):
        seen = set()
        for _ in range(5):
            res = quote_engine.generate_personalized_quote(
                user_id="user-repeat-test",
                primary="The Cartographer",
                shadow="The Quiet Storm",
                scores={"melodic_complexity": 85, "atmosphere": 79},
                genres=["ambient"],
                languages=["Hindi"],
                moods=["calm"],
            )
            seen.add(res["message"])
        assert len(seen) >= 4

    def test_semantic_similarity_rejects_near_duplicate(self):
        recent = ["You listen like an architect tracing quiet tension across Tamil songs."]
        cand_dup = "You listen like an architect tracing quiet tension across Tamil music."
        cand_new = "Between sudden percussion and silence, your taste builds rooms made for rain."
        assert quote_engine._is_too_similar_to_recent(cand_dup, recent) is True
        assert quote_engine._is_too_similar_to_recent(cand_new, recent) is False

    def test_gemini_adapter_integration_and_invalid_output_fallback(self):
        class _FakeOkAdapter:
            is_configured = True
            model = "gemini-3.5-flash-lite"
            last_responding_model = "gemini-3.5-flash-lite"

            def _execute_structured(self, **kwargs):
                return quote_engine.PersonalizedQuoteSchema(
                    quote="You turn late-night Tamil melodies into a private map of calm.",
                    theme="horizons",
                )

            def get_usage_logs(self):
                return [SimpleNamespace(status="ok")]

        res = quote_engine.generate_personalized_quote(
            user_id="user-gemini-ok",
            primary="The Midnight Drifter",
            shadow="The Cartographer",
            languages=["Tamil"],
            adapter=_FakeOkAdapter(),
        )
        assert res["source"] == "gemini"
        assert res["fallback_used"] is False
        assert res["model"] == "gemini-3.5-flash-lite"
        assert "Tamil" in res["message"]

        class _FakeBoomAdapter:
            is_configured = True
            model = "gemini-3.5-flash-lite"

            def _execute_structured(self, **kwargs):
                raise RuntimeError("upstream 503 outage")

            def get_usage_logs(self):
                return [SimpleNamespace(status="fallback:error")]

        fb = quote_engine.generate_personalized_quote(
            user_id="user-gemini-err",
            primary="The Quiet Storm",
            shadow="The Wordsmith",
            adapter=_FakeBoomAdapter(),
        )
        assert fb["source"] == "deterministic_fallback"
        assert fb["fallback_used"] is True
        assert len(fb["message"]) >= 12

    def test_personalized_message_endpoint_auth_and_isolation(self, client: TestClient):
        s1 = client.post("/user/session", json={"display_name": "m11_12_u1"}).json()["session_token"]
        s2 = client.post("/user/session", json={"display_name": "m11_12_u2"}).json()["session_token"]
        r1 = client.post(
            "/message/personalized",
            headers={"Authorization": f"Bearer {s1}"},
            json={"primary": "The Midnight Drifter", "shadow": "The Cartographer", "scores": {"energy": 40}, "languages": ["Tamil"]},
        )
        r2 = client.post(
            "/message/personalized",
            headers={"Authorization": f"Bearer {s2}"},
            json={"primary": "The Storm Chaser", "shadow": "The Eternal Optimist", "scores": {"energy": 92}, "languages": ["Hindi"]},
        )
        assert r1.status_code == 200 and r2.status_code == 200
        assert r1.json()["message"] != r2.json()["message"]
        assert "grounded_signals" in r1.json()
        assert "latency_ms" in r1.json()


class TestM1112AtlasAndPlaybackContracts:
    def test_quote_atlas_and_playback_upgrades_present(self):
        html = INDEX_HTML.read_text(encoding="utf-8")
        # Workstream 1: no fabricated song count in quote engine
        assert "COMPOSED FROM 1,247 OF YOUR SONGS" not in html
        assert "ENGINE · GEMINI · PERSONALIZED REFLECTION" in html
        assert "isComposingQuote" in html
        assert "composePersonalizedQuote" in html

        # Workstream 2: Originkit photo-card-globe replaces old SVG worldmap & fake listener claims
        assert "originkit-photo-card-globe-root" in html
        assert "/frontend/assets/photo-card-globe.js" in html
        assert 'id="worldmap"' not in html
        assert "WORLD_POLYGONS" not in html
        assert "12,402 listeners crossing tonight" not in html
        assert "Slow-burn matches up 38% this week" not in html
        assert "147 COUNTRIES · LIVE" not in html
        assert "M110,335 Q165,305" not in html  # old 6-oval blob removed

        # Workstream 3: idle pre-warm, artwork prefetch, latency telemetry
        assert "prefetchNextQueueArtwork" in html
        assert "window.__lastPlaybackLatencyMs" in html
        assert "requestIdleCallback" in html

    def test_all_inline_scripts_pass_node_check(self):
        node = shutil.which("node")
        if not node:
            pytest.skip("node not installed")
        html = INDEX_HTML.read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S | re.I)
        assert scripts
        for idx, body in enumerate(scripts):
            if not body.strip():
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
                fh.write(body)
                tmp_path = fh.name
            try:
                res = subprocess.run([node, "--check", tmp_path], capture_output=True, text=True)
                assert res.returncode == 0, f"Inline script #{idx} failed node --check: {res.stderr}"
            finally:
                os.unlink(tmp_path)
