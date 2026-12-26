"""
run_m8_benchmark.py — M8 Independent M7 Audit & Multi-Seed Evaluation Laboratory.

Independently audits the M7 benchmark (`run_m7_benchmark.py`, `recommendations.py`,
`evaluation.py`) and runs a rigorous 5-seed × 20-profile benchmark with:
  - Realistic stochastic observation noise on `observed_16d`
  - Independent non-linear holdout relevance labels (Gaussian RBF + latent dimension
    salience + pairwise feature interactions + stochastic taste noise + perturbed
    context weights — NOT computed from m7_v2's exact formula!)
  - Four evaluated strategies:
      1. baseline_popularity
      2. m6_v1
      3. m7_v2
      4. m8_v3_candidate  (local experimental confidence-calibrated + MMR diversity reranker)
  - Mean, std, and 95% confidence intervals (1.96 * std / sqrt(n)) across 5 seeds
  - Quantitative audit findings explaining leakage risks, ILD_A=1.000, ILD_G=0.353,
    and confidence calibration metrics.

Does NOT modify `recommendations.py`, `run_m7_benchmark.py`, or `evaluation.py`.

Usage:
  python run_m8_benchmark.py
  python run_m8_benchmark.py --k 10 --output ..\\docs\\product\\m8_benchmark_results.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import random
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

_BACKEND_DIR = Path(__file__).resolve().parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app_database import Base, GenomeSnapshot as AppGenomeSnapshot, User as AppUser
from evaluation import (
    _EVAL_CONTEXT_TARGETS,
    compute_artist_concentration,
    compute_catalog_coverage,
    compute_context_relevance,
    compute_duplicate_rate,
    compute_ndcg_at_k,
    compute_negative_preference_violation_rate,
    compute_precision_at_k,
    compute_recall_at_k,
    intra_list_diversity,
    novelty,
)
from independent_catalog import INDEPENDENT_CATALOG, get_catalog_stats
from preference_schema import DIMENSION_NAMES
from recommendations import (
    _CANONICAL_CONTEXT_PRIORS,
    RecRequest,
    RecommendationService,
)
from run_m7_benchmark import _build_synthetic_profiles

SEEDS: Tuple[int, ...] = (42, 101, 202, 303, 404)
STRATEGIES: Tuple[str, ...] = (
    "baseline_popularity",
    "m6_v1",
    "m7_v2",
    "m8_v3_candidate",
)

# Observation noise scale per profile archetype (realistic mismatch between
# observed quiz/behavior vector and true latent listener taste)
_PROFILE_OBS_NOISE_STD: Dict[str, float] = {
    "cold_start": 0.22,
    "contradictory": 0.20,
    "changing_moods": 0.18,
    "sparse_feedback": 0.16,
    "experimental": 0.12,
    "broad": 0.12,
}
_DEFAULT_OBS_NOISE_STD = 0.10


def _clamp01(value: Any, default: float = 0.5) -> float:
    try:
        v = float(value)
        if not math.isfinite(v):
            return default
        return max(0.0, min(1.0, v))
    except (TypeError, ValueError):
        return default


def _stats(values: Sequence[float]) -> Dict[str, float]:
    n = len(values)
    if n == 0:
        return {"mean": 0.0, "std": 0.0, "ci95": 0.0, "n": 0}
    mean = sum(values) / n
    if n < 2:
        return {"mean": round(mean, 4), "std": 0.0, "ci95": 0.0, "n": n}
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    std = math.sqrt(max(0.0, var))
    ci95 = 1.96 * std / math.sqrt(n)
    return {
        "mean": round(mean, 4),
        "std": round(std, 4),
        "ci95": round(ci95, 4),
        "n": n,
    }


def _pairwise_ild_16d(tracks: Sequence[Mapping[str, Any]], k: int = 10) -> float:
    """Mean pairwise normalized Euclidean distance in 16D feature space over top-K."""
    items = list(tracks or [])[:k]
    if len(items) < 2:
        return 0.0
    vecs: List[List[float]] = []
    for t in items:
        feats = t.get("track_features") or t.get("dimensions_16d") or t.get("dimensions") or {}
        vecs.append([_clamp01(feats.get(d, 0.5)) for d in DIMENSION_NAMES])
    total = 0.0
    pairs = 0
    for i in range(len(vecs)):
        for j in range(i + 1, len(vecs)):
            sq = sum((vecs[i][m] - vecs[j][m]) ** 2 for m in range(len(DIMENSION_NAMES)))
            total += math.sqrt(sq / len(DIMENSION_NAMES))
            pairs += 1
    return round(total / pairs, 4) if pairs else 0.0


def _pearson_r(xs: Sequence[float], ys: Sequence[float]) -> float:
    n = len(xs)
    if n < 2 or n != len(ys):
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx < 1e-9 or dy < 1e-9:
        return 0.0
    return round(num / (dx * dy), 4)


def _calibration_metrics(preds: Sequence[float], labels: Sequence[float]) -> Dict[str, float]:
    """Compute Brier score, 10-bin ECE, and Pearson r for predicted match probs vs binary relevance."""
    n = len(preds)
    if n == 0 or n != len(labels):
        return {"brier_score": 0.0, "ece_10bin": 0.0, "pearson_r": 0.0, "mean_pred": 0.0, "base_rate": 0.0}
    brier = sum((p - y) ** 2 for p, y in zip(preds, labels)) / n
    bins: List[List[Tuple[float, float]]] = [[] for _ in range(10)]
    for p, y in zip(preds, labels):
        idx = min(9, max(0, int(p * 10)))
        bins[idx].append((p, y))
    ece = 0.0
    for b in bins:
        if not b:
            continue
        avg_p = sum(x[0] for x in b) / len(b)
        avg_y = sum(x[1] for x in b) / len(b)
        ece += (len(b) / n) * abs(avg_p - avg_y)
    return {
        "brier_score": round(brier, 4),
        "ece_10bin": round(ece, 4),
        "pearson_r": _pearson_r(preds, labels),
        "mean_pred": round(sum(preds) / n, 4),
        "base_rate": round(sum(labels) / n, 4),
    }


def _perturb_observed_16d(
    profile: Mapping[str, Any],
    rng: random.Random,
) -> Dict[str, float]:
    """Add independent stochastic observation noise to the profile's observed 16D vector."""
    sigma = _PROFILE_OBS_NOISE_STD.get(str(profile.get("name") or ""), _DEFAULT_OBS_NOISE_STD)
    base_obs = profile["observed_16d"]
    noisy: Dict[str, float] = {}
    for d in DIMENSION_NAMES:
        noisy[d] = _clamp01(float(base_obs.get(d, 0.5)) + rng.gauss(0.0, sigma))
    return noisy


