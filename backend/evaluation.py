import math
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple


def _track_identity(track: Any) -> str:
    if not isinstance(track, Mapping):
        return str(track or "").strip().lower()
    explicit = (
        track.get("track_id")
        or track.get("id")
        or track.get("spotify_uri")
        or track.get("uri")
    )
    if explicit:
        return str(explicit).strip().lower()
    name = str(track.get("track_name") or track.get("name") or "").strip().lower()
    artist = str(track.get("artist_name") or track.get("artist") or "").strip().lower()
    return f"{name}:{artist}" if (name or artist) else ""


def _primary_artist(track: Any) -> str:
    if not isinstance(track, Mapping):
        return ""
    raw = track.get("artist_name") or track.get("artist") or ""
    return str(raw).split(",")[0].strip().lower()


def _track_genres(track: dict) -> List[str]:
    genres = track.get("artist_genres") or track.get("genres") or track.get("genre") or []
    if isinstance(genres, str):
        genres = genres.replace("[", "").replace("]", "").replace('"', "").split(",")
    return [str(genre).strip().lower() for genre in genres if str(genre).strip()]


def _item_identifiers(item: Any) -> Set[str]:
    """Collect all normalized lookup keys for a track dict or scalar identifier."""
    if not isinstance(item, Mapping):
        val = str(item or "").strip().lower()
        return {val} if val else set()

    keys: Set[str] = set()
    for field in ("track_id", "id", "spotify_uri", "uri", "track_name", "name"):
        val = str(item.get(field) or "").strip().lower()
        if val:
            keys.add(val)
    name = str(item.get("track_name") or item.get("name") or "").strip().lower()
    artist = str(item.get("artist_name") or item.get("artist") or "").strip().lower()
    if name and artist:
        keys.add(f"{name}:{artist}")
        keys.add(f"{name}|{artist}")
    return keys


def _canonical_dedupe_keys(item: Any) -> Tuple[Optional[str], Optional[Tuple[str, str]]]:
    """Return (id_key, (name, artist)_pair) for duplicate detection."""
    if not isinstance(item, Mapping):
        raw = str(item or "").strip().lower()
        return (raw or None, None)

    id_key = None
    for field in ("track_id", "id", "spotify_uri", "uri"):
        val = str(item.get(field) or "").strip().lower()
        if val:
            id_key = val
            break

    name = str(item.get("track_name") or item.get("name") or "").strip().lower()
    artist = str(item.get("artist_name") or item.get("artist") or "").strip().lower()
    pair = (name, artist) if (name and artist) else None
    return id_key, pair


def _as_vector(embedding) -> Optional[List[float]]:
    if embedding is None:
        return None
    try:
        values = embedding.tolist() if hasattr(embedding, "tolist") else list(embedding)
        vector = [float(value) for value in values]
    except Exception:
        return None
    if not vector or any(not math.isfinite(value) for value in vector):
        return None
    norm = math.sqrt(sum(value * value for value in vector))
    if norm <= 0:
        return None
    return [value / norm for value in vector]


def cosine_similarity(left_embedding, right_embedding) -> float:
    left = _as_vector(left_embedding)
    right = _as_vector(right_embedding)
    if left is None or right is None or len(left) != len(right):
        return 0.0
    return max(-1.0, min(1.0, sum(a * b for a, b in zip(left, right))))


def intra_list_diversity(tracks: Sequence[dict]) -> dict:
    if not tracks:
        return {"unique_artists_ratio": 0.0, "unique_genres_ratio": 0.0}
    artists = [_primary_artist(track) for track in tracks if _primary_artist(track)]
    genres = [genre for track in tracks for genre in _track_genres(track)]
    return {
        "unique_artists_ratio": round(len(set(artists)) / max(1, len(tracks)), 3),
        "unique_genres_ratio": round(len(set(genres)) / max(1, len(genres)), 3) if genres else 0.0,
    }


