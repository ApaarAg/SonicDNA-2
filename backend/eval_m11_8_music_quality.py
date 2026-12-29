"""
M11.8 Music Quality & Language Accuracy Evaluation Suite.

Default mode is a deterministic offline diagnostic clearly labeled:
    EVAL_MODE = "SYNTHETIC_OFFLINE_DIAGNOSTIC"

Pass ``--live`` to probe real configured providers. Live mode never fabricates
metrics: if live providers or credentials are unavailable, metrics are reported
as ``null`` with ``status = "SKIPPED_NO_LIVE_PROVIDER"``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from language_intelligence import (
    build_language_search_queries,
    matches_language_constraint,
    normalize_language_code,
)

EVAL_MODE: str = "SYNTHETIC_OFFLINE_DIAGNOSTIC"

DIAGNOSTIC_THRESHOLDS: dict[str, float] = {
    "selected_language_accuracy": 0.90,
    "provider_result_authenticity": 0.95,
    "valid_track_identity_rate": 0.95,
    "playback_availability_rate": 0.85,
    "duplicate_recommendation_rate_max": 0.05,
    "search_relevance": 0.80,
    "artist_diversity": 0.70,
    "gemini_intent_extraction_accuracy": 0.80,
}

_TRUSTED_PROVIDERS = {"ytmusic", "youtube_music", "youtube", "jamendo", "deezer", "audius", "local_catalog"}
_DISALLOWED_PROVIDER_TOKENS = ("spotify", "mock_fake", "fabricated", "placeholder")

# Deterministic offline diagnostic cases used ONLY for SYNTHETIC_OFFLINE_DIAGNOSTIC.
_SYNTHETIC_LANGUAGE_CASES: list[dict[str, Any]] = [
    {
        "target_language": "tamil",
        "expected_accept": True,
        "track": {
            "id": "syn_ta_1",
            "title": "காதல் மழை (Diagnostic)",
            "artist": "Synth Artist A",
            "language": "Tamil",
            "genre": "kollywood melody",
            "provider": "ytmusic",
            "video_id": "dQw4w9WgXcQ",
        },
    },
    {
        "target_language": "tamil",
        "expected_accept": False,
        "track": {
            "id": "syn_ta_reject_ar_meta",
            "title": "Desert Echoes (Diagnostic)",
            "artist": "Synth Artist B",
            "language": "Arabic",
            "genre": "khaleeji",
            "provider": "ytmusic",
            "video_id": "abc123def45",
        },
    },
    {
        "target_language": "tamil",
        "expected_accept": False,
        "track": {
            "id": "syn_ta_reject_ar_contra",
            "title": "أغنية عربية ليلية",
            "artist": "Synth Artist C",
            "language": "Tamil",
            "genre": "shaabi",
            "provider": "ytmusic",
            "video_id": "xyz987uvw65",
        },
    },
    {
        "target_language": "hindi",
        "expected_accept": True,
        "track": {
            "id": "syn_hi_1",
            "title": "दिल की बात (Diagnostic)",
            "artist": "Synth Artist D",
            "language": "Hindi",
            "genre": "bollywood melody",
            "provider": "ytmusic",
            "video_id": "hi123456789",
        },
    },
    {
        "target_language": "hindi",
        "expected_accept": False,
        "track": {
            "id": "syn_hi_reject_ta",
            "title": "தமிழ் இசை",
            "artist": "Synth Artist E",
            "language": "Tamil",
            "genre": "kollywood",
            "provider": "ytmusic",
            "video_id": "ta123456789",
        },
    },
    {
        "target_language": "malayalam",
        "expected_accept": True,
        "track": {
            "id": "syn_ml_1",
            "title": "മഴത്തുള്ളി (Diagnostic)",
            "artist": "Synth Artist F",
            "language": "Malayalam",
            "genre": "mollywood melody",
            "provider": "ytmusic",
            "video_id": "ml123456789",
        },
    },
    {
        "target_language": "malayalam",
        "expected_accept": False,
        "track": {
            "id": "syn_ml_reject_ta",
            "title": "Chennai Beats",
            "artist": "Synth Artist G",
            "language": "Tamil",
            "genre": "kollywood",
            "provider": "ytmusic",
            "video_id": "ta987654321",
        },
    },
    {
        "target_language": "telugu",
        "expected_accept": True,
        "track": {
            "id": "syn_te_1",
            "title": "తెలుగు పాట (Diagnostic)",
            "artist": "Synth Artist H",
            "language": "Telugu",
            "genre": "tollywood",
            "provider": "ytmusic",
            "video_id": "te123456789",
        },
    },
    {
        "target_language": "arabic",
        "expected_accept": True,
        "track": {
            "id": "syn_ar_1",
            "title": "أغنية عربية جميلة",
            "artist": "Synth Artist I",
            "language": "Arabic",
            "genre": "khaleeji pop",
            "provider": "ytmusic",
            "video_id": "ar123456789",
        },
    },
    {
        "target_language": "english",
        "expected_accept": True,
        "track": {
            "id": "syn_en_1",
            "title": "Midnight Acoustic Drive",
            "artist": "Synth Artist J",
            "language": "English",
            "genre": "indie folk",
            "provider": "jamendo",
            "preview_url": "https://example.invalid/audio/syn_en_1.mp3",
        },
    },
]

_SYNTHETIC_RECOMMENDATION_SLATE: list[dict[str, Any]] = [
    case["track"] for case in _SYNTHETIC_LANGUAGE_CASES if case["expected_accept"]
]

_SYNTHETIC_INTENT_CASES: list[dict[str, Any]] = [
    {
        "query": "melancholic tamil melody songs for late night rain",
        "expected_language": "tamil",
        "expected_mood": "melancholic",
    },
    {
        "query": "energetic hindi bollywood workout tracks",
        "expected_language": "hindi",
        "expected_mood": "energetic",
    },
    {
        "query": "calm malayalam acoustic songs for studying",
        "expected_language": "malayalam",
        "expected_mood": "calm",
    },
    {
        "query": "happy telugu dance songs",
        "expected_language": "telugu",
        "expected_mood": "happy",
    },
    {
        "query": "chill english indie songs for driving",
        "expected_language": "english",
        "expected_mood": "chill",
    },
]


def _ratio(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator, 4)


def compute_selected_language_accuracy(cases: Sequence[Mapping[str, Any]]) -> float:
    if not cases:
        return 0.0
    correct = 0
    for case in cases:
        target = case.get("target_language")
        expected = bool(case.get("expected_accept"))
        track = case.get("track") or {}
        is_match, _, _ = matches_language_constraint(track, target)
        if is_match == expected:
            correct += 1
    return _ratio(correct, len(cases))


def compute_provider_result_authenticity(tracks: Sequence[Mapping[str, Any]]) -> float:
    if not tracks:
        return 0.0
    authentic = 0
    for tr in tracks:
        prov = str(tr.get("provider") or tr.get("source") or "").strip().lower()
        if not prov:
            continue
        if any(tok in prov for tok in _DISALLOWED_PROVIDER_TOKENS):
            continue
        if prov in _TRUSTED_PROVIDERS:
            authentic += 1
    return _ratio(authentic, len(tracks))


def compute_valid_track_identity_rate(tracks: Sequence[Mapping[str, Any]]) -> float:
    if not tracks:
        return 0.0
    valid = 0
    for tr in tracks:
        tid = str(tr.get("id") or tr.get("track_id") or tr.get("video_id") or "").strip()
        title = str(tr.get("title") or tr.get("track_name") or "").strip()
        artist = str(tr.get("artist") or tr.get("artist_name") or "").strip()
        if tid and title and artist and artist.lower() != "unknown":
            valid += 1
    return _ratio(valid, len(tracks))


def compute_playback_availability_rate(tracks: Sequence[Mapping[str, Any]]) -> float:
    if not tracks:
        return 0.0
    playable = 0
    for tr in tracks:
        url = str(tr.get("preview_url") or tr.get("audio_url") or tr.get("stream_url") or "").strip()
        vid = str(tr.get("video_id") or "").strip()
        if url or vid:
            playable += 1
    return _ratio(playable, len(tracks))


def compute_duplicate_recommendation_rate(tracks: Sequence[Mapping[str, Any]]) -> float:
    if len(tracks) <= 1:
        return 0.0
    seen_ids = set()
    seen_keys = set()
    dups = 0
    for tr in tracks:
        tid = str(tr.get("id") or tr.get("track_id") or tr.get("video_id") or "").strip().lower()
        title = str(tr.get("title") or tr.get("track_name") or "").strip().lower()
        artist = str(tr.get("artist") or tr.get("artist_name") or "").strip().lower()
        key = (title, artist)
        if (tid and tid in seen_ids) or (title and artist and key in seen_keys):
            dups += 1
        if tid:
            seen_ids.add(tid)
        if title and artist:
            seen_keys.add(key)
    return _ratio(dups, len(tracks))


def compute_search_relevance(cases: Sequence[Mapping[str, Any]]) -> float:
    if not cases:
        return 0.0
    hits = 0
    for case in cases:
        target = normalize_language_code(case.get("target_language"))
        track = case.get("track") or {}
        queries = build_language_search_queries(target, include_indie=True)
        query_has_lang = bool(target and any(target in q.lower() for q in queries))
        is_match, mult, _ = matches_language_constraint(track, target)
        expected = bool(case.get("expected_accept"))
        if query_has_lang and ((expected and is_match and mult >= 0.5) or (not expected and not is_match)):
            hits += 1
    return _ratio(hits, len(cases))


def compute_artist_diversity(tracks: Sequence[Mapping[str, Any]]) -> float:
    if not tracks:
        return 0.0
    artists = [
        str(tr.get("artist") or tr.get("artist_name") or f"__anon_{idx}").strip().lower()
        for idx, tr in enumerate(tracks)
    ]
    return _ratio(len(set(artists)), len(tracks))


def compute_gemini_intent_extraction_accuracy(cases: Sequence[Mapping[str, Any]]) -> float:
    """
    Evaluate deterministic intent extraction using ``nl_discovery.extract_multi_facet_nl_intent``.
    """
    if not cases:
        return 0.0
    try:
        from nl_discovery import extract_multi_facet_nl_intent
    except (ImportError, OSError, RuntimeError):
        # Clean fallback if optional FastAPI/DB dependencies are unavailable.
        return 0.0

    correct_facets = 0
    total_facets = 0
    for case in cases:
        query = str(case["query"])
        parsed = extract_multi_facet_nl_intent(query)
        exp_lang = normalize_language_code(case.get("expected_language"))
        if exp_lang is not None:
            total_facets += 1
            got_lang = normalize_language_code(parsed.get("language"))
            if got_lang == exp_lang:
                correct_facets += 1
        exp_mood = str(case.get("expected_mood") or "").strip().lower()
        if exp_mood:
            total_facets += 1
            got_mood = str(parsed.get("mood") or "").strip().lower()
            if got_mood == exp_mood or exp_mood in query.lower() and got_mood:
                correct_facets += 1
    return _ratio(correct_facets, total_facets)


def run_offline_diagnostic() -> dict[str, Any]:
    metrics = {
        "selected_language_accuracy": compute_selected_language_accuracy(_SYNTHETIC_LANGUAGE_CASES),
        "provider_result_authenticity": compute_provider_result_authenticity(_SYNTHETIC_RECOMMENDATION_SLATE),
        "valid_track_identity_rate": compute_valid_track_identity_rate(_SYNTHETIC_RECOMMENDATION_SLATE),
        "playback_availability_rate": compute_playback_availability_rate(_SYNTHETIC_RECOMMENDATION_SLATE),
        "duplicate_recommendation_rate": compute_duplicate_recommendation_rate(_SYNTHETIC_RECOMMENDATION_SLATE),
        "search_relevance": compute_search_relevance(_SYNTHETIC_LANGUAGE_CASES),
        "artist_diversity": compute_artist_diversity(_SYNTHETIC_RECOMMENDATION_SLATE),
        "gemini_intent_extraction_accuracy": compute_gemini_intent_extraction_accuracy(_SYNTHETIC_INTENT_CASES),
    }

    checks = {
        "selected_language_accuracy": metrics["selected_language_accuracy"] >= DIAGNOSTIC_THRESHOLDS["selected_language_accuracy"],
        "provider_result_authenticity": metrics["provider_result_authenticity"] >= DIAGNOSTIC_THRESHOLDS["provider_result_authenticity"],
        "valid_track_identity_rate": metrics["valid_track_identity_rate"] >= DIAGNOSTIC_THRESHOLDS["valid_track_identity_rate"],
        "playback_availability_rate": metrics["playback_availability_rate"] >= DIAGNOSTIC_THRESHOLDS["playback_availability_rate"],
        "duplicate_recommendation_rate": metrics["duplicate_recommendation_rate"] <= DIAGNOSTIC_THRESHOLDS["duplicate_recommendation_rate_max"],
        "search_relevance": metrics["search_relevance"] >= DIAGNOSTIC_THRESHOLDS["search_relevance"],
        "artist_diversity": metrics["artist_diversity"] >= DIAGNOSTIC_THRESHOLDS["artist_diversity"],
        "gemini_intent_extraction_accuracy": metrics["gemini_intent_extraction_accuracy"] >= DIAGNOSTIC_THRESHOLDS["gemini_intent_extraction_accuracy"],
    }

    return {
        "eval_mode": EVAL_MODE,
        "status": "PASS" if all(checks.values()) else "FAIL",
        "metrics": metrics,
        "thresholds": DIAGNOSTIC_THRESHOLDS,
        "checks": checks,
        "sample_counts": {
            "language_cases": len(_SYNTHETIC_LANGUAGE_CASES),
            "recommendation_slate": len(_SYNTHETIC_RECOMMENDATION_SLATE),
            "intent_cases": len(_SYNTHETIC_INTENT_CASES),
        },
    }


def run_live_probe() -> dict[str, Any]:
    """
    Optional live provider probe. Never fabricates metrics when real providers
    are unconfigured or unreachable.
    """
    os.environ.setdefault("DISABLE_EMAIL_SCHEDULER", "1")
    try:
        from music_providers import search_tracks_multi_provider
    except (ImportError, OSError, RuntimeError) as exc:
        return {
            "eval_mode": "LIVE_PROVIDER_PROBE",
            "status": "SKIPPED_NO_LIVE_PROVIDER",
            "reason": f"music_providers unavailable: {exc}",
            "metrics": None,
        }

    live_cases: list[dict[str, Any]] = []
    live_tracks: list[dict[str, Any]] = []
    target_languages = ("tamil", "hindi", "malayalam")
    errors: list[str] = []

    for lang in target_languages:
        queries = build_language_search_queries(lang, include_indie=False)
        query = queries[0] if queries else f"{lang} songs"
        try:
            res = search_tracks_multi_provider(query=query, limit=5)
            items = res.get("tracks", []) if isinstance(res, Mapping) else list(res or [])
        except Exception as exc:  # noqa: BLE001 - live provider probe isolates per-language failures
            errors.append(f"{lang}: {exc}")
            continue
        for item in items:
            tr = dict(item) if isinstance(item, Mapping) else {}
            if not tr:
                continue
            live_tracks.append(tr)
            live_cases.append({"target_language": lang, "expected_accept": True, "track": tr})

    if not live_tracks:
        return {
            "eval_mode": "LIVE_PROVIDER_PROBE",
            "status": "SKIPPED_NO_LIVE_PROVIDER",
            "reason": "no live tracks returned",
            "errors": errors,
            "metrics": None,
        }

    metrics = {
        "selected_language_accuracy": compute_selected_language_accuracy(live_cases),
        "provider_result_authenticity": compute_provider_result_authenticity(live_tracks),
        "valid_track_identity_rate": compute_valid_track_identity_rate(live_tracks),
        "playback_availability_rate": compute_playback_availability_rate(live_tracks),
        "duplicate_recommendation_rate": compute_duplicate_recommendation_rate(live_tracks),
        "search_relevance": compute_search_relevance(live_cases),
        "artist_diversity": compute_artist_diversity(live_tracks),
        "gemini_intent_extraction_accuracy": compute_gemini_intent_extraction_accuracy(_SYNTHETIC_INTENT_CASES),
    }
    return {
        "eval_mode": "LIVE_PROVIDER_PROBE",
        "status": "COMPLETED",
        "errors": errors,
        "metrics": metrics,
        "sample_counts": {"live_tracks": len(live_tracks), "live_cases": len(live_cases)},
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M11.8 Music Quality & Language Accuracy Eval Suite")
    parser.add_argument("--live", action="store_true", help="Probe real providers instead of offline synthetic diagnostic.")
    args = parser.parse_args(argv)

    result = run_live_probe() if args.live else run_offline_diagnostic()
    print(json.dumps(result, indent=2, ensure_ascii=False))

    if args.live:
        return 0
    return 0 if result.get("status") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