def _independent_holdout_relevance(
    profile: Mapping[str, Any],
    rng: random.Random,
    *,
    top_n: int = 25,
) -> Tuple[Set[str], Dict[str, float], Dict[str, float]]:
    """
    Compute INDEPENDENT holdout relevance labels NOT using m7_v2's exact formula:
      - Listener-specific latent dimension salience weights (LogNormal)
      - Gaussian RBF affinity (non-linear penalty for large mismatches)
      - Pairwise sonic interaction terms (energy×valence, acoustic×lyrical, rhythm×tempo)
      - Perturbed holdout context targets (independent of _CANONICAL_CONTEXT_PRIORS)
      - Independent stochastic taste noise N(0, 0.045) per track
    Returns (relevant_ids, graded_relevance_3_2_1, full_utility_map).
    """
    true_16d = profile["true_16d"]
    disliked_t = {str(x).strip().lower() for x in (profile.get("disliked_tracks") or ())}
    disliked_a = {str(x).strip().lower() for x in (profile.get("disliked_artists") or ())}
    target_region = str(profile.get("region") or "").strip().lower()
    mode = str(profile.get("mode") or "")
    ctx = str(profile.get("context_tag") or "").strip().lower()

    # Listener-specific random dimension salience (different from m7_v2's flat/conf weights)
    salience: Dict[str, float] = {
        d: math.exp(rng.gauss(0.0, 0.35)) for d in DIMENSION_NAMES
    }
    sal_sum = sum(salience.values()) or 1.0

    # Perturbed context target (decoupled from _CANONICAL_CONTEXT_PRIORS / _EVAL_CONTEXT_TARGETS)
    ctx_target: Dict[str, float] = {}
    if ctx in _EVAL_CONTEXT_TARGETS:
        for d, v in _EVAL_CONTEXT_TARGETS[ctx].items():
            ctx_target[d] = _clamp01(float(v) + rng.gauss(0.0, 0.07))

    # Latent interaction weights specific to this listener
    w_ev = rng.uniform(-0.04, 0.06)
    w_al = rng.uniform(-0.03, 0.06)
    w_rt = rng.uniform(-0.02, 0.06)

    scored: List[Tuple[float, str]] = []
    util_map: Dict[str, float] = {}
    for entry in INDEPENDENT_CATALOG:
        tid = str(entry["track_id"]).lower()
        tname = str(entry["track_name"]).strip().lower()
        aname = str(entry["artist_name"]).strip().lower()
        if tname in disliked_t or tid in disliked_t or aname in disliked_a:
            continue

        t_16d = dict(entry["dimensions"])

        # Gaussian RBF affinity with listener-specific salience
        w_sq = sum(
            salience[d] * ((float(true_16d[d]) - float(t_16d.get(d, 0.5))) ** 2)
            for d in DIMENSION_NAMES
        ) / sal_sum
        rbf_sim = math.exp(-3.2 * w_sq)

        # Pairwise sonic interactions
        u_ev = 1.0 - abs(
            (float(true_16d["energy"]) - 0.5) * (float(true_16d["emotional_valence"]) - 0.5)
            - (float(t_16d.get("energy", 0.5)) - 0.5) * (float(t_16d.get("emotional_valence", 0.5)) - 0.5)
        )
        u_al = 1.0 - abs(
            (1.0 - float(true_16d["acoustic_vs_electronic"])) * float(true_16d["lyrical_importance"])
            - (1.0 - float(t_16d.get("acoustic_vs_electronic", 0.5))) * float(t_16d.get("lyrical_importance", 0.5))
        )
        u_rt = 1.0 - abs(
            float(true_16d["rhythmic_complexity"]) * float(true_16d["tempo_preference"])
            - float(t_16d.get("rhythmic_complexity", 0.5)) * float(t_16d.get("tempo_preference", 0.5))
        )
        interaction = w_ev * u_ev + w_al * u_al + w_rt * u_rt

        # Independent context utility
        ctx_bonus = 0.0
        if ctx_target:
            c_err = sum(abs(float(t_16d.get(d, 0.5)) - v) for d, v in ctx_target.items()) / len(ctx_target)
            ctx_bonus = (0.55 - c_err) * 0.14

        # Mode utility (different functional form/magnitudes from m7_v2)
        mode_bonus = 0.0
        nov = float(entry.get("novelty_score", 0.5))
        if mode == "cultural_exploration":
            if entry["region"] == target_region:
                mode_bonus = 0.06
            elif entry["region"] != "global_english":
                mode_bonus = 0.03
        elif mode == "experimental_discovery":
            mode_bonus = 0.07 * math.sqrt(max(0.0, nov))
        elif mode == "comfort":
            mode_bonus = 0.05 * math.sqrt(max(0.0, 1.0 - nov))

        # Independent stochastic taste noise
        taste_noise = rng.gauss(0.0, 0.045)
        utility = rbf_sim + interaction + ctx_bonus + mode_bonus + taste_noise
        scored.append((utility, tid))
        util_map[tid] = utility

    scored.sort(key=lambda pair: pair[0], reverse=True)
    rel_ids: Set[str] = set()
    graded: Dict[str, float] = {}
    for rank, (_, tid) in enumerate(scored[:top_n]):
        rel_ids.add(tid)
        if rank < 5:
            graded[tid] = 3.0
        elif rank < 12:
            graded[tid] = 2.0
        else:
            graded[tid] = 1.0
    return rel_ids, graded, util_map


