"""
run_m7_benchmark.py — Reproducible M7 Recommendation Evaluation Laboratory.

Executes 20 meaningfully distinct synthetic listener profiles across three
controlled ranking strategies:
  1. baseline_popularity  (non-personalized popularity baseline)
  2. m6_v1                (previous M6 flat-weighted 16D ranking)
  3. m7_v2                (confidence-aware, long/short-term, uncertainty-exploration,
                           context-conditioned, diversity-reranked M7 pipeline)

Reports REAL measured metrics:
  - Precision@K, Recall@K, NDCG@K
  - ILD (unique_artists_ratio, unique_genres_ratio)
  - Catalog Coverage
  - Novelty (inverse popularity)
  - Duplicate Rate
  - Negative Preference Violation Rate
  - Artist Concentration (Gini, HHI, max_share)
  - Context Relevance

Usage:
  python run_m7_benchmark.py
  python run_m7_benchmark.py --k 10 --output m7_benchmark_results.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend directory is importable regardless of cwd
_BACKEND_DIR = Path(__file__).resolve().parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app_database import Base, GenomeSnapshot as AppGenomeSnapshot, User as AppUser
from evaluation import (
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
from recommendations import RecRequest, RecommendationService


STRATEGIES: Tuple[str, ...] = ("baseline_popularity", "m6_v1", "m7_v2")


def _default_16d(**overrides: float) -> Dict[str, float]:
    vec = {dim: 0.50 for dim in DIMENSION_NAMES}
    for k, v in overrides.items():
        if k in vec:
            vec[k] = max(0.0, min(1.0, float(v)))
    return vec


def _build_synthetic_profiles() -> List[Dict[str, Any]]:
    """20 meaningfully distinct synthetic listener profiles."""
    return [
        {
            "name": "cold_start",
            "archetype": "The Cartographer",
            "region": "global_english",
            "mode": "adjacent_discovery",
            "mood": None,
            "context_tag": None,
            "exploration_ratio": 0.25,
            "true_16d": _default_16d(energy=0.52, emotional_valence=0.55, novelty_tolerance=0.55),
            "observed_16d": _default_16d(),
            "disliked_tracks": ["Neon Overdrive"],
            "disliked_artists": [],
        },
        {
            "name": "contradictory",
            "archetype": "The Maverick",
            "region": "global_english",
            "mode": "mood_discovery",
            "mood": "calm",
            "context_tag": "late_night_unwind",
            "exploration_ratio": 0.20,
            "true_16d": _default_16d(energy=0.25, acoustic_vs_electronic=0.20, atmospheric_preference=0.88, emotional_valence=0.35),
            "observed_16d": _default_16d(energy=0.72, acoustic_vs_electronic=0.80, atmospheric_preference=0.40),
            "disliked_tracks": [],
            "disliked_artists": ["Pulse Meridian"],
        },
        {
            "name": "narrow",
            "archetype": "The Acoustic Purist",
            "region": "uk",
            "mode": "comfort",
            "mood": "calm",
            "context_tag": "late_night_unwind",
            "exploration_ratio": 0.05,
            "true_16d": _default_16d(energy=0.28, acoustic_vs_electronic=0.08, vocal_vs_instrumental=0.82, familiarity_preference=0.80, novelty_tolerance=0.20),
            "observed_16d": _default_16d(energy=0.30, acoustic_vs_electronic=0.10, vocal_vs_instrumental=0.80, familiarity_preference=0.78, novelty_tolerance=0.22),
            "disliked_tracks": ["Subterranean Grid"],
            "disliked_artists": ["Klangwerk"],
        },
        {
            "name": "broad",
            "archetype": "The Sonic Explorer",
            "region": "global_english",
            "mode": "adjacent_discovery",
            "mood": None,
            "context_tag": "commute_social",
            "exploration_ratio": 0.30,
            "true_16d": _default_16d(energy=0.60, emotional_valence=0.65, cultural_openness=0.82, novelty_tolerance=0.68),
            "observed_16d": _default_16d(energy=0.58, emotional_valence=0.64, cultural_openness=0.80, novelty_tolerance=0.66),
            "disliked_tracks": [],
            "disliked_artists": [],
        },
        {
            "name": "cultural_exploration",
            "archetype": "The Global Nomad",
            "region": "west_africa",
            "mode": "cultural_exploration",
            "mood": "upbeat",
            "context_tag": "commute_social",
            "exploration_ratio": 0.35,
            "true_16d": _default_16d(cultural_openness=0.96, language_preference=0.92, rhythmic_complexity=0.86, energy=0.78, emotional_valence=0.82),
            "observed_16d": _default_16d(cultural_openness=0.94, language_preference=0.90, rhythmic_complexity=0.82, energy=0.76, emotional_valence=0.80),
            "disliked_tracks": [],
            "disliked_artists": [],
        },
        {
            "name": "changing_moods",
            "archetype": "The Alchemist",
            "region": "japan",
            "mode": "mood_discovery",
            "mood": "energetic",
            "context_tag": "exercise_high_energy",
            "exploration_ratio": 0.20,
            "true_16d": _default_16d(energy=0.86, tempo_preference=0.76, emotional_valence=0.72, cultural_openness=0.78),
            "observed_16d": _default_16d(energy=0.32, tempo_preference=0.28, emotional_valence=0.45, cultural_openness=0.75),
            "disliked_tracks": ["Moss Temple Bells"],
            "disliked_artists": [],
        },
        {
            "name": "sparse_feedback",
            "archetype": "The Quiet Listener",
            "region": "france",
            "mode": "adjacent_discovery",
            "mood": "romantic",
            "context_tag": "late_night_unwind",
            "exploration_ratio": 0.22,
            "true_16d": _default_16d(energy=0.36, emotional_valence=0.58, acoustic_vs_electronic=0.16, vocal_vs_instrumental=0.80, language_preference=0.84),
            "observed_16d": _default_16d(energy=0.42, emotional_valence=0.54, language_preference=0.75),
            "disliked_tracks": [],
            "disliked_artists": [],
        },
        {
            "name": "instrumental",
            "archetype": "The Architect",
            "region": "global_english",
            "mode": "mood_discovery",
            "mood": "focused",
            "context_tag": "focus_study",
            "exploration_ratio": 0.18,
            "true_16d": _default_16d(vocal_vs_instrumental=0.05, lyrical_importance=0.05, melodic_complexity=0.88, atmospheric_preference=0.88, energy=0.22),
            "observed_16d": _default_16d(vocal_vs_instrumental=0.08, lyrical_importance=0.06, melodic_complexity=0.84, atmospheric_preference=0.86, energy=0.25),
            "disliked_tracks": ["Concrete Cipher"],
            "disliked_artists": ["Marcus Vance"],
        },
        {
            "name": "multilingual",
            "archetype": "The Polyglot",
            "region": "korea",
            "mode": "cultural_exploration",
            "mood": "happy",
            "context_tag": "commute_social",
            "exploration_ratio": 0.28,
            "true_16d": _default_16d(cultural_openness=0.95, language_preference=0.96, emotional_valence=0.82, energy=0.74, vocal_vs_instrumental=0.82),
            "observed_16d": _default_16d(cultural_openness=0.92, language_preference=0.94, emotional_valence=0.78, energy=0.72),
            "disliked_tracks": [],
            "disliked_artists": [],
        },
        {
            "name": "experimental",
            "archetype": "The Avant-Garde",
            "region": "electronic_underground",
            "mode": "experimental_discovery",
            "mood": None,
            "context_tag": None,
            "exploration_ratio": 0.65,
            "true_16d": _default_16d(novelty_tolerance=0.96, familiarity_preference=0.10, rhythmic_complexity=0.88, melodic_complexity=0.78, acoustic_vs_electronic=0.90),
            "observed_16d": _default_16d(novelty_tolerance=0.92, familiarity_preference=0.14, rhythmic_complexity=0.85, melodic_complexity=0.74, acoustic_vs_electronic=0.88),
            "disliked_tracks": ["Golden Hour Echo"],
            "disliked_artists": ["The Harbor Pines"],
        },
        {
            "name": "workout",
            "archetype": "The Solar Dynamo",
            "region": "global_english",
            "mode": "mood_discovery",
            "mood": "energetic",
            "context_tag": "exercise_high_energy",
            "exploration_ratio": 0.12,
            "true_16d": _default_16d(energy=0.92, tempo_preference=0.82, rhythmic_complexity=0.82, production_density=0.82, atmospheric_preference=0.30),
            "observed_16d": _default_16d(energy=0.90, tempo_preference=0.80, rhythmic_complexity=0.80, production_density=0.80),
            "disliked_tracks": ["Stillwater Study"],
            "disliked_artists": [],
        },
        {
            "name": "focus",
            "archetype": "The Deep Thinker",
            "region": "nordic",
            "mode": "mood_discovery",
            "mood": "focused",
            "context_tag": "focus_study",
            "exploration_ratio": 0.15,
            "true_16d": _default_16d(energy=0.20, vocal_vs_instrumental=0.06, lyrical_importance=0.05, atmospheric_preference=0.94, tempo_preference=0.16),
            "observed_16d": _default_16d(energy=0.22, vocal_vs_instrumental=0.08, lyrical_importance=0.08, atmospheric_preference=0.92, tempo_preference=0.18),
            "disliked_tracks": ["Neon Palace"],
            "disliked_artists": [],
        },
        {
            "name": "late_night",
            "archetype": "The Midnight Drifter",
            "region": "global_english",
            "mode": "mood_discovery",
            "mood": "dark",
            "context_tag": "late_night_unwind",
            "exploration_ratio": 0.22,
            "true_16d": _default_16d(energy=0.34, emotional_valence=0.30, atmospheric_preference=0.88, tempo_preference=0.26, timbre=0.34),
            "observed_16d": _default_16d(energy=0.36, emotional_valence=0.32, atmospheric_preference=0.86, tempo_preference=0.28, timbre=0.36),
            "disliked_tracks": ["Rio Carnival Pulse"],
            "disliked_artists": [],
        },
        {
            "name": "acoustic_folk",
            "archetype": "The Storyteller",
            "region": "global_english",
            "mode": "comfort",
            "mood": "melancholic",
            "context_tag": "late_night_unwind",
            "exploration_ratio": 0.10,
            "true_16d": _default_16d(acoustic_vs_electronic=0.06, energy=0.30, vocal_vs_instrumental=0.84, lyrical_importance=0.80, production_density=0.24),
            "observed_16d": _default_16d(acoustic_vs_electronic=0.08, energy=0.32, vocal_vs_instrumental=0.82, lyrical_importance=0.78, production_density=0.26),
            "disliked_tracks": ["Warehouse 94"],
            "disliked_artists": [],
        },
        {
            "name": "basshead_electronic",
            "archetype": "The Pulse Engineer",
            "region": "electronic_underground",
            "mode": "mood_discovery",
            "mood": "energetic",
            "context_tag": "exercise_high_energy",
            "exploration_ratio": 0.25,
            "true_16d": _default_16d(acoustic_vs_electronic=0.94, energy=0.92, production_density=0.86, tempo_preference=0.82, vocal_vs_instrumental=0.10),
            "observed_16d": _default_16d(acoustic_vs_electronic=0.92, energy=0.90, production_density=0.84, tempo_preference=0.80, vocal_vs_instrumental=0.12),
            "disliked_tracks": ["Copper Lanterns"],
            "disliked_artists": [],
        },
        {
            "name": "vocal_lyricist",
            "archetype": "The Lyricist",
            "region": "global_english",
            "mode": "adjacent_discovery",
            "mood": None,
            "context_tag": "commute_social",
            "exploration_ratio": 0.18,
            "true_16d": _default_16d(vocal_vs_instrumental=0.92, lyrical_importance=0.92, energy=0.68, rhythmic_complexity=0.76),
            "observed_16d": _default_16d(vocal_vs_instrumental=0.90, lyrical_importance=0.90, energy=0.66, rhythmic_complexity=0.74),
            "disliked_tracks": ["Glass Cathedral"],
            "disliked_artists": [],
        },
        {
            "name": "nostalgic_comfort",
            "archetype": "The Classicist",
            "region": "classic_jazz_blues",
            "mode": "comfort",
            "mood": "romantic",
            "context_tag": "late_night_unwind",
            "exploration_ratio": 0.05,
            "true_16d": _default_16d(familiarity_preference=0.82, novelty_tolerance=0.22, acoustic_vs_electronic=0.12, melodic_complexity=0.84, energy=0.38),
            "observed_16d": _default_16d(familiarity_preference=0.80, novelty_tolerance=0.24, acoustic_vs_electronic=0.14, melodic_complexity=0.82, energy=0.40),
            "disliked_tracks": ["Neon Overdrive"],
            "disliked_artists": [],
        },
        {
            "name": "ambient_minimal",
            "archetype": "The Minimalist",
            "region": "nordic",
            "mode": "experimental_discovery",
            "mood": "focused",
            "context_tag": "focus_study",
            "exploration_ratio": 0.50,
            "true_16d": _default_16d(energy=0.18, atmospheric_preference=0.96, production_density=0.26, vocal_vs_instrumental=0.04, novelty_tolerance=0.86),
            "observed_16d": _default_16d(energy=0.20, atmospheric_preference=0.94, production_density=0.28, vocal_vs_instrumental=0.06, novelty_tolerance=0.84),
            "disliked_tracks": ["East End Grime"],
            "disliked_artists": [],
        },
        {
            "name": "fast_polyrhythmic",
            "archetype": "The Rhythm Weaver",
            "region": "brazil",
            "mode": "adjacent_discovery",
            "mood": "upbeat",
            "context_tag": "exercise_high_energy",
            "exploration_ratio": 0.25,
            "true_16d": _default_16d(rhythmic_complexity=0.94, tempo_preference=0.78, energy=0.86, emotional_valence=0.82, cultural_openness=0.86),
            "observed_16d": _default_16d(rhythmic_complexity=0.92, tempo_preference=0.76, energy=0.84, emotional_valence=0.80, cultural_openness=0.84),
            "disliked_tracks": ["Fjord Glass"],
            "disliked_artists": [],
        },
        {
            "name": "regional_fusion",
            "archetype": "The Bridge Builder",
            "region": "south_asia",
            "mode": "cultural_exploration",
            "mood": "warm",
            "context_tag": "commute_social",
            "exploration_ratio": 0.30,
            "true_16d": _default_16d(cultural_openness=0.90, language_preference=0.86, melodic_complexity=0.80, rhythmic_complexity=0.78, emotional_valence=0.72),
            "observed_16d": _default_16d(cultural_openness=0.88, language_preference=0.84, melodic_complexity=0.78, rhythmic_complexity=0.76, emotional_valence=0.70),
            "disliked_tracks": [],
            "disliked_artists": [],
        },
    ]


def _ground_truth_relevance(profile: Mapping[str, Any], k: int = 10) -> Tuple[set[str], Dict[str, float]]:
    """
    Compute honest ground-truth relevance from the synthetic listener's latent
    16D taste vector against all 260 independent catalog entries.
    """
    true_16d = profile["true_16d"]
    disliked_t = {str(x).strip().lower() for x in profile.get("disliked_tracks") or ()}
    disliked_a = {str(x).strip().lower() for x in profile.get("disliked_artists") or ()}
    target_region = str(profile.get("region") or "").strip().lower()
    mode = str(profile.get("mode") or "")

    scored: List[Tuple[float, str]] = []
    for entry in INDEPENDENT_CATALOG:
        tid = str(entry["track_id"]).lower()
        tname = str(entry["track_name"]).strip().lower()
        aname = str(entry["artist_name"]).strip().lower()
        if tname in disliked_t or tid in disliked_t or aname in disliked_a:
            continue

        # Convert catalog acoustic_vs_electronic (1=acoustic) -> canonical (1=electronic)
        t_16d = dict(entry["dimensions"])
        t_16d["acoustic_vs_electronic"] = 1.0 - float(t_16d.get("acoustic_vs_electronic", 0.5))

        errs = [(float(true_16d[d]) - float(t_16d.get(d, 0.5))) ** 2 for d in DIMENSION_NAMES]
        sim = max(0.0, 1.0 - math.sqrt(sum(errs) / len(DIMENSION_NAMES)))

        if mode == "cultural_exploration":
            if entry["region"] == target_region:
                sim += 0.08
            elif entry["region"] != "global_english":
                sim += 0.04
        elif mode == "experimental_discovery":
            sim += float(entry.get("novelty_score", 0.5)) * 0.08
        elif mode == "comfort":
            sim += (1.0 - float(entry.get("novelty_score", 0.5))) * 0.06

        scored.append((sim, tid))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    # Top 25 tracks form the relevant set with graded relevance 3 / 2 / 1
    rel_ids = set()
    graded: Dict[str, float] = {}
    for rank, (sim, tid) in enumerate(scored[:25]):
        rel_ids.add(tid)
        if rank < 5:
            graded[tid] = 3.0
        elif rank < 12:
            graded[tid] = 2.0
        else:
            graded[tid] = 1.0
    return rel_ids, graded


def _mean(values: List[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def run_benchmark(*, k: int = 10) -> Dict[str, Any]:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    profiles = _build_synthetic_profiles()
    catalog_size = len(INDEPENDENT_CATALOG)
    results_by_strategy: Dict[str, Dict[str, Any]] = {}

    with TestSession() as db:
        # Pre-seed users and snapshots in the isolated in-memory DB
        user_ids: Dict[str, str] = {}
        for p in profiles:
            uid = str(uuid.uuid4())
            user_ids[p["name"]] = uid
            db.add(AppUser(id=uid, username=f"bench_{p['name']}", email=f"bench_{p['name']}@example.com"))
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
            novelties: List[float] = []
            dup_rates: List[float] = []
            neg_viols: List[float] = []
            ginis: List[float] = []
            hhis: List[float] = []
            max_shares: List[float] = []
            ctx_rels: List[float] = []
            per_profile: List[Dict[str, Any]] = []

            for p in profiles:
                rel_ids, graded = _ground_truth_relevance(p, k=k)
                req = RecRequest(
                    user_id=user_ids[p["name"]],
                    mode=p["mode"],
                    mood=p["mood"],
                    region=p["region"],
                    context_tag=p["context_tag"],
                    exploration_ratio=p["exploration_ratio"],
                    disliked_tracks=p["disliked_tracks"],
                    disliked_artists=p["disliked_artists"],
                    ranking_strategy=strategy,
                    use_cache=False,
                )
                resp = svc.generate(req)
                tracks = resp.get("tracks") or []
                slates.append(tracks)

                prec = compute_precision_at_k(tracks, rel_ids, k=k)
                rec = compute_recall_at_k(tracks, rel_ids, k=k)
                ndcg = compute_ndcg_at_k(tracks, graded, k=k)
                ild = intra_list_diversity(tracks)
                nov = novelty(tracks)["inverse_popularity"]
                dup = compute_duplicate_rate(tracks)
                nv = compute_negative_preference_violation_rate(
                    tracks,
                    disliked_tracks=p["disliked_tracks"],
                    disliked_artists=p["disliked_artists"],
                )
                conc = compute_artist_concentration(tracks)
                ctx_r = compute_context_relevance(tracks, p["context_tag"])

                precisions.append(prec)
                recalls.append(rec)
                ndcgs.append(ndcg)
                ild_artists.append(ild["unique_artists_ratio"])
                ild_genres.append(ild["unique_genres_ratio"])
                novelties.append(nov)
                dup_rates.append(dup)
                neg_viols.append(nv)
                ginis.append(conc["gini"])
                hhis.append(conc["hhi"])
                max_shares.append(conc["max_share"])
                if ctx_r is not None:
                    ctx_rels.append(ctx_r)

                per_profile.append({
                    "profile": p["name"],
                    "precision_at_k": prec,
                    "recall_at_k": rec,
                    "ndcg_at_k": ndcg,
                    "novelty": nov,
                    "ild_artists": ild["unique_artists_ratio"],
                    "ild_genres": ild["unique_genres_ratio"],
                    "duplicate_rate": dup,
                    "neg_violation_rate": nv,
                    "artist_hhi": conc["hhi"],
                    "context_relevance": ctx_r,
                })

            coverage = compute_catalog_coverage(slates, catalog_size=catalog_size)
            results_by_strategy[strategy] = {
                "precision_at_k": _mean(precisions),
                "recall_at_k": _mean(recalls),
                "ndcg_at_k": _mean(ndcgs),
                "ild_unique_artists": _mean(ild_artists),
                "ild_unique_genres": _mean(ild_genres),
                "catalog_coverage": coverage,
                "novelty": _mean(novelties),
                "duplicate_rate": _mean(dup_rates),
                "negative_preference_violation_rate": _mean(neg_viols),
                "artist_gini": _mean(ginis),
                "artist_hhi": _mean(hhis),
                "artist_max_share": _mean(max_shares),
                "context_relevance": _mean(ctx_rels),
                "per_profile": per_profile,
            }

    return {
        "benchmark_version": "m7_v1",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "k": int(k),
        "profile_count": len(profiles),
        "catalog_stats": get_catalog_stats(),
        "strategies": results_by_strategy,
    }


def _print_table(report: Mapping[str, Any]) -> None:
    k = report["k"]
    print(f"\nSonicDNA M7 Evaluation Laboratory Benchmark (K={k}, Profiles={report['profile_count']}, Catalog={report['catalog_stats']['total_tracks']} tracks)")
    print("-" * 126)
    header = (
        f"{'Strategy':<22}"
        f"{'P@K':>8}{'R@K':>8}{'NDCG@K':>9}"
        f"{'ILD_A':>8}{'ILD_G':>8}{'Cov':>8}{'Nov':>8}"
        f"{'Dup%':>7}{'NegV%':>8}{'Gini':>7}{'HHI':>7}{'MaxSh':>8}{'CtxRel':>8}"
    )
    print(header)
    print("-" * 126)
    for strat in STRATEGIES:
        m = report["strategies"][strat]
        print(
            f"{strat:<22}"
            f"{m['precision_at_k']:>8.4f}"
            f"{m['recall_at_k']:>8.4f}"
            f"{m['ndcg_at_k']:>9.4f}"
            f"{m['ild_unique_artists']:>8.3f}"
            f"{m['ild_unique_genres']:>8.3f}"
            f"{m['catalog_coverage']:>8.4f}"
            f"{m['novelty']:>8.3f}"
            f"{m['duplicate_rate']*100:>6.2f}%"
            f"{m['negative_preference_violation_rate']*100:>7.2f}%"
            f"{m['artist_gini']:>7.3f}"
            f"{m['artist_hhi']:>7.3f}"
            f"{m['artist_max_share']:>8.3f}"
            f"{m['context_relevance']:>8.4f}"
        )
    print("-" * 126)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SonicDNA M7 A/B/C Recommendation Benchmark")
    parser.add_argument("--k", type=int, default=10, help="Top-K cutoff for Precision/Recall/NDCG (default: 10)")
    parser.add_argument("--output", type=str, default="", help="Optional path to write versioned JSON report")
    args = parser.parse_args()

    report = run_benchmark(k=max(1, int(args.k)))
    _print_table(report)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Saved JSON report to: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
