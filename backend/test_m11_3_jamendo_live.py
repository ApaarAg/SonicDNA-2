"""
Live Jamendo API v3 verification tests (M11.3).

Gated strictly by `SONICDNA_RUN_LIVE_JAMENDO=1` and `JAMENDO_CLIENT_ID`.
Never prints or logs `JAMENDO_CLIENT_ID`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from music_providers import JamendoProvider  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.getenv("SONICDNA_RUN_LIVE_JAMENDO", "").strip() != "1",
    reason="Live Jamendo test gated by SONICDNA_RUN_LIVE_JAMENDO=1",
)


def test_live_jamendo_search_metadata_and_stream_head() -> None:
    client_id = os.getenv("JAMENDO_CLIENT_ID", "").strip()
    if not client_id:
        pytest.skip("JAMENDO_CLIENT_ID is not set")

    provider = JamendoProvider(client_id=client_id, timeout_sec=10.0)
    assert provider.capabilities.configured is True

    playable_url: str | None = None
    for query in ("ambient", "jazz", "acoustic"):
        tracks = provider.search(query, limit=5, offset=0)
        assert len(tracks) > 0, f"Expected non-empty Jamendo results for {query!r}"
        for track in tracks:
            assert track.provider_id == "jamendo"
            assert track.track_name
            assert track.artist_name
            assert track.license_notes
            if track.direct_audio_url and playable_url is None:
                playable_url = track.direct_audio_url

    assert playable_url is not None, "Expected at least one direct_audio_url from Jamendo live results"

    with httpx.Client(timeout=10.0, follow_redirects=True) as client:
        resp = client.head(playable_url)
        if resp.status_code in {405, 501}:
            resp = client.get(playable_url, headers={"Range": "bytes=0-1023"})
        assert resp.status_code in {200, 206}, f"Unexpected stream status {resp.status_code}"
