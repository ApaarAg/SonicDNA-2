from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("SONICDNA_ENV", "development")
os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app_database import SessionLocal, init_db
from gemini_service import gemini_service
from nl_discovery import run_nl_discovery
from real_catalog import (
    VALID_VOCAL_STATUSES,
    load_real_catalog,
    validate_real_catalog_record,
)
from recommendations import RecRequest, RecommendationService


@pytest.fixture(scope="module")
def db_session():
    init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_real_catalog_vocal_status_audit_and_expansion():
    loaded = load_real_catalog(include_invalid=False, include_extended=True)
    tracks = loaded["tracks"]
    assert len(tracks) >= 534, f"Expected at least 534 preserved tracks, got {len(tracks)}"

    vocal_tracks = []
    for t in tracks:
        vs = t.get("vocal_status")
        assert vs in VALID_VOCAL_STATUSES, f"Track {t.get('track_id')} has invalid vocal_status={vs!r}"
        if vs == "vocal":
            vocal_tracks.append(t)
            assert t.get("license_id") in {"CC0-1.0", "PDM-1.0", "CC-BY-3.0", "CC-BY-4.0"}
            url = str(t.get("audio_url") or t.get("playback_url") or "").strip()
            assert url.startswith(("http://", "https://", "/audio/", "/real-audio/"))

    assert len(vocal_tracks) >= 50, f"Expected >= 50 verified real vocal tracks, got {len(vocal_tracks)}"


def test_validate_real_catalog_record_rejects_invalid_vocal_status():
    loaded = load_real_catalog(include_invalid=False, include_extended=False)
    sample = dict(loaded["tracks"][0])
    sample["vocal_status"] = "fabricated_vocal_status"
    ok, reasons, _ = validate_real_catalog_record(sample)
    assert not ok
    assert any(r.startswith("invalid_vocal_status:") for r in reasons)


def test_recommendation_service_honors_vocal_preferences(db_session):
    svc = RecommendationService(db_session)

    # 1. vocal_preference="vocal"
    res_vocal = svc.generate(
        RecRequest(
            user_id="m11_1_test_user",
            vocal_preference="vocal",
            strict_real_only=True,
            include_extended=True,
            skip_ai_explanations=True,
            use_cache=False,
            limit=10,
        ),
        allow_neutral_fallback=True,
    )
    assert len(res_vocal["tracks"]) >= 5
    for t in res_vocal["tracks"]:
        assert "vocal_status" in t
        assert t["vocal_status"] in {"vocal", "mixed"}

    # 2. vocal_preference="instrumental"
    res_inst = svc.generate(
        RecRequest(
            user_id="m11_1_test_user",
            vocal_preference="instrumental",
            strict_real_only=True,
            include_extended=True,
            skip_ai_explanations=True,
            use_cache=False,
            limit=10,
        ),
        allow_neutral_fallback=True,
    )
    assert len(res_inst["tracks"]) >= 5
    for t in res_inst["tracks"]:
        assert t["vocal_status"] == "instrumental"

    # 3. vocal_preference="mixed" / "both"
    for pref in ("mixed", "both"):
        res_mixed = svc.generate(
            RecRequest(
                user_id="m11_1_test_user",
                vocal_preference=pref,
                strict_real_only=True,
                include_extended=True,
                skip_ai_explanations=True,
                use_cache=False,
                limit=10,
            ),
            allow_neutral_fallback=True,
        )
        statuses = {t["vocal_status"] for t in res_mixed["tracks"]}
        assert "instrumental" in statuses
        assert statuses & {"vocal", "mixed"}

    # 4. Default (no explicit vocal_preference): never all-instrumental
    res_default = svc.generate(
        RecRequest(
            user_id="m11_1_test_user",
            vocal_preference=None,
            strict_real_only=True,
            include_extended=True,
            skip_ai_explanations=True,
            use_cache=False,
            limit=12,
        ),
        allow_neutral_fallback=True,
    )
    default_statuses = [t["vocal_status"] for t in res_default["tracks"]]
    assert any(s in {"vocal", "mixed"} for s in default_statuses), (
        f"Default slate should not be all-instrumental: {default_statuses}"
    )


def test_nl_intent_and_discovery_five_vocal_prompts(db_session):
    prompts_expected = [
        ("Recommend emotional songs with beautiful vocals.", "vocal"),
        ("Find real singers with powerful voices.", "vocal"),
        ("Mix cinematic instrumentals with vocal songs.", "mixed"),
        ("Recommend atmospheric music with both singing and instrumental sections.", "mixed"),
    ]
    for prompt, expected_pref in prompts_expected:
        intent = gemini_service.parse_nl_music_request(prompt)
        assert intent.vocal_preference == expected_pref, f"Prompt {prompt!r} -> {intent.vocal_preference}"

        out = run_nl_discovery(
            db_session,
            user_id="m11_1_nl_user",
            query=prompt,
            include_extended=True,
            limit=10,
        )
        assert out["track_count"] >= 4
        statuses = [t.get("vocal_status") for t in out["tracks"]]
        assert all(s in VALID_VOCAL_STATUSES for s in statuses)
        if expected_pref == "vocal":
            assert all(s in {"vocal", "mixed"} for s in statuses)
        elif expected_pref == "mixed":
            assert "instrumental" in statuses and any(s in {"vocal", "mixed"} for s in statuses)

    # 5th prompt: Hindi indie songs with acoustic instrumentation (honest catalog behavior)
    hindi_prompt = "Find Hindi indie songs with acoustic instrumentation."
    hindi_intent = gemini_service.parse_nl_music_request(hindi_prompt)
    assert hindi_intent.language == "Hindi"
    assert "indie" in hindi_intent.genres

    hindi_out = run_nl_discovery(
        db_session,
        user_id="m11_1_nl_user",
        query=hindi_prompt,
        include_extended=True,
        limit=10,
    )
    # Never fabricates Hindi tracks if none exist; if any are returned, they must be real verified tracks
    for t in hindi_out["tracks"]:
        assert str(t.get("language") or "").lower() == "hindi"
        assert t.get("vocal_status") in VALID_VOCAL_STATUSES