def novelty(tracks: Sequence[dict]) -> dict:
    if not tracks:
        return {
            "inverse_popularity": 0.0,
            "mainstream_ratio": 0.0,
            "niche_ratio": 0.0,
            "mainstream_niche_balance": 0.0,
        }
    popularities = [max(0.0, min(float(track.get("popularity") or 0), 100.0)) for track in tracks]
    inverse = sum(1.0 - (popularity / 100.0) for popularity in popularities) / len(popularities)
    mainstream = sum(1 for popularity in popularities if popularity >= 65.0) / len(popularities)
    niche = sum(1 for popularity in popularities if popularity <= 45.0) / len(popularities)
    return {
        "inverse_popularity": round(inverse, 3),
        "mainstream_ratio": round(mainstream, 3),
        "niche_ratio": round(niche, 3),
        "mainstream_niche_balance": round(1.0 - abs(mainstream - niche), 3),
    }


def playlist_overlap(left_tracks: Sequence[dict], right_tracks: Sequence[dict]) -> float:
    left_ids = {_track_identity(track) for track in left_tracks if _track_identity(track)}
    right_ids = {_track_identity(track) for track in right_tracks if _track_identity(track)}
    if not left_ids and not right_ids:
        return 0.0
    return round(len(left_ids & right_ids) / max(1, len(left_ids | right_ids)), 3)


def embedding_distance(left_embedding, right_embedding) -> float:
    return round(1.0 - ((cosine_similarity(left_embedding, right_embedding) + 1.0) / 2.0), 3)


def playlist_embedding_centroid(track_embeddings: Iterable) -> Optional[List[float]]:
    vectors = [_as_vector(embedding) for embedding in track_embeddings]
    vectors = [vector for vector in vectors if vector is not None]
    if not vectors:
        return None
    width = len(vectors[0])
    vectors = [vector for vector in vectors if len(vector) == width]
    if not vectors:
        return None
    centroid = [sum(vector[i] for vector in vectors) / len(vectors) for i in range(width)]
    return _as_vector(centroid)


def semantic_consistency(user_embedding, track_embeddings: Iterable) -> dict:
    centroid = playlist_embedding_centroid(track_embeddings)
    if user_embedding is None or centroid is None:
        return {"semantic_match": None, "embedding_distance": None}
    similarity = (cosine_similarity(user_embedding, centroid) + 1.0) / 2.0
    return {
        "semantic_match": round(similarity, 3),
        "embedding_distance": round(1.0 - similarity, 3),
    }


def personalization_separation(
    left_tracks: Sequence[dict],
    right_tracks: Sequence[dict],
    left_embedding=None,
    right_embedding=None,
) -> dict:
    return {
        "playlist_overlap": playlist_overlap(left_tracks, right_tracks),
        "embedding_distance": embedding_distance(left_embedding, right_embedding)
        if left_embedding is not None and right_embedding is not None else None,
    }


def ranking_consistency(first_ranking: Sequence, second_ranking: Sequence) -> dict:
    first_ids = [_track_identity(item) if isinstance(item, dict) else str(item) for item in first_ranking]
    second_ids = [_track_identity(item) if isinstance(item, dict) else str(item) for item in second_ranking]
    if not first_ids and not second_ids:
        return {"same_order_ratio": 1.0, "deterministic": True}
    shared = [track_id for track_id in first_ids if track_id in set(second_ids)]
    same_position = sum(
        1 for track_id in shared
        if first_ids.index(track_id) == second_ids.index(track_id)
    )
    return {
        "same_order_ratio": round(same_position / max(1, len(shared)), 3),
        "deterministic": first_ids == second_ids,
    }


def repeated_ranking_consistency(rankings: Sequence[Sequence]) -> dict:
    if len(rankings) < 2:
        return {"average_same_order_ratio": 1.0, "deterministic": True}
    results = [ranking_consistency(rankings[0], ranking) for ranking in rankings[1:]]
    return {
        "average_same_order_ratio": round(
            sum(result["same_order_ratio"] for result in results) / len(results),
            3,
        ),
        "deterministic": all(result["deterministic"] for result in results),
    }


def deterministic_ordering_validation(rankings: Sequence[Sequence]) -> bool:
    return bool(repeated_ranking_consistency(rankings)["deterministic"])


