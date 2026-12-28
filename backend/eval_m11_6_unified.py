"""
eval_m11_6_unified.py — Offline Synthetic Unified Intelligence Evaluation (M11.6).

IMPORTANT: All profiles, candidate pools, and metrics in this module are
SYNTHETIC OFFLINE DIAGNOSTICS ONLY. They must NEVER be presented as real-user
outcomes or live production telemetry.
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Mapping, Sequence

from eval_m11_3_recs import _build_synthetic_candidate_pool, _build_synthetic_profiles
from gemini_service import gemini_service
from preference_schema import DIMENSION_NAMES
from recommendations import normalize_candidates, score_musical_relevance

SYNTHETIC_DIAGNOSTIC_DISCLAIMER = (
    "SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY: Metrics are computed over deterministic "
    "synthetic listener profiles, synthetic multi-provider candidate pools, and "
    "offline NL queries, not real-user outcomes."
)


def _cosine_sim(a: Mapping[str, float], b: Mapping[str, float]) -> float:
    keys = [k for k in DIMENSION_NAMES if k in a or k in b]
    if not keys:
        return 0.0
    va = [float(a.get(k, 0.5)) for k in keys]
    vb = [float(b.get(k, 0.5)) for k in keys]
    dot = sum(x * y for x, y in zip(va, vb))
    na = math.sqrt(sum(x * x for x in va))
    nb = math.sqrt(sum(y * y for y in vb))
    if na <= 1e-9 or nb <= 1e-9:
        return 0.0
    return dot / (na * nb)


def _ndcg_at_k(relevances: Sequence[float], k: int = 5) -> float:
    top = list(relevances[:k])
    if not top:
        return 0.0
    dcg = sum(rel / math.log2(idx + 2) for idx, rel in enumerate(top))
    ideal = sorted(relevances, reverse=True)[:k]
    idcg = sum(rel / math.log2(idx + 2) for idx, rel in enumerate(ideal))
    return (dcg / idcg) if idcg > 1e-9 else 0.0


def _enrich_pool_for_unified_eval(pool: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    enriched: List[Dict[str, Any]] = []
    for idx, item in enumerate(pool):
        row = dict(item)
        prov = str(row.get("provider_id") or "")
        # Deterministic synthetic familiarity vs novelty score in [0, 1]
        row["familiarity_score"] = (
            0.85 if prov == "ytmusic_discovery" and idx % 2 == 0
            else 0.55 if prov == "local_catalog"
            else 0.25
        )
        row["novelty_score"] = round(1.0 - row["familiarity_score"], 4)
        enriched.append(row)
    return enriched


def evaluate_feedback_adaptation_lift(
    pool: Sequence[Dict[str, Any]],
    profiles: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Measure NDCG@5 lift after simulated positive/negative feedback updates."""
    norm_pool = normalize_candidates([dict(t) for t in pool])
    baseline_ndcgs: List[float] = []
    adapted_ndcgs: List[float] = []

    for prof in profiles:
        target_dims = dict(prof.get("dimensions") or {})
        vocal_pref = str(prof.get("vocal_preference") or "any")
        # Cold/unadapted profile starts neutral (0.5 across dimensions)
        neutral_dims = {d: 0.5 for d in DIMENSION_NAMES}

        def _rel(t: Mapping[str, Any]) -> float:
            t_dims = t.get("dimensions_16d") or {}
            sim = _cosine_sim(t_dims, target_dims)
            vs = str(t.get("vocal_status") or "unknown").lower()
            vocal_ok = (
                (vocal_pref == "instrumental" and vs == "instrumental")
                or (vocal_pref == "minimal_vocal" and vs in {"instrumental", "minimal_vocal"})
                or (vocal_pref == "vocal" and vs in {"vocal", "mixed"})
                or (vocal_pref in {"mixed", "any"})
            )
            return sim if vocal_ok else sim * 0.4

        base_ranked = score_musical_relevance(norm_pool, neutral_dims, vocal_preference="any")
        baseline_ndcgs.append(_ndcg_at_k([_rel(t) for t in base_ranked], k=5))

        # Simulate 2 positive feedback signals shifting profile toward target_dims
        adapted_dims = {
            d: round(0.25 * neutral_dims[d] + 0.75 * float(target_dims.get(d, 0.5)), 4)
            for d in DIMENSION_NAMES
        }
        adapted_ranked = score_musical_relevance(norm_pool, adapted_dims, vocal_preference=vocal_pref)
        adapted_ndcgs.append(_ndcg_at_k([_rel(t) for t in adapted_ranked], k=5))

    base_mean = round(sum(baseline_ndcgs) / max(len(baseline_ndcgs), 1), 4)
    adapt_mean = round(sum(adapted_ndcgs) / max(len(adapted_ndcgs), 1), 4)
    return {
        "baseline_ndcg_at_5": base_mean,
        "adapted_ndcg_at_5": adapt_mean,
        "ndcg_lift": round(adapt_mean - base_mean, 4),
    }


