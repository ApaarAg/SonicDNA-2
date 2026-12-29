"""
test_m12_load_and_container.py — M12 Infrastructure Hardening & Multi-Threaded Load Tests.

Validates:
  1. Static security & hardening contracts for Dockerfile, .dockerignore,
     docker-compose.yml, render.yaml, and .github/workflows/ci.yml.
  2. Multi-threaded TestClient load test across /health, /catalog/real,
     /recommendations/nl, /playlists/generate-from-prompt, and /auth/login
     rate limiting, reporting measured P50/P95/P99 latencies and tracemalloc peak MB.
"""

from __future__ import annotations

import math
import os
import re
import time
import tracemalloc
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import main

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover - optional in minimal environments
    yaml = None

REPO_ROOT = Path(__file__).resolve().parent.parent


def _read_repo_file(rel_path: str) -> str:
    path = REPO_ROOT / rel_path
    assert path.is_file(), f"Missing required infrastructure file: {path}"
    return path.read_text(encoding="utf-8")


def _load_yaml_if_available(text: str) -> Any:
    if yaml is None:
        return None
    return yaml.safe_load(text)


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return sorted_values[low]
    weight = rank - low
    return sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight


def _register_user(client: TestClient, label: str = "m12load") -> tuple[str, str, str]:
    email = f"{label}_{uuid.uuid4().hex[:10]}@example.com"
    password = "SonicDnaM12LoadPass!"
    reg = client.post(
        "/auth/register",
        json={"email": email, "password": password, "display_name": f"Load {label}"},
    )
    assert reg.status_code == 200, reg.text
    return reg.json()["session_token"], email, password


# ---------------------------------------------------------------------------
# 1. Static Infrastructure & Security Hardening Contracts
# ---------------------------------------------------------------------------


def test_dockerfile_hardening_contract():
    text = _read_repo_file("Dockerfile")
    assert re.search(r"^\s*USER\s+sonicdna\b", text, re.MULTILINE), "Dockerfile must run as non-root USER sonicdna"
    assert re.search(r"^\s*STOPSIGNAL\s+SIGTERM\b", text, re.MULTILINE), "Dockerfile must define STOPSIGNAL SIGTERM"
    assert "HEALTHCHECK" in text and "http://127.0.0.1:8000/health" in text, (
        "Dockerfile HEALTHCHECK must probe http://127.0.0.1:8000/health"
    )
    assert "--workers" in text and '"1"' in text, "uvicorn CMD must explicitly set --workers 1"
    assert "--timeout-graceful-shutdown" in text and '"15"' in text, (
        "uvicorn CMD must explicitly set --timeout-graceful-shutdown 15"
    )
    assert not re.search(r"AIza[0-9A-Za-z_-]{35}", text), "Dockerfile must not bake Gemini API keys"
    assert ".env" not in text.lower() or "requirements.txt" in text.lower()