def evaluate_playlist(
    tracks: Sequence[dict],
    user_embedding=None,
    track_embedding_fn: Optional[Callable[[dict], object]] = None,
) -> dict:
    track_embeddings = []
    if track_embedding_fn:
        for track in tracks:
            try:
                embedding = track_embedding_fn(track)
                if embedding is not None:
                    track_embeddings.append(embedding)
            except Exception:
                continue
    semantic = semantic_consistency(user_embedding, track_embeddings) if track_embeddings else {
        "semantic_match": None,
        "embedding_distance": None,
    }
    return {
        "diversity": intra_list_diversity(tracks),
        "novelty": novelty(tracks),
        "semantic": semantic,
    }


# ── M6 Ranking & Quality Evaluation Metrics ──────────────────────────────────

def _count_unique_relevant_hits(
    recommended: Sequence[Any],
    relevant_ids: Iterable[str],
    k: int,
) -> Tuple[int, int, int]:
    """Return (unique_hits_in_top_k, top_k_len, total_relevant_count)."""
    if k <= 0:
        return 0, 0, 0
    rel_set = {str(rid).strip().lower() for rid in (relevant_ids or []) if str(rid).strip()}
    top_k = list(recommended or [])[:k]
    if not top_k or not rel_set:
        return 0, len(top_k), len(rel_set)

    seen_ids: Set[str] = set()
    seen_pairs: Set[Tuple[str, str]] = set()
    matched_rel: Set[str] = set()
    hits = 0

    for item in top_k:
        id_key, pair = _canonical_dedupe_keys(item)
        if (id_key and id_key in seen_ids) or (pair and pair in seen_pairs):
            continue
        if id_key:
            seen_ids.add(id_key)
        if pair:
            seen_pairs.add(pair)

        overlap = _item_identifiers(item) & rel_set
        unseen_matches = overlap - matched_rel
        if unseen_matches:
            hits += 1
            matched_rel.update(unseen_matches)

    return hits, len(top_k), len(rel_set)


def compute_precision_at_k(
    recommended: Sequence[Any],
    relevant_ids: Iterable[str],
    k: int = 10,
) -> float:
    """Compute Precision@k over top-k unique recommended items."""
    hits, top_k_len, total_rel = _count_unique_relevant_hits(recommended, relevant_ids, k)
    if top_k_len <= 0 or total_rel <= 0:
        return 0.0
    return round(hits / top_k_len, 4)


def compute_recall_at_k(
    recommended: Sequence[Any],
    relevant_ids: Iterable[str],
    k: int = 10,
) -> float:
    """Compute Recall@k over distinct relevant items surfaced in top-k."""
    hits, top_k_len, total_rel = _count_unique_relevant_hits(recommended, relevant_ids, k)
    if top_k_len <= 0 or total_rel <= 0:
        return 0.0
    return round(min(1.0, hits / total_rel), 4)


def compute_ndcg_at_k(
    recommended: Sequence[Any],
    graded_relevance: Mapping[str, float],
    k: int = 10,
) -> float:
    """Compute Normalized Discounted Cumulative Gain (NDCG@k) with graded relevance."""
    if k <= 0 or not recommended or not graded_relevance:
        return 0.0

    rel_map: Dict[str, float] = {}
    for key, val in graded_relevance.items():
        norm_key = str(key).strip().lower()
        if norm_key:
            try:
                score = float(val)
                if math.isfinite(score) and score > 0.0:
                    rel_map[norm_key] = score
            except (TypeError, ValueError):
                continue

    if not rel_map:
        return 0.0

    top_k = list(recommended)[:k]
    seen_ids: Set[str] = set()
    seen_pairs: Set[Tuple[str, str]] = set()
    used_rel_keys: Set[str] = set()
    dcg = 0.0

    for rank_idx, item in enumerate(top_k, start=1):
        id_key, pair = _canonical_dedupe_keys(item)
        if (id_key and id_key in seen_ids) or (pair and pair in seen_pairs):
            continue
        if id_key:
            seen_ids.add(id_key)
        if pair:
            seen_pairs.add(pair)

        matching_keys = [k_id for k_id in _item_identifiers(item) if k_id in rel_map and k_id not in used_rel_keys]
        if not matching_keys:
            continue
        best_key = max(matching_keys, key=lambda key_id: rel_map[key_id])
        used_rel_keys.add(best_key)
        rel = rel_map[best_key]
        dcg += ((2.0 ** rel) - 1.0) / math.log2(rank_idx + 1)

    ideal_rels = sorted(rel_map.values(), reverse=True)[:k]
    idcg = sum(((2.0 ** rel) - 1.0) / math.log2(idx + 1) for idx, rel in enumerate(ideal_rels, start=1))
    if idcg <= 0.0:
        return 0.0
    return round(min(1.0, dcg / idcg), 4)