def _track_pair_similarity(a: Mapping[str, Any], b: Mapping[str, Any]) -> float:
    """Pairwise similarity in [0, 1] combining 16D closeness, canonical genre, subgenre, and region."""
    fa = a.get("dimensions_16d") or {}
    fb = b.get("dimensions_16d") or {}
    sq = sum((_clamp01(fa.get(d, 0.5)) - _clamp01(fb.get(d, 0.5))) ** 2 for d in DIMENSION_NAMES)
    sim_16d = max(0.0, 1.0 - math.sqrt(sq / len(DIMENSION_NAMES)))

    same_genre = 1.0 if str(a.get("genre") or "").lower() == str(b.get("genre") or "").lower() else 0.0
    same_subgenre = 1.0 if str(a.get("subgenre") or "").lower() == str(b.get("subgenre") or "").lower() else 0.0
    same_region = 1.0 if str(a.get("region") or "").lower() == str(b.get("region") or "").lower() else 0.0

    return max(0.0, min(1.0, 0.50 * sim_16d + 0.28 * same_genre + 0.12 * same_subgenre + 0.10 * same_region))


def _run_m8_v3_candidate(
    svc: RecommendationService,
    req: RecRequest,
    *,
    limit: int = 16,
) -> Tuple[List[Dict[str, Any]], List[float]]:
    """
    Local experimental `m8_v3_candidate` strategy evaluated cleanly inside run_m8_benchmark.py:
      1. Confidence-calibrated 16D scoring (shrinks uncertain dimensions toward neutral weight
         and dynamically adjusts long/short-term blend by mean confidence).
      2. Maximal Marginal Relevance (MMR) reranking optimizing relevance vs pairwise
         16D + genre + subgenre + region diversity.
      3. Calibrated predicted match probability in [0, 1] via logistic scaling.
    """
    profile_ctx = svc._load_user_profile_context(req)
    mode = svc._normalize_mode(req.mode, req.intent, req.mood)
    mood_norm = svc._normalize_mood(req.mood)
    region = profile_ctx["region"]
    pool_region = svc._resolve_region_pool_key(region)
    target_ind_region = svc._resolve_independent_region(region)

    try:
        interp = svc.local_llm.interpret_archetype(
            profile_ctx["legacy_genome"],
            profile_ctx["archetype"],
            profile_ctx["shadow_archetype"],
        )
    except Exception:
        interp = {}
    target_moods = interp.get("target_moods", ["chill", "contemplative"])
    adjacent_genres = interp.get("adjacent_genres", ["indie"])
    default_genre = "indie"
    for g in adjacent_genres:
        resolved = svc._resolve_track_genre(g, default_genre="", region=pool_region)
        if resolved:
            default_genre = resolved
            break

    raw_cands = svc._gather_candidates(
        mode=mode,
        effective_region=region,
        pool_region=pool_region,
        mood=mood_norm or req.mood,
        intent=req.intent,
        default_genre=default_genre,
        archetype=profile_ctx["archetype"],
        target_moods=target_moods,
        adjacent_genres=adjacent_genres,
    )
    validated = svc._validate_candidates(
        raw_cands,
        region=target_ind_region or pool_region,
        default_genre=default_genre,
    )
    eligible = svc.filter_eligibility(validated)

    disliked_t = (
        {str(t).strip().lower() for t in (req.disliked_tracks or []) if str(t).strip()}
        | profile_ctx["disliked_tracks_extra"]
    )
    disliked_a = (
        {str(a).strip().lower() for a in (req.disliked_artists or []) if str(a).strip()}
        | profile_ctx["disliked_artists_extra"]
    )
    eligible, _ = svc.filter_negative_preferences(
        eligible,
        disliked_tracks=disliked_t,
        disliked_artists=disliked_a,
    )

    user_16d = profile_ctx["dims_16d"]
    conf_map = profile_ctx.get("dim_confidence") or {}
    unc_map = profile_ctx.get("dim_uncertainty") or {}
    short_16d = profile_ctx.get("short_term_16d") or user_16d
    mean_conf = sum(_clamp01(conf_map.get(d, 0.5)) for d in DIMENSION_NAMES) / len(DIMENSION_NAMES)

    # Confidence-calibrated weights: shrink toward uniform prior when uncertainty is high
    cal_weights: Dict[str, float] = {}
    for d in DIMENSION_NAMES:
        c = _clamp01(conf_map.get(d, 0.5))
        u = _clamp01(unc_map.get(d, 0.25))
        cal_weights[d] = 0.35 + 0.65 * (c / (c + u + 0.25))

    # Score every eligible candidate
    scored: List[Tuple[float, float, Dict[str, Any]]] = []
    for track in eligible:
        t_16d = track.get("dimensions_16d") or {}
        sim_long, _ = svc._compute_16d_similarity(user_16d, t_16d, weights=cal_weights)
        sim_short, _ = svc._compute_16d_similarity(short_16d, t_16d, weights=cal_weights)
        alpha_long = 0.65 + 0.25 * mean_conf
        sim_blend = alpha_long * sim_long + (1.0 - alpha_long) * sim_short

        mood_adj, ctx_adj = svc.adjust_context(
            track,
            mood_norm=mood_norm,
            context_tag=req.context_tag,
            strategy="m7_v2",
        )
        # Mildly dampen context weight so it doesn't overfit exact priors
        ctx_adj *= 0.80

        nov_unc_adj = svc.adjust_novelty_and_uncertainty(
            track,
            profile_ctx=profile_ctx,
            req=req,
            mode=mode,
            sim_16d=sim_blend,
            mood_adj=mood_adj,
            target_ind_region=target_ind_region,
            strategy="m7_v2",
        )

        # Mild catalog-backed preference bonus to avoid ungrounded non-catalog tracks
        is_ind = str(track.get("provenance") or "").startswith("sonicdna_")
        cat_bonus = 0.04 if is_ind else 0.0

        total = 0.68 * sim_blend + mood_adj + ctx_adj + nov_unc_adj + cat_bonus
        scored.append((total, sim_blend, track))

    scored.sort(key=lambda x: (x[0], -int(x[2].get("popularity", 50) or 50)), reverse=True)

    # MMR Diversity Reranking (mode-adaptive lambda)
    mmr_lambda = 0.76
    if mode in {"experimental_discovery", "cultural_exploration"}:
        mmr_lambda = 0.66
    elif mode == "comfort":
        mmr_lambda = 0.84

    # Candidate shortlist for fast, deterministic MMR
    candidates_mmr = scored[: min(80, len(scored))]
    selected: List[Dict[str, Any]] = []
    sel_raw_scores: List[float] = []
    sel_tracks_meta: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()
    seen_pairs: Set[Tuple[str, str]] = set()
    artist_counts: Dict[str, int] = {}

    if candidates_mmr:
        scores_vals = [x[0] for x in candidates_mmr]
        s_min, s_max = min(scores_vals), max(scores_vals)
        s_span = max(1e-6, s_max - s_min)
    else:
        s_min, s_span = 0.0, 1.0

    remaining = list(candidates_mmr)
    while len(selected) < limit and remaining:
        best_idx = -1
        best_mmr = -1e9
        for idx, (tot, sim_b, tr) in enumerate(remaining):
            t_id = str(tr.get("track_id") or tr.get("id") or "").strip().lower()
            pair = (str(tr.get("name", "")).strip().lower(), str(tr.get("artist", "")).strip().lower())
            artist = str(tr.get("artist", "")).split(",")[0].strip().lower()
            if (t_id and t_id in seen_ids) or pair in seen_pairs:
                continue
            if artist_counts.get(artist, 0) >= 1:
                continue

            norm_rel = (tot - s_min) / s_span
            if not sel_tracks_meta:
                mmr = norm_rel
            else:
                max_sim = max(_track_pair_similarity(tr, prev) for prev in sel_tracks_meta)
                mmr = mmr_lambda * norm_rel - (1.0 - mmr_lambda) * max_sim

            if mmr > best_mmr:
                best_mmr = mmr
                best_idx = idx

        if best_idx < 0:
            break
        tot, sim_b, tr = remaining.pop(best_idx)
        t_id = str(tr.get("track_id") or tr.get("id") or "").strip().lower()
        pair = (str(tr.get("name", "")).strip().lower(), str(tr.get("artist", "")).strip().lower())
        artist = str(tr.get("artist", "")).split(",")[0].strip().lower()
        if t_id:
            seen_ids.add(t_id)
        seen_pairs.add(pair)
        artist_counts[artist] = artist_counts.get(artist, 0) + 1
        sel_tracks_meta.append(tr)
        sel_raw_scores.append(tot)

        track_out = dict(tr)
        track_out["track_id"] = tr.get("track_id") or tr.get("id")
        track_out["track_name"] = tr.get("name", "")
        track_out["artist_name"] = tr.get("artist", "")
        track_out["track_features"] = dict(tr.get("dimensions_16d") or {})
        track_out["match_score"] = int(round(max(50.0, min(99.0, 50.0 + 48.0 * sim_b))))
        selected.append(track_out)

    # Calibrated match probabilities via temperature-scaled logistic
    probs: List[float] = []
    if sel_raw_scores:
        mean_s = sum(sel_raw_scores) / len(sel_raw_scores)
        for s in sel_raw_scores:
            z = max(-6.0, min(6.0, (s - mean_s + 0.05) * 4.5))
            probs.append(1.0 / (1.0 + math.exp(-z)))
    return selected, probs


