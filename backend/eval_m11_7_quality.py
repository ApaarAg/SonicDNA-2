"""
M11.7 Recommendation Quality & Evaluation Harness (SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY).

This module provides deterministic, offline synthetic evaluation metrics for
`UnifiedMusicIntelligenceEngine` and `generate_discovery_feed`. Results reflect
synthetic offline diagnostics only and do not represent live production A/B
telemetry.
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set

from recommendations import (
    DIMENSION_NAMES,
    FEED_MODES,
    UnifiedMusicIntelligenceEngine,
    load_real_catalog,
)

SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY: bool = True


def compute_ndcg_at_k(
    ranked_ids: Sequence[str],
    relevance_map: Mapping[str, float],
    k: int = 10,
) -> float:
    """Compute Normalized Discounted Cumulative Gain at `k`."""
    if k <= 0 or not ranked_ids or not relevance_map:
        return 0.0
    top_ids = list(ranked_ids)[:k]
    dcg = 0.0
    for idx, tid in enumerate(top_ids):
        rel = float(relevance_map.get(str(tid), 0.0))
        if rel > 0.0:
            dcg += (2.0**rel - 1.0) / math.log2(idx + 2.0)

    ideal_rels = sorted((float(v) for v in relevance_map.values() if float(v) > 0.0), reverse=True)[:k]
    idcg = sum((2.0**rel - 1.0) / math.log2(idx + 2.0) for idx, rel in enumerate(ideal_rels))
    if idcg <= 0.0:
        return 0.0
    return round(min(1.0, dcg / idcg), 4)


def compute_precision_at_k(
    ranked_ids: Sequence[str],
    relevant_ids: Iterable[str],
    k: int = 10,
) -> float:
    """Compute Precision@k for a ranked list of track IDs."""
    if k <= 0 or not ranked_ids:
        return 0.0
    rel_set = {str(r) for r in relevant_ids}
    top_ids = [str(tid) for tid in list(ranked_ids)[:k]]
    hits = sum(1 for tid in top_ids if tid in rel_set)
    return round(hits / max(1, len(top_ids)), 4)


def compute_recall_at_k(
    ranked_ids: Sequence[str],
    relevant_ids: Iterable[str],
    k: int = 10,
) -> float:
    """Compute Recall@k for a ranked list of track IDs."""
    rel_set = {str(r) for r in relevant_ids}
    if k <= 0 or not rel_set or not ranked_ids:
        return 0.0
    top_ids = {str(tid) for tid in list(ranked_ids)[:k]}
    hits = len(top_ids & rel_set)
    return round(hits / len(rel_set), 4)


def compute_intra_list_diversity(tracks: Sequence[Mapping[str, Any]]) -> float:
    """
    Compute average pairwise 16D feature distance across recommended tracks in [0, 1].
    Returns 0.0 when fewer than 2 tracks are provided.
    """
    if len(tracks) < 2:
        return 0.0
    vectors: List[List[float]] = []
    for tr in tracks:
        dims = tr.get("dimensions_16d") if isinstance(tr.get("dimensions_16d"), Mapping) else {}
        vec = [float(dims.get(d, 0.5)) for d in DIMENSION_NAMES]
        vectors.append(vec)

    total_dist = 0.0
    pairs = 0
    for i in range(len(vectors)):
        for j in range(i + 1, len(vectors)):
            l1 = sum(abs(vectors[i][d] - vectors[j][d]) for d in range(len(DIMENSION_NAMES)))
            total_dist += l1 / len(DIMENSION_NAMES)
            pairs += 1
    return round(min(1.0, total_dist / max(1, pairs)), 4)


def compute_artist_repetition_rate(tracks: Sequence[Mapping[str, Any]]) -> float:
    """
    Compute artist repetition rate = 1 - (unique_artists / total_tracks) in [0, 1].
    0.0 means every track is by a distinct artist.
    """
    if not tracks:
        return 0.0
    artists: List[str] = []
    for idx, tr in enumerate(tracks):
        art = str(tr.get("artist_name") or tr.get("artist") or "").strip().lower()
        artists.append(art if art and art != "unknown" else f"__anon_{idx}")
    unique_count = len(set(artists))
    return round(max(0.0, 1.0 - (unique_count / len(tracks))), 4)


def compute_genre_diversity(tracks: Sequence[Mapping[str, Any]]) -> float:
    """
    Compute normalized genre diversity across recommended tracks in [0, 1].
    Uses normalized Shannon entropy when >= 2 genres exist, falling back cleanly
    for single-item or single-genre lists.
    """
    if not tracks:
        return 0.0
    counts: Dict[str, int] = {}
    for tr in tracks:
        g = str(tr.get("genre") or tr.get("subgenre") or "unknown").strip().lower() or "unknown"
        counts[g] = counts.get(g, 0) + 1
    if len(counts) <= 1:
        return round(1.0 / len(tracks), 4) if len(tracks) == 1 else 0.0
    total = float(len(tracks))
    entropy = -sum((c / total) * math.log(c / total) for c in counts.values() if c > 0)
    max_entropy = math.log(len(counts))
    ratio_unique = len(counts) / total
    norm_entropy = entropy / max_entropy if max_entropy > 0 else 0.0
    return round(min(1.0, 0.5 * norm_entropy + 0.5 * min(1.0, ratio_unique * 1.5)), 4)


def compute_catalog_coverage(
    recommended_lists: Sequence[Sequence[Mapping[str, Any]]],
    catalog_ids: Iterable[str],
) -> float:
    """Compute fraction of known catalog IDs surfaced across recommendation lists."""
    cat_set = {str(cid).strip() for cid in catalog_ids if str(cid).strip()}
    if not cat_set:
        return 0.0
    seen: Set[str] = set()
    for rec_list in recommended_lists:
        for tr in rec_list:
            tid = str(tr.get("track_id") or tr.get("id") or "").strip()
            if tid in cat_set:
                seen.add(tid)
    return round(len(seen) / len(cat_set), 4)


def compute_explanation_accuracy(tracks: Sequence[Mapping[str, Any]]) -> float:
    """
    Verify that `personalization_reasons` on each track accurately reflect
    active, non-zero signals in `intelligence_breakdown`.
    """
    if not tracks:
        return 0.0
    accurate = 0
    for tr in tracks:
        reasons = tr.get("personalization_reasons") or ()
        bd = tr.get("intelligence_breakdown")
        if not reasons or not isinstance(bd, Mapping):
            continue
        dna = float(bd.get("sonic_dna_match") or 0.0)
        ac = float(bd.get("acoustic_similarity") or 0.0)
        fb = float(bd.get("feedback_affinity") or 0.0)
        nov = float(bd.get("novelty_balance") or 0.0)
        ctx = float(bd.get("context_match") or 0.0)

        track_ok = True
        for r in reasons:
            low = str(r).lower()
            if any(k in low for k in ("sonicdna", "taste profile", "core sonicdna", "vocal match")) and dna <= 0.0:
                track_ok = False
                break
            if any(k in low for k in ("acoustic", "dsp", "texture")) and ac <= 0.0:
                track_ok = False
                break
            if any(k in low for k in ("feedback", "liked", "affinity", "affinities")) and fb <= 0.50:
                track_ok = False
                break
            if any(k in low for k in ("mood", "context")) and ctx <= 0.0:
                track_ok = False
                break
            if any(k in low for k in ("exploration", "novelty")) and nov <= 0.0:
                track_ok = False
                break
        if track_ok:
            accurate += 1
    return round(accurate / len(tracks), 4)


class _FailingRouter:
    """Synthetic failing provider router for offline resilience testing."""

    def search_all(self, *args: Any, **kwargs: Any) -> List[Dict[str, Any]]:
        raise RuntimeError("SYNTHETIC_OFFLINE_PROVIDER_FAILURE")

    def search(self, *args: Any, **kwargs: Any) -> List[Dict[str, Any]]:
        raise RuntimeError("SYNTHETIC_OFFLINE_PROVIDER_FAILURE")


def compute_provider_failure_recovery_rate(
    engine: Optional[UnifiedMusicIntelligenceEngine] = None,
    modes: Sequence[str] = FEED_MODES,
) -> float:
    """
    Measure fraction of discovery modes that recover cleanly with non-empty
    real-song recommendations when external providers fail.
    """
    eng = engine or UnifiedMusicIntelligenceEngine()
    failing_router = _FailingRouter()
    recovered = 0
    for mode in modes:
        try:
            res = eng.recommend(
                mode=mode,
                profile_dims=None,
                limit=8,
                include_external=True,
                router=failing_router,
            )
            if res.get("tracks"):
                recovered += 1
        except Exception:
            pass
    return round(recovered / max(1, len(modes)), 4)


def _synthetic_relevance_for_tracks(
    tracks: Sequence[Mapping[str, Any]],
    target_dims: Optional[Mapping[str, float]],
) -> Dict[str, float]:
    """Derive deterministic synthetic ground-truth relevance grades in {0, 1, 2, 3}."""
    rel: Dict[str, float] = {}
    for tr in tracks:
        tid = str(tr.get("track_id") or "").strip()
        if not tid:
            continue
        is_real_song = str(tr.get("vocal_status") or "").lower() != "beat" and not bool(tr.get("is_beat"))
        if not is_real_song:
            rel[tid] = 0.0
            continue
        if target_dims and isinstance(tr.get("dimensions_16d"), Mapping):
            dims = tr["dimensions_16d"]
            dist = sum(abs(float(dims.get(d, 0.5)) - float(target_dims.get(d, 0.5))) for d in DIMENSION_NAMES) / len(DIMENSION_NAMES)
            sim = 1.0 - dist
            rel[tid] = 3.0 if sim >= 0.78 else (2.0 if sim >= 0.65 else 1.0)
        else:
            pop = float(tr.get("popularity") or tr.get("popularity_score") or 60.0)
            rel[tid] = 3.0 if pop >= 85 else (2.0 if pop >= 65 else 1.0)
    return rel


def run_offline_diagnostic_evaluation() -> Dict[str, Any]:
    """
    Execute the full M11.7 offline synthetic diagnostic evaluation suite.
    """
    engine = UnifiedMusicIntelligenceEngine()
    catalog_tracks = list((load_real_catalog(include_invalid=False, include_extended=True) or {}).get("tracks") or [])
    catalog_ids = [str(t.get("track_id") or "") for t in catalog_tracks if t.get("track_id")]

    warm_profile = {
        "energy": 0.72,
        "emotional_valence": 0.65,
        "acoustic_vs_electronic": 0.45,
        "vocal_prominence": 0.85,
        "tempo_preference": 0.62,
        "melodic_complexity": 0.68,
    }
    warm_rel = _synthetic_relevance_for_tracks(catalog_tracks, warm_profile)
    cold_rel = _synthetic_relevance_for_tracks(catalog_tracks, None)

    all_rec_lists: List[List[Dict[str, Any]]] = []
    ndcg_scores: List[float] = []
    prec_scores: List[float] = []
    rec_scores: List[float] = []
    ild_scores: List[float] = []
    rep_scores: List[float] = []
    genre_scores: List[float] = []
    expl_scores: List[float] = []
    per_mode_summary: Dict[str, Dict[str, Any]] = {}

    for mode in FEED_MODES:
        res = engine.recommend(
            mode=mode,
            profile_dims=warm_profile,
            limit=12,
            include_external=False,
        )
        tracks = list(res.get("tracks") or [])
        all_rec_lists.append(tracks)
        ranked_ids = [str(t.get("track_id") or "") for t in tracks]

        mode_rel = dict(warm_rel)
        for t in tracks:
            tid = str(t.get("track_id") or "")
            if tid and tid not in mode_rel:
                mode_rel[tid] = 2.0
        relevant_ids = [tid for tid, grade in mode_rel.items() if grade >= 2.0]

        m_ndcg = compute_ndcg_at_k(ranked_ids, mode_rel, k=10)
        m_prec = compute_precision_at_k(ranked_ids, relevant_ids, k=10)
        m_rec = compute_recall_at_k(ranked_ids, relevant_ids, k=10)
        m_ild = compute_intra_list_diversity(tracks)
        m_rep = compute_artist_repetition_rate(tracks)
        m_gen = compute_genre_diversity(tracks)
        m_exp = compute_explanation_accuracy(tracks)

        ndcg_scores.append(m_ndcg)
        prec_scores.append(m_prec)
        rec_scores.append(m_rec)
        ild_scores.append(m_ild)
        rep_scores.append(m_rep)
        genre_scores.append(m_gen)
        expl_scores.append(m_exp)

        per_mode_summary[mode] = {
            "track_count": len(tracks),
            "ndcg_at_10": m_ndcg,
            "precision_at_10": m_prec,
            "recall_at_10": m_rec,
            "intra_list_diversity": m_ild,
            "artist_repetition_rate": m_rep,
            "genre_diversity": m_gen,
            "explanation_accuracy": m_exp,
        }

    # Cold-start evaluation (profile_dims=None, empty feedback)
    cold_res = engine.recommend(
        mode="for_you",
        profile_dims=None,
        user_id=None,
        limit=12,
        include_external=False,
    )
    cold_tracks = list(cold_res.get("tracks") or [])
    cold_ids = [str(t.get("track_id") or "") for t in cold_tracks]
    cold_mode_rel = dict(cold_rel)
    for t in cold_tracks:
        tid = str(t.get("track_id") or "")
        if tid and tid not in cold_mode_rel:
            cold_mode_rel[tid] = 2.0
    cold_start_ndcg = compute_ndcg_at_k(cold_ids, cold_mode_rel, k=10)

    def _avg(vals: Sequence[float]) -> float:
        return round(sum(vals) / max(1, len(vals)), 4)

    return {
        "diagnostic_scope": "SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY",
        "synthetic_offline_diagnostic_only": SYNTHETIC_OFFLINE_DIAGNOSTIC_ONLY,
        "ndcg_at_10": _avg(ndcg_scores),
        "precision_at_10": _avg(prec_scores),
        "recall_at_10": _avg(rec_scores),
        "intra_list_diversity": _avg(ild_scores),
        "artist_repetition_rate": _avg(rep_scores),
        "genre_diversity": _avg(genre_scores),
        "catalog_coverage": compute_catalog_coverage(all_rec_lists, catalog_ids),
        "cold_start_ndcg_at_10": cold_start_ndcg,
        "explanation_accuracy": _avg(expl_scores),
        "provider_failure_recovery_rate": compute_provider_failure_recovery_rate(engine=engine),
        "per_mode_summary": per_mode_summary,
    }


if __name__ == "__main__":
    print(json.dumps(run_offline_diagnostic_evaluation(), indent=2))