def compute_duplicate_rate(recommended: Sequence[Any]) -> float:
    """Return fraction of recommended items that duplicate an earlier item identity."""
    items = list(recommended or [])
    if not items:
        return 0.0

    seen_ids: Set[str] = set()
    seen_pairs: Set[Tuple[str, str]] = set()
    duplicates = 0

    for item in items:
        id_key, pair = _canonical_dedupe_keys(item)
        is_dup = (id_key is not None and id_key in seen_ids) or (pair is not None and pair in seen_pairs)
        if is_dup:
            duplicates += 1
        else:
            if id_key:
                seen_ids.add(id_key)
            if pair:
                seen_pairs.add(pair)

    return round(duplicates / len(items), 4)


def compute_negative_preference_violation_rate(
    recommended: Sequence[Any],
    disliked_tracks: Iterable[str] = (),
    disliked_artists: Iterable[str] = (),
) -> float:
    """Return fraction of recommended items violating explicit disliked tracks or artists."""
    items = list(recommended or [])
    if not items:
        return 0.0

    disliked_t = {str(t).strip().lower() for t in (disliked_tracks or ()) if str(t).strip()}
    disliked_a = {str(a).strip().lower() for a in (disliked_artists or ()) if str(a).strip()}
    if not disliked_t and not disliked_a:
        return 0.0

    violations = 0
    for item in items:
        if _item_identifiers(item) & disliked_t:
            violations += 1
            continue
        if isinstance(item, Mapping):
            raw_artist = str(item.get("artist_name") or item.get("artist") or "").strip().lower()
            if raw_artist:
                if raw_artist in disliked_a:
                    violations += 1
                    continue
                artist_tokens = {tok.strip().lower() for tok in raw_artist.split(",") if tok.strip()}
                if artist_tokens & disliked_a:
                    violations += 1
                    continue

    return round(violations / len(items), 4)


# ── M7 Laboratory Metrics: Coverage, Artist Concentration, Context Relevance ─

_EVAL_CONTEXT_TARGETS: Dict[str, Dict[str, float]] = {
    "focus_study": {
        "energy": 0.28,
        "vocal_vs_instrumental": 0.16,
        "lyrical_importance": 0.15,
        "atmospheric_preference": 0.82,
        "tempo_preference": 0.28,
    },
    "exercise_high_energy": {
        "energy": 0.86,
        "tempo_preference": 0.74,
        "rhythmic_complexity": 0.76,
        "production_density": 0.76,
    },
    "late_night_unwind": {
        "energy": 0.32,
        "atmospheric_preference": 0.80,
        "tempo_preference": 0.26,
        "timbre": 0.34,
    },
    "commute_social": {
        "energy": 0.68,
        "emotional_valence": 0.70,
        "rhythmic_complexity": 0.66,
        "vocal_vs_instrumental": 0.74,
    },
}


def compute_catalog_coverage(
    slates: Sequence[Sequence[Any]],
    catalog_size: int,
) -> float:
    """Return fraction of unique items across all recommendation slates over catalog_size."""
    if catalog_size <= 0 or not slates:
        return 0.0
    unique_ids: Set[str] = set()
    for slate in slates:
        for item in slate or ():
            ident = _track_identity(item)
            if ident:
                unique_ids.add(ident)
    return round(min(1.0, len(unique_ids) / float(catalog_size)), 4)