def _build_audit_findings(profiles: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Quantitatively audit M7 benchmark & recommendation pipeline."""
    cat_stats = get_catalog_stats()
    raw_genre_count = len(cat_stats.get("genres") or {})
    unique_artists = int(cat_stats.get("unique_artists") or 0)
    total_tracks = int(cat_stats.get("total_tracks") or 0)

    # Quantify |observed_16d - true_16d| in M7's 20 profiles
    per_profile_mae: List[Dict[str, Any]] = []
    all_diffs: List[float] = []
    low_noise_count = 0
    for p in profiles:
        diffs = [abs(float(p["observed_16d"][d]) - float(p["true_16d"][d])) for d in DIMENSION_NAMES]
        mae = sum(diffs) / len(diffs)
        all_diffs.extend(diffs)
        if mae < 0.02:
            low_noise_count += 1
        per_profile_mae.append({"profile": p["name"], "mae_obs_vs_true": round(mae, 4)})

    # Check exact overlap between _CANONICAL_CONTEXT_PRIORS and _EVAL_CONTEXT_TARGETS
    ctx_keys_rec = set(_CANONICAL_CONTEXT_PRIORS.keys())
    ctx_keys_eval = set(_EVAL_CONTEXT_TARGETS.keys())
    exact_ctx_match = (_CANONICAL_CONTEXT_PRIORS == _EVAL_CONTEXT_TARGETS)

    return {
        "ild_a_explanation": {
            "observed_m6_v1": 1.000,
            "observed_m7_v2": 1.000,
            "catalog_total_tracks": total_tracks,
            "catalog_unique_artists": unique_artists,
            "tracks_per_artist_ratio": round(total_tracks / max(1, unique_artists), 4),
            "artist_cap_enforced": "max_per_artist=1 in rerank_for_diversity() for both m6_v1 and m7_v2",
            "slate_limit": 16,
            "forced_hhi": round(1.0 / 16.0, 4),
            "forced_max_share": round(1.0 / 16.0, 4),
            "verdict": (
                "ILD_A=1.000 and Artist Gini=0.000 are mechanically forced by the hard "
                "max_per_artist=1 constraint combined with a 1-track-per-artist catalog "
                "(260 tracks / 260 unique artists). They do not distinguish ranking diversity "
                "between m6_v1 and m7_v2."
            ),
        },
        "ild_g_explanation": {
            "observed_m6_v1": 0.353,
            "observed_m7_v2": 0.353,
            "raw_catalog_genres": raw_genre_count,
            "canonical_collapsed_genres": 15,
            "genre_collapse_ratio": round(15.0 / max(1, raw_genre_count), 4),
            "metric_formula": "len(set(collapsed_genres)) / len(tracks) over full limit=16 slate (not K=10)",
            "implied_unique_genres_per_16_tracks": round(0.353 * 16, 2),
            "verdict": (
                "ILD_G stayed 0.353 because: (1) _resolve_track_genre() collapses 79 distinct "
                "catalog subgenres into only 15 canonical buckets; (2) evaluation.py evaluates "
                "unique_genres_ratio on all 16 returned tracks rather than K=10; and "
                "(3) m7_v2's reranker caps `subgenre <= 2`, not collapsed canonical `genre`, "
                "producing ~5.65 unique canonical genres per 16-track slate for both strategies."
            ),
        },
        "leakage_and_circularity": {
            "m7_low_noise_profiles_mae_lt_0_02": low_noise_count,
            "total_profiles": len(profiles),
            "m7_global_mae_obs_vs_true": round(sum(all_diffs) / max(1, len(all_diffs)), 4),
            "context_priors_exact_match_eval_targets": exact_ctx_match,
            "shared_context_keys": sorted(ctx_keys_rec & ctx_keys_eval),
            "m7_per_profile_obs_mae": per_profile_mae,
            "verdict": (
                f"{low_noise_count}/{len(profiles)} M7 profiles have observed_16d within MAE < 0.02 "
                "of true_16d (near-noiseless leakage). In addition, _CANONICAL_CONTEXT_PRIORS in "
                "recommendations.py is identical to _EVAL_CONTEXT_TARGETS in evaluation.py, meaning "
                "m7_v2 directly optimizes the exact target dictionary used to score Context Relevance. "
                "Ground-truth relevance in M7 also shares unweighted 16D distance and identical mode "
                "bonuses with the ranker, and lacks stochastic taste noise or multi-seed CIs."
            ),
        },
        "catalog_mismatch_note": (
            "RecommendationService merges INDEPENDENT_CATALOG (260 tracks) with PlaylistGenerator "
            "regional pools and LocalLLM offline archetype candidates, whereas M7 ground-truth "
            "relevance only grades the 260 INDEPENDENT_CATALOG tracks. Non-catalog tracks are "
            "implicitly graded as 0 relevance."
        ),
        "confidence_initialization_note": (
            "In recommendations.py _load_user_profile_context(), snapshots without alpha/beta "
            "are initialized with alpha=max(0.4, val*8.0), beta=max(0.4, (1-val)*8.0) and "
            "evidence_count=1 uniformly across all profiles, limiting confidence differentiation."
        ),
    }


def run_benchmark(*, k: int = 10) -> Dict[str, Any]:
    base_profiles = _build_synthetic_profiles()
    catalog_size = len(INDEPENDENT_CATALOG)
    ind_track_ids = {str(e["track_id"]).lower() for e in INDEPENDENT_CATALOG}

    audit_findings = _build_audit_findings(base_profiles)

    per_seed_summary: Dict[str, List[Dict[str, float]]] = {s: [] for s in STRATEGIES}
    cal_preds: Dict[str, List[float]] = {s: [] for s in STRATEGIES}
    cal_labels: Dict[str, List[float]] = {s: [] for s in STRATEGIES}
    non_catalog_fractions: Dict[str, List[float]] = {s: [] for s in STRATEGIES}

    for seed in SEEDS:
        rng = random.Random(seed)
        engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

        # Build noisy observations and independent holdout relevance per profile
        noisy_profiles: List[Dict[str, Any]] = []
        holdout_rel: Dict[str, Tuple[Set[str], Dict[str, float], Dict[str, float]]] = {}
        for p in base_profiles:
            p_copy = dict(p)
            p_copy["observed_16d"] = _perturb_observed_16d(p, rng)
            noisy_profiles.append(p_copy)
            holdout_rel[p["name"]] = _independent_holdout_relevance(p, rng, top_n=25)

        with TestSession() as db:
            user_ids: Dict[str, str] = {}
            for p in noisy_profiles:
                uid = str(uuid.uuid4())
                user_ids[p["name"]] = uid
                db.add(AppUser(id=uid, username=f"m8_{seed}_{p['name']}", email=f"m8_{seed}_{p['name']}@example.com"))
                db.flush()
                db.add(
                    AppGenomeSnapshot(
                        id=str(uuid.uuid4()),
                        user_id=uid,
                        archetype_name=p["archetype"],
                        shadow_archetype="The Maverick",
                        region=p["region"],
                        genome=json.dumps(p["observed_16d"]),
                    )
                )
            db.commit()

            svc = RecommendationService(db)

            for strategy in STRATEGIES:
                slates: List[List[Dict[str, Any]]] = []
                precisions: List[float] = []
                recalls: List[float] = []
                ndcgs: List[float] = []
                ild_artists: List[float] = []
                ild_genres: List[float] = []
                ild_genres_k: List[float] = []
                ild_16d: List[float] = []
                novelties: List[float] = []
                dup_rates: List[float] = []
                neg_viols: List[float] = []
                ginis: List[float] = []
                ctx_rels: List[float] = []

                for p in noisy_profiles:
                    rel_ids, graded, _ = holdout_rel[p["name"]]
                    req = RecRequest(
                        user_id=user_ids[p["name"]],
                        mode=p["mode"],
                        mood=p["mood"],
                        region=p["region"],
                        context_tag=p["context_tag"],
                        exploration_ratio=p["exploration_ratio"],
                        disliked_tracks=p["disliked_tracks"],
                        disliked_artists=p["disliked_artists"],
                        ranking_strategy=("m7_v2" if strategy == "m8_v3_candidate" else strategy),
                        use_cache=False,
                    )

                    if strategy == "m8_v3_candidate":
                        tracks, probs = _run_m8_v3_candidate(svc, req, limit=16)
                    else:
                        resp = svc.generate(req)
                        tracks = resp.get("tracks") or []
                        probs = [
                            _clamp01((float(t.get("match_score") or 50.0) - 50.0) / 50.0)
                            for t in tracks
                        ]

                    slates.append(tracks)

                    # Track non-catalog fraction
                    non_cat = sum(
                        1 for t in tracks
                        if str(t.get("track_id") or t.get("id") or "").lower() not in ind_track_ids
                    )
                    non_catalog_fractions[strategy].append(non_cat / max(1, len(tracks)))

                    # Calibration data on top-K
                    for t, prob in zip(tracks[:k], probs[:k]):
                        tid = str(t.get("track_id") or t.get("id") or "").lower()
                        cal_preds[strategy].append(prob)
                        cal_labels[strategy].append(1.0 if tid in rel_ids else 0.0)

                    precisions.append(compute_precision_at_k(tracks, rel_ids, k=k))
                    recalls.append(compute_recall_at_k(tracks, rel_ids, k=k))
                    ndcgs.append(compute_ndcg_at_k(tracks, graded, k=k))
                    ild_full = intra_list_diversity(tracks)
                    ild_k = intra_list_diversity(tracks[:k])
                    ild_artists.append(ild_full["unique_artists_ratio"])
                    ild_genres.append(ild_full["unique_genres_ratio"])
                    ild_genres_k.append(ild_k["unique_genres_ratio"])
                    ild_16d.append(_pairwise_ild_16d(tracks, k=k))
                    novelties.append(novelty(tracks)["inverse_popularity"])
                    dup_rates.append(compute_duplicate_rate(tracks))
                    neg_viols.append(
                        compute_negative_preference_violation_rate(
                            tracks,
                            disliked_tracks=p["disliked_tracks"],
                            disliked_artists=p["disliked_artists"],
                        )
                    )
                    ginis.append(compute_artist_concentration(tracks)["gini"])
                    ctx_r = compute_context_relevance(tracks, p["context_tag"])
                    if ctx_r is not None:
                        ctx_rels.append(ctx_r)

                coverage = compute_catalog_coverage(slates, catalog_size=catalog_size)
                per_seed_summary[strategy].append({
                    "seed": float(seed),
                    "precision_at_k": sum(precisions) / len(precisions),
                    "recall_at_k": sum(recalls) / len(recalls),
                    "ndcg_at_k": sum(ndcgs) / len(ndcgs),
                    "ild_unique_artists": sum(ild_artists) / len(ild_artists),
                    "ild_unique_genres": sum(ild_genres) / len(ild_genres),
                    "ild_unique_genres_at_k": sum(ild_genres_k) / len(ild_genres_k),
                    "ild_16d_at_k": sum(ild_16d) / len(ild_16d),
                    "catalog_coverage": coverage,
                    "novelty": sum(novelties) / len(novelties),
                    "duplicate_rate": sum(dup_rates) / len(dup_rates),
                    "negative_preference_violation_rate": sum(neg_viols) / len(neg_viols),
                    "artist_gini": sum(ginis) / len(ginis),
                    "context_relevance": sum(ctx_rels) / len(ctx_rels) if ctx_rels else 0.0,
                })

    metric_keys = (
        "precision_at_k",
        "recall_at_k",
        "ndcg_at_k",
        "ild_unique_artists",
        "ild_unique_genres",
        "ild_unique_genres_at_k",
        "ild_16d_at_k",
        "catalog_coverage",
        "novelty",
        "duplicate_rate",
        "negative_preference_violation_rate",
        "artist_gini",
        "context_relevance",
    )

    strategies_out: Dict[str, Any] = {}
    for s in STRATEGIES:
        rows = per_seed_summary[s]
        strategies_out[s] = {
            "metrics": {mk: _stats([r[mk] for r in rows]) for mk in metric_keys},
            "calibration": _calibration_metrics(cal_preds[s], cal_labels[s]),
            "non_catalog_track_fraction": round(
                sum(non_catalog_fractions[s]) / max(1, len(non_catalog_fractions[s])), 4
            ),
            "per_seed": [{k_: round(v_, 4) if k_ != "seed" else int(v_) for k_, v_ in r.items()} for r in rows],
        }

    return {
        "benchmark_version": "m8_v1",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "k": int(k),
        "seeds": list(SEEDS),
        "seed_count": len(SEEDS),
        "profile_count_per_seed": len(base_profiles),
        "total_profile_evaluations_per_strategy": len(SEEDS) * len(base_profiles),
        "methodology_notes": {
            "observation_noise": "Gaussian N(0, sigma) per dimension; sigma in [0.10, 0.22] by profile type.",
            "holdout_relevance": (
                "Independent non-linear listener utility: LogNormal dimension salience weights, "
                "Gaussian RBF affinity, pairwise sonic interactions, perturbed context targets "
                "(decoupled from _CANONICAL_CONTEXT_PRIORS), and N(0, 0.045) taste noise."
            ),
            "confidence_interval": "95% CI = 1.96 * sample_std / sqrt(n_seeds), n_seeds = 5.",
            "commercial_claims": (
                "Controlled synthetic-listener benchmark on the 260-track local catalog. "
                "Zero superiority claim is made over Spotify or any commercial service."
            ),
        },
        "catalog_stats": get_catalog_stats(),
        "audit_findings": audit_findings,
        "strategies": strategies_out,
    }


def _print_report(report: Mapping[str, Any]) -> None:
    k = report["k"]
    print(
        f"\nSonicDNA M8 Independent Multi-Seed Benchmark "
        f"(K={k}, Seeds={report['seeds']}, Profiles/Seed={report['profile_count_per_seed']})"
    )
    print("-" * 138)
    print(
        f"{'Strategy':<21}"
        f"{'P@10 (±CI)':>14}{'R@10 (±CI)':>14}{'NDCG@10 (±CI)':>15}"
        f"{'ILD_A':>7}{'ILD_G':>7}{'ILD16D':>8}{'Cov':>8}{'Nov':>7}"
        f"{'Dup%':>6}{'NegV%':>7}{'Gini':>6}{'CtxRel':>8}{'NonCat%':>9}"
    )
    print("-" * 138)
    for strat in STRATEGIES:
        sdata = report["strategies"][strat]
        m = sdata["metrics"]
        p10 = f"{m['precision_at_k']['mean']:.4f}±{m['precision_at_k']['ci95']:.3f}"
        r10 = f"{m['recall_at_k']['mean']:.4f}±{m['recall_at_k']['ci95']:.3f}"
        n10 = f"{m['ndcg_at_k']['mean']:.4f}±{m['ndcg_at_k']['ci95']:.3f}"
        print(
            f"{strat:<21}"
            f"{p10:>14}{r10:>14}{n10:>15}"
            f"{m['ild_unique_artists']['mean']:>7.3f}"
            f"{m['ild_unique_genres']['mean']:>7.3f}"
            f"{m['ild_16d_at_k']['mean']:>8.4f}"
            f"{m['catalog_coverage']['mean']:>8.4f}"
            f"{m['novelty']['mean']:>7.3f}"
            f"{m['duplicate_rate']['mean']*100:>5.2f}%"
            f"{m['negative_preference_violation_rate']['mean']*100:>6.2f}%"
            f"{m['artist_gini']['mean']:>6.3f}"
            f"{m['context_relevance']['mean']:>8.4f}"
            f"{sdata['non_catalog_track_fraction']*100:>8.1f}%"
        )
    print("-" * 138)
    print("\nConfidence Calibration (top-K predicted probability vs holdout relevance):")
    for strat in STRATEGIES:
        c = report["strategies"][strat]["calibration"]
        print(
            f"  {strat:<21} Brier={c['brier_score']:.4f}  ECE={c['ece_10bin']:.4f}  "
            f"Pearson_r={c['pearson_r']:.4f}  mean_pred={c['mean_pred']:.4f}  base_rate={c['base_rate']:.4f}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SonicDNA M8 Independent Benchmark & M7 Audit")
    parser.add_argument("--k", type=int, default=10, help="Top-K cutoff (default: 10)")
    parser.add_argument("--output", type=str, default="", help="Path to write JSON report")
    args = parser.parse_args()

    report = run_benchmark(k=max(1, int(args.k)))
    _print_report(report)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nSaved M8 JSON report to: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
