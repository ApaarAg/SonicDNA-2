"""
nl_discovery.py — Natural-Language Discovery & Prompt Playlist Coordinator (M10).

Coordinates Google Gemini structured intent parsing and grounded narratives with
the deterministic RecommendationService and PlaylistGenerator over verified real
catalog recordings (`real_catalog.py`), strictly enforcing the Spotify-exclusion
boundary and never letting Gemini compute numerical scores or invent tracks/URLs.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from app_database import (
    get_active_profile_version,
    get_playlist_for_owner,
    get_user_timeline,
    save_generated_playlist,
)
from gemini_service import gemini_service
from playlist_generator import PlaylistGenerator
from preference_schema import DIMENSION_NAMES, normalize_track_features_to_16d
from real_catalog import load_real_catalog
from recommendations import (
    DefaultRankingPolicy,
    RecRequest,
    RecommendationService,
    apply_default_ranking_policy,
    get_unified_intelligence_engine,
    merge_and_score_provider_tracks,
    select_compatible_famous_artists,
)

try:
    import music_providers
except ImportError:
    music_providers = None

_ALLOWED_ENERGY_PROGRESSIONS = frozenset({
    "gradual_build",
    "cooldown",
    "peak_wave",
    "steady",
})

_ALLOWED_FAMILIARITY_MODES = frozenset({
    "familiar",
    "unfamiliar",
    "balanced",
})

_ACTIVITY_TO_CONTEXT_TAG: Dict[str, str] = {
    "deep_focus": "focus_study",
    "studying": "focus_study",
    "workout": "exercise_high_energy",
    "sleep": "late_night_unwind",
    "relaxation": "late_night_unwind",
    "commute": "commute_social",
    "party": "commute_social",
}


def _clamp01(value: Any, default: float = 0.5) -> float:
    try:
        v = float(value)
        return max(0.0, min(1.0, v))
    except (TypeError, ValueError):
        return default


def _load_safe_profile_context(user_id: str) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Optional[str]]:
    """
    Load non-Spotify profile summary, 16D dimensions dict, and latest
    `genome_snapshot_id` for `user_id`. Never touches Spotify connections or tracks.
    """
    active_pv = None
    try:
        active_pv = get_active_profile_version(user_id)
    except Exception:
        active_pv = None

    timeline: List[dict] = []
    try:
        timeline = get_user_timeline(user_id) or []
    except Exception:
        timeline = []

    latest_snap = timeline[0] if timeline else None
    snapshot_id = str(latest_snap.get("id")) if latest_snap and latest_snap.get("id") else None

    if active_pv and isinstance(active_pv.get("profile"), Mapping):
        prof = active_pv["profile"]
        raw_dims = prof.get("dimensions") or {}
        dims_16d: Dict[str, float] = {}
        dim_conf: Dict[str, float] = {}
        dim_unc: Dict[str, float] = {}
        for dim in DIMENSION_NAMES:
            entry = raw_dims.get(dim)
            if isinstance(entry, Mapping):
                dims_16d[dim] = _clamp01(entry.get("value", 0.5))
                dim_conf[dim] = _clamp01(entry.get("confidence", 0.5))
                dim_unc[dim] = _clamp01(entry.get("uncertainty", 0.25))
            else:
                dims_16d[dim] = _clamp01(entry, 0.5)
                dim_conf[dim] = 0.5
                dim_unc[dim] = 0.25

        primary = prof.get("primary_archetype") or {}
        archetype_name = str(
            primary.get("archetype_name")
            or (latest_snap or {}).get("archetype_name")
            or "Sonic Explorer"
        )
        region = str(active_pv.get("region") or (latest_snap or {}).get("region") or "global_english")
        summary = {
            "archetype": archetype_name,
            "region": region,
            "dimensions": {d: round(v, 3) for d, v in dims_16d.items()},
        }
        profile_16d = {
            "dimensions": dims_16d,
            "dim_confidence": dim_conf,
            "dim_uncertainty": dim_unc,
        }
        return summary, profile_16d, snapshot_id

    if latest_snap and isinstance(latest_snap.get("genome"), Mapping):
        raw_genome = dict(latest_snap["genome"])
        dims_16d = normalize_track_features_to_16d(raw_genome)
        archetype_name = str(latest_snap.get("archetype_name") or "Sonic Explorer")
        region = str(latest_snap.get("region") or "global_english")
        summary = {
            "archetype": archetype_name,
            "region": region,
            "dimensions": {d: round(v, 3) for d, v in dims_16d.items()},
        }
        profile_16d = {
            "dimensions": dims_16d,
            "dim_confidence": {d: 0.65 for d in DIMENSION_NAMES},
            "dim_uncertainty": {d: 0.25 for d in DIMENSION_NAMES},
        }
        return summary, profile_16d, snapshot_id

    return {"archetype": "Sonic Explorer", "region": "global_english"}, None, None


def _project_tracks_for_gemini(tracks: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """
    Strip any forbidden/Spotify-named keys and forward only verified non-Spotify
    catalog metadata to Gemini explanation/narrative methods.
    """
    projected: List[Dict[str, Any]] = []
    for t in tracks:
        if not isinstance(t, Mapping):
            continue
        feats = t.get("track_features") if isinstance(t.get("track_features"), Mapping) else {}
        dims = t.get("dimensions") if isinstance(t.get("dimensions"), Mapping) else {}
        energy_val = dims.get("energy", feats.get("energy"))
        bpm_val = t.get("bpm") or t.get("tempo_bpm") or feats.get("bpm")
        projected.append({
            "track_id": str(t.get("track_id") or t.get("id") or "").strip(),
            "track_name": str(t.get("track_name") or t.get("name") or "").strip(),
            "artist_name": str(t.get("artist_name") or t.get("artist") or "").strip(),
            "genre": str(t.get("genre") or t.get("subgenre") or "").strip(),
            "region": str(t.get("region") or "unspecified").strip(),
            "energy": round(float(energy_val), 3) if energy_val is not None else None,
            "tempo_bpm": int(round(float(bpm_val))) if bpm_val is not None else None,
            "vocal_status": str(t.get("vocal_status") or "unknown").strip(),
            "provenance": str(t.get("provenance") or "internet_archive_verified_cc"),
        })
    return projected


def _filter_catalog_by_vocal_preference(
    tracks: Sequence[Mapping[str, Any]],
    vocal_preference: Optional[str],
) -> List[dict]:
    pref = str(vocal_preference or "").strip().lower()
    if pref in {"mixed", "both"}:
        vocals = [dict(t) for t in tracks if str(t.get("vocal_status") or "").strip().lower() in {"vocal", "mixed"}]
        insts = [dict(t) for t in tracks if str(t.get("vocal_status") or "").strip().lower() == "instrumental"]
        if vocals and insts:
            blended: List[dict] = []
            for i in range(max(len(vocals), len(insts))):
                if i < len(vocals):
                    blended.append(vocals[i])
                if i < len(insts):
                    blended.append(insts[i])
            return blended
        return [dict(t) for t in tracks]
    if pref not in {"instrumental", "minimal_vocal", "vocal"}:
        return [dict(t) for t in tracks]

    filtered: List[dict] = []
    for t in tracks:
        dims = t.get("dimensions") or {}
        vvi = _clamp01(dims.get("vocal_vs_instrumental", 0.5))
        lang = str(t.get("language") or "").strip().lower()
        vs = str(t.get("vocal_status") or "").strip().lower()
        if pref == "instrumental":
            if vs == "instrumental" or (not vs and (lang == "instrumental" or (lang in {"", "unspecified"} and vvi <= 0.32))):
                filtered.append(dict(t))
        elif pref == "minimal_vocal":
            if vs in {"instrumental", "mixed"} or vvi <= 0.50:
                filtered.append(dict(t))
        elif pref == "vocal":
            if vs == "vocal" or (not vs and lang != "instrumental" and vvi >= 0.45):
                filtered.append(dict(t))
    return filtered


def _extract_provider_tracks_from_result(ext_res: Any) -> List[Any]:
    if isinstance(ext_res, Mapping):
        return list(ext_res.get("tracks") or ext_res.get("results") or [])
    if hasattr(ext_res, "tracks"):
        return list(getattr(ext_res, "tracks") or [])
    if isinstance(ext_res, (list, tuple)):
        return list(ext_res)
    return []


_MOOD_FACET_MAP: Tuple[Tuple[str, str], ...] = (
    ("melancholic", "melancholic"),
    ("melancholy", "melancholic"),
    ("heartbreak", "melancholic"),
    ("bittersweet", "melancholic"),
    ("sad", "melancholic"),
    ("peaceful", "calm"),
    ("relaxed", "calm"),
    ("chill", "calm"),
    ("calm", "calm"),
    ("energetic", "energetic"),
    ("workout", "energetic"),
    ("hype", "energetic"),
    ("upbeat", "upbeat"),
    ("party", "upbeat"),
    ("happy", "happy"),
    ("joyful", "happy"),
    ("focused", "focused"),
    ("focus", "focused"),
    ("study", "focused"),
    ("romantic", "romantic"),
    ("nocturnal", "dark"),
    ("dark", "dark"),
    ("dreamy", "calm"),
)

_SITUATION_FACET_MAP: Tuple[Tuple[str, str], ...] = (
    ("rain-night", "rain_night"),
    ("rainy night", "rain_night"),
    ("rain night", "rain_night"),
    ("monsoon", "rain_night"),
    ("rain", "rain_night"),
    ("late night", "late_night"),
    ("late-night", "late_night"),
    ("midnight", "late_night"),
    ("night drive", "late_night"),
    ("deep focus", "focus_study"),
    ("study", "focus_study"),
    ("coding", "focus_study"),
    ("workout", "workout"),
    ("gym", "workout"),
    ("running", "workout"),
    ("road trip", "road_trip"),
    ("morning coffee", "morning_coffee"),
    ("commute", "commute"),
    ("party", "party"),
    ("evening", "chill_evening"),
)

_INSTRUMENT_LEXICON: Tuple[str, ...] = (
    "acoustic guitar",
    "electric guitar",
    "classical guitar",
    "bass guitar",
    "guitar",
    "grand piano",
    "piano",
    "violin",
    "cello",
    "sitar",
    "flute",
    "bansuri",
    "saxophone",
    "trumpet",
    "drums",
    "percussion",
    "synth",
    "synthesizer",
    "tabla",
    "harmonium",
    "ukulele",
)

_LANGUAGE_LEXICON: Tuple[Tuple[str, str], ...] = (
    ("tamil film", "Tamil"),
    ("tamil indie", "Tamil"),
    ("kollywood", "Tamil"),
    ("tamil", "Tamil"),
    ("mollywood", "Malayalam"),
    ("malayalam", "Malayalam"),
    ("tollywood", "Telugu"),
    ("telugu", "Telugu"),
    ("sandalwood", "Kannada"),
    ("kannada", "Kannada"),
    ("hindi", "Hindi"),
    ("bollywood", "Hindi"),
    ("punjabi", "Punjabi"),
    ("marathi", "Marathi"),
    ("bengali", "Bengali"),
    ("bangla", "Bengali"),
    ("gujarati", "Gujarati"),
    ("arabic", "Arabic"),
    ("urdu", "Urdu"),
    ("english", "English"),
    ("spanish", "Spanish"),
    ("japanese", "Japanese"),
    ("korean", "Korean"),
    ("french", "French"),
)


def extract_multi_facet_nl_intent(
    query: str,
    *,
    base_intent: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Deterministically extract structured multi-facet constraints from complex
    natural-language prompts combining moods, situations, instruments,
    languages, eras, seed artists, tempo, energy, and vocal preferences.
    Never fabricates scores or tracks.
    """
    raw = str(query or "").strip()
    low = raw.lower()
    base = dict(base_intent or {})

    # 1. Mood
    mood = str(base.get("mood") or "").strip().lower() or None
    if not mood:
        for kw, canonical in _MOOD_FACET_MAP:
            if re.search(rf"\b{re.escape(kw)}\b", low):
                mood = canonical
                break

    # 2. Situation
    situation = None
    for kw, canonical in _SITUATION_FACET_MAP:
        if kw in low:
            situation = canonical
            break

    # 3. Instruments (longest match first, no substring duplicates)
    instruments: List[str] = []
    for inst in _INSTRUMENT_LEXICON:
        if re.search(rf"\b{re.escape(inst)}\b", low):
            if not any(inst in existing for existing in instruments):
                instruments.append(inst)

    # 4. Language
    language = str(base.get("language") or "").strip() or None
    if not language:
        for kw, canonical in _LANGUAGE_LEXICON:
            if re.search(rf"\b{re.escape(kw)}\b", low):
                language = canonical
                break

    # 5. Era (e.g. 90s -> 1990s, 1990s -> 1990s, 2000s -> 2000s)
    era = None
    m_era_4 = re.search(r"\b(19[5-9]0s|20[0-2]0s)\b", low)
    if m_era_4:
        era = m_era_4.group(1)
    else:
        m_era_2 = re.search(r"\b([5-9]0s)\b", low)
        if m_era_2:
            era = f"19{m_era_2.group(1)}"

    # 6. Seed artists (e.g. "like Arijit Singh", "similar to Radiohead")
    seed_artists: List[str] = []
    artist_pattern = re.compile(
        r"\b(?:like|similar\s+to|sounds\s+like|vibe\s+of|by)\s+"
        r"([A-Z][a-zA-Z0-9.'-]+(?:\s+[A-Z][a-zA-Z0-9.'-]+){0,3})"
    )
    stop_tail = {"with", "for", "and", "in", "on", "at", "songs", "tracks", "music"}
    for match in artist_pattern.finditer(raw):
        words = match.group(1).strip().split()
        cleaned: List[str] = []
        for w in words:
            if w.lower() in stop_tail:
                break
            cleaned.append(w)
        cand_artist = " ".join(cleaned).strip(" ,.;:-")
        if cand_artist and cand_artist not in seed_artists:
            seed_artists.append(cand_artist)

    # 7. Tempo preference
    tempo_preference = None
    if any(kw in low for kw in ("slow tempo", "slow", "downtempo", "laid back", "ballad")):
        tempo_preference = "slow"
    elif any(kw in low for kw in ("fast tempo", "fast", "uptempo", "high bpm")):
        tempo_preference = "fast"
    elif any(kw in low for kw in ("medium tempo", "mid-tempo", "mid tempo", "moderate tempo")):
        tempo_preference = "medium"

    # 8. Energy preference
    energy_preference = None
    if any(kw in low for kw in ("low energy", "soft", "gentle", "mellow", "quiet", "chill")):
        energy_preference = "low"
    elif any(kw in low for kw in ("high energy", "intense", "hype", "powerful", "energetic")):
        energy_preference = "high"
    elif any(kw in low for kw in ("medium energy", "moderate energy", "balanced energy")):
        energy_preference = "medium"
    elif base.get("energy_target") is not None:
        et = _clamp01(base.get("energy_target"), 0.5)
        energy_preference = "low" if et <= 0.38 else ("high" if et >= 0.72 else "medium")

    # 9. Vocal preference
    vocal_preference = str(base.get("vocal_preference") or "").strip().lower() or "any"
    if vocal_preference == "any":
        if any(kw in low for kw in ("instrumental", "no vocals", "without vocals")):
            vocal_preference = "instrumental"
        elif any(kw in low for kw in ("minimal vocal", "sparse vocal")):
            vocal_preference = "minimal_vocal"
        elif any(kw in low for kw in ("songs", "singing", "vocal", "lyrics")):
            vocal_preference = "vocal"

    # 10. Multilingual & instrumental flags + targeted search queries
    allow_multilingual = bool(base.get("allow_multilingual", False)) or any(
        kw in low
        for kw in ("multilingual", "any language", "multiple languages", "mix of languages", "across languages", "global mix")
    )
    allow_instrumental = bool(base.get("allow_instrumental", True))
    if any(kw in low for kw in ("no instrumental", "no instrumentals", "vocals only", "vocal only", "with lyrics only")):
        allow_instrumental = False

    base_queries = base.get("search_queries") if isinstance(base.get("search_queries"), list) else []
    search_queries: List[str] = []
    for q_item in base_queries:
        cleaned_q = str(q_item or "").strip()
        if cleaned_q and cleaned_q.lower() not in {x.lower() for x in search_queries}:
            search_queries.append(cleaned_q)
        if len(search_queries) >= 5:
            break

    return {
        "mood": mood,
        "situation": situation,
        "instruments": instruments,
        "language": language,
        "era": era,
        "seed_artists": seed_artists,
        "tempo_preference": tempo_preference,
        "energy_preference": energy_preference,
        "vocal_preference": vocal_preference,
        "allow_multilingual": allow_multilingual,
        "allow_instrumental": allow_instrumental,
        "search_queries": search_queries,
    }