def evaluate_repetition_reduction(
    pool: Sequence[Dict[str, Any]],
    profiles: Sequence[Mapping[str, Any]],
    *,
    k: int = 5,
) -> Dict[str, Any]:
    """Measure repetition reduction across consecutive turns using exclude_track_ids."""
    norm_pool = normalize_candidates([dict(t) for t in pool])
    overlap_rates_without_excl: List[float] = []
    overlap_rates_with_excl: List[float] = []

    for prof in profiles:
        dims = dict(prof.get("dimensions") or {})
        vocal_pref = str(prof.get("vocal_preference") or "any")
        turn1 = score_musical_relevance(norm_pool, dims, vocal_preference=vocal_pref)[:k]
        turn1_ids = {str(t.get("track_id")) for t in turn1 if t.get("track_id")}

        # Without exclude_track_ids, turn 2 repeats turn 1
        turn2_no_excl = score_musical_relevance(norm_pool, dims, vocal_preference=vocal_pref)[:k]
        t2_no_ids = {str(t.get("track_id")) for t in turn2_no_excl if t.get("track_id")}
        overlap_rates_without_excl.append(len(turn1_ids & t2_no_ids) / max(len(turn1_ids), 1))

        # With exclude_track_ids
        filtered_pool = [t for t in norm_pool if str(t.get("track_id")) not in turn1_ids]
        turn2_excl = score_musical_relevance(filtered_pool, dims, vocal_preference=vocal_pref)[:k]
        t2_excl_ids = {str(t.get("track_id")) for t in turn2_excl if t.get("track_id")}
        overlap_rates_with_excl.append(len(turn1_ids & t2_excl_ids) / max(len(turn1_ids), 1))

    no_excl_mean = round(sum(overlap_rates_without_excl) / max(len(overlap_rates_without_excl), 1), 4)
    with_excl_mean = round(sum(overlap_rates_with_excl) / max(len(overlap_rates_with_excl), 1), 4)
    return {
        "repeat_rate_without_exclude": no_excl_mean,
        "repeat_rate_with_exclude": with_excl_mean,
        "repetition_reduction": round(no_excl_mean - with_excl_mean, 4),
    }


def evaluate_exploration_familiarity_shift(
    pool: Sequence[Dict[str, Any]],
    profiles: Sequence[Mapping[str, Any]],
    *,
    k: int = 5,
) -> Dict[str, Any]:
    """Measure novelty/discovery shift between low (0.1) and high (0.9) exploration_ratio."""
    enriched_by_id = {
        str(row.get("track_id")): row
        for row in _enrich_pool_for_unified_eval(pool)
        if row.get("track_id")
    }
    norm_pool = normalize_candidates([dict(t) for t in pool])
    for t in norm_pool:
        meta = enriched_by_id.get(str(t.get("track_id"))) or {}
        t["familiarity_score"] = meta.get("familiarity_score", 0.5)
        t["novelty_score"] = meta.get("novelty_score", 0.5)
    nov_low: List[float] = []
    nov_high: List[float] = []

    def _rerank_with_exploration(tracks: Sequence[Dict[str, Any]], ratio: float) -> List[Dict[str, Any]]:
        scored_rows = []
        for t in tracks:
            rel = float(t.get("match_score") or 50.0) / 100.0
            nov = float(t.get("novelty_score") or 0.5)
            fam = float(t.get("familiarity_score") or 0.5)
            blended = (1.0 - ratio) * (0.7 * rel + 0.3 * fam) + ratio * (0.4 * rel + 0.6 * nov)
            scored_rows.append((blended, t))
        scored_rows.sort(key=lambda pair: pair[0], reverse=True)
        return [row[1] for row in scored_rows[:k]]

    for prof in profiles:
        dims = dict(prof.get("dimensions") or {})
        vocal_pref = str(prof.get("vocal_preference") or "any")
        base_scored = score_musical_relevance(norm_pool, dims, vocal_preference=vocal_pref)
        low_top = _rerank_with_exploration(base_scored, 0.10)
        high_top = _rerank_with_exploration(base_scored, 0.90)
        nov_low.append(sum(float(t.get("novelty_score", 0.5)) for t in low_top) / max(len(low_top), 1))
        nov_high.append(sum(float(t.get("novelty_score", 0.5)) for t in high_top) / max(len(high_top), 1))

    low_mean = round(sum(nov_low) / max(len(nov_low), 1), 4)
    high_mean = round(sum(nov_high) / max(len(nov_high), 1), 4)
    return {
        "mean_novelty_at_0_1": low_mean,
        "mean_novelty_at_0_9": high_mean,
        "exploration_novelty_shift": round(high_mean - low_mean, 4),
    }


