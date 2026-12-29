"""Regression tests for Vercel deployment recovery, asset routing, API config, and critical endpoints."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as backend_main  # noqa: E402


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(backend_main.app)


def test_vercel_json_valid_and_points_to_frontend():
    vercel_path = ROOT / "vercel.json"
    assert vercel_path.exists(), "vercel.json must exist at repository root"
    cfg = json.loads(vercel_path.read_text(encoding="utf-8"))
    assert cfg["outputDirectory"] == "frontend"
    assert cfg["buildCommand"] == "npm run build"
    assert cfg["installCommand"] == "npm ci"
    rewrite_sources = {r["source"] for r in cfg.get("rewrites", [])}
    assert "/login" in rewrite_sources
    assert "/reset-password" in rewrite_sources
    assert "/app" in rewrite_sources


def test_globe_asset_served_at_root_assets_path(client: TestClient):
    res = client.get("/assets/photo-card-globe.js")
    assert res.status_code == 200
    assert "javascript" in (res.headers.get("content-type") or "").lower()
    assert len(res.content) > 50_000

    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'src="/assets/photo-card-globe.js"' in html
    assert 'src="/frontend/assets/photo-card-globe.js"' not in html
    assert 'src="/runtime-config.js"' in html


def test_runtime_config_served_and_blocks_silent_vercel_fallback(client: TestClient):
    res = client.get("/runtime-config.js")
    assert res.status_code == 200
    assert "javascript" in (res.headers.get("content-type") or "").lower()
    text = res.text
    assert "isStaticVercelHost" in text
    assert "sonicdna-api-base" in text
    assert "window.SONIC_CONFIG" in text
    assert "BACKEND_UNCONFIGURED" in text
    assert "isRelativeApiPath" in text
    assert "https://sonicdna-2.onrender.com" not in text

    login_html = (ROOT / "frontend" / "login.html").read_text(encoding="utf-8")
    assert 'src="/runtime-config.js"' in login_html


def test_runtime_config_fetch_guard_blocks_api_and_allows_assets():
    import subprocess
    runtime_cfg = (ROOT / "frontend" / "runtime-config.js").read_text(encoding="utf-8")
    driver = f"""
let origCalled = 0;
const window = {{
  location: {{ hostname: 'sonic-dna-2.vercel.app', protocol: 'https:', port: '', origin: 'https://sonic-dna-2.vercel.app' }},
  fetch: async () => {{ origCalled += 1; return new Response('ok', {{ status: 200 }}); }},
}};
const document = {{ querySelector: () => null, createElement: () => ({{ setAttribute() {{}}, appendChild() {{}}, style: {{}} }}), body: null, addEventListener() {{}} }};
const console = {{ warn: () => {{}} }};
const fn = new Function('window', 'document', 'console', 'Response', {json.dumps(runtime_cfg)});
fn(window, document, console, Response);
(async () => {{
  const rApi = await window.fetch('/regions');
  if (rApi.status !== 503 || origCalled !== 0) process.exit(1);
  const body = await rApi.json();
  if (body.code !== 'BACKEND_UNCONFIGURED') process.exit(2);
  const rAsset = await window.fetch('/assets/photo-card-globe.js');
  if (rAsset.status !== 200 || origCalled !== 1) process.exit(3);
  process.stdout.write('OK');
}})();
"""
    proc = subprocess.run(["node", "-e", driver], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"fetch guard failed: {proc.stderr or proc.stdout}"


@pytest.mark.parametrize(
    "endpoint",
    [
        "/health",
        "/regions",
        "/ai/gemini/status",
        "/validation/summary",
        "/providers/capabilities",
        "/catalog/real",
        "/validation/info",
        "/share/analytics/global",
        "/social/stats",
    ],
)
def test_all_critical_public_endpoints_return_200_json(client: TestClient, endpoint: str):
    res = client.get(endpoint)
    assert res.status_code == 200, f"{endpoint} returned {res.status_code}: {res.text[:200]}"
    assert "application/json" in (res.headers.get("content-type") or "").lower()
    payload = res.json()
    assert isinstance(payload, dict)


def test_render_yaml_has_no_stale_spotify_oauth_vars():
    render_text = (ROOT / "render.yaml").read_text(encoding="utf-8")
    for stale in (
        "SPOTIFY_CLIENT_ID",
        "SPOTIFY_CLIENT_SECRET",
        "SPOTIFY_REDIRECT_URI",
        "SPOTIFY_TOKEN_ENCRYPTION_KEY",
    ):
        assert stale not in render_text


def test_cors_excludes_wildcard_in_production(monkeypatch):
    monkeypatch.setenv("SONICDNA_ENV", "production")
    monkeypatch.setenv("FRONTEND_URL", "https://sonic-dna-2.vercel.app")
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", "*,https://sonic-dna-2.vercel.app,null")
    origins = backend_main._cors_origins()
    assert "*" not in origins
    assert "null" not in origins
    assert "https://sonic-dna-2.vercel.app" in origins
