"""
test_m11_9_playback_reliability.py — M11.9 Playback Failure Investigation,
Track Identity Verification & Safe Recovery Tests.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, List

import pytest

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from playback_service import (  # noqa: E402
    MAX_RECOVERY_ATTEMPTS,
    PLAYABILITY_STATUSES,
    YOUTUBE_VIDEO_ID_RE,
    classify_youtube_error,
    is_valid_youtube_video_id,
    recover_playback_track,
    verify_track_video_identity,
)


class _StubRouter:
    """Deterministic fake router for recovery unit tests."""

    def __init__(self, responses: List[Any]) -> None:
        self.responses = list(responses)
        self.calls: List[str] = []

    def search(self, query: str, limit: int = 10, strict_video_id: bool = False) -> List[Any]:
        del limit, strict_video_id
        self.calls.append(query)
        idx = len(self.calls) - 1
        if idx >= len(self.responses):
            return []
        item = self.responses[idx]
        if isinstance(item, Exception):
            raise item
        return list(item)


# ---------------------------------------------------------------------------
# 1. Canonical M11.9 Playability Statuses
# ---------------------------------------------------------------------------


def test_canonical_playability_statuses() -> None:
    expected = (
        "playable",
        "metadata_only",
        "unavailable",
        "embedding_restricted",
        "region_restricted",
        "verification_pending",
        "provider_error",
    )
    assert PLAYABILITY_STATUSES == expected
    assert len(set(PLAYABILITY_STATUSES)) == 7


# ---------------------------------------------------------------------------
# 2. YouTube Error Code Classification
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw_error", "expected_status", "expected_reason"),
    [
        (2, "unavailable", "invalid_video_id"),
        ("2", "unavailable", "invalid_video_id"),
        (5, "provider_error", "html5_player_error"),
        ("5", "provider_error", "html5_player_error"),
        (100, "unavailable", "video_not_found_or_private"),
        ("100", "unavailable", "video_not_found_or_private"),
        (101, "embedding_restricted", "embedding_disabled_by_owner"),
        ("101", "embedding_restricted", "embedding_disabled_by_owner"),
        (150, "embedding_restricted", "embedding_disabled_by_owner"),
        ("150", "embedding_restricted", "embedding_disabled_by_owner"),
        ("region_restricted", "region_restricted", "region_restricted"),
        ("geo-blocked in your country", "region_restricted", "region_restricted"),
        ("video not available in your territory", "region_restricted", "region_restricted"),
        ("request timeout after 6s", "provider_error", "provider_timeout"),
        ("Connection timed out", "provider_error", "provider_timeout"),
        ("network unreachable", "provider_error", "network_or_provider_error"),
        ("503 service unavailable", "provider_error", "network_or_provider_error"),
    ],
)
def test_classify_youtube_error(raw_error: Any, expected_status: str, expected_reason: str) -> None:
    status, reason = classify_youtube_error(raw_error)
    assert status in PLAYABILITY_STATUSES
    assert status == expected_status
    assert reason == expected_reason


# ---------------------------------------------------------------------------
# 3. Strict 11-Character YouTube Video ID Validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("video_id", "expected"),
    [
        ("dQw4w9WgXcQ", True),
        ("fJ9rUzIMcZQ", True),
        ("aB3_cD4-eF5", True),
        ("short", False),
        ("dQw4w9WgXcQ1", False),  # 12 chars
        ("dQw4w9WgXc", False),    # 10 chars
        ("dQw4w9WgXc!", False),   # invalid char
        ("", False),
        ("           ", False),
        (None, False),
        (12345678901, False),
    ],
)
def test_strict_youtube_video_id_validation(video_id: Any, expected: bool) -> None:
    assert is_valid_youtube_video_id(video_id) is expected
    if expected:
        assert YOUTUBE_VIDEO_ID_RE.match(video_id) is not None


# ---------------------------------------------------------------------------
# 4. Track Identity Verification
# ---------------------------------------------------------------------------


def test_verify_track_video_identity_exact_match() -> None:
    assert verify_track_video_identity(
        "Blinding Lights",
        "The Weeknd",
        "Blinding Lights",
        "The Weeknd",
    ) is True


def test_verify_track_video_identity_remaster_and_feat_match() -> None:
    assert verify_track_video_identity(
        "Bohemian Rhapsody",
        "Queen",
        "Bohemian Rhapsody (Remastered 2011)",
        "Queen - Topic",
    ) is True
    assert verify_track_video_identity(
        "Stay",
        "The Kid LAROI",
        "Stay (feat. Justin Bieber) [Official Video]",
        "The Kid LAROI & Justin Bieber",
    ) is True


def test_verify_track_video_identity_rejects_wrong_song_or_artist() -> None:
    assert verify_track_video_identity(
        "Blinding Lights",
        "The Weeknd",
        "Starboy",
        "The Weeknd",
    ) is False
    assert verify_track_video_identity(
        "Hello",
        "Adele",
        "Hello",
        "Lionel Richie",
    ) is False
    assert verify_track_video_identity(
        "Hello",
        "Adele",
        "Hello Goodbye Yesterday Tomorrow",
        "Adele",
    ) is False


@pytest.mark.parametrize(
    ("cand_title", "cand_artist"),
    [
        ("Bohemian Rhapsody (Karaoke Version)", "Sing Along Karaoke"),
        ("Bohemian Rhapsody Acoustic Cover", "Random Guitarist"),
        ("First Time Reaction to Bohemian Rhapsody", "Music Reactor"),
        ("Bohemian Rhapsody Type Beat", "Producer XYZ"),
    ],
)
def test_verify_track_video_identity_rejects_derivatives(cand_title: str, cand_artist: str) -> None:
    assert verify_track_video_identity(
        "Bohemian Rhapsody",
        "Queen",
        cand_title,
        cand_artist,
    ) is False


def test_verify_track_video_identity_allows_derivative_when_expected() -> None:
    assert verify_track_video_identity(
        "Bohemian Rhapsody (Karaoke)",
        "Queen",
        "Bohemian Rhapsody Karaoke Version",
        "Queen",
    ) is True


# ---------------------------------------------------------------------------
# 5. Bounded Retry & Safe Alternative Recovery
# ---------------------------------------------------------------------------


def test_recover_playback_track_finds_verified_same_song_and_excludes_failed_ids() -> None:
    router = _StubRouter([
        [
            {
                "video_id": "BAD11111111",
                "track_name": "Bohemian Rhapsody",
                "artist_name": "Queen",
                "provider_id": "ytmusic_discovery",
            },
            {
                "video_id": "COV22222222",
                "track_name": "Bohemian Rhapsody (Acoustic Cover)",
                "artist_name": "Some Cover Artist",
                "provider_id": "ytmusic_discovery",
            },
            {
                "video_id": "fJ9rUzIMcZQ",
                "track_name": "Bohemian Rhapsody (Remastered 2011)",
                "artist_name": "Queen",
                "provider_id": "ytmusic_discovery",
            },
        ]
    ])
    result = recover_playback_track(
        {
            "track_name": "Bohemian Rhapsody",
            "artist_name": "Queen",
            "embed_url": "https://www.youtube-nocookie.com/embed/BAD11111111",
        },
        error_code=150,
        failed_video_ids=["BAD11111111"],
        router=router,
        max_attempts=2,
    )
    assert result["recovered"] is True
    assert result["playability_status"] == "playable"
    assert result["failure_reason"] == "embedding_disabled_by_owner"
    assert result["attempts"] == 1
    assert result["candidate"] is not None
    assert result["candidate"]["video_id"] == "fJ9rUzIMcZQ"
    assert result["candidate"]["embed_url"] == "https://www.youtube-nocookie.com/embed/fJ9rUzIMcZQ"
    assert result["candidate"]["identity_verified"] is True
    assert result["fallback_external_url"]


def test_recover_playback_track_rejects_unrelated_song_and_invalid_ids() -> None:
    router = _StubRouter([
        [
            {
                "video_id": "NOT_AN_ID",
                "track_name": "Bohemian Rhapsody",
                "artist_name": "Queen",
                "provider_id": "ytmusic_discovery",
            },
            {
                "video_id": "WRG33333333",
                "track_name": "We Will Rock You",
                "artist_name": "Queen",
                "provider_id": "ytmusic_discovery",
            },
        ]
    ])
    result = recover_playback_track(
        {
            "track_name": "Bohemian Rhapsody",
            "artist_name": "Queen",
            "external_url": "https://music.youtube.com/watch?v=BAD11111111",
        },
        error_code=100,
        router=router,
        max_attempts=1,
    )
    assert result["recovered"] is False
    assert result["playability_status"] == "unavailable"
    assert result["failure_reason"] == "video_not_found_or_private"
    assert result["candidate"] is None
    assert result["attempts"] == 1
    assert result["fallback_external_url"] == "https://music.youtube.com/watch?v=BAD11111111"


def test_recover_playback_track_enforces_bounded_retry_cap() -> None:
    router = _StubRouter([
        RuntimeError("transient timeout 1"),
        RuntimeError("transient timeout 2"),
        [],
        [],
        [],
    ])
    result = recover_playback_track(
        {
            "track_name": "Midnight City",
            "artist_name": "M83",
        },
        error_code="timeout",
        router=router,
        max_attempts=10,  # Must be clamped to MAX_RECOVERY_ATTEMPTS (3)
    )
    assert result["recovered"] is False
    assert result["playability_status"] == "unavailable"
    assert result["failure_reason"] == "provider_timeout"
    assert result["attempts"] == MAX_RECOVERY_ATTEMPTS == 3
    assert len(router.calls) == 3
    assert result["fallback_external_url"].startswith("https://music.youtube.com/search?q=")
