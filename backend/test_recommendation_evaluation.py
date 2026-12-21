import json
import math
import uuid
from typing import Any, Dict, List

from app_database import (
    SessionLocal,
    User as AppUser,
    GenomeSnapshot as AppGenomeSnapshot,
)
from recommendations import RecRequest, RecommendationService


def _std(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return math.sqrt(variance)


def _create_user_with_snapshot(
    db,
    genome: Dict[str, float],
    archetype: str,
    shadow: str = "The Maverick",
    region: str = "global_english",
) -> str:
    uid = str(uuid.uuid4())
    user = AppUser(id=uid, username=f"eval_{uid[:8]}", email=f"eval_{uid[:8]}@example.com")
    db.add(user)
    db.flush()
    snap = AppGenomeSnapshot(
        id=str(uuid.uuid4()),
        user_id=uid,
        archetype_name=archetype,
        shadow_archetype=shadow,
        region=region,
        genome=json.dumps(genome),
    )
    db.add(snap)
    db.commit()
    return uid


def test_profile_sensitivity_contrasting_genomes():
    high_energy_genome = {
        "energy": 0.92,
        "danceability": 0.90,
        "valence": 0.82,
        "acousticness": 0.08,
        "instrumentalness": 0.05,
        "speechiness": 0.12,
        "tempo": 134.0,
    }
    ambient_genome = {
        "energy": 0.18,
        "danceability": 0.25,
        "valence": 0.28,
        "acousticness": 0.90,
        "instrumentalness": 0.82,
        "speechiness": 0.03,
        "tempo": 74.0,
    }

    with SessionLocal() as db:
        uid_high = _create_user_with_snapshot(db, high_energy_genome, "The Solar Dynamo")
        uid_amb = _create_user_with_snapshot(db, ambient_genome, "The Midnight Drifter")
        svc = RecommendationService(db)

        res_high = svc.generate(RecRequest(user_id=uid_high, use_cache=False))
        res_amb = svc.generate(RecRequest(user_id=uid_amb, use_cache=False))

        set_high = {(t["track_name"].lower(), t["artist_name"].lower()) for t in res_high["tracks"]}
        set_amb = {(t["track_name"].lower(), t["artist_name"].lower()) for t in res_amb["tracks"]}

        union = set_high | set_amb
        jaccard = len(set_high & set_amb) / len(union) if union else 1.0
        assert jaccard < 0.7, f"Expected contrasting profiles to diverge (Jaccard={jaccard:.3f})"

        avg_bpm_high = sum(t["bpm"] for t in res_high["tracks"]) / len(res_high["tracks"])
        avg_bpm_amb = sum(t["bpm"] for t in res_amb["tracks"]) / len(res_amb["tracks"])
        assert avg_bpm_high > avg_bpm_amb, (
            f"Expected high-energy profile avg BPM ({avg_bpm_high:.1f}) > ambient ({avg_bpm_amb:.1f})"
        )


def test_no_constant_mock_features_and_valid_scores():
    genome = {
        "energy": 0.65,
        "danceability": 0.70,
        "valence": 0.58,
        "acousticness": 0.25,
        "instrumentalness": 0.12,
        "speechiness": 0.06,
        "tempo": 120.0,
    }
    with SessionLocal() as db:
        uid = _create_user_with_snapshot(db, genome, "Neon Dreamer")
        svc = RecommendationService(db)

        res = svc.generate(RecRequest(user_id=uid, use_cache=False))
        tracks = res["tracks"]
        assert len(tracks) >= 8

        bpms = [float(t["bpm"]) for t in tracks]
        assert all(b > 0 for b in bpms)
        assert _std(bpms) > 1.0, f"Expected non-constant BPMs, got {bpms}"

        for t in tracks:
            assert t["match_score"] is not None
            assert 0 <= t["match_score"] <= 100

        # Also verify candidate audio_features dict variance directly
        validated = svc._validate_candidates(
            [
                {"track_name": t["track_name"], "artist_name": t["artist_name"], "genre": t.get("genre")}
                for t in tracks
            ],
            region="global_english",
            default_genre="indie",
        )
        energies = [float(c["audio_features"]["energy"]) for c in validated]
        valences = [float(c["audio_features"]["valence"]) for c in validated]
        assert _std(energies) > 0.02, f"Expected energy variance > 0.02, got {_std(energies):.4f}"
        assert _std(valences) > 0.02, f"Expected valence variance > 0.02, got {_std(valences):.4f}"


def test_mood_and_intent_conditioning():
    genome = {
        "energy": 0.60,
        "danceability": 0.62,
        "valence": 0.52,
        "acousticness": 0.35,
        "instrumentalness": 0.20,
        "speechiness": 0.05,
        "tempo": 115.0,
    }
    with SessionLocal() as db:
        uid = _create_user_with_snapshot(db, genome, "Sonic Explorer")
        svc = RecommendationService(db)

        res_energetic = svc.generate(RecRequest(user_id=uid, mood="energetic", intent="discovery", use_cache=False))
        res_calm = svc.generate(RecRequest(user_id=uid, mood="calm", intent="discovery", use_cache=False))

        bpm_energetic = sum(t["bpm"] for t in res_energetic["tracks"]) / len(res_energetic["tracks"])
        bpm_calm = sum(t["bpm"] for t in res_calm["tracks"]) / len(res_calm["tracks"])
        assert bpm_energetic > bpm_calm, (
            f"Expected energetic mood avg BPM ({bpm_energetic:.1f}) > calm ({bpm_calm:.1f})"
        )
        energetic_keys = [(t["track_name"], t["artist_name"]) for t in res_energetic["tracks"]]
        calm_keys = [(t["track_name"], t["artist_name"]) for t in res_calm["tracks"]]
        assert energetic_keys != calm_keys

        res_discovery = svc.generate(
            RecRequest(user_id=uid, mood="focus", intent="discovery", discovery_ratio=0.85, use_cache=False)
        )
        res_familiarity = svc.generate(
            RecRequest(user_id=uid, mood="focus", intent="familiarity", discovery_ratio=0.15, use_cache=False)
        )
        assert res_discovery["source"] == "hybrid_engine"
        assert res_familiarity["source"] == "hybrid_engine"
        discovery_order = [(t["track_name"], t["artist_name"]) for t in res_discovery["tracks"]]
        familiarity_order = [(t["track_name"], t["artist_name"]) for t in res_familiarity["tracks"]]
        assert discovery_order != familiarity_order


def test_negative_preference_conditioning_and_cache_invalidation():
    genome = {
        "energy": 0.55,
        "danceability": 0.60,
        "valence": 0.50,
        "acousticness": 0.30,
        "instrumentalness": 0.15,
        "speechiness": 0.05,
        "tempo": 112.0,
    }
    with SessionLocal() as db:
        uid = _create_user_with_snapshot(db, genome, "Curator")
        svc = RecommendationService(db)

        baseline = svc.generate(RecRequest(user_id=uid, mood="calm", use_cache=True))
        assert len(baseline["tracks"]) >= 3
        disliked_by_name = baseline["tracks"][0]["track_name"]
        disliked_by_uri = baseline["tracks"][1]["spotify_uri"]
        disliked_artist = baseline["tracks"][2]["artist_name"]

        req_baseline = RecRequest(user_id=uid, mood="calm", use_cache=True)
        req_filtered = RecRequest(
            user_id=uid,
            mood="calm",
            disliked_tracks=[disliked_by_name, disliked_by_uri],
            disliked_artists=[disliked_artist],
            use_cache=True,
        )
        assert svc._get_context_key(req_baseline) != svc._get_context_key(req_filtered)

        filtered = svc.generate(req_filtered)
        assert filtered["cached"] is False, "Changing dislikes must bypass stale cache via context_key"

        for t in filtered["tracks"]:
            assert t["track_name"].lower() != disliked_by_name.lower()
            assert t["spotify_uri"] != disliked_by_uri
            assert disliked_artist.lower() not in t["artist_name"].lower()


def test_artist_diversity_and_duplicate_elimination():
    genome = {
        "energy": 0.70,
        "danceability": 0.72,
        "valence": 0.65,
        "acousticness": 0.20,
        "instrumentalness": 0.10,
        "speechiness": 0.05,
        "tempo": 122.0,
    }
    with SessionLocal() as db:
        uid = _create_user_with_snapshot(db, genome, "Groove Architect")
        svc = RecommendationService(db)

        res = svc.generate(RecRequest(user_id=uid, mood="energetic", use_cache=False))
        tracks = res["tracks"]
        assert len(tracks) >= 8

        seen_uris = set()
        seen_pairs = set()
        artist_counts: Dict[str, int] = {}

        for t in tracks:
            uri = t["spotify_uri"]
            pair = (t["track_name"].strip().lower(), t["artist_name"].strip().lower())
            assert uri not in seen_uris, f"Duplicate spotify_uri: {uri}"
            assert pair not in seen_pairs, f"Duplicate (track, artist): {pair}"
            seen_uris.add(uri)
            seen_pairs.add(pair)

            primary_artist = t["artist_name"].split(",")[0].strip().lower()
            artist_counts[primary_artist] = artist_counts.get(primary_artist, 0) + 1

        max_per_artist = max(artist_counts.values())
        assert max_per_artist <= 2, f"Artist flooding detected: {artist_counts}"


def test_region_conditioning_japanese_vs_global():
    genome = {
        "energy": 0.62,
        "danceability": 0.64,
        "valence": 0.55,
        "acousticness": 0.30,
        "instrumentalness": 0.18,
        "speechiness": 0.04,
        "tempo": 116.0,
    }
    with SessionLocal() as db:
        uid_jp = _create_user_with_snapshot(db, genome, "Tokyo Drifter", region="japanese")
        uid_gl = _create_user_with_snapshot(db, genome, "Global Drifter", region="global_english")
        svc = RecommendationService(db)

        res_jp = svc.generate(RecRequest(user_id=uid_jp, use_cache=False))
        res_gl = svc.generate(RecRequest(user_id=uid_gl, use_cache=False))

        assert res_jp["region"] == "japanese"
        assert res_gl["region"] == "global_english"

        jp_tracks = {(t["track_name"].lower(), t["artist_name"].lower()) for t in res_jp["tracks"]}
        gl_tracks = {(t["track_name"].lower(), t["artist_name"].lower()) for t in res_gl["tracks"]}
        assert jp_tracks != gl_tracks, "Japanese region should inject regional pool tracks distinct from global"
