"""M11.2 Frontend Contracts: Discovery Source Toggle, Official YouTube Embed Player & External Handoff UI."""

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


def test_no_demo_showcase_mentions():
    index_html = _read(INDEX_HTML)
    login_html = _read(LOGIN_HTML)
    assert "Demo showcase" not in index_html
    assert "Demo showcase" not in login_html
    assert (
        "Connect Spotify for optional playlist export & preview showcase only. Your Sonic DNA comes strictly from your listening calibration."
        in index_html
    )


def test_nl_discovery_source_ensemble_toggle_and_capabilities():
    index_html = _read(INDEX_HTML)

    # Accessible checkbox #nl-include-external inside #nl-discovery-panel, unchecked by default
    toggle_match = re.search(r'<input[^>]*id="nl-include-external"[^>]*>', index_html)
    assert toggle_match is not None, "Missing #nl-include-external toggle in index.html"
    toggle_tag = toggle_match.group(0)
    assert 'type="checkbox"' in toggle_tag
    assert 'aria-label=' in toggle_tag
    # M11.4 updated default: real-song-first discovery includes external providers by default
    assert "checked" in toggle_tag.lower(), "#nl-include-external must default to checked in M11.4 (Real-Song First)"

    assert "Verified Local Audio" in index_html
    assert "Include YouTube Music Discovery" in index_html
    assert "/providers/capabilities" in index_html
    assert "include_external_discovery" in index_html
    assert 'id="nl-provider-status"' in index_html


def test_track_card_provider_badges_and_playback_modes():
    index_html = _read(INDEX_HTML)

    assert "rec-provider-badge" in index_html
    assert "rec-embed-play-btn" in index_html
    assert "LOCAL AUDIO" in index_html
    assert "YOUTUBE EMBED" in index_html
    assert "YOUTUBE MUSIC ↗" in index_html

    assert "playback_mode === 'youtube_embed'" in index_html
    assert "playback_mode === 'external_handoff'" in index_html
    assert "music.youtube.com" in index_html
    assert "Play Embed ▶" in index_html
    assert "Open on YouTube Music ↗" in index_html

    # Never render <audio> MP3 controls for YouTube embed or external handoff
    assert "!isYoutubeEmbed && !isExternalHandoff" in index_html


def test_youtube_embed_modal_contract():
    index_html = _read(INDEX_HTML)

    assert 'id="yt-embed-modal"' in index_html
    assert 'id="yt-embed-iframe"' in index_html
    assert 'allow="autoplay; encrypted-media"' in index_html
    assert 'id="yt-embed-close-btn"' in index_html
    assert 'id="yt-embed-title"' in index_html
    assert 'id="yt-embed-artist"' in index_html
    assert 'id="yt-embed-external-link"' in index_html

    # Stops mini-player/audio on open and destroys iframe.src on close
    assert "openYoutubeEmbedModal" in index_html
    assert "closeYoutubeEmbedModal" in index_html
    assert "iframe.removeAttribute('src')" in index_html
    assert "e.key === 'Escape'" in index_html
