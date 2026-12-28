"""M11.1 Frontend Contracts: Demo/Guest Removal, Sonic Genome Layout, Vocal Badges & Atlas Hover Fix."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = ROOT / "frontend" / "index.html"
LOGIN_HTML = ROOT / "frontend" / "login.html"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _extract_inline_scripts(html: str) -> list[str]:
    return re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S | re.I)


def test_all_inline_scripts_pass_node_check():
    for path in (INDEX_HTML, LOGIN_HTML):
        scripts = _extract_inline_scripts(_read(path))
        assert scripts, f"Expected inline scripts in {path.name}"
        for idx, js in enumerate(scripts, 1):
            fd, tmp_name = tempfile.mkstemp(suffix=f"_{path.name}_{idx}.js")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(js)
                proc = subprocess.run(
                    ["node", "--check", tmp_name],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                assert proc.returncode == 0, f"{path.name} script #{idx} failed node --check: {proc.stderr}"
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)


def test_demo_and_guest_removed_from_login_and_index():
    login_html = _read(LOGIN_HTML)
    index_html = _read(INDEX_HTML)

    forbidden_tokens = [
        "Try Demo Profile",
        "Enter as Guest",
        "demo-btn",
        "guest-btn",
        "guest-elevate-note",
        "DEMO_PRESETS",
        "btn-demo-connect",
        "?demo=true",
        "?guest=true",
        "Spotify OAuth not configured on server — use Demo Mode or Account",
        "Try Demo Profile or Create an Account",
    ]
    for token in forbidden_tokens:
        assert token not in login_html, f"Forbidden token {token!r} still present in login.html"
        assert token not in index_html, f"Forbidden token {token!r} still present in index.html"

    # Honest Spotify server-unconfigured message & OAuth error banner handling in login.html
    assert (
        "Spotify sign-in is unavailable until server OAuth keys are configured. Sign in or create a SonicDNA account above."
        in login_html
    )
    assert "urlParams.get('spotify')" in login_html
    assert "urlParams.get('reason')" in login_html
    assert 'id="auth-alert"' in login_html

    # Independent listening calibration bypass kept; no silent guest session on boot
    assert 'id="btn-spotify-bypass"' in index_html
    assert "Continue without Spotify" in index_html
    assert 'id="header-user-name"' in index_html
    assert ">Not Signed In<" in index_html


def test_scene_3_genome_layout_and_16d_empty_state():
    index_html = _read(INDEX_HTML)
    scene3_match = re.search(r'<section id="scene-3" class="([^"]+)"', index_html)
    assert scene3_match is not None, "Missing #scene-3 section"
    classes = scene3_match.group(1).split()
    assert "flex" in classes
    assert "flex-col" in classes
    assert "justify-center" in classes

    assert 'id="sonic-16d-panel"' in index_html
    assert 'id="sonic-16d-empty"' in index_html
    assert "Awaiting Calibration" in index_html


def test_scene_8_atlas_hover_and_tooltip_clamping():
    index_html = _read(INDEX_HTML)

    city_node_css = re.search(r"\.city-node\s*\{([^}]+)\}", index_html)
    assert city_node_css is not None, "Missing .city-node CSS rule"
    css_body = city_node_css.group(1)
    assert "transform-box: fill-box;" in css_body
    assert "transform-origin: center;" in css_body

    # Steady transparent hit-target & pointer-events="none" on animated ripple
    assert 'r="10" fill="transparent"' in index_html
    assert 'pointer-events="none"' in index_html

    # Tooltip clamping inside container bounds
    assert "Math.min(left, Math.max(pad, rect.width - tipW - pad))" in index_html
    assert "Math.min(top, Math.max(pad, rect.height - tipH - pad))" in index_html


def test_vocal_badges_rendered_on_track_cards():
    index_html = _read(INDEX_HTML)

    for label in ("VOCAL", "INSTRUMENTAL", "MIXED", "SPOKEN WORD"):
        assert f"label: '{label}'" in index_html, f"Missing vocal badge mapping for {label}"
    assert "t.vocal_status" in index_html
    assert "rec-vocal-badge" in index_html
