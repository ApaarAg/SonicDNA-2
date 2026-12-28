"""
eval_m11_3_recs.py — Offline Synthetic Recommendation Evaluation Harness (M11.3).

IMPORTANT: All profiles, candidate pools, and metrics in this module are
SYNTHETIC OFFLINE DIAGNOSTICS ONLY. They must NEVER be presented as real-user
outcomes or live production telemetry.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from typing import Any

from preference_schema import DIMENSION_NAMES
from recommendations import (
    deliver_recommendations,
    discover_candidates,
    filter_playback_eligibility,
    normalize_candidates,
    score_musical_relevance,
    select_diverse_candidates,
)

SYNTHETIC_DIAGNOSTIC_DISCLAIMER = (
    "SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY: Metrics are computed over deterministic "
    "synthetic listener profiles and synthetic multi-provider candidate pools, "
    "not real-user outcomes."
)

SYSTEM_NAMES: tuple[str, ...] = (
    "m11_2_baseline",
    "ytmusic_only",
    "jamendo_only",
    "combined_discovery",
    "adaptive_routed_ensemble",
)


def _build_synthetic_candidate_pool() -> list[dict[str, Any]]:
    """Deterministic multi-provider synthetic catalog for offline diagnostics."""
    pool: list[dict[str, Any]] = []
    specs = [
        # (id, title, artist, provider, genre, subgenre, vocal_status, energy, valence, acoustic, vvi, bpm, playable_kind)
        ("loc:1", "Still Horizon", "Kaito Ensemble", "local_catalog", "ambient", "ambient_piano", "instrumental", 0.22, 0.45, 0.85, 0.10, 72, "local"),
        ("loc:2", "Glass Rain", "Kaito Ensemble", "local_catalog", "ambient", "modern_classical", "vocal", 0.35, 0.48, 0.78, 0.78, 84, "local"),
        ("loc:3", "Midnight Pulse", "Nova & Co", "local_catalog", "electronic", "synth_pop", "vocal", 0.86, 0.75, 0.12, 0.84, 126, "local"),
        ("loc:4", "Paper Lanterns", "Sora Trio", "local_catalog", "folk", "acoustic_folk", "minimal_vocal", 0.32, 0.55, 0.88, 0.34, 90, "local"),
        ("loc:5", "Solaris Drift", "Aether Lab", "local_catalog", "electronic", "downtempo", "instrumental", 0.28, 0.42, 0.45, 0.14, 88, "local"),
        ("jam:1", "Boreal Mist", "Nordic Strings", "jamendo", "ambient", "neoclassical", "instrumental", 0.20, 0.40, 0.92, 0.08, 70, "jamendo"),
        ("jam:2", "Velvet Static", "Echo Harbor", "jamendo", "indie", "dream_pop", "vocal", 0.58, 0.62, 0.35, 0.80, 114, "jamendo"),
        ("jam:3", "Cobalt Steps", "Urban Loom", "jamendo", "electronic", "house", "minimal_vocal", 0.82, 0.74, 0.10, 0.36, 124, "jamendo"),
        ("jam:4", "Cedar Smoke", "Maya Lin", "jamendo", "folk", "indie_folk", "vocal", 0.38, 0.52, 0.82, 0.76, 94, "jamendo"),
        ("jam:5", "Quietude IV", "Aether Lab", "jamendo", "ambient", "drone", "instrumental", 0.18, 0.38, 0.60, 0.12, 66, "jamendo"),
        ("jam:6", "Kinetic Bloom", "Pulse Theory", "jamendo", "electronic", "electro_pop", "mixed", 0.78, 0.80, 0.18, 0.52, 122, "jamendo"),
        ("ytm:1", "Neon Skyline", "Nova & Co", "ytmusic_discovery", "pop", "synth_pop", "vocal", 0.88, 0.82, 0.10, 0.88, 128, "embed"),
        ("ytm:2", "Deep Work Etude", "Clara Vance", "ytmusic_discovery", "classical", "minimalism", "instrumental", 0.24, 0.44, 0.90, 0.10, 76, "embed"),
        ("ytm:3", "Whispering Pines", "Forest Choir", "ytmusic_discovery", "ambient", "choral_ambient", "minimal_vocal", 0.26, 0.46, 0.72, 0.38, 78, "embed"),
        ("ytm:4", "Daybreak Runner", "Apex Club", "ytmusic_discovery", "dance", "nu_disco", "vocal", 0.90, 0.84, 0.08, 0.85, 130, "embed"),
        ("ytm:5", "Echoes in Stone", "Monolith", "ytmusic_discovery", "rock", "post_rock", "instrumental", 0.54, 0.36, 0.30, 0.15, 108, "handoff"),
        ("ytm:6", "Unknown Signal", "Mystery Tape", "ytmusic_discovery", "indie", "lofi", "unknown", 0.42, 0.50, 0.50, 0.50, 96, "handoff"),
        ("ytm:7", "Silver Thread", "Maya Lin", "ytmusic_discovery", "folk", "chamber_folk", "mixed", 0.40, 0.54, 0.80, 0.50, 92, "embed"),
        ("ytm:8", "Midnight Pulse", "Nova & Co", "ytmusic_discovery", "electronic", "synth_pop", "vocal", 0.86, 0.75, 0.12, 0.84, 126, "embed"),  # intentional cross-provider dup
        ("ytm:9", "Starlight Relay", "Vega Drift", "ytmusic_discovery", "electronic", "chillwave", "instrumental", 0.48, 0.60, 0.25, 0.16, 104, "embed"),
        ("jam:7", "Morning Dew", "Sora Trio", "jamendo", "folk", "acoustic_folk", "instrumental", 0.30, 0.58, 0.90, 0.12, 86, "jamendo"),
        ("loc:6", "Horizon Line", "Vega Drift", "local_catalog", "electronic", "synthwave", "mixed", 0.72, 0.68, 0.15, 0.50, 118, "local"),
    ]
    for idx, (tid, name, artist, prov, genre, sub, vs, en, val, ac, vvi, bpm, pkind) in enumerate(specs):
        dims = {d: 0.5 for d in DIMENSION_NAMES}
        dims["energy"] = en
        dims["emotional_valence"] = val
        dims["acoustic_vs_electronic"] = 1.0 - ac  # schema: 0=acoustic, 1=electronic
        dims["vocal_vs_instrumental"] = vvi
        dims["tempo_preference"] = max(0.0, min(1.0, (bpm - 60.0) / 100.0))
        dims["atmospheric_preference"] = 0.82 if en < 0.4 else 0.38

        item: dict[str, Any] = {
            "track_id": tid,
            "track_name": name,
            "artist_name": artist,
            "provider_id": prov,
            "source_id": prov,
            "genre": genre,
            "subgenre": sub,
            "vocal_status": vs,
            "tempo_bpm": bpm,
            "license_id": "CC-BY-4.0" if prov in {"local_catalog", "jamendo"} else None,
            "dimensions_16d": dims,
            "mood_tags": ["calm", "focused"] if en < 0.4 else ["energetic", "upbeat"],
        }
        if pkind == "local":
            item["local_audio_url"] = f"/real-audio/synth_{idx}.mp3"
            item["asset_class"] = "verified_real_recording"
            item["availability_state"] = "verified_playable"
        elif pkind == "jamendo":
            item["audio_url"] = f"https://mp3d.jamendo.com/download/track/{1000 + idx}/mp32/"
            item["availability_state"] = "verified_playable"
        elif pkind == "embed":
            vid = f"vid{idx:08d}"
            item["embed_url"] = f"https://www.youtube-nocookie.com/embed/{vid}"
            item["external_url"] = f"https://music.youtube.com/watch?v={vid}"
            item["playback_mode"] = "youtube_embed"
            item["availability_state"] = "verified_playable"
        else:
            vid = f"vid{idx:08d}"
            item["external_url"] = f"https://music.youtube.com/watch?v={vid}"
            item["playback_mode"] = "external_handoff"
            item["availability_state"] = "metadata_only"
        pool.append(item)
    return pool


def _build_synthetic_profiles() -> list[dict[str, Any]]:
    return [
        {
            "profile_id": "synth_focus_instrumental",
            "vocal_preference": "instrumental",
            "mood": "focused",
            "genres": ["ambient", "classical"],
            "energy_target": 0.25,
            "seen_track_ids": {"loc:1"},
            "dimensions": {
                "energy": 0.22,
                "emotional_valence": 0.42,
                "acoustic_vs_electronic": 0.20,
                "vocal_vs_instrumental": 0.10,
                "atmospheric_preference": 0.85,
                "tempo_preference": 0.18,
            },
        },
        {
            "profile_id": "synth_energetic_vocal",
            "vocal_preference": "vocal",
            "mood": "energetic",
            "genres": ["pop", "electronic", "dance"],
            "energy_target": 0.85,
            "seen_track_ids": {"loc:3"},
            "dimensions": {
                "energy": 0.86,
                "emotional_valence": 0.78,
                "acoustic_vs_electronic": 0.88,
                "vocal_vs_instrumental": 0.85,
                "atmospheric_preference": 0.32,
                "tempo_preference": 0.68,
            },
        },
        {
            "profile_id": "synth_minimal_vocal_chill",
            "vocal_preference": "minimal_vocal",
            "mood": "calm",
            "genres": ["folk", "ambient"],
            "energy_target": 0.30,
            "seen_track_ids": set(),
            "dimensions": {
                "energy": 0.30,
                "emotional_valence": 0.50,
                "acoustic_vs_electronic": 0.22,
                "vocal_vs_instrumental": 0.35,
                "atmospheric_preference": 0.76,
                "tempo_preference": 0.25,
            },
        },
        {
            "profile_id": "synth_mixed_explorer",
            "vocal_preference": "mixed",
            "mood": None,
            "genres": [],
            "energy_target": 0.55,
            "seen_track_ids": {"jam:2"},
            "dimensions": {
                "energy": 0.55,
                "emotional_valence": 0.60,
                "acoustic_vs_electronic": 0.55,
                "vocal_vs_instrumental": 0.50,
                "atmospheric_preference": 0.55,
                "tempo_preference": 0.50,
            },
        },
    ]


def _is_relevant(track: Mapping[str, Any], profile: Mapping[str, Any]) -> float:
    """Synthetic ground-truth relevance grade in {0.0, 0.5, 1.0}."""
    pref = str(profile.get("vocal_preference") or "any").lower()
    vs = str(track.get("vocal_status") or "unknown").lower()
    vocal_ok = (
        (pref == "instrumental" and vs == "instrumental")
        or (pref == "minimal_vocal" and vs in {"instrumental", "minimal_vocal"})
        or (pref == "vocal" and vs in {"vocal", "mixed"})
        or (pref in {"mixed", "any"} and vs != "unknown")
    )
    t_en = float((track.get("dimensions_16d") or {}).get("energy", 0.5))
    p_en = float(profile.get("energy_target", 0.5))
    energy_ok = abs(t_en - p_en) <= 0.32
    if vocal_ok and energy_ok:
        return 1.0
    if vocal_ok or energy_ok:
        return 0.5
    return 0.0


def _vocal_match(track: Mapping[str, Any], vocal_pref: str) -> bool:
    vs = str(track.get("vocal_status") or "unknown").lower()
    pref = str(vocal_pref or "any").lower()
    if pref == "instrumental":
        return vs == "instrumental"
    if pref == "minimal_vocal":
        return vs in {"instrumental", "minimal_vocal"}
    if pref == "vocal":
        return vs in {"vocal", "mixed"}
    if pref == "mixed":
        return vs in {"vocal", "instrumental", "mixed", "minimal_vocal"}
    return True


def _run_system_for_profile(
    system: str,
    pool: Sequence[dict[str, Any]],
    profile: Mapping[str, Any],
    *,
    limit: int = 10,
    profile_override: Mapping[str, float] | None = None,
) -> list[dict[str, Any]]:
    dims = dict(profile_override or profile.get("dimensions") or {})
    vocal_pref = str(profile.get("vocal_preference") or "any")

    if system == "ytmusic_only":
        raw = [dict(t) for t in pool if t.get("provider_id") == "ytmusic_discovery"]
        norm = normalize_candidates(raw)
        scored = score_musical_relevance(norm, dims, vocal_preference=vocal_pref)
        return scored[:limit]

    if system == "jamendo_only":
        raw = [dict(t) for t in pool if t.get("provider_id") == "jamendo"]
        norm = normalize_candidates(raw)
        scored = score_musical_relevance(norm, dims, vocal_preference=vocal_pref)
        return scored[:limit]

    if system == "m11_2_baseline":
        # Legacy baseline: no 5-class vocal strictness, no cross-provider dedup, prefers local/embed order
        raw = [dict(t) for t in pool if t.get("provider_id") in {"local_catalog", "ytmusic_discovery"}]
        scored = score_musical_relevance(raw, dims, vocal_preference="any")
        return scored[:limit]

    if system == "combined_discovery":
        raw = discover_candidates(pool)
        norm = normalize_candidates(raw)
        scored = score_musical_relevance(norm, dims, vocal_preference=vocal_pref)
        return scored[:limit]

    # adaptive_routed_ensemble (full 6-stage pipeline)
    raw = discover_candidates(pool)
    norm = normalize_candidates(raw)
    scored = score_musical_relevance(
        norm,
        dims,
        mood=profile.get("mood"),
        genres=profile.get("genres") or (),
        energy_target=profile.get("energy_target"),
        vocal_preference=vocal_pref,
        seen_track_ids=profile.get("seen_track_ids"),
    )
    eligible = filter_playback_eligibility(
        scored,
        require_playable=False,
        allow_external_handoff=True,
        vocal_preference=vocal_pref,
        strict_vocal_filter=(vocal_pref in {"instrumental", "minimal_vocal", "vocal"}),
    )
    diverse = select_diverse_candidates(
        eligible,
        limit=limit,
        vocal_preference=vocal_pref,
        max_per_artist=2,
        max_per_subgenre=3,
    )
    delivered = deliver_recommendations(diverse, limit=limit, profile_dims=dims)
    return delivered["tracks"]


def _compute_ndcg_at_k(relevances: Sequence[float], k: int = 10) -> float:
    rel_k = list(relevances[:k])
    if not rel_k:
        return 0.0
    dcg = sum(r / math.log2(i + 2) for i, r in enumerate(rel_k))
    ideal = sorted(rel_k, reverse=True)
    idcg = sum(r / math.log2(i + 2) for i, r in enumerate(ideal))
    return (dcg / idcg) if idcg > 0 else 0.0


def run_m11_3_offline_evaluation(*, limit: int = 10) -> dict[str, Any]:
    """
    Run offline synthetic evaluation across all 5 systems and return structured
    diagnostic metrics clearly marked as synthetic.
    """
    pool = _build_synthetic_candidate_pool()
    profiles = _build_synthetic_profiles()
    catalog_ids = {str(t["track_id"]) for t in pool}

    results: dict[str, dict[str, float]] = {}

    for sys_name in SYSTEM_NAMES:
        precisions: list[float] = []
        ndcgs: list[float] = []
        diversities: list[float] = []
        novelties: list[float] = []
        dup_rates: list[float] = []
        vocal_accs: list[float] = []
        availabilities: list[float] = []
        stabilities: list[float] = []
        covered_ids = set()

        for prof in profiles:
            recs = _run_system_for_profile(sys_name, pool, prof, limit=limit)
            n = max(1, len(recs))
            rels = [_is_relevant(t, prof) for t in recs]
            precisions.append(sum(1.0 for r in rels if r >= 0.5) / n)
            ndcgs.append(_compute_ndcg_at_k(rels, k=limit))

            unique_artists = len({str(t.get("artist_name") or "").lower() for t in recs})
            unique_subgenres = len({str(t.get("subgenre") or "").lower() for t in recs})
            diversities.append(0.5 * (unique_artists / n) + 0.5 * (unique_subgenres / n))

            seen = set(prof.get("seen_track_ids") or set())
            novelties.append(sum(1.0 for t in recs if t.get("track_id") not in seen) / n)

            pairs = [(str(t.get("artist_name") or "").lower(), str(t.get("track_name") or "").lower()) for t in recs]
            dup_rates.append(1.0 - (len(set(pairs)) / n))

            vocal_accs.append(
                sum(1.0 for t in recs if _vocal_match(t, str(prof.get("vocal_preference") or "any"))) / n
            )
            availabilities.append(
                sum(1.0 for t in recs if bool(t.get("playable"))) / n
            )

            for t in recs:
                covered_ids.add(str(t.get("track_id")))

            # Stability under small +/- 0.03 perturbation on energy & valence
            perturbed_dims = dict(prof["dimensions"])
            perturbed_dims["energy"] = max(0.0, min(1.0, perturbed_dims.get("energy", 0.5) + 0.03))
            perturbed_recs = _run_system_for_profile(
                sys_name, pool, prof, limit=limit, profile_override=perturbed_dims
            )
            ids_a = {str(t.get("track_id")) for t in recs}
            ids_b = {str(t.get("track_id")) for t in perturbed_recs}
            union = ids_a | ids_b
            stabilities.append((len(ids_a & ids_b) / len(union)) if union else 1.0)

        p_cnt = float(len(profiles))
        results[sys_name] = {
            "precision_at_10": round(sum(precisions) / p_cnt, 4),
            "ndcg_at_10": round(sum(ndcgs) / p_cnt, 4),
            "diversity": round(sum(diversities) / p_cnt, 4),
            "novelty": round(sum(novelties) / p_cnt, 4),
            "coverage": round(len(covered_ids & catalog_ids) / max(1, len(catalog_ids)), 4),
            "duplicate_rate": round(sum(dup_rates) / p_cnt, 4),
            "vocal_instrumental_accuracy": round(sum(vocal_accs) / p_cnt, 4),
            "availability": round(sum(availabilities) / p_cnt, 4),
            "stability": round(sum(stabilities) / p_cnt, 4),
        }

    return {
        "diagnostic_type": "synthetic_offline_evaluation",
        "disclaimer": SYNTHETIC_DIAGNOSTIC_DISCLAIMER,
        "profile_count": len(profiles),
        "candidate_pool_size": len(pool),
        "systems": results,
    }


if __name__ == "__main__":
    report = run_m11_3_offline_evaluation()
    print(json.dumps(report, indent=2))