def compute_artist_concentration(recommended: Sequence[Any]) -> Dict[str, float]:
    """
    Compute artist concentration metrics over a recommendation slate:
    - gini: 0.0 (perfectly equal) -> 1.0 (completely concentrated)
    - hhi: Herfindahl-Hirschman Index in [1/N, 1.0]
    - max_share: largest single-artist share of the slate
    - unique_artists: distinct primary artist count
    """
    items = list(recommended or [])
    if not items:
        return {"gini": 0.0, "hhi": 0.0, "max_share": 0.0, "unique_artists": 0}

    counts: Dict[str, int] = {}
    for item in items:
        artist = _primary_artist(item) or "unknown"
        counts[artist] = counts.get(artist, 0) + 1

    total = float(sum(counts.values()))
    freqs = sorted(counts.values())
    n = len(freqs)
    if n <= 1:
        gini = 0.0
    else:
        cumulative = sum((idx + 1) * val for idx, val in enumerate(freqs))
        gini = (2.0 * cumulative) / (n * total) - (n + 1.0) / n
        gini = max(0.0, min(1.0, gini))

    shares = [val / total for val in freqs]
    hhi = sum(s * s for s in shares)
    max_share = max(shares) if shares else 0.0
    return {
        "gini": round(gini, 4),
        "hhi": round(hhi, 4),
        "max_share": round(max_share, 4),
        "unique_artists": int(n),
    }


def compute_context_relevance(
    recommended: Sequence[Any],
    context_tag: Optional[str],
) -> Optional[float]:
    """
    Compute mean [0, 1] alignment of a recommendation slate against canonical
    listening context targets (`focus_study`, `exercise_high_energy`,
    `late_night_unwind`, `commute_social`).
    """
    if not context_tag:
        return None
    norm_ctx = str(context_tag).strip().lower()
    target = _EVAL_CONTEXT_TARGETS.get(norm_ctx)
    if not target:
        return None
    items = [item for item in (recommended or []) if isinstance(item, Mapping)]
    if not items:
        return 0.0

    scores: List[float] = []
    for item in items:
        feats = item.get("track_features") or item.get("dimensions_16d") or item.get("dimensions") or item
        errs: List[float] = []
        for dim, t_val in target.items():
            raw = feats.get(dim) if isinstance(feats, Mapping) else None
            if raw is None and dim == "tempo_preference":
                bpm = item.get("bpm") or item.get("tempo_bpm")
                if bpm is not None:
                    raw = max(0.0, min(1.0, (float(bpm) - 60.0) / 115.0))
            if raw is None:
                continue
            try:
                val = max(0.0, min(1.0, float(raw)))
                if math.isfinite(val):
                    errs.append(abs(val - t_val))
            except (TypeError, ValueError):
                continue
        if errs:
            scores.append(1.0 - (sum(errs) / len(errs)))
    if not scores:
        return 0.0
    return round(sum(scores) / len(scores), 4)


def evaluate_recommendation_slate(
    recommended: Sequence[Any],
    *,
    relevant_ids: Optional[Iterable[str]] = None,
    graded_relevance: Optional[Mapping[str, float]] = None,
    disliked_tracks: Iterable[str] = (),
    disliked_artists: Iterable[str] = (),
    context_tag: Optional[str] = None,
    k: int = 10,
) -> Dict[str, Any]:
    """Compute comprehensive M6/M7 quality, diversity, novelty, and ranking metrics for a slate."""
    items = list(recommended or [])
    dict_items = [item for item in items if isinstance(item, Mapping)]
    return {
        "count": len(items),
        "k": int(k),
        "diversity": intra_list_diversity(dict_items),
        "novelty": novelty(dict_items),
        "artist_concentration": compute_artist_concentration(dict_items),
        "context_relevance": compute_context_relevance(dict_items, context_tag),
        "duplicate_rate": compute_duplicate_rate(items),
        "negative_preference_violation_rate": compute_negative_preference_violation_rate(
            items,
            disliked_tracks=disliked_tracks,
            disliked_artists=disliked_artists,
        ),
        "precision_at_k": compute_precision_at_k(items, relevant_ids, k=k) if relevant_ids is not None else None,
        "recall_at_k": compute_recall_at_k(items, relevant_ids, k=k) if relevant_ids is not None else None,
        "ndcg_at_k": compute_ndcg_at_k(items, graded_relevance, k=k) if graded_relevance is not None else None,
    }