def test_dockerignore_excludes_tests_and_secrets():
    text = _read_repo_file(".dockerignore")
    lines = {line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")}
    required_patterns = {
        "backend/test_*.py",
        "backend/*_test.py",
        "backend/conftest.py",
        "backend/run_m8_benchmark.py",
        "backend/.pytest_cache/",
        ".env",
        ".env.*",
    }
    missing = required_patterns - lines
    assert not missing, f".dockerignore is missing required exclusions: {sorted(missing)}"


def test_docker_compose_hardening_and_no_legacy_ai_vars():
    text = _read_repo_file("docker-compose.yml")
    assert "GROQ_" not in text, "Legacy GROQ_* env vars must be removed from docker-compose.yml"
    assert "OPENROUTER_" not in text, "Legacy OPENROUTER_* env vars must be removed from docker-compose.yml"
    assert "GEMINI_API_KEY" in text
    assert "DATABASE_URL" in text

    parsed = _load_yaml_if_available(text)
    if parsed is not None:
        api = parsed["services"]["api"]
        assert "no-new-privileges:true" in api.get("security_opt", [])
        assert api.get("stop_grace_period") == "20s"
        assert str(api.get("mem_limit")).lower() == "1g"
        assert str(api.get("cpus")) == "1.0"
    else:
        assert "no-new-privileges:true" in text
        assert "stop_grace_period: 20s" in text
        assert "mem_limit: 1g" in text
        assert 'cpus: "1.0"' in text


def test_render_yaml_blueprint_contract():
    text = _read_repo_file("render.yaml")
    assert "healthCheckPath: /health" in text
    assert "--timeout-graceful-shutdown 15" in text

    parsed = _load_yaml_if_available(text)
    if parsed is not None:
        dbs = parsed.get("databases", [])
        assert len(dbs) >= 1
        assert str(dbs[0].get("postgresMajorVersion")) == "16"
        assert dbs[0].get("plan") == "starter"

        services = parsed.get("services", [])
        assert len(services) >= 1
        web = services[0]
        assert web.get("type") == "web"
        assert web.get("plan") == "starter"
        assert web.get("healthCheckPath") == "/health"

        env_by_key = {item["key"]: item for item in web.get("envVars", [])}
        for secret_key in (
            "SESSION_TOKEN_SECRET",
            "GEMINI_API_KEY",
            "SONICDNA_ADMIN_TOKEN",
        ):
            assert secret_key in env_by_key, f"Missing {secret_key} in render.yaml envVars"
            assert env_by_key[secret_key].get("sync") is False, f"{secret_key} must use sync: false"
            assert "value" not in env_by_key[secret_key], f"{secret_key} must not hardcode a value"
        # M11.8: Spotify OAuth login/env vars removed
        for removed_key in (
            "SPOTIFY_TOKEN_ENCRYPTION_KEY",
            "SPOTIFY_CLIENT_ID",
            "SPOTIFY_CLIENT_SECRET",
            "SPOTIFY_REDIRECT_URI",
        ):
            assert removed_key not in env_by_key, f"Stale {removed_key} must not remain in render.yaml"


def test_github_actions_ci_contract():
    text = _read_repo_file(".github/workflows/ci.yml")
    parsed = _load_yaml_if_available(text)
    if parsed is not None:
        jobs = parsed["jobs"]
        assert "backend-and-frontend" in jobs
        assert "GEMINI_API_KEY" not in str(jobs["backend-and-frontend"])

        live = jobs["gemini-live-integration"]
        assert "secrets.GEMINI_API_KEY" in str(live)
        assert "pull_request" in str(live.get("if", ""))

        pg = jobs["postgres16-schema-check"]
        pg_text = str(pg)
        assert "alembic upgrade head" in pg_text
        assert "scripts/backup_restore.py" in pg_text
        assert "get_indexes" in pg_text

        docker_job = jobs["docker-build"]
        docker_text = str(docker_job)
        assert "sonicdna-2:ci" in docker_text
        assert "http://127.0.0.1:8000/health" in docker_text
        assert "docker stop" in docker_text

        gate = jobs["release-readiness-gate"]
        assert gate.get("if") == "github.event_name == 'workflow_dispatch'"
    else:
        assert "alembic upgrade head" in text
        assert "scripts/backup_restore.py" in text
        assert "docker stop" in text
        assert "release-readiness-gate" in text


# ---------------------------------------------------------------------------
# 2. Multi-Threaded Load Test & Latency / Memory Telemetry
# ---------------------------------------------------------------------------


def test_multithreaded_load_and_auth_rate_limiting(monkeypatch: pytest.MonkeyPatch):
    """Run concurrent threads against core endpoints and verify auth rate limiting."""
    monkeypatch.setenv("SONICDNA_AUTH_RATE_LIMIT_RPM", "300")
    monkeypatch.setenv("SONICDNA_NL_RATE_LIMIT_RPM", "300")

    with TestClient(main.app) as client:
        session_token, email, password = _register_user(client, label="m12")
        headers = {"Authorization": f"Bearer {session_token}"}

        def _hit(endpoint_name: str) -> tuple[str, int, float]:
            start = time.perf_counter()
            if endpoint_name == "health":
                resp = client.get("/health")
            elif endpoint_name == "catalog_real":
                resp = client.get("/catalog/real", params={"include_extended": "true", "limit": 20})
            elif endpoint_name == "recommendations_nl":
                resp = client.post(
                    "/recommendations/nl",
                    json={"query": "chill atmospheric electronic", "limit": 5},
                    headers=headers,
                )
            elif endpoint_name == "playlists_generate":
                resp = client.post(
                    "/playlists/generate-from-prompt",
                    json={
                        "query": "calm focus instrumental",
                        "max_tracks": 6,
                        "save": False,
                        "use_sonic_dna": False,
                    },
                    headers=headers,
                )
            else:
                raise ValueError(f"Unknown endpoint: {endpoint_name}")
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return endpoint_name, resp.status_code, elapsed_ms

        workload = (
            ["health"] * 24
            + ["catalog_real"] * 24
            + ["recommendations_nl"] * 12
            + ["playlists_generate"] * 12
        )

        latencies_ms: dict[str, list[float]] = {
            "health": [],
            "catalog_real": [],
            "recommendations_nl": [],
            "playlists_generate": [],
        }
        failures: list[tuple[str, int]] = []

        tracemalloc.start()
        try:
            with ThreadPoolExecutor(max_workers=8) as pool:
                futures = [pool.submit(_hit, ep) for ep in workload]
                for fut in as_completed(futures):
                    ep, status, ms = fut.result()
                    latencies_ms[ep].append(ms)
                    if status != 200:
                        failures.append((ep, status))
            _, peak_bytes = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

        assert not failures, f"Unexpected non-200 responses under concurrent load: {failures}"

        peak_mb = peak_bytes / (1024.0 * 1024.0)
        print(f"\n[M12 Load] tracemalloc peak: {peak_mb:.2f} MB across {len(workload)} concurrent requests")
        for ep, samples in latencies_ms.items():
            ordered = sorted(samples)
            p50 = _percentile(ordered, 50)
            p95 = _percentile(ordered, 95)
            p99 = _percentile(ordered, 99)
            print(f"[M12 Load] {ep}: n={len(ordered)} p50={p50:.2f}ms p95={p95:.2f}ms p99={p99:.2f}ms")
            assert len(ordered) > 0

        # Verify /auth/login rate limiting under tight RPM ceiling
        monkeypatch.setenv("SONICDNA_AUTH_RATE_LIMIT_RPM", "5")
        if hasattr(main, "_rate_limiter") and hasattr(main._rate_limiter, "_buckets"):
            main._rate_limiter._buckets.clear()

        def _hit_login(_: int) -> tuple[int, str | None, float]:
            start = time.perf_counter()
            resp = client.post("/auth/login", json={"email": email, "password": password})
            return resp.status_code, resp.headers.get("retry-after"), (time.perf_counter() - start) * 1000.0

        with ThreadPoolExecutor(max_workers=4) as pool:
            login_results = list(pool.map(_hit_login, range(10)))

        statuses = [r[0] for r in login_results]
        retry_afters = [r[1] for r in login_results if r[0] == 429]
        login_ms = sorted(r[2] for r in login_results)
        print(
            f"[M12 Load] auth_login_rate_limit: statuses={statuses} "
            f"p50={_percentile(login_ms, 50):.2f}ms p95={_percentile(login_ms, 95):.2f}ms"
        )
        assert 200 in statuses, f"Expected initial /auth/login requests to succeed, got {statuses}"
        assert 429 in statuses, f"Expected /auth/login rate limiter to trigger 429, got {statuses}"
        assert all(ra and int(ra) >= 1 for ra in retry_afters), "429 responses must include Retry-After header"