def _fetch_external_discovery_tracks(
    query_text: str,
    *,
    vocal_preference: Optional[str] = None,
    mood: Optional[str] = None,
    genres: Sequence[str] = (),
    language: Optional[str] = None,
    allow_multilingual: bool = False,
    facets: Optional[Mapping[str, Any]] = None,
    search_queries: Sequence[str] = (),
    limit: int = 12,
) -> List[Any]:
    """
    Prefer `music_providers.get_default_router().search(...)` when available
    (expanding complex multi-facet prompts via Gemini `search_queries` and
    `build_multi_facet_search_queries`), falling back safely to
    `get_default_registry().search_all(...)`.
    """
    if music_providers is None:
        return []

    queries: List[str] = []
    seen_q: set[str] = set()
    for q_cand in list(search_queries or ()):
        clean_c = str(q_cand or "").strip()
        if clean_c and clean_c.lower() not in seen_q:
            seen_q.add(clean_c.lower())
            queries.append(clean_c)
        if len(queries) >= 4:
            break

    if not queries:
        q_builder = getattr(music_providers, "build_multi_facet_search_queries", None)
        if callable(q_builder) and facets:
            built = q_builder(query_text, facets=facets, max_queries=3)
            if built:
                queries = list(built)
    if not queries:
        queries = [query_text]

    router_getter = getattr(music_providers, "get_default_router", None)
    if callable(router_getter):
        try:
            router = router_getter()
            search_fn = getattr(router, "search", None)
            if callable(search_fn):
                collected: List[Any] = []
                per_q_limit = max(4, limit // max(1, len(queries))) if len(queries) > 1 else limit
                norm_lang = str(language or "").strip().lower()
                is_specific_non_inst_lang = bool(norm_lang and norm_lang not in {"instrumental", "any", "all"})
                for q_item in queries:
                    try:
                        ext_res = search_fn(
                            q_item,
                            vocal_preference=vocal_preference,
                            mood=mood,
                            genres=list(genres or ()),
                            language=language,
                            allow_multilingual=allow_multilingual,
                            limit=per_q_limit,
                        )
                    except TypeError:
                        try:
                            ext_res = search_fn(
                                q_item,
                                vocal_preference=vocal_preference,
                                mood=mood,
                                genres=list(genres or ()),
                                limit=per_q_limit,
                            )
                        except TypeError:
                            ext_res = search_fn(q_item, limit=per_q_limit)
                    collected.extend(_extract_provider_tracks_from_result(ext_res))
                    if collected and (len(collected) >= limit or not is_specific_non_inst_lang):
                        break
                if collected:
                    return collected
        except Exception:
            pass

    getter = getattr(music_providers, "get_default_registry", None) or getattr(
        music_providers, "get_provider_registry", None
    )
    registry = getter() if callable(getter) else (
        music_providers.ProviderRegistry() if hasattr(music_providers, "ProviderRegistry") else None
    )
    if registry is None:
        return []

    if hasattr(registry, "search_all") and callable(registry.search_all):
        ext_res = registry.search_all(
            queries[0],
            provider_ids=["ytmusic_discovery"],
            limit=limit,
        )
        return _extract_provider_tracks_from_result(ext_res)
    if hasattr(registry, "search") and callable(registry.search):
        ext_res = registry.search(
            queries[0],
            provider="ytmusic_discovery",
            limit=limit,
        )
        return _extract_provider_tracks_from_result(ext_res)
    return []


def run_nl_discovery(
    db: Session,
    *,
    user_id: str,
    session_token: Optional[str] = None,
    query: str,
    include_extended: bool = True,
    limit: int = 12,
    disliked_tracks: Sequence[str] = (),
    disliked_artists: Sequence[str] = (),
    include_external_discovery: bool = True,
) -> Dict[str, Any]:
    """
    Execute Natural-Language Discovery:
      1. Parse sanitized query into structured musical intent via Gemini (no Spotify data).
      2. Run deterministic RecommendationService over verified real catalog tracks
         (preserving `strict_real_only=True` when `include_external_discovery=False`).
      3. By default (`include_external_discovery=True`), blend external real vocal
         songs via `AdaptiveQueryRouter` / `get_default_registry` and
         `merge_and_score_provider_tracks`.
      4. Apply M11.4 `apply_default_ranking_policy` so generic beats/backing tracks
         are excluded unless the user explicitly asks for instrumentals/beats.
      5. Explain ONLY the returned eligible tracks via Gemini and attach status.
    """
    raw_query = str(query or "").strip()
    if not raw_query:
        raise ValueError("query must be non-empty.")

    capped_limit = max(1, min(50, int(limit or 12)))
    profile_summary, profile_16d, _ = _load_safe_profile_context(user_id)
    intent_model = gemini_service.parse_nl_music_request(raw_query, profile_summary=profile_summary)
    intent_dict = intent_model.model_dump()
    facets = extract_multi_facet_nl_intent(raw_query, base_intent=intent_dict)
    intent_dict["facets"] = facets
    if not intent_dict.get("mood") and facets.get("mood"):
        intent_dict["mood"] = facets["mood"]
    if not intent_dict.get("language") and facets.get("language"):
        intent_dict["language"] = facets["language"]
    sanitized_focus = (intent_model.sanitized_focus or raw_query).strip()

    raw_q_low = raw_query.lower()
    allow_beats = any(
        kw in raw_q_low
        for kw in (
            "type beat",
            "backing track",
            "karaoke",
            "hip hop beat",
            "trap beat",
            "lofi beat",
            "lo-fi beat",
            "study beat",
            "beats to study",
            "instrumental beat",
        )
    )
    eff_vocal_pref = str(
        intent_model.vocal_preference
        if intent_model.vocal_preference and intent_model.vocal_preference != "any"
        else (facets.get("vocal_preference") or "any")
    ).strip().lower() or "any"
    if eff_vocal_pref == "instrumental":
        eff_song_type_pref = "instrumental"
    elif eff_vocal_pref in {"mixed", "both"}:
        eff_song_type_pref = "any"
    else:
        eff_song_type_pref = "vocal"

    fam_mode = intent_model.familiarity_mode
    legacy_intent = (
        "discovery"
        if fam_mode == "unfamiliar"
        else ("familiarity" if fam_mode == "familiar" else "balanced")
    )
    discovery_ratio = 0.85 if fam_mode == "unfamiliar" else (0.20 if fam_mode == "familiar" else 0.50)
    exploration_ratio = 0.35 if fam_mode == "unfamiliar" else (0.05 if fam_mode == "familiar" else 0.15)
    context_tag = _ACTIVITY_TO_CONTEXT_TAG.get(intent_model.activity or "")

    eff_mood = intent_model.mood or facets.get("mood")
    eff_language = intent_model.language or facets.get("language")
    eff_allow_multilingual = bool(intent_dict.get("allow_multilingual") or facets.get("allow_multilingual"))
    eff_search_queries = list(intent_dict.get("search_queries") or facets.get("search_queries") or ())
    eff_energy_target = intent_model.energy_target
    if eff_energy_target is None and facets.get("energy_preference"):
        eff_energy_target = {"low": 0.28, "medium": 0.55, "high": 0.84}.get(facets["energy_preference"])

    rec_req = RecRequest(
        user_id=user_id,
        session_token=session_token,
        mood=eff_mood,
        intent=legacy_intent,
        mode=intent_model.discovery_mode,
        context_tag=context_tag,
        discovery_ratio=discovery_ratio,
        exploration_ratio=exploration_ratio,
        disliked_tracks=list(disliked_tracks or ()),
        disliked_artists=list(disliked_artists or ()),
        ranking_strategy="m7_v2",
        use_cache=False,
        include_extended=include_extended,
        genres=list(intent_model.genres or ()),
        language=eff_language,
        vocal_preference=eff_vocal_pref,
        energy_target=eff_energy_target,
        custom_dimensions=dict(intent_model.target_dimensions or {}),
        strict_real_only=True,
        skip_ai_explanations=True,
        limit=capped_limit,
    )

    rec_result = RecommendationService(db).generate(rec_req, allow_neutral_fallback=True)
    selected_tracks = list(rec_result.get("tracks") or [])
    shortfall_flag = bool(rec_result.get("shortfall", False))

    if include_external_discovery and music_providers is not None:
        raw_ext_tracks: List[Any] = []
        try:
            raw_ext_tracks = _fetch_external_discovery_tracks(
                sanitized_focus,
                vocal_preference=eff_vocal_pref,
                mood=eff_mood,
                genres=list(intent_model.genres or ()),
                language=eff_language,
                allow_multilingual=eff_allow_multilingual,
                facets=facets,
                search_queries=eff_search_queries,
                limit=max(capped_limit, 12),
            )
        except Exception:
            raw_ext_tracks = []

        prof_dims = (
            profile_16d.get("dimensions")
            if isinstance(profile_16d, Mapping) and isinstance(profile_16d.get("dimensions"), Mapping)
            else (profile_summary.get("dimensions") if isinstance(profile_summary, Mapping) else None)
        )

        # M11.6: Also query UnifiedMusicIntelligenceEngine with extracted facets
        # so multi-facet prompts (mood, situation, instruments, era, seed_artists,
        # tempo/energy) get unified scoring & breakdown when external discovery is on.
        try:
            engine = get_unified_intelligence_engine()
            eng_mode = "instrumentals" if eff_song_type_pref == "instrumental" else (
                "classics" if facets.get("era") in {"1970s", "1980s", "1990s", "2000s"} else "for_you"
            )
            eng_res = engine.recommend(
                mode=eng_mode,
                user_id=user_id,
                profile_dims=prof_dims,
                seed_artists=list(facets.get("seed_artists") or ()),
                preferred_genres=list(intent_model.genres or ()),
                language=eff_language,
                era=facets.get("era") or "all",
                mood=eff_mood,
                vocal_preference=eff_vocal_pref,
                energy_target=eff_energy_target,
                facets=facets,
                exploration_ratio=exploration_ratio,
                disliked_tracks=list(disliked_tracks or ()),
                disliked_artists=list(disliked_artists or ()),
                limit=capped_limit,
                include_external=False,
                allow_beats_and_backing=allow_beats,
            )
            for et in (eng_res.get("tracks") or ()):
                raw_ext_tracks.append(et)
        except Exception:
            pass

        # M11.5: Enrich non-instrumental NL discovery with personalized
        # latest_release and hidden_gem signals from compatible famous artists
        # when SonicDNA profile dimensions are available.
        if prof_dims and eff_song_type_pref != "instrumental":
            pref_langs = [intent_model.language] if intent_model.language else None
            compat_artists = select_compatible_famous_artists(
                prof_dims,
                preferred_genres=list(intent_model.genres or ()),
                preferred_languages=pref_langs,
                limit=4,
            )
            latest_fn = getattr(music_providers, "get_latest_tracks_by_artists", None)
            if callable(latest_fn) and compat_artists and intent_model.familiarity_mode != "unfamiliar":
                try:
                    try:
                        l_res = latest_fn(compat_artists[:3], limit=4)
                    except TypeError:
                        l_res = latest_fn(artists=compat_artists[:3], limit=4)
                    for item in _extract_provider_tracks_from_result(l_res):
                        d = dict(item) if isinstance(item, Mapping) else dict(vars(item))
                        d.setdefault("discovery_bucket", "latest_release")
                        if not d.get("personalization_reasons"):
                            art = d.get("artist_name") or d.get("artist") or "compatible artist"
                            d["personalization_reasons"] = [
                                f"Latest release from {art}",
                                "Matches your SonicDNA taste profile",
                            ]
                        raw_ext_tracks.append(d)
                except Exception:
                    pass

            gems_fn = getattr(music_providers, "discover_hidden_gems_candidates", None)
            if callable(gems_fn):
                try:
                    try:
                        hg_res = gems_fn(
                            sanitized_focus or "indie hidden gems",
                            profile_dims=prof_dims,
                            genres=list(intent_model.genres or ()),
                            language=intent_model.language,
                            limit=4,
                        )
                    except TypeError:
                        hg_res = gems_fn(sanitized_focus or "indie hidden gems", limit=4)
                    for item in _extract_provider_tracks_from_result(hg_res):
                        d = dict(item) if isinstance(item, Mapping) else dict(vars(item))
                        d.setdefault("discovery_bucket", "hidden_gem")
                        if not d.get("personalization_reasons"):
                            d["personalization_reasons"] = ["Hidden gem aligned with your SonicDNA & prompt"]
                        raw_ext_tracks.append(d)
                except Exception:
                    pass

        if eff_language and not eff_allow_multilingual and raw_ext_tracks:
            req_lang_low = str(eff_language).strip().lower()
            if req_lang_low != "instrumental":
                mismatch_fn = getattr(music_providers, "is_language_mismatch", None)
                detect_fn = getattr(music_providers, "detect_track_language", None)
                norm_fn = getattr(music_providers, "normalize_language_label", None)
                req_norm_lbl = (norm_fn(eff_language) if callable(norm_fn) else None) or eff_language
                if callable(mismatch_fn):
                    filtered_ext: List[Any] = []
                    for t in raw_ext_tracks:
                        t_lang = (t.get("language") if isinstance(t, Mapping) else getattr(t, "language", "")) or ""
                        t_title = (t.get("track_name") if isinstance(t, Mapping) else getattr(t, "track_name", "")) or ""
                        t_artist = (t.get("artist_name") if isinstance(t, Mapping) else getattr(t, "artist_name", "")) or ""
                        t_album = (t.get("album") if isinstance(t, Mapping) else getattr(t, "album", "")) or ""
                        if mismatch_fn(
                            eff_language,
                            t_lang,
                            title=str(t_title),
                            artist=str(t_artist),
                            album=str(t_album),
                            allow_multilingual=False,
                        ):
                            continue
                        # Strict language mode: do not let unverified "unspecified"/"unknown"/empty tracks leak in
                        t_lang_low = str(t_lang or "").strip().lower()
                        if t_lang_low in {"", "unspecified", "unknown", "none"}:
                            det = (
                                detect_fn(str(t_title), artist=str(t_artist), album=str(t_album), explicit_language=str(t_lang))
                                if callable(detect_fn)
                                else {}
                            )
                            det_lang = str((det or {}).get("language") or "").strip().lower()
                            if det_lang != str(req_norm_lbl).strip().lower():
                                continue
                        filtered_ext.append(t)
                    raw_ext_tracks = filtered_ext
                else:
                    raw_ext_tracks = [
                        t for t in raw_ext_tracks
                        if str((t.get("language") if isinstance(t, Mapping) else getattr(t, "language", "")) or "").strip().lower() == req_lang_low
                    ]

        if raw_ext_tracks:
            scored_ext = merge_and_score_provider_tracks(
                raw_ext_tracks,
                profile_dims=prof_dims,
                vocal_preference=intent_model.vocal_preference,
                limit=capped_limit,
                song_type_preference=eff_song_type_pref,
                allow_beats_and_backing=allow_beats,
            )
            disliked_t_set = {str(x).strip().lower() for x in (disliked_tracks or ()) if str(x).strip()}
            disliked_a_set = {str(x).strip().lower() for x in (disliked_artists or ()) if str(x).strip()}

            # Blend external real songs with local catalog tracks so external
            # vocal songs are surfaced even when local catalog already has `capped_limit` items.
            blended: List[Dict[str, Any]] = []
            seen_ids: set[str] = set()
            seen_names: set[Tuple[str, str]] = set()
            max_idx = max(len(scored_ext), len(selected_tracks))
            for i in range(max_idx):
                for pool_item in (
                    scored_ext[i] if i < len(scored_ext) else None,
                    selected_tracks[i] if i < len(selected_tracks) else None,
                ):
                    if pool_item is None:
                        continue
                    t_dict = dict(pool_item)
                    tid = str(t_dict.get("track_id") or t_dict.get("id") or "").strip().lower()
                    name_key = (
                        str(t_dict.get("artist_name") or t_dict.get("artist") or "").strip().lower(),
                        str(t_dict.get("track_name") or t_dict.get("name") or "").strip().lower(),
                    )
                    if (tid and tid in seen_ids) or name_key in seen_names:
                        continue
                    if tid in disliked_t_set or name_key[1] in disliked_t_set or name_key[0] in disliked_a_set:
                        continue
                    blended.append(t_dict)
                    if tid:
                        seen_ids.add(tid)
                    seen_names.add(name_key)

            selected_tracks = blended

    # Apply M11.4 default real-song-first policy (excludes beats/backing/karaoke by default)
    if eff_vocal_pref in {"mixed", "both"}:
        policy_filtered = apply_default_ranking_policy(
            selected_tracks,
            policy=DefaultRankingPolicy(
                song_type_preference="any",
                keep_instrumental_secondary=False,
                allow_beats_and_backing=allow_beats,
            ),
        )
        voc_items = [t for t in policy_filtered if str(t.get("vocal_status") or "").lower() in {"vocal", "mixed"}]
        inst_items = [t for t in policy_filtered if str(t.get("vocal_status") or "").lower() == "instrumental"]
        other_items = [t for t in policy_filtered if str(t.get("vocal_status") or "").lower() not in {"vocal", "mixed", "instrumental"}]
        mixed_out: List[Dict[str, Any]] = []
        for idx in range(max(len(voc_items), len(inst_items))):
            if idx < len(voc_items):
                mixed_out.append(voc_items[idx])
            if idx < len(inst_items):
                mixed_out.append(inst_items[idx])
        mixed_out.extend(other_items)
        selected_tracks = mixed_out[:capped_limit]
    else:
        selected_tracks = apply_default_ranking_policy(
            selected_tracks,
            song_type_preference=eff_song_type_pref,
            allow_beats_and_backing=allow_beats,
        )[:capped_limit]

    if eff_language and not eff_allow_multilingual and str(eff_language).strip().lower() != "instrumental":
        mismatch_fn = getattr(music_providers, "is_language_mismatch", None) if music_providers is not None else None
        detect_fn = getattr(music_providers, "detect_track_language", None) if music_providers is not None else None
        norm_fn = getattr(music_providers, "normalize_language_label", None) if music_providers is not None else None
        req_norm_lbl = (norm_fn(eff_language) if callable(norm_fn) else None) or str(eff_language)
        req_norm_low = str(req_norm_lbl).strip().lower()
        strict_selected: List[Dict[str, Any]] = []
        for t in selected_tracks:
            t_lang = str(t.get("language") or "").strip()
            t_lang_low = t_lang.lower()
            t_title = str(t.get("track_name") or t.get("title") or "")
            t_artist = str(t.get("artist_name") or t.get("artist") or "")
            t_album = str(t.get("album") or "")
            if callable(mismatch_fn) and mismatch_fn(
                eff_language,
                t_lang,
                title=t_title,
                artist=t_artist,
                album=t_album,
                allow_multilingual=False,
            ):
                continue
            if t_lang_low in {"", "unspecified", "unknown", "none"}:
                det = (
                    detect_fn(t_title, artist=t_artist, album=t_album, explicit_language=t_lang)
                    if callable(detect_fn)
                    else {}
                )
                det_lang = str((det or {}).get("language") or "").strip().lower()
                if det_lang != req_norm_low:
                    continue
            strict_selected.append(t)
        selected_tracks = strict_selected[:capped_limit]

    shortfall_flag = len(selected_tracks) < capped_limit

    clean_selected = _project_tracks_for_gemini(selected_tracks)

    explanation = gemini_service.explain_nl_recommendations(
        sanitized_focus,
        intent_dict,
        clean_selected,
    )
    if selected_tracks:
        narrative_text = explanation.narrative
    else:
        narrative_text = (
            f"No verified catalog tracks matched all strict constraints for '{sanitized_focus}'."
        )

    return {
        "query": sanitized_focus if intent_model.prompt_injection_detected else raw_query,
        "intent": intent_dict,
        "facets": facets,
        "discovery_mode": rec_result.get("mode") or intent_model.discovery_mode,
        "narrative": narrative_text,
        "ai_narrative": narrative_text,
        "exploration_theme": explanation.exploration_theme,
        "tracks": selected_tracks,
        "track_count": len(selected_tracks),
        "shortfall": shortfall_flag,
        "include_external_discovery": bool(include_external_discovery),
        "gemini_status": gemini_service.get_status(),
        "recommendation_id": rec_result.get("recommendation_id"),
        "archetype": rec_result.get("archetype"),
    }


def generate_prompt_playlist(
    *,
    user_id: str,
    query: Optional[str] = None,
    playlist_name: Optional[str] = None,
    mood: Optional[str] = None,
    activity: Optional[str] = None,
    energy_target: Optional[float] = None,
    energy_progression: Optional[str] = None,
    genres: Sequence[str] = (),
    language: Optional[str] = None,
    context_tag: Optional[str] = None,
    familiarity_mode: Optional[str] = None,
    target_minutes: Optional[int] = None,
    max_tracks: int = 12,
    seed_track_ids: Sequence[str] = (),
    disliked_tracks: Sequence[str] = (),
    disliked_artists: Sequence[str] = (),
    include_extended: bool = True,
    save: bool = True,
    use_sonic_dna: bool = True,
) -> Dict[str, Any]:
    """
    Generate an intelligent, smoothly sequenced playlist from a natural-language
    prompt and/or structured parameters over verified real catalog recordings.
    """
    if energy_progression is not None:
        prog_clean = str(energy_progression).strip().lower()
        if prog_clean not in _ALLOWED_ENERGY_PROGRESSIONS:
            raise ValueError(
                f"Invalid energy_progression '{energy_progression}'. "
                f"Expected one of {sorted(_ALLOWED_ENERGY_PROGRESSIONS)}"
            )
    if familiarity_mode is not None:
        fam_clean = str(familiarity_mode).strip().lower()
        if fam_clean not in _ALLOWED_FAMILIARITY_MODES:
            raise ValueError(
                f"Invalid familiarity_mode '{familiarity_mode}'. "
                f"Expected one of {sorted(_ALLOWED_FAMILIARITY_MODES)}"
            )

    if use_sonic_dna:
        profile_summary, profile_16d, snapshot_id = _load_safe_profile_context(user_id)
    else:
        profile_summary = {"archetype": "Sonic Explorer", "region": "global_english"}
        profile_16d = None
        snapshot_id = None

    parsed_intent_dict: Optional[Dict[str, Any]] = None
    parsed_intent_model = None
    clean_query = str(query).strip() if query is not None else ""
    if clean_query:
        parsed_intent_model = gemini_service.parse_nl_music_request(
            clean_query,
            profile_summary=profile_summary,
        )
        parsed_intent_dict = parsed_intent_model.model_dump()

    eff_mood = mood if mood is not None else (parsed_intent_model.mood if parsed_intent_model else None)
    eff_activity = activity if activity is not None else (parsed_intent_model.activity if parsed_intent_model else None)
    eff_energy_target = (
        float(energy_target)
        if energy_target is not None
        else (parsed_intent_model.energy_target if parsed_intent_model else None)
    )
    eff_progression = (
        str(energy_progression).strip().lower()
        if energy_progression is not None
        else (parsed_intent_model.energy_progression if parsed_intent_model else "steady")
    )
    eff_genres = (
        [str(g).strip() for g in genres if str(g).strip()]
        if genres
        else (list(parsed_intent_model.genres) if parsed_intent_model else [])
    )
    eff_vocal_pref = parsed_intent_model.vocal_preference if parsed_intent_model else "any"
    eff_language = language if language is not None else (parsed_intent_model.language if parsed_intent_model else None)
    if eff_language is None and eff_vocal_pref == "instrumental":
        eff_language = "Instrumental"
    eff_familiarity = (
        str(familiarity_mode).strip().lower()
        if familiarity_mode is not None
        else (parsed_intent_model.familiarity_mode if parsed_intent_model else "balanced")
    )
    eff_target_minutes = (
        target_minutes
        if target_minutes is not None
        else (parsed_intent_model.duration_minutes if parsed_intent_model else None)
    )
    eff_max_tracks = max(1, min(50, int(max_tracks or (parsed_intent_model.max_tracks if parsed_intent_model and parsed_intent_model.max_tracks else 12))))
    eff_context_tag = context_tag or _ACTIVITY_TO_CONTEXT_TAG.get(eff_activity or "")

    # Blend parsed NL target_dimensions into 16D profile when available
    effective_profile_16d = dict(profile_16d) if profile_16d else None
    if parsed_intent_model and parsed_intent_model.target_dimensions:
        base_dims = dict((profile_16d or {}).get("dimensions") or {d: 0.5 for d in DIMENSION_NAMES})
        base_conf = dict((profile_16d or {}).get("dim_confidence") or {d: 0.5 for d in DIMENSION_NAMES})
        base_unc = dict((profile_16d or {}).get("dim_uncertainty") or {d: 0.25 for d in DIMENSION_NAMES})
        for dim, val in parsed_intent_model.target_dimensions.items():
            if dim in base_dims:
                base_dims[dim] = _clamp01(0.75 * float(val) + 0.25 * base_dims[dim])
                base_conf[dim] = max(base_conf.get(dim, 0.5), 0.85)
        effective_profile_16d = {
            "dimensions": base_dims,
            "dim_confidence": base_conf,
            "dim_uncertainty": base_unc,
        }

    # Load verified real catalog and resolve optional seed tracks
    loaded = load_real_catalog(include_invalid=False, include_extended=include_extended)
    catalog_tracks = list(loaded.get("tracks") or [])
    by_id = {str(t.get("track_id") or "").strip(): t for t in catalog_tracks if t.get("track_id")}

    resolved_seeds: List[dict] = []
    for raw_sid in (seed_track_ids or ()):
        sid = str(raw_sid or "").strip()
        if not sid:
            continue
        if sid not in by_id:
            raise LookupError(f"Seed track '{sid}' not found in verified real catalog.")
        resolved_seeds.append(dict(by_id[sid]))

    candidate_pool = _filter_catalog_by_vocal_preference(catalog_tracks, eff_vocal_pref)

    pg = PlaylistGenerator()
    generated = pg.generate_intelligent_playlist(
        candidate_tracks=candidate_pool,
        profile_16d=effective_profile_16d,
        mood=eff_mood,
        activity=eff_activity,
        energy_target=eff_energy_target,
        energy_progression=eff_progression,
        genres=eff_genres,
        language=eff_language,
        context_tag=eff_context_tag,
        familiarity_mode=eff_familiarity,
        target_minutes=eff_target_minutes,
        max_tracks=eff_max_tracks,
        seed_tracks=resolved_seeds,
        disliked_tracks=list(disliked_tracks or ()),
        disliked_artists=list(disliked_artists or ()),
        playlist_name=playlist_name,
    )

    clean_tracks_meta = _project_tracks_for_gemini(generated.get("tracks") or [])
    req_summary = {
        "mood": eff_mood,
        "activity": eff_activity,
        "energy_progression": eff_progression,
        "familiarity_mode": eff_familiarity,
        "genres": eff_genres,
        "language": eff_language,
        "target_minutes": eff_target_minutes,
    }
    meta = gemini_service.generate_playlist_metadata(
        tracks_meta=clean_tracks_meta,
        request_summary=req_summary,
        profile_summary=profile_summary,
    )

    resolved_name = (
        str(playlist_name).strip()
        if playlist_name is not None and str(playlist_name).strip()
        else (meta.title.strip() if meta.title and meta.title.strip() else generated["name"])
    )
    resolved_description = (meta.description or "").strip() or (
        f"Curated {eff_progression.replace('_', ' ')} mix from verified real recordings."
    )
    source_type = "natural_language" if clean_query else ("seed_similarity" if resolved_seeds else "intelligent")
    prompt_summary = (
        (parsed_intent_model.sanitized_focus or clean_query)
        if parsed_intent_model is not None
        else None
    )

    if parsed_intent_dict is None:
        parsed_intent_dict = {
            "mood": eff_mood,
            "activity": eff_activity,
            "discovery_mode": "mood_discovery",
            "energy_target": eff_energy_target if eff_energy_target is not None else 0.5,
            "energy_progression": eff_progression,
            "vocal_preference": eff_vocal_pref,
            "familiarity_mode": eff_familiarity,
            "genres": eff_genres,
            "language": eff_language,
            "target_dimensions": {},
            "duration_minutes": eff_target_minutes,
            "max_tracks": eff_max_tracks,
            "sanitized_focus": "",
            "prompt_injection_detected": False,
        }

    if save:
        pl_id = save_generated_playlist(
            user_id=user_id,
            playlist_name=resolved_name,
            tracks=generated.get("tracks") or [],
            playlist_type="intelligent",
            description=resolved_description,
            genome_snapshot_id=snapshot_id,
            source_type=source_type,
            energy_curve=eff_progression,
            mood=eff_mood,
            activity=eff_activity,
            duration_minutes=eff_target_minutes or generated.get("actual_minutes"),
            prompt_summary=prompt_summary,
            is_custom_edited=False,
        )
        playlist_obj = get_playlist_for_owner(pl_id, user_id)
    else:
        tracks_list = list(generated.get("tracks") or [])
        playlist_obj = {
            "id": None,
            "user_id": user_id,
            "name": resolved_name,
            "playlist_name": resolved_name,
            "type": "intelligent",
            "description": resolved_description,
            "tracks": tracks_list,
            "track_count": len(tracks_list),
            "spotify_playlist_id": None,
            "genome_snapshot_id": snapshot_id,
            "source_type": source_type,
            "energy_curve": eff_progression,
            "mood": eff_mood,
            "activity": eff_activity,
            "duration_minutes": eff_target_minutes or generated.get("actual_minutes"),
            "is_custom_edited": False,
            "prompt_summary": prompt_summary,
            "saved": False,
        }

    return {
        "playlist": playlist_obj,
        "flow_summary": generated.get("flow_summary") or {},
        "transition_scores": generated.get("transition_scores") or [],
        "estimated_total_seconds": generated.get("estimated_total_seconds", 0.0),
        "preview_total_seconds": generated.get("preview_total_seconds", 0.0),
        "duration_basis": generated.get("duration_basis", "none"),
        "duration_target_met": generated.get("duration_target_met"),
        "shortfall": bool(generated.get("shortfall", False)),
        "intent": parsed_intent_dict,
        "curator_note": meta.curator_note,
        "grounded_track_ids": list(meta.grounded_track_ids or []),
        "gemini_status": gemini_service.get_status(),
    }