def evaluate_acoustic_similarity_integration(
    pool: Sequence[Dict[str, Any]],
    *,
    k: int = 5,
) -> Dict[str, Any]:
    """Measure cosine similarity lift when ranking around a seed track's acoustic 16D vector."""
    norm_pool = normalize_candidates([dict(t) for t in pool])
    seed_tracks = [norm_pool[0], norm_pool[2]]
    baseline_sims: List[float] = []
    acoustic_sims: List[float] = []

    for seed in seed_tracks:
        seed_id = seed.get("track_id")
        seed_dims = seed.get("dimensions_16d") or {}
        candidates = [t for t in norm_pool if t.get("track_id") != seed_id]

        # Unpersonalized neutral order
        neutral = score_musical_relevance(candidates, {d: 0.5 for d in DIMENSION_NAMES}, vocal_preference="any")[:k]
        baseline_sims.append(
            sum(_cosine_sim(seed_dims, t.get("dimensions_16d") or {}) for t in neutral) / max(len(neutral), 1)
        )

        # Acoustic-similarity-weighted ranking
        acoustic = score_musical_relevance(candidates, seed_dims, vocal_preference=str(seed.get("vocal_status") or "any"))[:k]
        acoustic_sims.append(
            sum(_cosine_sim(seed_dims, t.get("dimensions_16d") or {}) for t in acoustic) / max(len(acoustic), 1)
        )

    base_mean = round(sum(baseline_sims) / max(len(baseline_sims), 1), 4)
    ac_mean = round(sum(acoustic_sims) / max(len(acoustic_sims), 1), 4)
    return {
        "baseline_acoustic_cosine": base_mean,
        "integrated_acoustic_cosine": ac_mean,
        "acoustic_similarity_lift": round(ac_mean - base_mean, 4),
    }


def evaluate_multi_facet_nl_intent_accuracy() -> Dict[str, Any]:
    """Evaluate offline NL intent parsing across multi-facet queries."""
    cases = [
        {
            "query": "Atmospheric electronic music with warm textures, a gradual build, and minimal vocals",
            "expected": {
                "vocal_preference": {"minimal_vocal", "instrumental"},
                "energy_progression": {"gradual_build"},
            },
        },
        {
            "query": "High-energy workout rhythm with upbeat electronic beats",
            "expected": {
                "activity": {"workout", "exercise_high_energy"},
            },
        },
        {
            "query": "Relaxing instrumental focus study music",
            "expected": {
                "vocal_preference": {"instrumental"},
            },
        },
        {
            "query": "Unfamiliar acoustic indie gems for late night unwind",
            "expected": {
                "familiarity_mode": {"unfamiliar"},
            },
        },
    ]

    total_facets = 0
    matched_facets = 0
    for case in cases:
        parsed = gemini_service.parse_nl_music_request(case["query"])
        parsed_dict = parsed.model_dump() if hasattr(parsed, "model_dump") else dict(parsed)
        for facet_key, allowed_vals in case["expected"].items():
            total_facets += 1
            actual = str(parsed_dict.get(facet_key) or "").strip().lower()
            if actual in {v.lower() for v in allowed_vals}:
                matched_facets += 1

    accuracy = round(matched_facets / max(total_facets, 1), 4)
    return {
        "queries_evaluated": len(cases),
        "facets_checked": total_facets,
        "facets_matched": matched_facets,
        "multi_facet_intent_accuracy": accuracy,
    }


def run_m11_6_unified_evaluation() -> Dict[str, Any]:
    """Run all M11.6 offline synthetic diagnostics and return structured summary."""
    pool = _build_synthetic_candidate_pool()
    profiles = _build_synthetic_profiles()

    feedback_metrics = evaluate_feedback_adaptation_lift(pool, profiles)
    repetition_metrics = evaluate_repetition_reduction(pool, profiles)
    exploration_metrics = evaluate_exploration_familiarity_shift(pool, profiles)
    acoustic_metrics = evaluate_acoustic_similarity_integration(pool)
    nl_metrics = evaluate_multi_facet_nl_intent_accuracy()

    return {
        "disclaimer": SYNTHETIC_DIAGNOSTIC_DISCLAIMER,
        "feedback_adaptation": feedback_metrics,
        "repetition_reduction": repetition_metrics,
        "exploration_familiarity_shift": exploration_metrics,
        "acoustic_similarity": acoustic_metrics,
        "multi_facet_nl_intent": nl_metrics,
    }


if __name__ == "__main__":
    print(json.dumps(run_m11_6_unified_evaluation(), indent=2))
