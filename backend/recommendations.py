from __future__ import annotations

import datetime
import hashlib
import json
import math
import re
import threading
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import app_database
from app_database import (
    GenomeSnapshot as AppGenomeSnapshot,
    User as AppUser,
    get_db,
)
from dynamic_clips import CURATED_FALLBACK_PREVIEWS
from gemini_service import GeminiService as LocalLLMClient
from independent_catalog import (
    CULTURAL_REGIONS as INDEPENDENT_REGIONS,
    PROVENANCE_TAG as INDEPENDENT_PROVENANCE_TAG,
    retrieve_candidates as retrieve_independent_candidates,
)
from models.recommendation_models import RecommendationCache
from playlist_generator import PlaylistGenerator
from real_catalog import load_real_catalog
from preference_schema import (
    DIMENSION_METADATA,
    DIMENSION_NAMES,
    SonicDNAProfileV2,
    apply_explicit_feedback_signal,
    build_profile_v2,
    create_empty_dimensions,
    normalize_track_features_to_16d,
    profile_to_legacy_7d_genome,
)

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])

DISCOVERY_MODES: Tuple[str, ...] = (
    "comfort",
    "adjacent_discovery",
    "cultural_exploration",
    "experimental_discovery",
    "mood_discovery",
)

MODE_BADGES: Dict[str, str] = {
    "comfort": "Comfort & Familiar",
    "adjacent_discovery": "Adjacent Discovery",
    "cultural_exploration": "Cultural Exploration",
    "experimental_discovery": "Experimental Discovery",
    "mood_discovery": "Mood Discovery",
}

# Unified 16D mood targets aligned with playlist_generator.py
UNIFIED_MOOD_TARGETS: Dict[str, Dict[str, float]] = {
    "calm": {
        "energy": 0.24,
        "emotional_valence": 0.48,
        "acoustic_vs_electronic": 0.28,
        "vocal_vs_instrumental": 0.30,
        "tempo_preference": 0.22,
        "atmospheric_preference": 0.80,
        "production_density": 0.32,
    },
    "energetic": {
        "energy": 0.86,
        "emotional_valence": 0.70,
        "acoustic_vs_electronic": 0.76,
        "rhythmic_complexity": 0.76,
        "tempo_preference": 0.72,
        "production_density": 0.76,
        "atmospheric_preference": 0.34,
    },
    "melancholic": {
        "energy": 0.34,
        "emotional_valence": 0.26,
        "acoustic_vs_electronic": 0.34,
        "tempo_preference": 0.28,
        "atmospheric_preference": 0.76,
        "melodic_complexity": 0.70,
    },
    "happy": {
        "energy": 0.76,
        "emotional_valence": 0.86,
        "rhythmic_complexity": 0.68,
        "tempo_preference": 0.62,
        "atmospheric_preference": 0.34,
    },
    "focused": {
        "energy": 0.26,
        "emotional_valence": 0.44,
        "vocal_vs_instrumental": 0.12,
        "lyrical_importance": 0.10,
        "tempo_preference": 0.24,
        "atmospheric_preference": 0.86,
        "melodic_complexity": 0.76,
    },
    "romantic": {
        "energy": 0.38,
        "emotional_valence": 0.60,
        "acoustic_vs_electronic": 0.24,
        "vocal_vs_instrumental": 0.76,
        "tempo_preference": 0.30,
        "atmospheric_preference": 0.68,
    },
    "dark": {
        "energy": 0.48,
        "emotional_valence": 0.22,
        "acoustic_vs_electronic": 0.68,
        "production_density": 0.72,
        "atmospheric_preference": 0.78,
        "timbre": 0.70,
    },
    "upbeat": {
        "energy": 0.80,
        "emotional_valence": 0.82,
        "rhythmic_complexity": 0.72,
        "tempo_preference": 0.64,
        "production_density": 0.70,
    },
}

_MOOD_ALIASES: Dict[str, str] = {
    "chill": "calm",
    "relaxed": "calm",
    "peaceful": "calm",
    "sleep": "calm",
    "healing": "calm",
    "workout": "energetic",
    "hype": "energetic",
    "party": "upbeat",
    "rage": "dark",
    "nocturnal": "dark",
    "night_drive": "dark",
    "sad": "melancholic",
    "heartbreak": "melancholic",
    "introspective": "melancholic",
    "bittersweet": "melancholic",
    "euphoric": "happy",
    "joyful": "happy",
    "bright": "happy",
    "celebration": "upbeat",
    "focus": "focused",
    "deep-focus": "focused",
    "deep_focus": "focused",
    "study": "focused",
    "ambient": "focused",
    "warm": "romantic",
}

_CANONICAL_CONTEXT_PRIORS: Dict[str, Dict[str, float]] = {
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

_NON_PENALIZING_SIGNALS = frozenset({"skip", "replay"})
_POSITIVE_SIGNALS = frozenset({"like", "save", "more_like_this"})
_NEGATIVE_TRACK_SIGNALS = frozenset({"dislike", "less_like_this"})

# ── M11.8 Canonical Language Intelligence & Constraint Layer ─────────────────
try:
    import language_intelligence as _lang_intel  # type: ignore[import-not-found]
except ImportError:
    _lang_intel = None  # type: ignore[assignment]

_CANONICAL_REGION_ALIASES: Dict[str, str] = {
    "india_tamil": "india_tamil",
    "tamil": "india_tamil",
    "kollywood": "india_tamil",
    "ta": "india_tamil",
    "india_hindi": "india_hindi",
    "hindi": "india_hindi",
    "bollywood": "india_hindi",
    "hindustani": "india_hindi",
    "hi": "india_hindi",
    "india_malayalam": "india_malayalam",
    "malayalam": "india_malayalam",
    "mollywood": "india_malayalam",
    "ml": "india_malayalam",
    "india_telugu": "india_telugu",
    "telugu": "india_telugu",
    "tollywood": "india_telugu",
    "te": "india_telugu",
    "india_kannada": "india_kannada",
    "kannada": "india_kannada",
    "sandalwood": "india_kannada",
    "kn": "india_kannada",
    "india_bengali": "india_bengali",
    "bengali": "india_bengali",
    "bangla": "india_bengali",
    "bn": "india_bengali",
    "india_punjabi": "india_punjabi",
    "punjabi": "india_punjabi",
    "bhangra": "india_punjabi",
    "pa": "india_punjabi",
    "india_marathi": "india_marathi",
    "marathi": "india_marathi",
    "mr": "india_marathi",
    "arab_world": "arab_world",
    "global_arabic": "arab_world",
    "arabic": "arab_world",
    "arab": "arab_world",
    "middle_east": "arab_world",
    "mena": "arab_world",
    "ar": "arab_world",
    "global_english": "global_english",
    "english": "global_english",
    "global": "global_english",
    "en": "global_english",
    "uk": "uk",
    "british": "uk",
    "united_kingdom": "uk",
    "global_spanish": "global_spanish",
    "spanish": "global_spanish",
    "espanol": "global_spanish",
    "es": "global_spanish",
    "latin_america": "latin_america",
    "latin": "latin_america",
    "japan": "japan",
    "japanese": "japan",
    "jp": "japan",
    "ja": "japan",
    "south_korea": "south_korea",
    "korea": "south_korea",
    "korean": "south_korea",
    "kr": "south_korea",
    "ko": "south_korea",
    "france": "france",
    "french": "france",
    "fr": "france",
    "brazil": "brazil",
    "brazilian": "brazil",
    "br": "brazil",
    "portuguese": "brazil",
    "pt": "brazil",
    "nigeria": "nigeria",
    "nigerian": "nigeria",
    "west_africa": "nigeria",
    "afrobeats": "nigeria",
    "south_asia": "south_asia",
    "india": "south_asia",
    "in": "south_asia",
}

_REGION_TO_LANGUAGE: Dict[str, str] = {
    "india_tamil": "tamil",
    "india_hindi": "hindi",
    "india_malayalam": "malayalam",
    "india_telugu": "telugu",
    "india_kannada": "kannada",
    "india_bengali": "bengali",
    "india_punjabi": "punjabi",
    "india_marathi": "marathi",
    "arab_world": "arabic",
    "global_arabic": "arabic",
    "middle_east": "arabic",
    "global_english": "english",
    "uk": "english",
    "global_spanish": "spanish",
    "latin_america": "spanish",
    "japan": "japanese",
    "south_korea": "korean",
    "korea": "korean",
    "france": "french",
    "brazil": "portuguese",
}

_CANONICAL_LANGUAGE_ALIASES: Dict[str, str] = {
    "ta": "tamil",
    "tam": "tamil",
    "tamil": "tamil",
    "kollywood": "tamil",
    "india_tamil": "tamil",
    "hi": "hindi",
    "hin": "hindi",
    "hindi": "hindi",
    "bollywood": "hindi",
    "hindustani": "hindi",
    "india_hindi": "hindi",
    "ml": "malayalam",
    "mal": "malayalam",
    "malayalam": "malayalam",
    "mollywood": "malayalam",
    "india_malayalam": "malayalam",
    "te": "telugu",
    "tel": "telugu",
    "telugu": "telugu",
    "tollywood": "telugu",
    "india_telugu": "telugu",
    "kn": "kannada",
    "kan": "kannada",
    "kannada": "kannada",
    "sandalwood": "kannada",
    "india_kannada": "kannada",
    "bn": "bengali",
    "ben": "bengali",
    "bengali": "bengali",
    "bangla": "bengali",
    "india_bengali": "bengali",
    "pa": "punjabi",
    "pan": "punjabi",
    "punjabi": "punjabi",
    "bhangra": "punjabi",
    "india_punjabi": "punjabi",
    "mr": "marathi",
    "marathi": "marathi",
    "india_marathi": "marathi",
    "ar": "arabic",
    "ara": "arabic",
    "arabic": "arabic",
    "arab": "arabic",
    "arab_world": "arabic",
    "global_arabic": "arabic",
    "middle_east": "arabic",
    "en": "english",
    "eng": "english",
    "english": "english",
    "global_english": "english",
    "es": "spanish",
    "spa": "spanish",
    "spanish": "spanish",
    "espanol": "spanish",
    "global_spanish": "spanish",
    "latin_america": "spanish",
    "ja": "japanese",
    "jpn": "japanese",
    "japanese": "japanese",
    "japan": "japanese",
    "ko": "korean",
    "kor": "korean",
    "korean": "korean",
    "korea": "korean",
    "south_korea": "korean",
    "fr": "french",
    "fra": "french",
    "french": "french",
    "france": "french",
    "pt": "portuguese",
    "por": "portuguese",
    "portuguese": "portuguese",
    "brazil": "portuguese",
    "instrumental": "instrumental",
}

_NON_CONSTRAINT_LANG_TOKENS = frozenset(
    {"", "any", "all", "none", "unspecified", "unknown", "multilingual", "mixed"}
)

_SCRIPT_RANGES: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("arabic", re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+")),
    ("tamil", re.compile(r"[\u0B80-\u0BFF]+")),
    ("malayalam", re.compile(r"[\u0D00-\u0D7F]+")),
    ("telugu", re.compile(r"[\u0C00-\u0C7F]+")),
    ("kannada", re.compile(r"[\u0C80-\u0CFF]+")),
    ("bengali", re.compile(r"[\u0980-\u09FF]+")),
    ("punjabi", re.compile(r"[\u0A00-\u0A7F]+")),
    ("hindi", re.compile(r"[\u0900-\u097F]+")),
    ("korean", re.compile(r"[\uAC00-\uD7AF\u1100-\u11FF]+")),
    ("japanese", re.compile(r"[\u3040-\u30FF]+")),
    ("hebrew", re.compile(r"[\u0590-\u05FF]+")),
    ("thai", re.compile(r"[\u0E00-\u0E7F]+")),
    ("russian", re.compile(r"[\u0400-\u04FF]+")),
)

_YTMUSIC_PROVIDER_IDS = frozenset({"ytmusic", "youtube_music", "youtube_data_v3", "youtube"})
_SYNTHETIC_PROVENANCE_TOKENS = ("illustrative", "synthetic", "fallback", "offline_pool", "curated_metadata")


def normalize_region(region: Optional[str]) -> Optional[str]:
    """Normalize a region label into a fine-grained canonical key without collapsing Indian languages."""
    if region is None:
        return None
    if _lang_intel is not None:
        fn = getattr(_lang_intel, "normalize_region", None)
        if callable(fn):
            try:
                res = fn(region)
                if res:
                    return str(res).strip().lower()
            except Exception:
                pass
    key = str(region).strip().lower().replace("-", "_").replace(" ", "_")
    if key in {"", "all", "any", "none"}:
        return None
    return _CANONICAL_REGION_ALIASES.get(key, key)


def normalize_language(language: Optional[str]) -> Optional[str]:
    """Normalize a language label, ISO code, or region key to a canonical lowercase language name."""
    if language is None:
        return None
    if _lang_intel is not None:
        fn = getattr(_lang_intel, "normalize_language", None)
        if callable(fn):
            try:
                res = fn(language)
                if res:
                    low = str(res).strip().lower()
                    if low not in _NON_CONSTRAINT_LANG_TOKENS:
                        return low
            except Exception:
                pass
    key = str(language).strip().lower().replace("-", "_").replace(" ", "_")
    if key in _NON_CONSTRAINT_LANG_TOKENS:
        return None
    return _CANONICAL_LANGUAGE_ALIASES.get(key, key)


def _resolve_language(region: Optional[str] = None, language: Optional[str] = None) -> Optional[str]:
    """Resolve the effective canonical language constraint from explicit language or fine-grained region."""
    norm_lang = normalize_language(language)
    if norm_lang:
        return norm_lang
    norm_reg = normalize_region(region)
    if norm_reg and norm_reg in _REGION_TO_LANGUAGE:
        return _REGION_TO_LANGUAGE[norm_reg]
    return None


def _detect_script_languages(text: str) -> List[str]:
    """Detect non-Latin script languages present in text."""
    if not text:
        return []
    found: List[str] = []
    for lang, pattern in _SCRIPT_RANGES:
        if pattern.search(text):
            found.append(lang)
    return found


def _classify_track_language(track: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Classify a track's effective language using Unicode script checks and explicit metadata.
    Detects contradictory metadata (e.g., claims Tamil but title contains Arabic script).
    """
    title = str(track.get("track_name") or track.get("title") or track.get("name") or "").strip()
    artist = str(track.get("artist_name") or track.get("artist") or "").strip()
    album = str(track.get("album") or "").strip()
    script_langs = _detect_script_languages(f"{title} {artist} {album}")

    # Check explicit declared language metadata
    raw_decl = (
        track.get("detected_language")
        or track.get("language")
        or track.get("lang")
    )
    declared_lang = normalize_language(str(raw_decl)) if raw_decl else None

    # Secondary hint from region / seed_region (only when specific)
    region_hint_lang = _resolve_language(region=track.get("seed_region") or track.get("region"))

    # Genre/subgenre explicit language keyword hint
    genre_blob = " ".join(
        str(track.get(k) or "") for k in ("raw_genre", "genre", "subgenre")
    ).lower()
    genre_lang_hint: Optional[str] = None
    for tok, lang in (
        ("tamil", "tamil"),
        ("kollywood", "tamil"),
        ("malayalam", "malayalam"),
        ("mollywood", "malayalam"),
        ("telugu", "telugu"),
        ("tollywood", "telugu"),
        ("kannada", "kannada"),
        ("sandalwood", "kannada"),
        ("bengali", "bengali"),
        ("bangla", "bengali"),
        ("punjabi", "punjabi"),
        ("bhangra", "punjabi"),
        ("hindi", "hindi"),
        ("bollywood", "hindi"),
        ("arabic", "arabic"),
        ("k-pop", "korean"),
        ("kpop", "korean"),
        ("j-pop", "japanese"),
        ("jpop", "japanese"),
    ):
        if re.search(rf"\b{re.escape(tok)}\b", genre_blob):
            genre_lang_hint = lang
            break

    # Determine instrumental status
    vs = str(track.get("vocal_status") or "").strip().lower()
    is_inst = (
        vs == "instrumental"
        or bool(track.get("is_instrumental"))
        or declared_lang == "instrumental"
    )
    if declared_lang == "instrumental":
        declared_lang = None

    effective_declared = declared_lang or genre_lang_hint or region_hint_lang

    # Optional enrichment from external language_intelligence module when present
    if _lang_intel is not None:
        ext_fn = getattr(_lang_intel, "classify_track_language", None)
        if callable(ext_fn):
            try:
                ext_res = ext_fn(track)
                if isinstance(ext_res, Mapping) and ext_res.get("language"):
                    ext_lang = normalize_language(str(ext_res.get("language")))
                    if ext_lang and not script_langs:
                        effective_declared = ext_lang
            except Exception:
                pass

    # Detect contradiction between non-Latin script in text and declared/region metadata
    conflict = False
    if script_langs:
        primary_script_lang = script_langs[0]
        if effective_declared and effective_declared not in script_langs:
            conflict = True
        resolved_lang: Optional[str] = primary_script_lang
        confidence = 0.95
    elif effective_declared:
        resolved_lang = effective_declared
        confidence = 0.85 if declared_lang else 0.70
    else:
        resolved_lang = None
        confidence = 0.0

    return {
        "language": resolved_lang,
        "detected_scripts": script_langs,
        "declared_language": effective_declared,
        "conflict": conflict,
        "is_instrumental": is_inst,
        "confidence": confidence,
    }


def _matches_language_constraint(
    track: Mapping[str, Any],
    target_language: Optional[str],
    *,
    allow_multilingual: bool = False,
    allow_instrumental: bool = True,
) -> Tuple[bool, str]:
    """
    Evaluate whether a candidate satisfies `target_language`.
    Strongly rejects clearly mismatched or contradictory-script tracks unless `allow_multilingual=True`.
    """
    norm_target = normalize_language(target_language)
    if not norm_target:
        return True, "no_constraint"

    info = _classify_track_language(track)
    is_inst = bool(info["is_instrumental"])
    track_lang = info["language"]
    conflict = bool(info["conflict"])

    if norm_target == "instrumental":
        return (is_inst, "instrumental_match" if is_inst else "not_instrumental")

    if allow_multilingual:
        if is_inst and not allow_instrumental:
            return False, "instrumental_excluded"
        return True, "multilingual_allowed"

    # Script conflict with non-matching target (e.g., claims Tamil, Arabic script title)
    if conflict and track_lang != norm_target:
        return False, "metadata_script_conflict"

    if is_inst:
        if not allow_instrumental:
            return False, "instrumental_excluded"
        if track_lang and track_lang != "instrumental" and track_lang != norm_target:
            return False, "language_mismatch"
        return True, "instrumental_allowed"

    if track_lang:
        if track_lang == norm_target:
            return True, "language_match"
        return False, "language_mismatch"

    return True, "unknown_language"


def _canonical_video_id(track: Mapping[str, Any]) -> Optional[str]:
    """Extract canonical video ID if present on a track dict."""
    for key in ("video_id", "youtube_video_id", "yt_video_id"):
        val = str(track.get(key) or "").strip()
        if val:
            return val.lower()
    src_id = str(track.get("source_id") or "").strip()
    prov = str(track.get("provider_id") or track.get("source") or "").strip().lower()
    if src_id and prov in _YTMUSIC_PROVIDER_IDS:
        return src_id.lower()
    return None


def _norm_title_artist_pair(track: Mapping[str, Any]) -> Tuple[str, str]:
    title = str(track.get("track_name") or track.get("title") or track.get("name") or "").strip().lower()
    artist = str(track.get("artist_name") or track.get("artist") or "").strip().lower()
    return (re.sub(r"\s+", " ", title), re.sub(r"\s+", " ", artist))


def _is_ytmusic_or_real_candidate(track: Mapping[str, Any]) -> int:
    """
    Return priority tier (higher is better):
      3 = YouTube Music / YouTube real candidate
      2 = Verified real recording (other external provider or real catalog playable)
      1 = Unverified / metadata-only non-synthetic candidate
      0 = Synthetic / illustrative / local fallback asset
    """
    prov = str(track.get("provider_id") or track.get("source") or "").strip().lower()
    provenance = str(track.get("provenance") or "").strip().lower()
    asset_class = str(track.get("asset_class") or "").strip().lower()
    if prov in _YTMUSIC_PROVIDER_IDS or bool(track.get("video_id") or track.get("youtube_video_id")):
        return 3
    if asset_class == "verified_real_recording" or (
        bool(track.get("playable_real_audio"))
        and not any(tok in provenance for tok in _SYNTHETIC_PROVENANCE_TOKENS)
    ):
        return 2
    if any(tok in asset_class for tok in _SYNTHETIC_PROVENANCE_TOKENS) or any(
        tok in provenance for tok in _SYNTHETIC_PROVENANCE_TOKENS
    ):
        return 0
    return 1


def _utcnow_naive() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _clamp01(value: Any, default: float = 0.5) -> float:
    try:
        v = float(value)
        if not math.isfinite(v):
            return default
        return max(0.0, min(1.0, v))
    except (TypeError, ValueError):
        return default


def _parse_json_obj(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _get_optional_model(attr_name: str) -> Optional[Any]:
    model = getattr(app_database, attr_name, None)
    if model is not None:
        return model
    try:
        import models.persistence_models as pm
        return getattr(pm, attr_name, None)
    except Exception:
        return None


# ── Pydantic Request/Response Models ──────────────────────────────────────────


class RecRequest(BaseModel):
    user_id: str
    session_token: Optional[str] = None
    mood: Optional[str] = None
    intent: Optional[str] = "discovery"  # "discovery" | "familiarity" | "balanced"
    mode: Optional[str] = None  # "comfort" | "adjacent_discovery" | "cultural_exploration" | "experimental_discovery" | "mood_discovery"
    region: Optional[str] = None
    context_tag: Optional[str] = None
    feedback_signals: Optional[List[Dict[str, Any]]] = None
    discovery_ratio: float = Field(0.5, ge=0.0, le=1.0)
    exploration_ratio: float = Field(0.1, ge=0.0, le=1.0)
    disliked_tracks: List[str] = Field(default_factory=list)
    disliked_artists: List[str] = Field(default_factory=list)
    ranking_strategy: str = "m7_v2"  # "m7_v2" | "m6_v1" | "baseline_popularity"
    use_cache: bool = True
    include_extended: bool = True
    genres: List[str] = Field(default_factory=list)
    language: Optional[str] = None
    allow_multilingual: bool = False
    allow_instrumental: bool = True
    vocal_preference: Optional[str] = None
    energy_target: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    custom_dimensions: Optional[Dict[str, float]] = None
    strict_real_only: bool = False
    skip_ai_explanations: bool = False
    limit: int = Field(default=16, ge=1, le=50)


class TrackRecommendation(BaseModel):
    spotify_uri: str
    track_id: Optional[str] = None
    track_name: str
    artist_name: str
    album: Optional[str] = None
    popularity: int
    reason: str
    genre: Optional[str] = "ambient"
    subgenre: Optional[str] = None
    mood_tags: List[str] = Field(default_factory=list)
    language: Optional[str] = None
    region: Optional[str] = None
    duration_ms: Optional[int] = 180000
    bpm: Optional[int] = None
    match_score: Optional[int] = None
    novelty_score: Optional[float] = None
    mode: Optional[str] = None
    source: Optional[str] = None
    provenance: Optional[str] = None
    explanation_features: List[str] = Field(default_factory=list)
    track_features: Optional[Dict[str, Any]] = None
    preview_url: Optional[str] = None
    album_image: Optional[str] = None
    spotify_url: Optional[str] = None
    asset_class: str = "illustrative_metadata"
    availability_state: str = "metadata_only"
    playable: bool = False
    playable_real_audio: bool = False
    playback_url: Optional[str] = None
    audio_url: Optional[str] = None
    is_preview: bool = False
    duration_sec: Optional[float] = None
    license_id: Optional[str] = None
    license_url: Optional[str] = None
    attribution: Optional[str] = None
    source_id: Optional[str] = None
    source_url: Optional[str] = None
    region_provenance: Optional[str] = None
    feature_provenance: Optional[str] = None
    verified_at_utc: Optional[str] = None
    dsp_sample_bytes: Optional[int] = None
    mime_type: Optional[str] = None


class RecResponse(BaseModel):
    recommendation_id: str
    user_id: str
    archetype: str
    region: Optional[str] = None
    mode: Optional[str] = None
    mode_badge: Optional[str] = None
    context_tag: Optional[str] = None
    profile_version_id: Optional[str] = None
    source: str = "hybrid_engine"
    tracks: List[TrackRecommendation]
    narrative: str
    cached: bool
    shortfall: bool = False


# ── Service Layer ─────────────────────────────────────────────────────────────


class RecommendationService:
    def __init__(self, db: Session):
        self.db = db
        self.local_llm = LocalLLMClient()

    # ── Normalization & Region Mapping ────────────────────────────────────────

    _CANONICAL_GENRES = (
        "ambient", "indie", "electronic", "r&b", "world",
        "cinematic", "pop", "rock", "jazz", "classical",
        "hip-hop", "acoustic", "latin", "blues", "reggae",
    )

    @staticmethod
    def _normalize_mode(mode: Optional[str], intent: Optional[str], mood: Optional[str]) -> Optional[str]:
        if not mode:
            return None
        raw = str(mode).strip().lower().replace("-", "_").replace(" ", "_")
        aliases = {
            "comfort": "comfort",
            "familiar": "comfort",
            "familiarity": "comfort",
            "adjacent": "adjacent_discovery",
            "adjacent_discovery": "adjacent_discovery",
            "cultural": "cultural_exploration",
            "cultural_exploration": "cultural_exploration",
            "experimental": "experimental_discovery",
            "experimental_discovery": "experimental_discovery",
            "mood": "mood_discovery",
            "mood_discovery": "mood_discovery",
        }
        return aliases.get(raw, raw if raw in DISCOVERY_MODES else None)

    @staticmethod
    def _normalize_mood(mood: Optional[str]) -> Optional[str]:
        if not mood:
            return None
        raw = str(mood).strip().lower().replace(" ", "_")
        if raw in UNIFIED_MOOD_TARGETS:
            return raw
        if raw in _MOOD_ALIASES:
            return _MOOD_ALIASES[raw]
        clean_dash = raw.replace("_", "-")
        if clean_dash in _MOOD_ALIASES:
            return _MOOD_ALIASES[clean_dash]
        return raw

    @staticmethod
    def _resolve_region_pool_key(region: Optional[str]) -> str:
        """Map saved region labels or demonyms to PlaylistGenerator seed pool keys."""
        key = str(region or "global_english").strip().lower().replace("-", "_").replace(" ", "_")
        aliases = {
            "japanese": "japan",
            "jp": "japan",
            "korean": "south_korea",
            "korea": "south_korea",
            "kr": "south_korea",
            "brazilian": "brazil",
            "br": "brazil",
            "french": "france",
            "fr": "france",
            "hindi": "india_hindi",
            "bollywood": "india_hindi",
            "tamil": "india_tamil",
            "kollywood": "india_tamil",
            "malayalam": "india_malayalam",
            "mollywood": "india_malayalam",
            "telugu": "india_telugu",
            "tollywood": "india_telugu",
            "kannada": "india_kannada",
            "sandalwood": "india_kannada",
            "bengali": "india_bengali",
            "bangla": "india_bengali",
            "punjabi": "india_punjabi",
            "marathi": "india_marathi",
            "south_asia": "india_hindi",
            "india": "india_hindi",
            "nigerian": "nigeria",
            "west_africa": "nigeria",
            "afrobeats": "nigeria",
            "arabic": "arab_world",
            "arab": "arab_world",
            "middle_east": "arab_world",
            "spanish": "global_spanish",
            "latin": "latin_america",
            "english": "global_english",
            "global": "global_english",
            "uk": "global_english",
            "nordic": "global_english",
            "electronic_underground": "global_english",
            "classic_jazz_blues": "global_english",
        }
        return aliases.get(key, key or "global_english")

    @staticmethod
    def _resolve_independent_region(region: Optional[str]) -> Optional[str]:
        """Map region label or PlaylistGenerator key to independent_catalog CULTURAL_REGIONS."""
        if not region:
            return None
        key = str(region).strip().lower().replace("-", "_").replace(" ", "_")
        if key in {"", "all", "any", "none"}:
            return None
        if key in INDEPENDENT_REGIONS:
            return key
        aliases = {
            "japanese": "japan",
            "jp": "japan",
            "korean": "korea",
            "south_korea": "korea",
            "kr": "korea",
            "latin": "latin_america",
            "global_spanish": "latin_america",
            "spanish": "latin_america",
            "nigeria": "west_africa",
            "nigerian": "west_africa",
            "afrobeats": "west_africa",
            "india": "south_asia",
            "india_hindi": "south_asia",
            "india_tamil": "south_asia",
            "india_punjabi": "south_asia",
            "bollywood": "south_asia",
            "hindi": "south_asia",
            "tamil": "south_asia",
            "punjabi": "south_asia",
            "arab_world": "middle_east",
            "global_arabic": "middle_east",
            "arabic": "middle_east",
            "french": "france",
            "fr": "france",
            "british": "uk",
            "united_kingdom": "uk",
            "brazilian": "brazil",
            "br": "brazil",
            "global": "global_english",
            "english": "global_english",
        }
        return aliases.get(key)

    def _resolve_track_genre(
        self,
        raw_genre: Optional[str],
        default_genre: str = "indie",
        region: str = "global_english",
    ) -> str:
        g = str(raw_genre or "").strip().lower()
        for cg in self._CANONICAL_GENRES:
            if cg in g:
                return cg
        if g:
            if any(k in g for k in ("folk", "singer", "chanson", "bossa", "mpb", "bolero")):
                return "acoustic"
            if any(k in g for k in ("rap", "trap", "soul", "grime")):
                return "hip-hop"
            if any(k in g for k in ("shoegaze", "dream", "alt", "post-rock")):
                return "indie"
            if any(k in g for k in ("edm", "house", "techno", "synth", "disco", "trip-hop", "idm", "breakbeat", "drum and bass", "garage")):
                return "electronic"
            if any(k in g for k in ("afrobeat", "reggaeton", "samba", "brazil", "salsa", "baile", "mbalax", "highlife")):
                return "latin"
            if any(k in g for k in ("bebop", "swing")):
                return "jazz"
            if any(k in g for k in ("qawwali", "bhangra", "anatolian", "desert")):
                return "world"
        region_genre_map = {
            "japan": "pop",
            "south_korea": "pop",
            "korea": "pop",
            "india_hindi": "pop",
            "india_tamil": "pop",
            "india_punjabi": "pop",
            "south_asia": "world",
            "nigeria": "latin",
            "west_africa": "latin",
            "brazil": "latin",
            "latin_america": "latin",
            "global_spanish": "latin",
            "arab_world": "world",
            "middle_east": "world",
            "global_arabic": "world",
            "france": "pop",
        }
        return region_genre_map.get(region, default_genre or "indie")

    def _fallback_preview_for_track(
        self,
        track_stub: Mapping[str, Any],
        genre: str,
        region: str = "global_english",
    ) -> str:
        """Resolve a verified local /audio/... preview URL (never Spotify URLs)."""
        existing = str(track_stub.get("preview_url") or "")
        if existing.startswith("/audio/") or existing.startswith("/assessment-audio/"):
            return existing

        genre_key = str(genre or "").lower().strip()
        preview_aliases = {
            "r&b": "hip-hop",
            "world": "latin",
            "cinematic": "dark_orchestral",
            "rock": "indie",
        }
        mapped = preview_aliases.get(genre_key, genre_key)
        if mapped in CURATED_FALLBACK_PREVIEWS and CURATED_FALLBACK_PREVIEWS[mapped]:
            bucket = CURATED_FALLBACK_PREVIEWS[mapped]
            seed_str = f"{track_stub.get('name', track_stub.get('track_name', ''))}|{track_stub.get('artist', track_stub.get('artist_name', ''))}"
            idx = int(hashlib.sha1(seed_str.encode("utf-8")).hexdigest()[:8], 16) % len(bucket)
            url = bucket[idx].get("preview_url")
            if url:
                return url
        return PlaylistGenerator._resolve_fallback_preview_url(dict(track_stub), region)

    @staticmethod
    def _get_query_hash(artist: str, track: str) -> str:
        normalized = f"{artist.strip().lower()}|{track.strip().lower()}"
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    # ── Profile & Feedback Loading ────────────────────────────────────────────

    def _load_user_profile_context(
        self,
        req: RecRequest,
        *,
        allow_neutral_fallback: bool = False,
    ) -> Dict[str, Any]:
        """
        Load user's active ProfileVersion (full 16D + context_profiles) if available,
        gracefully falling back to GenomeSnapshot, then apply context_tag and
        PreferenceFeedbackEvent / inline feedback_signals (never penalizing skips).
        """
        snap = (
            self.db.query(AppGenomeSnapshot)
            .filter(AppGenomeSnapshot.user_id == req.user_id)
            .order_by(AppGenomeSnapshot.taken_at.desc())
            .first()
        )

        pv_row = None
        pv_model = _get_optional_model("ProfileVersion")
        if pv_model is not None:
            try:
                q = self.db.query(pv_model).filter(pv_model.user_id == req.user_id)
                if hasattr(pv_model, "is_active"):
                    active_rows = q.filter(pv_model.is_active == True).all()  # noqa: E712
                    candidates = active_rows if active_rows else q.all()
                else:
                    candidates = q.all()
                non_spotify = [
                    r for r in candidates
                    if "spotify" not in str(getattr(r, "source", "") or "").lower()
                ]
                if non_spotify:
                    non_spotify.sort(
                        key=lambda r: (
                            int(getattr(r, "version_number", getattr(r, "version", 0)) or 0),
                            str(getattr(r, "created_at", "") or ""),
                        ),
                        reverse=True,
                    )
                    pv_row = non_spotify[0]
            except Exception:
                pv_row = None

        if pv_row is None and snap is None:
            if not allow_neutral_fallback:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User {req.user_id} has no completed genome snapshots. Please complete the quiz first.",
                )
            neutral_dims = {dim: 0.5 for dim in DIMENSION_NAMES}
            neutral_region = (req.region or "").strip()
            if not neutral_region or neutral_region.lower() in {"all", "any", "none"}:
                neutral_region = "global_english"
            return {
                "genome_snapshot_id": None,
                "profile_version_id": None,
                "dims_16d": neutral_dims,
                "dim_confidence": {dim: 0.35 for dim in DIMENSION_NAMES},
                "dim_uncertainty": {dim: 0.45 for dim in DIMENSION_NAMES},
                "short_term_16d": dict(neutral_dims),
                "legacy_genome": profile_to_legacy_7d_genome(neutral_dims),
                "archetype": "Sonic Explorer",
                "shadow_archetype": "Balanced Listener",
                "region": neutral_region,
                "context_profiles": {},
                "disliked_tracks_extra": set(),
                "disliked_artists_extra": set(),
                "liked_genres": set(),
                "disliked_genres": set(),
                "feedback_count": 0,
            }

        # Parse profile payload
        raw_profile_dict: Dict[str, Any] = {}
        context_profiles: Dict[str, Dict[str, float]] = {}
        context_profile_models: Dict[str, Any] = {}
        archetype = "Unknown"
        shadow = "Unknown"
        saved_region = "global_english"
        profile_version_id: Optional[str] = None
        pv_created_at = getattr(pv_row, "created_at", None) if pv_row is not None else None
        pv_source = str(getattr(pv_row, "source", "") or "").strip().lower() if pv_row is not None else ""

        if pv_row is not None:
            profile_version_id = (
                str(
                    getattr(pv_row, "id", "")
                    or getattr(pv_row, "version_number", "")
                    or getattr(pv_row, "version", "")
                    or ""
                )
                or None
            )
            for attr in ("profile_json", "dimensions_json", "dimensions", "genome_json", "genome"):
                parsed = _parse_json_obj(getattr(pv_row, attr, None))
                if parsed:
                    raw_profile_dict = parsed
                    break
            raw_ctx = _parse_json_obj(
                getattr(pv_row, "context_profiles_json", None)
                or getattr(pv_row, "context_profiles", None)
                or raw_profile_dict.get("context_profiles")
            )
            from preference_schema import ContextPreferenceProfile
            for k, v in raw_ctx.items():
                if isinstance(v, Mapping):
                    ctx_key = str(k).strip().lower()
                    overrides = v.get("dimension_overrides") if isinstance(v.get("dimension_overrides"), Mapping) else v
                    clean_overrides = {
                        dim: _clamp01(overrides[dim])
                        for dim in DIMENSION_NAMES
                        if dim in overrides and overrides[dim] is not None
                    }
                    context_profiles[ctx_key] = clean_overrides
                    context_profile_models[ctx_key] = ContextPreferenceProfile(
                        context_name=str(v.get("context_name") or ctx_key),
                        dimension_overrides=clean_overrides,
                        evidence_count=int(v.get("evidence_count") or 0),
                        summary=str(v.get("summary") or ""),
                    )
            archetype = (
                getattr(pv_row, "archetype_name", None)
                or getattr(pv_row, "archetype", None)
                or (raw_profile_dict.get("primary_archetype") or {}).get("archetype_name")
                or (snap.archetype if snap else None)
                or "Unknown"
            )
            shadow = (
                getattr(pv_row, "secondary_archetype", None)
                or getattr(pv_row, "shadow_archetype", None)
                or getattr(pv_row, "secondary_name", None)
                or (raw_profile_dict.get("secondary_archetype") or {}).get("archetype_name")
                or (snap.shadow_archetype if snap else None)
                or "Unknown"
            )
            saved_region = (
                getattr(pv_row, "region", None)
                or raw_profile_dict.get("region")
                or (getattr(snap, "region", None) if snap else None)
                or "global_english"
            )
        else:
            raw_profile_dict = _parse_json_obj(getattr(snap, "genome", None))
            archetype = snap.archetype or "Unknown"
            shadow = snap.shadow_archetype or "Unknown"
            saved_region = (getattr(snap, "region", None) or "").strip() or "global_english"

        # Extract 16D vector cleanly (supports SonicDNAProfileV2 dict, 16D dict, or legacy 7D genome)
        dims_source = raw_profile_dict.get("dimensions") if isinstance(raw_profile_dict.get("dimensions"), Mapping) else raw_profile_dict
        dims_16d = self._extract_16d_vector(dims_source)

        # Build a SonicDNAProfileV2 instance for Beta-consistent explicit feedback updates
        dims_est = create_empty_dimensions()
        for dim in DIMENSION_NAMES:
            val = _clamp01(dims_16d.get(dim, 0.5))
            # If ProfileVersion had alpha/beta, preserve it; otherwise initialize focused Beta estimate
            raw_entry = dims_source.get(dim) if isinstance(dims_source, Mapping) else None
            if isinstance(raw_entry, Mapping) and "alpha" in raw_entry and "beta" in raw_entry:
                from preference_schema import DimensionEstimate
                dims_est[dim] = DimensionEstimate.from_alpha_beta(
                    alpha=float(raw_entry["alpha"]),
                    beta=float(raw_entry["beta"]),
                    evidence_count=int(raw_entry.get("evidence_count", 1)),
                )
            else:
                from preference_schema import DimensionEstimate
                dims_est[dim] = DimensionEstimate.from_alpha_beta(
                    alpha=max(0.4, val * 8.0),
                    beta=max(0.4, (1.0 - val) * 8.0),
                    evidence_count=1,
                )

        profile_v2 = build_profile_v2(dimensions=dims_est, context_profiles=context_profile_models)

        # Collect explicit feedback events from DB + inline request
        feedback_events = self._load_feedback_events(req)
        disliked_tracks_extra: Set[str] = set()
        disliked_artists_extra: Set[str] = set()
        liked_genres: Set[str] = set()
        disliked_genres: Set[str] = set()

        def _is_strictly_after(ev_dt: Any, pv_dt: Any) -> bool:
            if ev_dt is None or pv_dt is None:
                return False
            try:
                e_cmp = ev_dt.replace(tzinfo=None) if getattr(ev_dt, "tzinfo", None) else ev_dt
                p_cmp = pv_dt.replace(tzinfo=None) if getattr(pv_dt, "tzinfo", None) else pv_dt
                return e_cmp > p_cmp
            except Exception:
                return False

        seen_fb_ids: Set[str] = set()
        now_utc = _utcnow_naive()

        for ev in feedback_events:
            signal = str(ev.get("signal_kind") or "").strip().lower()
            if not signal or signal in _NON_PENALIZING_SIGNALS:
                # CRITICAL: NEVER penalize skips (or replays)
                continue

            is_pre_epoch_db_event = (
                not ev.get("is_inline")
                and pv_row is not None
                and pv_created_at is not None
                and not _is_strictly_after(ev.get("created_at"), pv_created_at)
            )
            if is_pre_epoch_db_event and pv_source == "reset":
                # Profile Reset clears historical pre-reset feedback so the user gets a fresh slate
                continue

            t_feats = ev.get("track_features") or {}
            genre_hint = str(ev.get("genre") or t_feats.get("genre") or "").strip().lower()
            if signal in _NEGATIVE_TRACK_SIGNALS:
                for key in ("track_id", "track_name", "name", "spotify_uri", "uri"):
                    val = str(ev.get(key) or "").strip().lower()
                    if val:
                        disliked_tracks_extra.add(val)
                if signal == "less_like_this" and genre_hint:
                    disliked_genres.add(genre_hint)
            elif signal in _POSITIVE_SIGNALS and genre_hint:
                liked_genres.add(genre_hint)

            if is_pre_epoch_db_event:
                continue

            # Exponential temporal decay (30-day half-life, floor 0.15)
            decay_factor = 1.0
            ev_dt = ev.get("created_at")
            if ev_dt is not None:
                try:
                    ev_cmp = ev_dt.replace(tzinfo=None) if getattr(ev_dt, "tzinfo", None) else ev_dt
                    age_days = max(0.0, (now_utc - ev_cmp).total_seconds() / 86400.0)
                    decay_factor = max(0.15, min(1.0, math.exp(-math.log(2.0) * age_days / 30.0)))
                except Exception:
                    decay_factor = 1.0

            ev_id = ev.get("event_id") or ev.get("id")
            if signal in {
                "like", "dislike", "save", "more_like_this", "less_like_this", "too_familiar", "too_experimental"
            }:
                try:
                    profile_v2 = apply_explicit_feedback_signal(
                        profile_v2,
                        signal_kind=signal,
                        track_features=t_feats,
                        context_tag=ev.get("context_tag") or req.context_tag,
                        event_id=str(ev_id) if ev_id is not None else None,
                        decay_factor=decay_factor,
                        seen_event_ids=seen_fb_ids,
                    )
                    for dim in DIMENSION_NAMES:
                        dims_16d[dim] = _clamp01(profile_v2.dimensions[dim].value)
                except Exception:
                    continue

        # Apply context_tag conditioning AFTER feedback updates so context overrides are preserved
        context_key_norm = str(req.context_tag or "").strip().lower()
        if context_key_norm:
            updated_ctx_map = {
                str(k).strip().lower(): v
                for k, v in (profile_v2.context_profiles or {}).items()
            }
            ctx_entry = updated_ctx_map.get(context_key_norm)
            ctx_overrides = (
                dict(ctx_entry.dimension_overrides)
                if ctx_entry is not None and getattr(ctx_entry, "dimension_overrides", None)
                else context_profiles.get(context_key_norm)
            )
            if ctx_overrides:
                for dim, val in ctx_overrides.items():
                    if dim in dims_16d:
                        dims_16d[dim] = _clamp01(0.75 * float(val) + 0.25 * dims_16d.get(dim, 0.5))
            elif context_key_norm in _CANONICAL_CONTEXT_PRIORS:
                for dim, val in _CANONICAL_CONTEXT_PRIORS[context_key_norm].items():
                    dims_16d[dim] = _clamp01(0.45 * val + 0.55 * dims_16d.get(dim, 0.5))

        # Effective region: explicit request override wins when non-empty/non-all
        req_region = (req.region or "").strip()
        effective_region = (
            req_region
            if req_region and req_region.lower() not in {"all", "any", "none"}
            else saved_region
        )

        # Preserve fallback archetype name if profile_v2 says something else vs legacy snapshot
        if archetype == "Unknown":
            archetype = (profile_v2.primary_archetype or {}).get("archetype_name") or "The Cartographer"
        if shadow == "Unknown":
            shadow = (profile_v2.secondary_archetype or {}).get("archetype_name") or "The Midnight Drifter"

        return {
            "genome_snapshot_id": getattr(snap, "id", None),
            "profile_version_id": profile_version_id,
            "dims_16d": dims_16d,
            "dim_confidence": {dim: _clamp01(profile_v2.dimensions[dim].confidence, 0.5) for dim in DIMENSION_NAMES},
            "dim_uncertainty": {dim: _clamp01(profile_v2.dimensions[dim].uncertainty, 0.25) for dim in DIMENSION_NAMES},
            "short_term_16d": {
                dim: _clamp01((profile_v2.short_term_dimensions or {}).get(dim, dims_16d.get(dim, 0.5)))
                for dim in DIMENSION_NAMES
            },
            "legacy_genome": profile_to_legacy_7d_genome(dims_16d),
            "archetype": archetype,
            "shadow_archetype": shadow,
            "region": effective_region,
            "context_profiles": context_profiles,
            "disliked_tracks_extra": disliked_tracks_extra,
            "disliked_artists_extra": disliked_artists_extra,
            "liked_genres": liked_genres,
            "disliked_genres": disliked_genres,
            "feedback_count": len(feedback_events),
        }

    def _extract_16d_vector(self, raw_dims: Mapping[str, Any]) -> Dict[str, float]:
        """Convert either 16D DimensionEstimate/float map or legacy 7D genome into [0, 1] 16D."""
        if not isinstance(raw_dims, Mapping) or not raw_dims:
            return {dim: 0.5 for dim in DIMENSION_NAMES}

        has_16d = any(dim in raw_dims for dim in ("cultural_openness", "novelty_tolerance", "atmospheric_preference", "timbre"))
        if has_16d:
            out: Dict[str, float] = {}
            for dim in DIMENSION_NAMES:
                entry = raw_dims.get(dim, 0.5)
                if isinstance(entry, Mapping):
                    out[dim] = _clamp01(entry.get("value", 0.5))
                else:
                    out[dim] = _clamp01(entry, 0.5)
            return out

        return normalize_track_features_to_16d(raw_dims)

    def _load_feedback_events(self, req: RecRequest) -> List[Dict[str, Any]]:
        """Load chronological PreferenceFeedbackEvent DB rows plus inline request feedback_signals."""
        events: List[Dict[str, Any]] = []
        fb_model = _get_optional_model("PreferenceFeedbackEvent")
        if fb_model is not None:
            try:
                q = self.db.query(fb_model).filter(fb_model.user_id == req.user_id)
                order_col = getattr(fb_model, "created_at", None) or getattr(fb_model, "id", None)
                if order_col is not None:
                    q = q.order_by(order_col.asc())
                for row in q.all():
                    signal = (
                        getattr(row, "signal_kind", None)
                        or getattr(row, "feedback_type", None)
                        or getattr(row, "signal_type", None)
                        or getattr(row, "action", None)
                    )
                    feats = _parse_json_obj(
                        getattr(row, "track_features_json", None)
                        or getattr(row, "track_features", None)
                        or getattr(row, "features_json", None)
                        or getattr(row, "metadata_json", None)
                    )
                    events.append({
                        "id": getattr(row, "id", None),
                        "event_id": getattr(row, "event_id", None) or getattr(row, "id", None),
                        "signal_kind": signal,
                        "track_id": getattr(row, "track_id", None),
                        "track_name": getattr(row, "track_name", None),
                        "artist_name": getattr(row, "artist_name", None),
                        "genre": getattr(row, "genre", None),
                        "context_tag": getattr(row, "context_tag", None),
                        "track_features": feats,
                        "created_at": getattr(row, "created_at", None),
                        "is_inline": False,
                    })
            except Exception:
                pass

        for item in (req.feedback_signals or []):
            if not isinstance(item, Mapping):
                continue
            signal = (
                item.get("signal_kind")
                or item.get("feedback_type")
                or item.get("signal_type")
                or item.get("action")
            )
            feats = item.get("track_features") or item.get("features") or item.get("dimensions") or {}
            if isinstance(feats, str):
                feats = _parse_json_obj(feats)
            events.append({
                "id": item.get("event_id") or item.get("id"),
                "event_id": item.get("event_id") or item.get("id"),
                "signal_kind": signal,
                "track_id": item.get("track_id") or item.get("id"),
                "track_name": item.get("track_name") or item.get("name"),
                "artist_name": item.get("artist_name") or item.get("artist"),
                "genre": item.get("genre"),
                "context_tag": item.get("context_tag"),
                "track_features": dict(feats) if isinstance(feats, Mapping) else {},
                "created_at": None,
                "is_inline": True,
            })
        return events

    # ── Cache Key ─────────────────────────────────────────────────────────────

    def _get_context_key(
        self,
        req: RecRequest,
        region: str = "global_english",
        profile_version_id: Optional[str] = None,
        feedback_count: int = 0,
    ) -> str:
        """Generate a compact <=255-char cache key covering mode, region, context_tag, dislikes, and profile version."""
        disliked_payload = {
            "tracks": sorted({str(t).strip().lower() for t in (req.disliked_tracks or []) if str(t).strip()}),
            "artists": sorted({str(a).strip().lower() for a in (req.disliked_artists or []) if str(a).strip()}),
            "feedback": req.feedback_signals or [],
            "fb_count": feedback_count,
            "include_extended": bool(req.include_extended),
            "strict_real_only": bool(req.strict_real_only),
            "genres": sorted({str(g).strip().lower() for g in (req.genres or []) if str(g).strip()}),
            "language": (req.language or "").strip().lower() or None,
            "vocal_preference": (req.vocal_preference or "").strip().lower() or None,
            "energy_target": round(float(req.energy_target), 3) if req.energy_target is not None else None,
            "custom_dimensions": {
                str(k): round(float(v), 3)
                for k, v in sorted((req.custom_dimensions or {}).items())
            },
            "limit": int(req.limit or 16),
        }
        disliked_hash = hashlib.sha256(
            json.dumps(disliked_payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()[:12]
        eff_region = (req.region or region or "global_english").strip().lower()
        strategy = str(req.ranking_strategy or "m7_v2").strip().lower()
        parts = [
            f"r={eff_region[:24]}",
            f"s={strategy[:12]}",
            f"m={req.mode or 'default'}",
            f"c={req.context_tag or 'none'}",
            f"md={req.mood or 'none'}",
            f"i={req.intent or 'discovery'}",
            f"d={round(req.discovery_ratio, 2)}",
            f"e={round(req.exploration_ratio, 2)}",
            f"pv={profile_version_id or 'legacy'}",
            f"dh={disliked_hash}",
        ]
        return ":".join(parts)[:255]

    # ── Candidate Retrieval & Local Enrichment (Zero Spotify) ─────────────────

    def _catalog_entry_to_candidate(self, entry: Mapping[str, Any]) -> Dict[str, Any]:
        """Convert an independent_catalog 16D track into canonical candidate format."""
        # independent_catalog now uses canonical preference_schema polarity directly:
        # acoustic_vs_electronic: 0.0 = Acoustic & Organic, 1.0 = Electronic & Synthetic.
        canonical_ave = _clamp01(entry.get("acoustic_vs_electronic", 0.5))
        acousticness = _clamp01(entry.get("acousticness", 1.0 - canonical_ave))
        vocal_vs_inst = _clamp01(entry.get("vocal_vs_instrumental", 0.5))
        energy = _clamp01(entry.get("energy", 0.5))
        valence = _clamp01(entry.get("emotional_valence", 0.5))
        rhythm = _clamp01(entry.get("rhythmic_complexity", 0.5))
        lyrical = _clamp01(entry.get("lyrical_importance", 0.3))
        tempo_bpm = float(entry.get("tempo_bpm") or 110.0)

        dims_16d = {
            dim: _clamp01(entry.get(dim, 0.5))
            for dim in DIMENSION_NAMES
        }
        dims_16d["acoustic_vs_electronic"] = canonical_ave

        audio_features = {
            "danceability": round(_clamp01(0.65 * rhythm + 0.35 * energy), 3),
            "energy": round(energy, 3),
            "valence": round(valence, 3),
            "acousticness": round(acousticness, 3),
            "instrumentalness": round(_clamp01(1.0 - vocal_vs_inst), 3),
            "speechiness": round(_clamp01(0.65 * lyrical), 3),
            "tempo": round(tempo_bpm, 1),
        }

        return {
            "id": entry.get("track_id"),
            "track_id": entry.get("track_id"),
            "track_name": entry.get("track_name", ""),
            "artist_name": entry.get("artist_name", ""),
            "region": entry.get("region", "global_english"),
            "seed_region": entry.get("region", "global_english"),
            "genre": entry.get("genre", "indie"),
            "subgenre": entry.get("subgenre") or entry.get("genre", "indie"),
            "album": entry.get("album"),
            "availability": entry.get("availability", "playable"),
            "catalog_version": entry.get("catalog_version", "1.0.0"),
            "language": entry.get("language", "English"),
            "mood_tags": list(entry.get("mood_tags") or []),
            "popularity": int(entry.get("popularity", 50)),
            "novelty_score": round(_clamp01(entry.get("novelty_score", 0.5)), 3),
            "tempo_bpm": int(round(tempo_bpm)),
            "duration_ms": 195_000,
            "preview_url": entry.get("preview_url"),
            "source": "discovery" if float(entry.get("novelty_score", 0.5)) >= 0.45 else "library",
            "provenance": entry.get("provenance", INDEPENDENT_PROVENANCE_TAG),
            "asset_class": "illustrative_metadata",
            "availability_state": "metadata_only",
            "playable_real_audio": False,
            "playback_url": None,
            "is_preview": False,
            "region_provenance": "curated_catalog_metadata",
            "feature_provenance": "curated_metadata_estimate",
            "is_regional_seed": entry.get("region") != "global_english",
            "dimensions_16d": dims_16d,
            "audio_features": audio_features,
        }

    @staticmethod
    def _infer_audio_mime_type(url: Optional[str]) -> Optional[str]:
        if not url:
            return None
        clean = str(url).split("?", 1)[0].split("#", 1)[0].strip().lower()
        if clean.endswith(".wav"):
            return "audio/wav"
        if clean.endswith(".mp3"):
            return "audio/mpeg"
        if clean.endswith((".ogg", ".oga")):
            return "audio/ogg"
        if clean.endswith(".flac"):
            return "audio/flac"
        if clean.endswith(".m4a"):
            return "audio/mp4"
        return None

    def _real_catalog_entry_to_candidate(self, entry: Mapping[str, Any]) -> Dict[str, Any]:
        """Convert a verified M9 real_music_catalog entry into canonical candidate format."""
        raw_dims = entry.get("dimensions") or {}
        dims_16d = {dim: _clamp01(raw_dims.get(dim, 0.5)) for dim in DIMENSION_NAMES}
        acousticness = _clamp01(1.0 - dims_16d["acoustic_vs_electronic"])
        energy = dims_16d["energy"]
        valence = dims_16d["emotional_valence"]
        rhythm = dims_16d["rhythmic_complexity"]
        vocal_vs_inst = dims_16d["vocal_vs_instrumental"]
        lyrical = dims_16d["lyrical_importance"]
        tempo_bpm = float(entry.get("tempo_bpm") or 110.0)
        duration_sec = float(entry.get("duration_sec") or 15.0)
        duration_ms = int(round(duration_sec * 1000.0))

        audio_features = {
            "danceability": round(_clamp01(0.65 * rhythm + 0.35 * energy), 3),
            "energy": round(energy, 3),
            "valence": round(valence, 3),
            "acousticness": round(acousticness, 3),
            "instrumentalness": round(_clamp01(1.0 - vocal_vs_inst), 3),
            "speechiness": round(_clamp01(0.65 * lyrical), 3),
            "tempo": round(tempo_bpm, 1),
        }

        avail_state = str(entry.get("availability_state") or "metadata_only").strip()
        raw_url = str(
            entry.get("playback_url")
            or entry.get("local_audio_url")
            or entry.get("audio_url")
            or entry.get("preview_url")
            or ""
        ).strip()
        is_playable = avail_state in {"verified_playable", "verified_preview_only"} and bool(raw_url)
        playback_url = raw_url if is_playable else None
        is_preview = bool(entry.get("is_preview", avail_state == "verified_preview_only"))
        mime_type = entry.get("mime_type") or self._infer_audio_mime_type(playback_url)

        return {
            "id": entry.get("track_id"),
            "track_id": entry.get("track_id"),
            "track_name": entry.get("track_name", ""),
            "artist_name": entry.get("artist_name", ""),
            "region": entry.get("region") or "unspecified",
            "seed_region": entry.get("region") or "unspecified",
            "genre": entry.get("genre", "indie"),
            "subgenre": entry.get("subgenre") or entry.get("genre", "indie"),
            "album": entry.get("album"),
            "availability": "playable" if is_playable else "metadata_only",
            "availability_state": avail_state,
            "asset_class": "verified_real_recording",
            "playable": is_playable,
            "playable_real_audio": is_playable,
            "playback_url": playback_url,
            "audio_url": playback_url,
            "preview_url": None,
            "is_preview": is_preview,
            "duration_sec": duration_sec,
            "license_id": entry.get("license_id"),
            "license_url": entry.get("license_url"),
            "attribution": entry.get("attribution"),
            "source_id": entry.get("source_id"),
            "source_url": entry.get("source_url"),
            "region_provenance": entry.get("region_provenance") or "not_specified_by_source",
            "feature_provenance": entry.get("feature_provenance") or "dsp_measured_from_real_audio",
            "verified_at_utc": entry.get("verified_at_utc"),
            "dsp_sample_bytes": entry.get("dsp_sample_bytes"),
            "mime_type": mime_type,
            "catalog_version": entry.get("catalog_version", "3.0.0-real-ia"),
            "language": entry.get("language", "Instrumental"),
            "vocal_status": entry.get("vocal_status"),
            "mood_tags": list(entry.get("mood_tags") or []),
            "popularity": int(entry.get("popularity", 50)),
            "novelty_score": round(_clamp01(entry.get("novelty_score", 0.5)), 3),
            "tempo_bpm": int(round(tempo_bpm)),
            "duration_ms": duration_ms,
            "source": "discovery" if float(entry.get("novelty_score", 0.5)) >= 0.50 else "library",
            "provenance": entry.get("provenance") or "internet_archive_verified_cc",
            "is_regional_seed": False,
            "dimensions_16d": dims_16d,
            "audio_features": audio_features,
        }

    def _build_heuristic_track(
        self,
        candidate: Dict[str, Any],
        pg: PlaylistGenerator,
        region: str = "global_english",
        default_genre: str = "indie",
    ) -> Dict[str, Any]:
        artist = str(candidate.get("artist_name") or candidate.get("artist") or "").strip()
        track = str(candidate.get("track_name") or candidate.get("name") or "").strip()
        qh = self._get_query_hash(artist, track)
        digest = hashlib.sha1(f"{artist.lower()}|{track.lower()}".encode("utf-8")).digest()

        raw_genre = candidate.get("genre")
        resolved_genre = self._resolve_track_genre(raw_genre, default_genre=default_genre, region=region)
        popularity = candidate.get("popularity")
        if popularity is None:
            popularity = 32 + (digest[0] % 47)
        duration_ms = candidate.get("duration_ms")
        if not duration_ms:
            duration_ms = 165_000 + (digest[1] % 110) * 1_000

        track_id = str(candidate.get("track_id") or candidate.get("id") or f"pool_{qh[:12]}")
        track_region = str(candidate.get("region") or candidate.get("seed_region") or region)

        stub = {
            "id": track_id,
            "name": track,
            "artist": artist,
            "album": candidate.get("album") or f"{track_region.replace('_', ' ').title()} Selection",
            "genre": resolved_genre,
            "region": track_region,
            "popularity": int(popularity),
            "duration_ms": int(duration_ms),
        }

        precomputed_features = candidate.get("audio_features")
        if isinstance(precomputed_features, dict) and all(
            precomputed_features.get(k) is not None
            for k in ("danceability", "energy", "valence", "acousticness", "instrumentalness", "speechiness", "tempo")
        ):
            features = dict(precomputed_features)
        else:
            features = pg._heuristic_audio_features(stub)

        novelty_score = candidate.get("novelty_score")
        if novelty_score is None:
            novelty_score = _clamp01(1.0 - (int(popularity) - 15.0) / 80.0, 0.5)

        dims_16d = candidate.get("dimensions_16d")
        if not isinstance(dims_16d, dict) or len(dims_16d) < len(DIMENSION_NAMES):
            feat_input = dict(features)
            feat_input["tags"] = [resolved_genre] + [str(t).lower() for t in (candidate.get("mood_tags") or [])]
            dims_16d = normalize_track_features_to_16d(feat_input)
            dims_16d["familiarity_preference"] = round(_clamp01((float(popularity) - 15.0) / 73.0), 3)
            dims_16d["novelty_tolerance"] = round(_clamp01(novelty_score), 3)
            dims_16d["cultural_openness"] = round(0.45 if track_region == "global_english" else 0.80, 3)

        is_real = candidate.get("asset_class") == "verified_real_recording"
        if is_real:
            avail_state = str(candidate.get("availability_state") or "metadata_only")
            playback_url = candidate.get("playback_url") if avail_state in {"verified_playable", "verified_preview_only"} else None
            playable_real = bool(candidate.get("playable_real_audio")) and bool(playback_url)
            asset_class = "verified_real_recording"
            preview_url = None
            audio_url = playback_url
            availability_legacy = "playable" if playable_real else "metadata_only"
            region_prov = candidate.get("region_provenance") or "not_specified_by_source"
            feature_prov = candidate.get("feature_provenance") or "dsp_measured_from_real_audio"
        else:
            avail_state = "metadata_only"
            playback_url = None
            playable_real = False
            asset_class = "illustrative_metadata"
            preview_url = None
            audio_url = None
            availability_legacy = "metadata_only"
            region_prov = candidate.get("region_provenance") or "curated_catalog_metadata"
            feature_prov = candidate.get("feature_provenance") or "curated_metadata_estimate"

        return {
            "id": track_id,
            "track_id": track_id,
            "uri": f"sonicdna:track:{track_id}",
            "name": track,
            "artist": artist,
            "album": stub["album"],
            "popularity": int(popularity),
            "novelty_score": round(float(novelty_score), 3),
            "duration_ms": int(duration_ms),
            "duration_sec": candidate.get("duration_sec") or round(int(duration_ms) / 1000.0, 2),
            "preview_url": preview_url,
            "playback_url": playback_url,
            "audio_url": audio_url,
            "playable": playable_real,
            "playable_real_audio": playable_real,
            "asset_class": asset_class,
            "availability_state": avail_state,
            "is_preview": bool(candidate.get("is_preview", False)) if is_real else False,
            "license_id": candidate.get("license_id") if is_real else None,
            "license_url": candidate.get("license_url") if is_real else None,
            "attribution": candidate.get("attribution") if is_real else None,
            "source_id": candidate.get("source_id") if is_real else None,
            "source_url": candidate.get("source_url") if is_real else None,
            "region_provenance": region_prov,
            "feature_provenance": feature_prov,
            "verified_at_utc": candidate.get("verified_at_utc") if is_real else None,
            "dsp_sample_bytes": candidate.get("dsp_sample_bytes") if is_real else None,
            "mime_type": candidate.get("mime_type") if is_real else None,
            "album_image": candidate.get("album_image"),
            "spotify_url": None,
            "genre": resolved_genre,
            "subgenre": str(candidate.get("subgenre") or raw_genre or resolved_genre),
            "raw_genre": str(raw_genre or resolved_genre),
            "language": str(candidate.get("language") or "Unspecified"),
            "vocal_status": str(
                candidate.get("vocal_status")
                or ("instrumental" if str(candidate.get("language") or "").strip().lower() == "instrumental" else "unknown")
            ).strip().lower(),
            "availability": availability_legacy,
            "catalog_version": str(candidate.get("catalog_version") or "1.0.0"),
            "region": track_region,
            "mood_tags": list(candidate.get("mood_tags") or []),
            "source": candidate.get("source", "discovery"),
            "provenance": candidate.get("provenance", "sonicdna_curated_pool"),
            "is_regional_seed": bool(candidate.get("is_regional_seed", False)),
            "dimensions_16d": dims_16d,
            "audio_features": features,
        }

    def _validate_candidates(
        self,
        candidates: List[Dict[str, Any]],
        region: str = "global_english",
        default_genre: str = "indie",
    ) -> List[Dict[str, Any]]:
        """
        Validate and enrich candidates purely locally (zero Spotify API or cache).
        Matches against independent_catalog when available, otherwise derives
        deterministic audio features, 16D dimensions, and verified /audio/... previews.
        """
        pg = PlaylistGenerator()
        ind_lookup: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for item in retrieve_independent_candidates(region=None, limit=300):
            k = (str(item.get("track_name", "")).strip().lower(), str(item.get("artist_name", "")).strip().lower())
            ind_lookup[k] = item

        validated: List[Dict[str, Any]] = []
        for c in candidates:
            artist = str(c.get("artist_name") or c.get("artist") or "").strip()
            track = str(c.get("track_name") or c.get("name") or "").strip()
            if not artist or not track:
                continue

            if not c.get("dimensions_16d") and (track.lower(), artist.lower()) in ind_lookup:
                c = self._catalog_entry_to_candidate(ind_lookup[(track.lower(), artist.lower())])

            validated.append(self._build_heuristic_track(c, pg, region=region, default_genre=default_genre))

        return validated

    def _gather_candidates(
        self,
        *,
        mode: Optional[str],
        effective_region: str,
        pool_region: str,
        mood: Optional[str],
        intent: Optional[str],
        default_genre: str,
        archetype: str,
        target_moods: List[str],
        adjacent_genres: List[str],
        include_extended: bool = True,
        strict_real_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve candidates from the verified real catalog (`real_music_catalog.json` +
        `real_music_catalog_extended.json` when `include_extended=True`), and when
        `strict_real_only=False` supplement with `independent_catalog` and
        `PlaylistGenerator` non-Spotify regional pools. Never passes Spotify seeds.
        """
        ind_region = self._resolve_independent_region(effective_region)
        ind_mode = "balanced"
        if mode == "comfort":
            ind_mode = "familiar"
        elif mode in {"experimental_discovery", "cultural_exploration", "adjacent_discovery"}:
            ind_mode = "discovery"
        elif mode == "mood_discovery" and mood:
            ind_mode = mood

        raw_pool: List[Dict[str, Any]] = []

        # 0. M9/M10 Verified Real Music Catalog (24 core + 510 extended)
        try:
            real_loaded = load_real_catalog(
                include_invalid=False,
                include_extended=include_extended,
            )
            for real_entry in (real_loaded.get("tracks") or []):
                raw_pool.append(self._real_catalog_entry_to_candidate(real_entry))
        except Exception as exc:
            print(f"[recommendations.real_catalog_load_warn] {exc}")

        if strict_real_only:
            deduped_real: List[Dict[str, Any]] = []
            seen_real: Set[Tuple[str, str]] = set()
            for c in raw_pool:
                t_name = str(c.get("track_name") or c.get("name") or "").strip()
                a_name = str(c.get("artist_name") or c.get("artist") or "").strip()
                if not t_name or not a_name:
                    continue
                k = (t_name.lower(), a_name.lower())
                if k in seen_real:
                    continue
                seen_real.add(k)
                deduped_real.append(c)
            return deduped_real

        # 1. Independent Catalog retrieval (all 260 v1+v2 tracks across 13 regions)
        if mode == "cultural_exploration":
            if ind_region and ind_region != "global_english":
                for entry in retrieve_independent_candidates(region=ind_region, mood=mood, mode="discovery", limit=24):
                    raw_pool.append(self._catalog_entry_to_candidate(entry))
            # Pull broad cross-regional catalog so cultural exploration covers diverse regions
            for entry in retrieve_independent_candidates(region=None, mood=mood, mode="discovery", limit=260):
                raw_pool.append(self._catalog_entry_to_candidate(entry))
        else:
            if ind_region and ind_region != "global_english":
                for entry in retrieve_independent_candidates(region=ind_region, mood=mood, mode=ind_mode, limit=24):
                    raw_pool.append(self._catalog_entry_to_candidate(entry))
            for entry in retrieve_independent_candidates(region=None, mood=mood, mode=ind_mode, limit=260):
                raw_pool.append(self._catalog_entry_to_candidate(entry))

        # 2. PlaylistGenerator non-Spotify regional pools
        pg = PlaylistGenerator()
        pg_regions = [pool_region]
        if mode == "cultural_exploration" and pool_region == "global_english":
            pg_regions = ["japan", "south_korea", "india_hindi", "nigeria", "brazil", "france", "arab_world"]

        for r_key in pg_regions:
            familiar_pool = pg._curated_familiar_seed_tracks(r_key, mood)
            discovery_pool = pg._internal_discovery_tracks(r_key, mood)
            ordered_regional = (
                familiar_pool + discovery_pool
                if (mode == "comfort" or str(intent or "").lower() == "familiarity")
                else discovery_pool + familiar_pool
            )
            limit_per_region = 8 if len(pg_regions) > 1 else len(ordered_regional)
            for rt in ordered_regional[:limit_per_region]:
                pop = int(rt.get("popularity", 50) or 50)
                nov = float(rt.get("novelty_score") if rt.get("novelty_score") is not None else _clamp01(1.0 - (pop - 15.0) / 80.0))
                raw_pool.append({
                    "id": rt.get("id"),
                    "track_name": rt.get("name", ""),
                    "artist_name": rt.get("artist", ""),
                    "album": rt.get("album"),
                    "popularity": pop,
                    "novelty_score": round(nov, 3),
                    "duration_ms": rt.get("duration_ms"),
                    "preview_url": rt.get("preview_url"),
                    "source": rt.get("source", "discovery"),
                    "provenance": "playlist_generator_regional_pool",
                    "genre": self._resolve_track_genre(rt.get("genre"), default_genre=default_genre, region=r_key),
                    "region": normalize_region(r_key) or r_key,
                    "language": rt.get("language") or _resolve_language(region=r_key),
                    "is_regional_seed": True,
                    "seed_region": r_key,
                    "audio_features": {
                        k: rt.get(k)
                        for k in ("danceability", "energy", "valence", "acousticness", "instrumentalness", "speechiness", "tempo")
                        if rt.get(k) is not None
                    },
                })

        # 3. Supplemental archetype candidates from LocalLLM with ZERO Spotify seed tracks
        try:
            llm_candidates = self.local_llm.generate_candidates(archetype, target_moods, adjacent_genres, []) or []
        except Exception:
            llm_candidates = []
        for c in llm_candidates:
            if isinstance(c, Mapping):
                item = dict(c)
                item.setdefault("provenance", "archetype_offline_pool")
                raw_pool.append(item)

        # Deduplicate while preserving priority
        deduped: List[Dict[str, Any]] = []
        seen_keys: Set[Tuple[str, str]] = set()
        for c in raw_pool:
            t_name = str(c.get("track_name") or c.get("name") or "").strip()
            a_name = str(c.get("artist_name") or c.get("artist") or "").strip()
            if not t_name or not a_name:
                continue
            key = (t_name.lower(), a_name.lower())
            if key in seen_keys:
                continue
            seen_keys.add(key)
            deduped.append(c)

        return deduped

    # ── Negative Preference & Scoring ─────────────────────────────────────────

    @staticmethod
    def _is_disliked(track: Mapping[str, Any], disliked_tracks: Set[str], disliked_artists: Set[str]) -> bool:
        track_identifiers = (
            track.get("name"),
            track.get("track_name"),
            track.get("uri"),
            track.get("spotify_uri"),
            track.get("id"),
            track.get("track_id"),
        )
        for ident in track_identifiers:
            norm = str(ident or "").strip().lower()
            if norm and norm in disliked_tracks:
                return True

        raw_artist = str(track.get("artist") or track.get("artist_name") or "").strip().lower()
        if raw_artist and raw_artist in disliked_artists:
            return True
        artist_tokens = {a.strip().lower() for a in raw_artist.split(",") if a.strip()}
        return bool(artist_tokens & disliked_artists)

    @staticmethod
    def _compute_16d_similarity(
        user_16d: Mapping[str, float],
        track_16d: Mapping[str, float],
        weights: Optional[Mapping[str, float]] = None,
    ) -> Tuple[float, List[Tuple[str, float]]]:
        """
        Compute weighted 16D vector similarity in [0, 1] and return top matched
        dimension contributions for grounded explanations.
        """
        u_vec: List[float] = []
        t_vec: List[float] = []
        w_vec: List[float] = []
        dim_matches: List[Tuple[str, float]] = []

        for dim in DIMENSION_NAMES:
            uv = _clamp01(user_16d.get(dim, 0.5))
            tv = _clamp01(track_16d.get(dim, 0.5))
            w = float((weights or {}).get(dim, 1.0))
            u_vec.append(uv * math.sqrt(w))
            t_vec.append(tv * math.sqrt(w))
            w_vec.append(w)

            closeness = 1.0 - abs(uv - tv)
            salience = abs(uv - 0.5) * 0.45 + closeness * 0.55
            dim_matches.append((dim, round(salience * w, 4)))

        w_sum = sum(w_vec) or 1.0
        sq_err = sum((a - b) ** 2 for a, b in zip(u_vec, t_vec)) / w_sum
        euclid_sim = max(0.0, 1.0 - math.sqrt(sq_err))

        dot = sum(a * b for a, b in zip(u_vec, t_vec))
        mag_u = math.sqrt(sum(a * a for a in u_vec))
        mag_t = math.sqrt(sum(b * b for b in t_vec))
        cosine_sim = (dot / (mag_u * mag_t)) if (mag_u > 1e-6 and mag_t > 1e-6) else euclid_sim

        sim = max(0.0, min(1.0, 0.60 * euclid_sim + 0.40 * cosine_sim))
        dim_matches.sort(key=lambda item: item[1], reverse=True)
        return sim, dim_matches

    @staticmethod
    def _compute_mood_fit(
        track: Mapping[str, Any],
        mood_norm: Optional[str],
    ) -> float:
        """Compute mood fit adjustment in [-0.25, +0.35] using unified 16D mood targets and tags."""
        if not mood_norm:
            return 0.0

        track_16d = track.get("dimensions_16d") or {}
        feat = track.get("audio_features") or {}
        target = UNIFIED_MOOD_TARGETS.get(mood_norm)

        tag_bonus = 0.0
        tags = {str(t).strip().lower() for t in (track.get("mood_tags") or [])}
        if mood_norm in tags or any(mood_norm in tag for tag in tags):
            tag_bonus += 0.12

        if target and track_16d:
            errs = [abs(_clamp01(track_16d.get(dim, 0.5)) - t_val) for dim, t_val in target.items()]
            mean_fit = 1.0 - (sum(errs) / max(1, len(errs)))
            # Center around 0.62 so good mood alignment is strongly positive, mismatch negative
            adj = (mean_fit - 0.62) * 0.72 + tag_bonus
            return max(-0.28, min(0.35, adj))

        # Legacy fallback heuristic if only 7D audio_features exist
        energy = float(feat.get("energy") or 0.5)
        valence = float(feat.get("valence") or 0.5)
        acoustic = float(feat.get("acousticness") or 0.35)
        inst = float(feat.get("instrumentalness") or 0.1)
        tempo = float(feat.get("tempo") or 115.0)
        adj = tag_bonus
        if mood_norm == "calm":
            adj += (0.55 - energy) * 0.28 + (acoustic - 0.35) * 0.22 + (0.06 if tempo <= 112 else -0.08)
        elif mood_norm in {"energetic", "upbeat"}:
            adj += (energy - 0.50) * 0.30 + (valence - 0.45) * 0.16 + (0.06 if tempo >= 118 else -0.06)
        elif mood_norm in {"melancholic", "dark"}:
            adj += (0.55 - valence) * 0.28
        elif mood_norm == "happy":
            adj += (valence - 0.48) * 0.30
        elif mood_norm == "focused":
            adj += (inst - 0.15) * 0.25 + (0.65 - energy) * 0.14
        elif mood_norm == "romantic":
            adj += (0.14 - abs(valence - 0.58) * 0.35) + (acoustic - 0.30) * 0.12
        return max(-0.25, min(0.32, adj))

    def _compute_mode_adjustment(
        self,
        *,
        mode: Optional[str],
        intent: Optional[str],
        discovery_ratio: float,
        exploration_ratio: float,
        user_16d: Mapping[str, float],
        track: Mapping[str, Any],
        sim_16d: float,
        mood_adj: float,
        target_ind_region: Optional[str],
    ) -> float:
        """Compute mode-specific scoring delta across all 5 discovery modes (or M5 intent fallback)."""
        nov = _clamp01(track.get("novelty_score", 0.5))
        pop = float(track.get("popularity", 50) or 50)
        track_region = str(track.get("region") or "global_english").lower()
        t_16d = track.get("dimensions_16d") or {}

        if mode == "comfort":
            # Favor high profile alignment + familiarity / lower novelty (<= 0.45)
            nov_bonus = 0.22 if nov <= 0.45 else max(-0.28, 0.22 - (nov - 0.45) * 1.15)
            pop_bonus = ((pop - 45.0) / 100.0) * 0.24
            align_bonus = (sim_16d - 0.5) * 0.20
            return nov_bonus + pop_bonus + align_bonus

        if mode == "adjacent_discovery":
            # Moderate novelty [0.35..0.68] peaking around 0.52 while anchored in dominant 16D dimensions
            if 0.35 <= nov <= 0.68:
                nov_bonus = 0.24 - abs(nov - 0.52) * 0.45
            elif nov < 0.35:
                nov_bonus = -0.14 + (nov / 0.35) * 0.12
            else:
                nov_bonus = -0.12 - (nov - 0.68) * 0.45
            return nov_bonus + (sim_16d - 0.5) * 0.16

        if mode == "cultural_exploration":
            cultural_open = _clamp01(user_16d.get("cultural_openness", 0.65))
            lang_pref = _clamp01(user_16d.get("language_preference", 0.60))
            cultural_scale = 0.55 + 0.45 * (0.6 * cultural_open + 0.4 * lang_pref)
            if target_ind_region and target_ind_region != "global_english":
                region_bonus = 0.28 if track_region == target_ind_region else (-0.10 if track_region == "global_english" else 0.06)
            else:
                region_bonus = 0.26 if track_region != "global_english" else -0.18
            nov_bonus = 0.10 if 0.25 <= nov <= 0.85 else 0.0
            return (region_bonus + nov_bonus) * cultural_scale

        if mode == "experimental_discovery":
            # Uncapped exploration: strongly push high-novelty / complex / unfamiliar tracks (>= 0.55)
            nov_tol = _clamp01(user_16d.get("novelty_tolerance", 0.60))
            exp_scale = 0.65 + 0.35 * max(nov_tol, exploration_ratio)
            if nov >= 0.55:
                nov_bonus = (0.24 + (nov - 0.55) * 0.50) * exp_scale
            else:
                nov_bonus = (-0.28 - (0.55 - nov) * 0.45)
            complexity = (
                _clamp01(t_16d.get("rhythmic_complexity", 0.5))
                + _clamp01(t_16d.get("melodic_complexity", 0.5))
                + _clamp01(t_16d.get("atmospheric_preference", 0.5))
            ) / 3.0
            complexity_bonus = (complexity - 0.45) * 0.22
            unfamiliar_bonus = max(0.0, (60.0 - pop) / 100.0) * 0.22
            return nov_bonus + complexity_bonus + unfamiliar_bonus

        if mode == "mood_discovery":
            # Amplify unified mood target fit
            return mood_adj * 0.85 + (0.06 if 0.20 <= nov <= 0.80 else 0.0)

        # Legacy M5 intent fallback
        intent_key = str(intent or "discovery").strip().lower()
        adj = 0.0
        if intent_key == "familiarity":
            adj += ((pop - 50.0) / 100.0) * 0.22
            if track.get("source") == "library":
                adj += 0.08
        elif intent_key == "balanced":
            adj += 0.06 if 40 <= pop <= 82 else -0.04
        else:
            disc_weight = max(0.25, float(discovery_ratio or 0.5))
            if pop <= 65:
                adj += 0.14 * disc_weight
            elif pop > 80:
                adj -= 0.16 * disc_weight
            if track.get("source") == "discovery":
                adj += 0.05

        if target_ind_region and target_ind_region != "global_english":
            if track_region == target_ind_region or track.get("is_regional_seed"):
                adj += 0.20
        return adj

    # ── Grounded Explainability ───────────────────────────────────────────────

    def _build_grounded_explanation(
        self,
        *,
        track: Mapping[str, Any],
        user_16d: Mapping[str, float],
        dim_matches: List[Tuple[str, float]],
        archetype: str,
        region: str,
        mood_norm: Optional[str],
        mode: Optional[str],
        bpm: int,
        match_score: int,
        use_adapter_explain: bool = False,
    ) -> Tuple[str, List[str]]:
        """Build a factual explanation grounded in matched 16D dimensions, BPM, genre, region, and mode."""
        top_dims = [dim for dim, _ in dim_matches[:3]]
        matched_features: List[str] = []
        readable_traits: List[str] = []
        t_16d = track.get("dimensions_16d") or {}

        for dim in top_dims:
            meta = DIMENSION_METADATA.get(dim, {})
            label = meta.get("label", dim.replace("_", " ").title())
            val = _clamp01(t_16d.get(dim, 0.5))
            pct = int(round(val * 100))
            matched_features.append(f"{dim}={round(val, 2)}")
            pole = meta.get("high_label") if val >= 0.60 else (meta.get("low_label") if val <= 0.40 else label)
            readable_traits.append(f"{pole} ({pct}%)")

        genre = str(track.get("raw_genre") or track.get("genre") or "indie")
        track_region = str(track.get("region") or region or "global_english").replace("_", " ").title()
        nov = _clamp01(track.get("novelty_score", 0.5))
        arch_label = archetype if archetype and archetype != "Unknown" else "SonicDNA profile"

        # Cleanly invoke GeminiProviderAdapter.explain_recommendation when online client is active
        if use_adapter_explain and hasattr(self.local_llm, "explain_recommendation"):
            adapter = getattr(self.local_llm, "adapter", None)
            if adapter is not None and getattr(adapter, "client", None) is not None:
                try:
                    clean_track_meta = {
                        "track_id": track.get("track_id") or track.get("id"),
                        "track_name": track.get("name"),
                        "artist_name": track.get("artist"),
                        "genre": genre,
                        "region": track_region,
                        "tempo_bpm": bpm,
                        "novelty_score": round(nov, 2),
                        "energy": round(_clamp01(t_16d.get("energy", 0.5)), 2),
                        "emotional_valence": round(_clamp01(t_16d.get("emotional_valence", 0.5)), 2),
                        "acoustic_vs_electronic": round(_clamp01(t_16d.get("acoustic_vs_electronic", 0.5)), 2),
                        "provenance": track.get("provenance", INDEPENDENT_PROVENANCE_TAG),
                    }
                    clean_profile = {
                        "archetype": arch_label,
                        "mode": mode or "discovery",
                        "mood": mood_norm or "balanced",
                        "top_dimensions": {d: round(_clamp01(user_16d.get(d, 0.5)), 2) for d in top_dims},
                    }
                    rank_factors = {
                        "match_score": match_score,
                        "novelty_score": round(nov, 2),
                        "bpm": bpm,
                    }
                    exp = self.local_llm.explain_recommendation(clean_track_meta, clean_profile, rank_factors)
                    if getattr(exp, "reason", None):
                        return str(exp.reason).strip(), list(getattr(exp, "matched_features", matched_features) or matched_features)
                except Exception:
                    pass

        trait_summary = " & ".join(readable_traits[:2]) if readable_traits else "balanced 16D sonic profile"
        mode_note = f" [{MODE_BADGES[mode]}]" if mode in MODE_BADGES else ""
        mood_note = f" for a {mood_norm} mood" if mood_norm else ""
        lang_info = _classify_track_language(track)
        target_lang = _resolve_language(region=region)
        if target_lang and lang_info["language"] == target_lang and not lang_info["conflict"]:
            region_note = f" ({track_region} · {target_lang.title()} match · {genre}, {bpm} BPM)"
        elif track_region.lower() != "global english" and not lang_info["conflict"]:
            region_note = f" ({track_region} · {genre}, {bpm} BPM)"
        else:
            region_note = f" ({genre}, {bpm} BPM)"
        reason = (
            f"Matches your {arch_label} profile{mood_note} via {trait_summary}"
            f"{region_note}{mode_note}."
        )
        return reason, matched_features

    @staticmethod
    def _compute_match_score(alignment_16d: float, mood_adj: float) -> int:
        combined = max(0.0, min(1.0, alignment_16d + mood_adj * 0.35))
        scaled = 64.0 + ((combined - 0.35) / 0.57) * 35.0
        return int(round(max(64.0, min(99.0, scaled))))

    # ── M7 8-Stage Deterministic Ranking Pipeline ─────────────────────────────

    def retrieve_candidates(
        self,
        *,
        mode: Optional[str],
        effective_region: str,
        pool_region: str,
        mood: Optional[str],
        intent: Optional[str],
        default_genre: str,
        archetype: str,
        target_moods: List[str],
        adjacent_genres: List[str],
        include_extended: bool = True,
        strict_real_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """Stage 1: Retrieve non-Spotify candidates from real catalog + optional regional pools."""
        return self._gather_candidates(
            mode=mode,
            effective_region=effective_region,
            pool_region=pool_region,
            mood=mood,
            intent=intent,
            default_genre=default_genre,
            archetype=archetype,
            target_moods=target_moods,
            adjacent_genres=adjacent_genres,
            include_extended=include_extended,
            strict_real_only=strict_real_only,
        )

    @staticmethod
    def _norm_filter_token(raw: Any) -> str:
        return str(raw or "").strip().lower().replace("_", " ").replace("-", " ")

    def filter_constraints(
        self,
        candidates: List[Dict[str, Any]],
        *,
        genres: Sequence[str] = (),
        language: Optional[str] = None,
        vocal_preference: Optional[str] = None,
        region: Optional[str] = None,
        allow_multilingual: bool = False,
        allow_instrumental: bool = True,
    ) -> List[Dict[str, Any]]:
        """Filter candidates by strict genre, language, script, and vocal preference constraints."""
        req_genres = [self._norm_filter_token(g) for g in (genres or ()) if str(g or "").strip()]
        raw_lang = str(language or "").strip().lower()
        if raw_lang in {"", "any", "all"}:
            raw_lang = ""
        req_lang = normalize_language(raw_lang) if raw_lang else _resolve_language(region=region)
        req_vocal = str(vocal_preference or "").strip().lower()
        if req_vocal in {"", "any", "all"}:
            req_vocal = ""

        if not req_genres and not req_lang and not req_vocal and allow_instrumental:
            return list(candidates)

        filtered: List[Dict[str, Any]] = []
        for track in candidates:
            dims = track.get("dimensions_16d") or {}

            if req_genres:
                primary_tags = [
                    track.get("genre"),
                    track.get("subgenre"),
                    track.get("raw_genre"),
                ]
                secondary_tags = list(track.get("mood_tags") or [])
                norm_primary = [self._norm_filter_token(t) for t in primary_tags if t]
                norm_secondary = [self._norm_filter_token(t) for t in secondary_tags if t]
                primary_words = {w for nt in norm_primary for w in nt.split() if w}
                matched_genre = False
                for g in req_genres:
                    g_words = {w for w in g.split() if w}
                    if (
                        any(g == nt or g in nt or (nt in g_words) for nt in norm_primary)
                        or (g_words and g_words.issubset(primary_words))
                    ):
                        matched_genre = True
                        break
                    if any(g == nt for nt in norm_secondary):
                        matched_genre = True
                        break
                if not matched_genre:
                    continue

            t_lang = str(track.get("language") or "").strip().lower()
            vvi = _clamp01(dims.get("vocal_vs_instrumental", 0.5))
            vs = str(track.get("vocal_status") or "").strip().lower()

            if req_lang:
                if req_lang == "instrumental":
                    sub_blob = f"{track.get('genre', '')} {track.get('subgenre', '')}".lower()
                    is_inst = (vs == "instrumental") or (t_lang == "instrumental") or (
                        not vs and t_lang in {"", "unspecified"} and (vvi <= 0.30 or "instrumental" in sub_blob)
                    )
                    if not is_inst:
                        continue
                else:
                    lang_ok, _ = _matches_language_constraint(
                        track,
                        req_lang,
                        allow_multilingual=allow_multilingual,
                        allow_instrumental=allow_instrumental,
                    )
                    if not lang_ok:
                        continue
            elif not allow_instrumental and (vs == "instrumental" or t_lang == "instrumental"):
                continue

            if req_vocal:
                if req_vocal == "instrumental":
                    if not (
                        vs == "instrumental"
                        or (not vs and (t_lang == "instrumental" or (t_lang in {"", "unspecified"} and vvi <= 0.32)))
                    ):
                        continue
                elif req_vocal == "minimal_vocal":
                    if vs == "vocal" or vvi > 0.50:
                        continue
                elif req_vocal == "vocal":
                    if vs:
                        if vs not in {"vocal", "mixed"}:
                            continue
                    elif t_lang == "instrumental" or vvi < 0.45:
                        continue
                elif req_vocal in {"mixed", "both"}:
                    if vs and vs not in {"vocal", "mixed", "instrumental"}:
                        continue

            filtered.append(track)

        return filtered

    def filter_eligibility(
        self,
        candidates: List[Dict[str, Any]],
        *,
        excluded_ids: Optional[Set[str]] = None,
        require_playable: bool = False,
        allowed_regions: Optional[Set[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Stage 2: Filter candidates by availability separation, excluded IDs, and region rules."""
        excluded = {str(x).strip().lower() for x in (excluded_ids or set()) if str(x).strip()}
        regions = {str(r).strip().lower() for r in (allowed_regions or set()) if str(r).strip()}
        eligible: List[Dict[str, Any]] = []
        for track in candidates:
            t_id = str(track.get("track_id") or track.get("id") or "").strip().lower()
            if t_id and t_id in excluded:
                continue
            avail_state = str(track.get("availability_state") or "").strip().lower()
            if avail_state in {"quarantined", "rights_unverified"}:
                continue
            if require_playable and not (
                bool(track.get("playable_real_audio"))
                and avail_state in {"verified_playable", "verified_preview_only"}
            ):
                continue
            if regions:
                t_reg = str(track.get("region") or "").strip().lower()
                if t_reg not in regions:
                    continue
            eligible.append(track)
        return eligible

    def filter_negative_preferences(
        self,
        candidates: List[Dict[str, Any]],
        *,
        disliked_tracks: Set[str],
        disliked_artists: Set[str],
        allow_empty_fallback: bool = True,
    ) -> Tuple[List[Dict[str, Any]], Set[str]]:
        """
        Stage 7: Separate explicit disliked tracks / artists (`dislike`, `less_like_this`)
        so they are excluded cleanly. Never penalizes skips or replays.
        """
        disliked_ids: Set[str] = set()
        kept: List[Dict[str, Any]] = []
        for track in candidates:
            if self._is_disliked(track, disliked_tracks, disliked_artists):
                t_id = str(track.get("track_id") or track.get("id") or "").strip().lower()
                if t_id:
                    disliked_ids.add(t_id)
                continue
            kept.append(track)
        if not allow_empty_fallback:
            return kept, disliked_ids
        # Safety fallback: only keep disliked items if literally zero eligible items remain
        return (kept if kept else list(candidates)), disliked_ids

    def score_preferences(
        self,
        track: Mapping[str, Any],
        *,
        profile_ctx: Dict[str, Any],
        mode: Optional[str],
        mood_norm: Optional[str],
        strategy: str,
        custom_dimensions: Optional[Mapping[str, float]] = None,
        energy_target: Optional[float] = None,
    ) -> Tuple[float, float, List[Tuple[str, float]]]:
        """
        Stage 3: Score preference alignment.
        - baseline_popularity: popularity-driven baseline without 16D personalization.
        - m6_v1: flat-weighted 16D similarity without confidence/short-term separation.
        - m7_v2: confidence-weighted 16D similarity blending long-term Beta posteriors
                 and short-term EMA preferences.
        """
        if strategy == "baseline_popularity":
            pop = float(track.get("popularity", 50) or 50)
            pop_score = max(0.0, min(1.0, (pop - 15.0) / 75.0))
            return pop_score, pop_score, []

        user_16d = dict(profile_ctx["dims_16d"])
        t_16d = track.get("dimensions_16d") or {}

        dim_weights: Dict[str, float] = {}
        if mode == "mood_discovery" and mood_norm in UNIFIED_MOOD_TARGETS:
            for dim in UNIFIED_MOOD_TARGETS[mood_norm]:
                dim_weights[dim] = 1.6
        elif mode == "cultural_exploration":
            dim_weights["cultural_openness"] = 1.7
            dim_weights["language_preference"] = 1.5
        elif mode == "experimental_discovery":
            dim_weights["novelty_tolerance"] = 1.8
            dim_weights["rhythmic_complexity"] = 1.35
            dim_weights["melodic_complexity"] = 1.35
            dim_weights["timbre"] = 1.3
        elif mode == "comfort":
            dim_weights["familiarity_preference"] = 1.6

        if custom_dimensions:
            for dim, raw_val in custom_dimensions.items():
                if dim in DIMENSION_NAMES:
                    target_val = _clamp01(raw_val)
                    user_16d[dim] = _clamp01(0.70 * target_val + 0.30 * user_16d.get(dim, 0.5))
                    dim_weights[dim] = max(dim_weights.get(dim, 1.0), 1.65)
        if energy_target is not None:
            e_tgt = _clamp01(energy_target)
            user_16d["energy"] = _clamp01(0.75 * e_tgt + 0.25 * user_16d.get("energy", 0.5))
            dim_weights["energy"] = max(dim_weights.get("energy", 1.0), 1.75)

        if strategy == "m6_v1":
            sim_16d, dim_matches = self._compute_16d_similarity(user_16d, t_16d, weights=dim_weights)
            sim_weight = 0.55 if mode == "mood_discovery" else (0.72 if mode in {"comfort", "adjacent_discovery"} else 0.65)
            return sim_16d * sim_weight, sim_16d, dim_matches

        # m7_v2: Confidence-weighted long-term + short-term EMA preference blending
        conf_map = profile_ctx.get("dim_confidence") or {}
        short_term_map = profile_ctx.get("short_term_16d") or user_16d
        blended_weights: Dict[str, float] = {}
        for dim in DIMENSION_NAMES:
            base_w = float(dim_weights.get(dim, 1.0))
            conf = _clamp01(conf_map.get(dim, 0.5), 0.5)
            # Certain dimensions anchor relevance strongly; uncertain dimensions still contribute
            blended_weights[dim] = base_w * (0.55 + 0.75 * conf)

        sim_long, dim_matches = self._compute_16d_similarity(user_16d, t_16d, weights=blended_weights)
        sim_short, _ = self._compute_16d_similarity(short_term_map, t_16d, weights=blended_weights)
        sim_16d = max(0.0, min(1.0, 0.76 * sim_long + 0.24 * sim_short))
        sim_weight = 0.56 if mode == "mood_discovery" else (0.74 if mode in {"comfort", "adjacent_discovery"} else 0.68)
        return sim_16d * sim_weight, sim_16d, dim_matches

    def adjust_context(
        self,
        track: Mapping[str, Any],
        *,
        mood_norm: Optional[str],
        context_tag: Optional[str],
        strategy: str,
        energy_target: Optional[float] = None,
        custom_dimensions: Optional[Mapping[str, float]] = None,
    ) -> Tuple[float, float]:
        """
        Stage 4: Adjust score for unified moods, NL dimension/energy targets, and
        listening contexts (`focus_study`, `exercise_high_energy`, `late_night_unwind`, `commute_social`).
        """
        mood_adj = self._compute_mood_fit(track, mood_norm)
        ctx_adj = 0.0
        t_16d = track.get("dimensions_16d") or {}
        if strategy == "m7_v2" and context_tag:
            ctx_key = str(context_tag).strip().lower()
            ctx_target = _CANONICAL_CONTEXT_PRIORS.get(ctx_key)
            if ctx_target and t_16d:
                errs = [abs(_clamp01(t_16d.get(d, 0.5)) - v) for d, v in ctx_target.items()]
                mean_fit = 1.0 - (sum(errs) / max(1, len(errs)))
                ctx_adj = max(-0.18, min(0.24, (mean_fit - 0.60) * 0.58))
        if t_16d and (custom_dimensions or energy_target is not None):
            targets = {
                str(k): _clamp01(v)
                for k, v in (custom_dimensions or {}).items()
                if str(k) in DIMENSION_NAMES
            }
            if energy_target is not None:
                targets["energy"] = _clamp01(energy_target)
            if targets:
                errs = [abs(_clamp01(t_16d.get(d, 0.5)) - v) for d, v in targets.items()]
                mean_fit = 1.0 - (sum(errs) / len(errs))
                ctx_adj += max(-0.22, min(0.28, (mean_fit - 0.58) * 0.65))
        return mood_adj, ctx_adj

    def adjust_novelty_and_uncertainty(
        self,
        track: Mapping[str, Any],
        *,
        profile_ctx: Dict[str, Any],
        req: RecRequest,
        mode: Optional[str],
        sim_16d: float,
        mood_adj: float,
        target_ind_region: Optional[str],
        strategy: str,
    ) -> float:
        """
        Stage 5: Novelty/familiarity mode balancing + uncertainty-guided exploration
        for uncertain Beta dimensions (only in m7_v2; never overrides negative filters).
        """
        if strategy == "baseline_popularity":
            return 0.0

        mode_adj = self._compute_mode_adjustment(
            mode=mode,
            intent=req.intent,
            discovery_ratio=req.discovery_ratio,
            exploration_ratio=req.exploration_ratio,
            user_16d=profile_ctx["dims_16d"],
            track=track,
            sim_16d=sim_16d,
            mood_adj=mood_adj,
            target_ind_region=target_ind_region,
        )
        if strategy != "m7_v2":
            return mode_adj

        # Uncertainty-guided exploration bonus: mildly boost informative tracks
        # along dimensions where the listener has higher posterior uncertainty.
        unc_map = profile_ctx.get("dim_uncertainty") or {}
        t_16d = track.get("dimensions_16d") or {}
        exp_scale = _clamp01(req.exploration_ratio, 0.1)
        if mode == "experimental_discovery":
            exp_scale = max(exp_scale, 0.35)
        elif mode == "comfort":
            exp_scale = min(exp_scale, 0.05)

        info_gain = 0.0
        if unc_map and t_16d and exp_scale > 0.01:
            weighted_salience = 0.0
            unc_sum = 0.0
            for dim in DIMENSION_NAMES:
                u = _clamp01(unc_map.get(dim, 0.0), 0.0)
                if u <= 0.12:
                    continue
                tv = _clamp01(t_16d.get(dim, 0.5))
                salience = abs(tv - 0.5) * 2.0
                weighted_salience += u * salience
                unc_sum += u
            if unc_sum > 1e-6:
                info_gain = (weighted_salience / unc_sum) * (0.10 * exp_scale)
        return mode_adj + info_gain

    def rerank_for_diversity(
        self,
        pool: List[Tuple[float, bool, int, int, List[Tuple[str, float]], Dict[str, Any]]],
        *,
        mode: Optional[str],
        target_ind_region: Optional[str],
        strategy: str,
        limit: int = 16,
        strict_real_only: bool = False,
        vocal_preference: Optional[str] = None,
    ) -> List[Tuple[int, int, List[Tuple[str, float]], Dict[str, Any]]]:
        """
        Stage 6: Rerank candidates enforcing duplicate elimination, artist caps,
        and (in m7_v2) greedy subgenre & region diversity spread.
        """
        selected: List[Tuple[int, int, List[Tuple[str, float]], Dict[str, Any]]] = []
        seen_ids: Set[str] = set()
        seen_video_ids: Set[str] = set()
        seen_pairs: Set[Tuple[str, str]] = set()
        artist_counts: Dict[str, int] = {}
        region_counts: Dict[str, int] = {}
        subgenre_counts: Dict[str, int] = {}

        def _try_add(item_tuple, max_per_artist: int, max_per_region: Optional[int] = None, max_per_subgenre: Optional[int] = None) -> bool:
            _, _, bpm, match_score, dim_matches, track = item_tuple
            t_id = str(track.get("track_id") or track.get("id") or "").strip().lower()
            vid = _canonical_video_id(track)
            pair = _norm_title_artist_pair(track)
            primary_artist = str(track.get("artist") or track.get("artist_name") or "").split(",")[0].strip().lower()
            t_region = str(track.get("region") or "global_english").strip().lower()
            t_subgenre = str(track.get("subgenre") or track.get("genre") or "indie").strip().lower()

            if (t_id and t_id in seen_ids) or (vid and vid in seen_video_ids) or (pair != ("", "") and pair in seen_pairs):
                return False
            if artist_counts.get(primary_artist, 0) >= max_per_artist:
                return False
            if max_per_region is not None and region_counts.get(t_region, 0) >= max_per_region:
                return False
            if max_per_subgenre is not None and subgenre_counts.get(t_subgenre, 0) >= max_per_subgenre:
                return False

            if t_id:
                seen_ids.add(t_id)
            if vid:
                seen_video_ids.add(vid)
            if pair != ("", ""):
                seen_pairs.add(pair)
            artist_counts[primary_artist] = artist_counts.get(primary_artist, 0) + 1
            region_counts[t_region] = region_counts.get(t_region, 0) + 1
            subgenre_counts[t_subgenre] = subgenre_counts.get(t_subgenre, 0) + 1
            selected.append((bpm, match_score, dim_matches, track))
            return True

        if strategy == "baseline_popularity":
            for item in pool:
                if len(selected) >= limit:
                    break
                _try_add(item, max_per_artist=16)
            return selected

        def _is_verified_real(item_tuple) -> bool:
            tr = item_tuple[5]
            return (
                not bool(item_tuple[1])
                and tr.get("asset_class") == "verified_real_recording"
                and str(tr.get("availability_state") or "").lower() in {"verified_playable", "verified_preview_only"}
                and bool(tr.get("playable_real_audio"))
            )

        real_pool = [item for item in pool if _is_verified_real(item)]
        req_vocal_norm = str(vocal_preference or "").strip().lower()

        def _item_vocal_status(item_tuple) -> str:
            return str(item_tuple[5].get("vocal_status") or "unknown").strip().lower()

        # Vocal-aware seeding & balancing
        if req_vocal_norm in {"mixed", "both"}:
            voc_items = [it for it in pool if _item_vocal_status(it) in {"vocal", "mixed"}]
            inst_items = [it for it in pool if _item_vocal_status(it) == "instrumental"]
            v_i, i_i = 0, 0
            while len(selected) < limit and (v_i < len(voc_items) or i_i < len(inst_items)):
                if v_i < len(voc_items):
                    _try_add(voc_items[v_i], max_per_artist=1, max_per_subgenre=(2 if strategy == "m7_v2" else None))
                    v_i += 1
                if len(selected) >= limit:
                    break
                if i_i < len(inst_items):
                    _try_add(inst_items[i_i], max_per_artist=1, max_per_subgenre=(2 if strategy == "m7_v2" else None))
                    i_i += 1
        elif req_vocal_norm == "vocal":
            strict_voc = [it for it in pool if _item_vocal_status(it) == "vocal"]
            for item in strict_voc:
                if len(selected) >= limit:
                    break
                _try_add(item, max_per_artist=1, max_per_subgenre=(2 if strategy == "m7_v2" else None))
        elif req_vocal_norm in {"", "any", "all"}:
            # Avoid an all-instrumental slate when vocal tracks are eligible
            voc_items = [it for it in pool if _item_vocal_status(it) in {"vocal", "mixed"}]
            inst_items = [it for it in pool if _item_vocal_status(it) == "instrumental"]
            if voc_items and inst_items and limit >= 3:
                target_voc = min(max(2, limit // 3), len(voc_items))
                target_inst = min(max(2, limit // 3), len(inst_items))
                v_added = 0
                i_added = 0
                v_i = 0
                i_i = 0
                while len(selected) < limit and (v_added < target_voc or i_added < target_inst) and (v_i < len(voc_items) or i_i < len(inst_items)):
                    if v_added < target_voc and v_i < len(voc_items):
                        if _try_add(voc_items[v_i], max_per_artist=1, max_per_subgenre=(2 if strategy == "m7_v2" else None)):
                            v_added += 1
                        v_i += 1
                    if len(selected) >= limit:
                        break
                    if i_added < target_inst and i_i < len(inst_items):
                        if _try_add(inst_items[i_i], max_per_artist=1, max_per_subgenre=(2 if strategy == "m7_v2" else None)):
                            i_added += 1
                        i_i += 1

        real_seed_cap = (
            min(4, limit)
            if (not strict_real_only and (mode == "cultural_exploration" or (target_ind_region and target_ind_region != "global_english")))
            else limit
        )
        for item in real_pool:
            if len(selected) >= real_seed_cap:
                break
            _try_add(item, max_per_artist=1, max_per_subgenre=(2 if strategy == "m7_v2" else None))

        # Cultural exploration without a single target region: encourage multi-region diversity
        if mode == "cultural_exploration" and (not target_ind_region or target_ind_region == "global_english"):
            for item in pool:
                if len(selected) >= limit:
                    break
                if str(item[5].get("region") or "").lower() != "global_english":
                    _try_add(item, max_per_artist=1, max_per_region=2, max_per_subgenre=(2 if strategy == "m7_v2" else None))
        elif target_ind_region and target_ind_region != "global_english":
            regional_pool = [
                item for item in pool
                if str(item[5].get("region") or "").lower() == target_ind_region or item[5].get("is_regional_seed")
            ]
            other_pool = [item for item in pool if item not in regional_pool]
            target_reg_count = min(8, len(regional_pool))
            r_idx = 0
            o_idx = 0
            while len(selected) < limit and (r_idx < target_reg_count or o_idx < len(other_pool)):
                if r_idx < target_reg_count:
                    _try_add(regional_pool[r_idx], 1, max_per_subgenre=(2 if strategy == "m7_v2" else None))
                    r_idx += 1
                if len(selected) >= limit:
                    break
                if o_idx < len(other_pool):
                    _try_add(other_pool[o_idx], 1, max_per_subgenre=(2 if strategy == "m7_v2" else None))
                    o_idx += 1

        # m7_v2: Pass 1 spreads subgenres (<=2) and artists (<=1)
        if strategy == "m7_v2":
            for item in pool:
                if len(selected) >= limit:
                    break
                _try_add(item, max_per_artist=1, max_per_subgenre=2)

        # Fallback passes: <= 1 track per artist, then <= 2 per artist if needed
        for max_per_artist in (1, 2):
            for item in pool:
                if len(selected) >= limit:
                    break
                _try_add(item, max_per_artist)
            if len(selected) >= min(12, len(pool)) or len(selected) >= limit:
                break

        return selected[:limit]

    def generate_explanations(
        self,
        selected: List[Tuple[int, int, List[Tuple[str, float]], Dict[str, Any]]],
        *,
        user_16d: Mapping[str, float],
        archetype: str,
        region: str,
        mood_norm: Optional[str],
        mode: Optional[str],
        strategy: str,
        use_ai_explanations: bool = True,
    ) -> List[Dict[str, Any]]:
        """Stage 8: Attach deterministic grounded explanations (with optional Gemini adapter hook)."""
        out: List[Dict[str, Any]] = []
        for idx, (bpm, match_score, dim_matches, track) in enumerate(selected):
            track_copy = dict(track)
            track_copy["bpm"] = bpm
            track_copy["match_score"] = match_score
            if strategy == "baseline_popularity":
                genre = str(track_copy.get("raw_genre") or track_copy.get("genre") or "indie")
                track_copy["reason"] = f"Popular {genre} baseline selection ({track_copy.get('popularity', 50)} popularity, {bpm} BPM)."
                track_copy["explanation_features"] = [f"popularity={track_copy.get('popularity', 50)}"]
            else:
                reason, exp_features = self._build_grounded_explanation(
                    track=track_copy,
                    user_16d=user_16d,
                    dim_matches=dim_matches,
                    archetype=archetype,
                    region=region,
                    mood_norm=mood_norm,
                    mode=mode,
                    bpm=bpm,
                    match_score=match_score,
                    use_adapter_explain=(idx < 3 and use_ai_explanations),
                )
                track_copy["reason"] = reason
                track_copy["explanation_features"] = exp_features
            out.append(track_copy)
        return out

    # ── Ranking Engine ────────────────────────────────────────────────────────

    def _rank_candidates(
        self,
        *,
        profile_ctx: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        req: RecRequest,
        mode: Optional[str],
        mood_norm: Optional[str],
        target_ind_region: Optional[str],
    ) -> List[Dict[str, Any]]:
        strategy = str(req.ranking_strategy or "m7_v2").strip().lower()
        if strategy not in {"m7_v2", "m6_v1", "baseline_popularity"}:
            strategy = "m7_v2"

        user_16d = profile_ctx["dims_16d"]
        archetype = profile_ctx["archetype"]
        region = profile_ctx["region"]
        liked_genres: Set[str] = profile_ctx["liked_genres"]
        disliked_genres: Set[str] = profile_ctx["disliked_genres"]

        disliked_t_set = (
            {str(t).strip().lower() for t in (req.disliked_tracks or []) if str(t).strip()}
            | profile_ctx["disliked_tracks_extra"]
        )
        disliked_a_set = (
            {str(a).strip().lower() for a in (req.disliked_artists or []) if str(a).strip()}
            | profile_ctx["disliked_artists_extra"]
        )

        effective_lang = _resolve_language(
            region=region if mode != "cultural_exploration" else None,
            language=req.language,
        )
        has_constraints = bool(
            req.strict_real_only
            or req.genres
            or effective_lang
            or (req.vocal_preference and str(req.vocal_preference).strip().lower() not in {"any", "all"})
        )

        # Stage 2: Eligibility & constraint filtering
        eligible = self.filter_eligibility(candidates, require_playable=bool(req.strict_real_only))
        eligible = self.filter_constraints(
            eligible,
            genres=req.genres,
            language=effective_lang,
            vocal_preference=req.vocal_preference,
            allow_multilingual=bool(getattr(req, "allow_multilingual", False)),
            allow_instrumental=bool(getattr(req, "allow_instrumental", True)),
        )

        # Stage 7 (pre-score exclusion for negative preferences so dislikes never leak)
        if strategy != "baseline_popularity":
            eligible, disliked_ids = self.filter_negative_preferences(
                eligible,
                disliked_tracks=disliked_t_set,
                disliked_artists=disliked_a_set,
                allow_empty_fallback=not has_constraints,
            )
        else:
            disliked_ids = set()

        scored: List[Tuple[float, bool, int, int, List[Tuple[str, float]], Dict[str, Any]]] = []
        for track in eligible:
            feat = track.get("audio_features") or {}
            t_id = str(track.get("track_id") or track.get("id") or "").strip().lower()

            # Stage 3: Preference scoring
            pref_score, sim_16d, dim_matches = self.score_preferences(
                track,
                profile_ctx=profile_ctx,
                mode=mode,
                mood_norm=mood_norm,
                strategy=strategy,
                custom_dimensions=req.custom_dimensions,
                energy_target=req.energy_target,
            )

            # Stage 4: Context & mood adjustment
            mood_adj, ctx_adj = self.adjust_context(
                track,
                mood_norm=mood_norm,
                context_tag=req.context_tag,
                strategy=strategy,
                energy_target=req.energy_target,
                custom_dimensions=req.custom_dimensions,
            )

            # Stage 5: Novelty & uncertainty-guided exploration
            nov_unc_adj = self.adjust_novelty_and_uncertainty(
                track,
                profile_ctx=profile_ctx,
                req=req,
                mode=mode,
                sim_16d=sim_16d,
                mood_adj=mood_adj,
                target_ind_region=target_ind_region,
                strategy=strategy,
            )

            # Feedback genre adjustments (never from skips)
            t_genre = str(track.get("genre") or "").lower()
            fb_adj = 0.0
            if strategy != "baseline_popularity":
                if t_genre and t_genre in liked_genres:
                    fb_adj += 0.08
                if t_genre and t_genre in disliked_genres:
                    fb_adj -= 0.14

            disliked = t_id in disliked_ids or self._is_disliked(track, disliked_t_set, disliked_a_set)
            dislike_penalty = -0.80 if (disliked and strategy != "baseline_popularity") else 0.0

            avail_state = str(track.get("availability_state") or "metadata_only").lower()
            is_real_playable = (
                track.get("asset_class") == "verified_real_recording"
                and avail_state in {"verified_playable", "verified_preview_only"}
                and bool(track.get("playable_real_audio"))
                and not disliked
            )
            real_audio_bonus = 0.0
            if strategy != "baseline_popularity":
                tier = _is_ytmusic_or_real_candidate(track)
                if tier == 3 and not disliked:
                    real_audio_bonus = 0.30
                elif is_real_playable:
                    real_audio_bonus = 0.24 if avail_state == "verified_playable" else 0.18
                elif tier == 0:
                    real_audio_bonus = -0.10

            genre_match_bonus = 0.0
            if req.genres:
                norm_req_g = [self._norm_filter_token(g) for g in req.genres if str(g or "").strip()]
                prim_tags = [
                    self._norm_filter_token(track.get(k))
                    for k in ("genre", "subgenre", "raw_genre")
                    if track.get(k)
                ]
                if any(rg == pt or rg in pt for rg in norm_req_g for pt in prim_tags):
                    genre_match_bonus = 0.15

            total_score = (
                pref_score
                + mood_adj
                + ctx_adj
                + nov_unc_adj
                + fb_adj
                + dislike_penalty
                + real_audio_bonus
                + genre_match_bonus
            )
            bpm = int(round(float(track.get("tempo_bpm") or feat.get("tempo") or 115.0)))
            match_score = self._compute_match_score(sim_16d, mood_adj)
            scored.append((total_score, disliked, bpm, match_score, dim_matches, track))

        scored.sort(key=lambda x: (x[0], -int(x[5].get("popularity", 50) or 50)), reverse=True)

        # Stage 6: Diversity reranking
        rec_limit = max(1, min(50, int(req.limit or 16)))
        selected = self.rerank_for_diversity(
            scored,
            mode=mode,
            target_ind_region=target_ind_region,
            strategy=strategy,
            limit=rec_limit,
            strict_real_only=bool(req.strict_real_only),
            vocal_preference=req.vocal_preference,
        )

        # Stage 8: Grounded explanation generation
        return self.generate_explanations(
            selected,
            user_16d=user_16d,
            archetype=archetype,
            region=region,
            mood_norm=mood_norm,
            mode=mode,
            strategy=strategy,
            use_ai_explanations=not bool(req.skip_ai_explanations),
        )

    # ── Orchestrator ──────────────────────────────────────────────────────────

    def generate(
        self,
        req: RecRequest,
        *,
        allow_neutral_fallback: bool = False,
    ) -> Dict[str, Any]:
        """Orchestrate the non-Spotify 16D recommendation pipeline."""
        profile_ctx = self._load_user_profile_context(
            req,
            allow_neutral_fallback=allow_neutral_fallback,
        )
        archetype = profile_ctx["archetype"]
        shadow = profile_ctx["shadow_archetype"]
        region = profile_ctx["region"]
        legacy_genome = profile_ctx["legacy_genome"]
        profile_version_id = profile_ctx["profile_version_id"]
        genome_snapshot_id = profile_ctx["genome_snapshot_id"]

        mode = self._normalize_mode(req.mode, req.intent, req.mood)
        mood_norm = self._normalize_mood(req.mood)
        pool_region = self._resolve_region_pool_key(region)
        target_ind_region = self._resolve_independent_region(region)

        # 1. Check Recommendation Cache
        context_key = self._get_context_key(
            req,
            region=region,
            profile_version_id=profile_version_id,
            feedback_count=profile_ctx["feedback_count"],
        )
        if req.use_cache:
            q = self.db.query(RecommendationCache).filter(
                RecommendationCache.user_id == req.user_id,
                RecommendationCache.context_key == context_key,
                RecommendationCache.expires_at > _utcnow_naive(),
            )
            if genome_snapshot_id:
                q = q.filter(RecommendationCache.genome_snapshot_id == genome_snapshot_id)
            cached_rec = q.first()
            if cached_rec:
                cached_data = json.loads(cached_rec.recommendations_json)
                cached_data["cached"] = True
                cached_data.setdefault("region", region)
                cached_data.setdefault("mode", mode)
                cached_data.setdefault("mode_badge", MODE_BADGES.get(mode or "", "Personalized Discovery"))
                cached_data.setdefault("context_tag", req.context_tag)
                cached_data.setdefault("profile_version_id", profile_version_id)
                cached_data.setdefault("source", "hybrid_engine")
                return cached_data

        # 2. Archetype Interpretation (offline/Gemini sanitized)
        if req.skip_ai_explanations:
            interpretation = {}
        else:
            try:
                interpretation = self.local_llm.interpret_archetype(legacy_genome, archetype, shadow)
            except Exception:
                interpretation = {}
        target_moods = interpretation.get("target_moods", ["chill", "contemplative"])
        adjacent_genres = interpretation.get("adjacent_genres", ["indie"])

        default_genre = "indie"
        for g in adjacent_genres:
            resolved = self._resolve_track_genre(g, default_genre="", region=pool_region)
            if resolved:
                default_genre = resolved
                break

        # 3. Non-Spotify Candidate Retrieval (real catalog + optional regional pools)
        candidates = self._gather_candidates(
            mode=mode,
            effective_region=region,
            pool_region=pool_region,
            mood=mood_norm or req.mood,
            intent=req.intent,
            default_genre=default_genre,
            archetype=archetype,
            target_moods=target_moods,
            adjacent_genres=adjacent_genres,
            include_extended=bool(req.include_extended),
            strict_real_only=bool(req.strict_real_only),
        )

        # 4. Local deterministic enrichment & validation
        validated_candidates = self._validate_candidates(
            candidates,
            region=target_ind_region or pool_region,
            default_genre=default_genre,
        )

        # 5. Multi-dimensional 16D + mode + mood + feedback + diversity ranking
        ranked_tracks = self._rank_candidates(
            profile_ctx=profile_ctx,
            candidates=validated_candidates,
            req=req,
            mode=mode,
            mood_norm=mood_norm,
            target_ind_region=target_ind_region,
        )

        # 6. Narrative generation (strictly non-Spotify)
        user_row = self.db.query(AppUser).filter(AppUser.id == req.user_id).first()
        username = user_row.username if user_row and user_row.username else "Listener"
        if req.skip_ai_explanations:
            narrative = f"Curated for {username} as {archetype} ({MODE_BADGES.get(mode or '', 'Discovery')})."
        else:
            try:
                narrative = self.local_llm.generate_narrative(
                    username, archetype, ranked_tracks, legacy_genome, region=region, mood=req.mood
                )
            except TypeError:
                narrative = self.local_llm.generate_narrative(username, archetype, ranked_tracks, legacy_genome)
            except Exception:
                narrative = f"Curated for {username} as {archetype} ({MODE_BADGES.get(mode or '', 'Discovery')})."

        # 7. Format Response Payload
        rec_id = str(uuid.uuid4())
        mode_badge = MODE_BADGES.get(mode or "", "Personalized Discovery")
        tracks_out: List[Dict[str, Any]] = []
        for t in ranked_tracks:
            feat = t.get("audio_features") or {}
            bpm = t.get("bpm") or int(round(float(feat.get("tempo") or 115.0)))
            track_genre = self._resolve_track_genre(t.get("genre"), default_genre=default_genre, region=pool_region)
            track_region = str(t.get("region") or region)
            is_real = t.get("asset_class") == "verified_real_recording"
            avail_state = str(t.get("availability_state") or "metadata_only")
            playback_url = t.get("playback_url") if (is_real and avail_state in {"verified_playable", "verified_preview_only"}) else None
            playable_real = bool(t.get("playable_real_audio")) and bool(playback_url)
            track_id = str(t.get("track_id") or t.get("id") or "")
            t_16d = t.get("dimensions_16d") or {}
            compact_features = {
                "energy": round(_clamp01(t_16d.get("energy", feat.get("energy", 0.5))), 4),
                "emotional_valence": round(_clamp01(t_16d.get("emotional_valence", feat.get("valence", 0.5))), 4),
                "acoustic_vs_electronic": round(_clamp01(t_16d.get("acoustic_vs_electronic", 0.5)), 4),
                "vocal_vs_instrumental": round(_clamp01(t_16d.get("vocal_vs_instrumental", 0.5)), 4),
                "rhythmic_complexity": round(_clamp01(t_16d.get("rhythmic_complexity", 0.5)), 4),
                "melodic_complexity": round(_clamp01(t_16d.get("melodic_complexity", 0.5)), 4),
                "instrumentation": round(_clamp01(t_16d.get("instrumentation", 0.5)), 4),
                "timbre": round(_clamp01(t_16d.get("timbre", 0.5)), 4),
                "production_density": round(_clamp01(t_16d.get("production_density", 0.5)), 4),
                "tempo_preference": round(_clamp01(t_16d.get("tempo_preference", 0.5)), 4),
                "lyrical_importance": round(_clamp01(t_16d.get("lyrical_importance", 0.3)), 4),
                "familiarity_preference": round(_clamp01(t_16d.get("familiarity_preference", 0.5)), 4),
                "cultural_openness": round(_clamp01(t_16d.get("cultural_openness", 0.5)), 4),
                "language_preference": round(_clamp01(t_16d.get("language_preference", 0.5)), 4),
                "novelty_tolerance": round(_clamp01(t_16d.get("novelty_tolerance", t.get("novelty_score", 0.5))), 4),
                "atmospheric_preference": round(_clamp01(t_16d.get("atmospheric_preference", 0.5)), 4),
                "genre": track_genre,
                "bpm": int(bpm),
            }
            tracks_out.append({
                "spotify_uri": t.get("uri") or f"sonicdna:track:{track_id}",
                "track_id": track_id or None,
                "track_name": t["name"],
                "artist_name": t["artist"],
                "album": t.get("album"),
                "popularity": int(t.get("popularity", 50)),
                "reason": t.get("reason", "Aligned with your 16-dimensional SonicDNA profile."),
                "genre": track_genre,
                "subgenre": t.get("subgenre") or track_genre,
                "mood_tags": list(t.get("mood_tags") or []),
                "language": t.get("language"),
                "vocal_status": str(t.get("vocal_status") or "unknown"),
                "region": track_region,
                "duration_ms": int(t.get("duration_ms", 180000)),
                "duration_sec": t.get("duration_sec") or round(int(t.get("duration_ms", 180000)) / 1000.0, 2),
                "bpm": int(bpm),
                "match_score": t.get("match_score"),
                "novelty_score": t.get("novelty_score"),
                "mode": mode,
                "source": t.get("source", "discovery"),
                "provenance": t.get("provenance", INDEPENDENT_PROVENANCE_TAG),
                "explanation_features": list(t.get("explanation_features") or []),
                "track_features": compact_features,
                "preview_url": None,
                "playback_url": playback_url,
                "audio_url": playback_url,
                "playable": playable_real,
                "playable_real_audio": playable_real,
                "asset_class": "verified_real_recording" if is_real else "illustrative_metadata",
                "availability_state": avail_state if is_real else "metadata_only",
                "is_preview": bool(t.get("is_preview", False)) if is_real else False,
                "license_id": t.get("license_id") if is_real else None,
                "license_url": t.get("license_url") if is_real else None,
                "attribution": t.get("attribution") if is_real else None,
                "source_id": t.get("source_id") if is_real else None,
                "source_url": t.get("source_url") if is_real else None,
                "region_provenance": t.get("region_provenance") if is_real else "curated_catalog_metadata",
                "feature_provenance": t.get("feature_provenance") if is_real else "curated_metadata_estimate",
                "verified_at_utc": t.get("verified_at_utc") if is_real else None,
                "dsp_sample_bytes": t.get("dsp_sample_bytes") if is_real else None,
                "mime_type": t.get("mime_type") if is_real else None,
                "album_image": t.get("album_image") or t.get("album_art"),
                "spotify_url": None,
            })

        rec_limit = max(1, min(50, int(req.limit or 16)))
        has_constraints = bool(
            req.strict_real_only
            or req.genres
            or (req.language and str(req.language).strip().lower() not in {"any", "all"})
            or (req.vocal_preference and str(req.vocal_preference).strip().lower() not in {"any", "all"})
        )
        response_payload = {
            "recommendation_id": rec_id,
            "user_id": req.user_id,
            "archetype": archetype,
            "region": region,
            "mode": mode,
            "mode_badge": mode_badge,
            "context_tag": req.context_tag,
            "profile_version_id": profile_version_id,
            "source": "hybrid_engine",
            "tracks": tracks_out,
            "narrative": narrative,
            "cached": False,
            "shortfall": bool(has_constraints and len(tracks_out) < rec_limit),
        }

        # 8. Cache results (24-hour TTL) when GenomeSnapshot FK is available
        if genome_snapshot_id:
            expiry = _utcnow_naive() + datetime.timedelta(hours=24)
            cache_entry = RecommendationCache(
                id=rec_id,
                user_id=req.user_id,
                genome_snapshot_id=genome_snapshot_id,
                context_key=context_key,
                recommendations_json=json.dumps(response_payload),
                expires_at=expiry,
            )
            try:
                self.db.add(cache_entry)
                self.db.commit()
            except Exception as e:
                self.db.rollback()
                print(f"[recommendations.cache_rec_error] error={e}")

        return response_payload


# ── API Endpoint Declarations ─────────────────────────────────────────────────


@router.get("/modes", status_code=status.HTTP_200_OK)
def list_recommendation_modes():
    """Return supported M6-M9 discovery modes and display badges."""
    return {
        "modes": [
            {"id": mode_id, "label": MODE_BADGES.get(mode_id, mode_id)}
            for mode_id in DISCOVERY_MODES
        ]
    }


@router.post("/generate", response_model=RecResponse, status_code=status.HTTP_200_OK)
def generate_recommendations(payload: RecRequest, request: Request, db: Session = Depends(get_db)):
    """
    Main non-Spotify recommendation engine endpoint.
    Orchestrates 16D profile loading, independent catalog + regional retrieval,
    discovery modes, context/feedback conditioning, and grounded explanations.
    """
    from main import _require_authenticated_user

    _require_authenticated_user(
        session_token=payload.session_token,
        request=request,
        expected_user_id=payload.user_id,
    )
    service = RecommendationService(db)
    return service.generate(payload)


@router.delete("/cache/{user_id}", status_code=status.HTTP_200_OK)
def clear_rec_cache(
    user_id: str,
    request: Request,
    session_token: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Evicts all cached recommendation sets for a specific user."""
    from main import _require_authenticated_user

    _require_authenticated_user(
        session_token=session_token,
        request=request,
        expected_user_id=user_id,
    )
    try:
        deleted = db.query(RecommendationCache).filter(RecommendationCache.user_id == user_id).delete()
        db.commit()
        return {"user_id": user_id, "deleted_count": deleted}
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear recommendation cache.",
        )


_INST_KEYWORDS = (
    "instrumental",
    "karaoke",
    "no vocal",
    "no vocals",
    "piano solo",
    "guitar solo",
    "ambient",
    "lofi beat",
    "lo-fi beat",
    "beats to study",
    "study beats",
    "backing track",
)


def _coerce_provider_dict(item: Any) -> Optional[Dict[str, Any]]:
    if item is None:
        return None
    if isinstance(item, Mapping):
        return dict(item)
    if hasattr(item, "model_dump") and callable(item.model_dump):
        return dict(item.model_dump())
    if hasattr(item, "to_dict") and callable(item.to_dict):
        return dict(item.to_dict())
    if hasattr(item, "__dict__"):
        return dict(vars(item))
    return None


def _is_spotify_contaminated_provider_track(raw: Mapping[str, Any]) -> bool:
    for key in (
        "provider",
        "source_id",
        "provenance",
        "track_id",
        "id",
        "external_url",
        "embed_url",
        "playback_url",
        "audio_url",
        "source_url",
        "spotify_id",
        "spotify_uri",
        "spotify_url",
    ):
        val = raw.get(key)
        if val is not None and "spotify" in str(val).lower():
            return True
    return False


def _normalize_profile_dims_map(profile_dims: Optional[Mapping[str, Any]]) -> Dict[str, float]:
    raw = profile_dims or {}
    if isinstance(raw.get("dimensions"), Mapping):
        raw = raw["dimensions"]
    out: Dict[str, float] = {}
    for dim in DIMENSION_NAMES:
        entry = raw.get(dim)
        if isinstance(entry, Mapping):
            out[dim] = _clamp01(entry.get("value", 0.5))
        else:
            out[dim] = _clamp01(entry, 0.5)
    return out


_VOCAL_CLASSES_5: frozenset[str] = frozenset({
    "vocal",
    "instrumental",
    "minimal_vocal",
    "mixed",
    "unknown",
})

_VOCAL_PREFERENCES_5: frozenset[str] = frozenset({
    "vocal",
    "instrumental",
    "minimal_vocal",
    "mixed",
    "any",
})

_MINIMAL_VOCAL_KEYWORDS: Tuple[str, ...] = (
    "minimal vocal",
    "light vocal",
    "vocalise",
    "wordless",
    "chant",
    "spoken",
)

_MIXED_VOCAL_KEYWORDS: Tuple[str, ...] = (
    "duet",
    "feat.",
    "ft.",
    "mixed vocal",
    "vocal & instrumental",
)

_VERSION_PATTERNS_RECS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("live", re.compile(r"(?:\b|\(|\[)(?:live|concert|session|unplugged)(?:\b|\)|\])", re.I)),
    ("remix", re.compile(r"(?:\b|\(|\[)(?:remix|rework|vip\s*mix|club\s*mix|dub\s*mix)(?:\b|\)|\])", re.I)),
    ("acoustic", re.compile(r"(?:\b|\(|\[)(?:acoustic|stripped)(?:\b|\)|\])", re.I)),
    ("cover", re.compile(r"(?:\b|\(|\[)(?:cover|tribute\s+to)(?:\b|\)|\])", re.I)),
    ("instrumental", re.compile(r"(?:\b|\(|\[)(?:instrumental|karaoke|backing\s+track)(?:\b|\)|\])", re.I)),
    ("radio_edit", re.compile(r"(?:\b|\(|\[)(?:radio\s+edit|clean\s+edit)(?:\b|\)|\])", re.I)),
)


def _detect_recording_version_recs(raw: Mapping[str, Any]) -> str:
    explicit = str(raw.get("recording_version") or raw.get("version") or "").strip().lower()
    if explicit:
        return explicit
    try:
        import music_providers

        detector = getattr(music_providers, "detect_recording_version", None)
        if callable(detector):
            val = detector(dict(raw))
            if isinstance(val, str) and val.strip():
                return val.strip().lower()
    except Exception:
        pass
    title = str(raw.get("track_name") or raw.get("title") or raw.get("name") or "")
    subtitle = str(raw.get("subtitle") or raw.get("version_tag") or "")
    blob = f"{title} {subtitle}".strip()
    for label, pat in _VERSION_PATTERNS_RECS:
        if pat.search(blob):
            return label
    return "original"


def _classify_provider_vocal_status(
    raw: Mapping[str, Any],
    dims_16d: Mapping[str, float],
    *,
    vocal_classifier: Optional[Any] = None,
) -> str:
    """
    5-class vocal classifier (`vocal`, `instrumental`, `minimal_vocal`, `mixed`, `unknown`).
    Never defaults `unknown` to `instrumental`.
    """
    if callable(vocal_classifier):
        try:
            custom = str(vocal_classifier(dict(raw)) or "").strip().lower()
            if custom in _VOCAL_CLASSES_5:
                return custom
        except Exception:
            pass

    explicit = str(raw.get("vocal_status") or "").strip().lower()
    if explicit in _VOCAL_CLASSES_5:
        return explicit

    try:
        import music_providers

        mp_cls = getattr(music_providers, "classify_vocal_status", None)
        if callable(mp_cls):
            val = str(mp_cls(dict(raw)) or "").strip().lower()
            if val in _VOCAL_CLASSES_5:
                return val
    except Exception:
        pass

    lang = str(raw.get("language") or "").strip().lower()
    if lang == "instrumental":
        return "instrumental"

    text_blob = " ".join([
        str(raw.get("track_name") or raw.get("title") or raw.get("name") or ""),
        str(raw.get("genre") or ""),
        str(raw.get("subgenre") or ""),
        " ".join(str(t) for t in (raw.get("mood_tags") or [])),
    ]).lower()
    if any(kw in text_blob for kw in _INST_KEYWORDS):
        return "instrumental"
    if any(kw in text_blob for kw in _MINIMAL_VOCAL_KEYWORDS):
        return "minimal_vocal"
    if any(kw in text_blob for kw in _MIXED_VOCAL_KEYWORDS):
        return "mixed"

    # Only infer from vocal_vs_instrumental if explicit 16D or audio_features were supplied
    raw_dims = raw.get("dimensions_16d") or raw.get("dimensions")
    raw_feats = raw.get("audio_features") or raw.get("track_features")
    has_explicit_vvi = isinstance(raw_dims, Mapping) and ("vocal_vs_instrumental" in raw_dims)
    has_vocal_feats = isinstance(raw_feats, Mapping) and (
        "instrumentalness" in raw_feats or "speechiness" in raw_feats or "vocal_vs_instrumental" in raw_feats
    )
    if not has_explicit_vvi and not has_vocal_feats:
        return "unknown"

    vvi = _clamp01(dims_16d.get("vocal_vs_instrumental", 0.5))
    if vvi <= 0.28:
        return "instrumental"
    if vvi <= 0.44:
        return "minimal_vocal"
    if vvi <= 0.56:
        return "mixed"
    return "vocal"


# ── Confidence-Weighted Multi-Signal User Feedback (M11.3) ───────────────────

_FEEDBACK_LOCK = threading.RLock()
_USER_FEEDBACK_STORE: Dict[str, List[Dict[str, Any]]] = {}
_USER_VOCAL_PREF_STORE: Dict[str, str] = {}

_FEEDBACK_SIGNAL_CONFIG: Dict[str, Dict[str, Any]] = {
    "like": {"weight": 0.22, "confidence": 0.95, "half_life_days": 45.0, "is_explicit": True},
    "more_like_this": {"weight": 0.20, "confidence": 0.92, "half_life_days": 45.0, "is_explicit": True},
    "playlist_add": {"weight": 0.18, "confidence": 0.90, "half_life_days": 45.0, "is_explicit": True},
    "save": {"weight": 0.18, "confidence": 0.90, "half_life_days": 45.0, "is_explicit": True},
    "replay": {"weight": 0.15, "confidence": 0.80, "half_life_days": 30.0, "is_explicit": False},
    "completed_listen": {"weight": 0.12, "confidence": 0.75, "half_life_days": 30.0, "is_explicit": False},
    "manual_search": {"weight": 0.10, "confidence": 0.65, "half_life_days": 21.0, "is_explicit": True},
    "skip": {"weight": -0.04, "confidence": 0.35, "half_life_days": 14.0, "is_explicit": False},
    "dislike": {"weight": -0.45, "confidence": 1.00, "half_life_days": 90.0, "is_explicit": True},
    "less_like_this": {"weight": -0.40, "confidence": 0.95, "half_life_days": 90.0, "is_explicit": True},
    "vocal_preference": {"weight": 0.0, "confidence": 1.00, "half_life_days": 180.0, "is_explicit": True},
}


def clear_user_feedback_store(user_id: Optional[str] = None) -> None:
    """Clear in-memory M11.3 feedback state (all users or a specific `user_id`)."""
    with _FEEDBACK_LOCK:
        if user_id is None:
            _USER_FEEDBACK_STORE.clear()
            _USER_VOCAL_PREF_STORE.clear()
        else:
            uid = str(user_id).strip()
            _USER_FEEDBACK_STORE.pop(uid, None)
            _USER_VOCAL_PREF_STORE.pop(uid, None)


def record_user_feedback_signal(
    user_id: str,
    *,
    signal_kind: str,
    track_id: Optional[str] = None,
    track_name: Optional[str] = None,
    artist_name: Optional[str] = None,
    vocal_preference: Optional[str] = None,
    context_tag: Optional[str] = None,
    track_features: Optional[Mapping[str, Any]] = None,
    confidence: Optional[float] = None,
    timestamp: Optional[datetime.datetime] = None,
    persist_db: bool = True,
) -> Dict[str, Any]:
    """
    Record a confidence-weighted multi-signal feedback event strictly isolated to `user_id`.
    Supports: `like`, `dislike`, `skip`, `replay`, `completed_listen`, `playlist_add`,
    `manual_search`, and explicit `vocal_preference`.
    """
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("user_id must be non-empty")

    sig = str(signal_kind or "").strip().lower()
    if sig not in _FEEDBACK_SIGNAL_CONFIG:
        raise ValueError(f"Unsupported signal_kind: {signal_kind}")

    cfg = _FEEDBACK_SIGNAL_CONFIG[sig]
    eff_conf = _clamp01(confidence, cfg["confidence"]) if confidence is not None else cfg["confidence"]
    ts = timestamp or _utcnow_naive()
    if ts.tzinfo is not None:
        ts = ts.astimezone(datetime.timezone.utc).replace(tzinfo=None)

    eff_vocal_pref: Optional[str] = None
    if sig == "vocal_preference" or vocal_preference is not None:
        raw_vp = str(
            vocal_preference
            or (track_features or {}).get("vocal_preference")
            or ""
        ).strip().lower()
        if raw_vp in _VOCAL_PREFERENCES_5:
            eff_vocal_pref = raw_vp

    event_id = str(uuid.uuid4())
    tid = str(track_id or ("__vocal_pref__" if sig == "vocal_preference" else "")).strip()
    tname = str(track_name or ("Vocal Preference" if sig == "vocal_preference" else "Unknown Track")).strip()
    aname = str(artist_name or "Unknown Artist").strip()
    feats_dict = dict(track_features) if isinstance(track_features, Mapping) else {}
    if eff_vocal_pref:
        feats_dict["vocal_preference"] = eff_vocal_pref

    record = {
        "event_id": event_id,
        "user_id": uid,
        "signal_kind": sig,
        "track_id": tid,
        "track_name": tname,
        "artist_name": aname,
        "vocal_preference": eff_vocal_pref,
        "context_tag": context_tag,
        "track_features": feats_dict,
        "confidence": eff_conf,
        "created_at": ts,
    }

    with _FEEDBACK_LOCK:
        _USER_FEEDBACK_STORE.setdefault(uid, []).append(record)
        if eff_vocal_pref is not None:
            _USER_VOCAL_PREF_STORE[uid] = eff_vocal_pref

    if persist_db and tid:
        try:
            app_database.record_preference_feedback(
                user_id=uid,
                track_id=tid,
                track_name=tname,
                artist_name=aname,
                signal_kind=sig,
                is_explicit=bool(cfg["is_explicit"]),
                context_tag=context_tag,
                track_features=feats_dict or None,
            )
        except Exception:
            pass

    return {
        "event_id": event_id,
        "user_id": uid,
        "signal_kind": sig,
        "track_id": tid,
        "vocal_preference": eff_vocal_pref,
        "confidence": eff_conf,
        "created_at": ts.isoformat(),
    }


def _parse_event_dt(raw_dt: Any, fallback: datetime.datetime) -> datetime.datetime:
    if isinstance(raw_dt, datetime.datetime):
        if raw_dt.tzinfo is not None:
            return raw_dt.astimezone(datetime.timezone.utc).replace(tzinfo=None)
        return raw_dt
    if isinstance(raw_dt, str) and raw_dt.strip():
        try:
            parsed = datetime.datetime.fromisoformat(raw_dt.strip().replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                return parsed.astimezone(datetime.timezone.utc).replace(tzinfo=None)
            return parsed
        except ValueError:
            pass
    return fallback


def get_user_feedback_adjustments(
    user_id: str,
    track_ids: Sequence[str] = (),
    *,
    db: Optional[Session] = None,
    now: Optional[datetime.datetime] = None,
) -> Dict[str, Any]:
    """
    Compute confidence-weighted, exponentially time-decayed per-track and per-artist
    adjustments strictly for `user_id` (no cross-user leakage).
    A single `skip` NEVER permanently suppresses/buries a track.
    """
    uid = str(user_id or "").strip()
    if not uid:
        return {
            "user_id": "",
            "track_adjustments": {},
            "artist_adjustments": {},
            "vocal_preference": None,
            "suppressed_track_ids": [],
            "event_count": 0,
        }

    ref_now = now or _utcnow_naive()
    if ref_now.tzinfo is not None:
        ref_now = ref_now.astimezone(datetime.timezone.utc).replace(tzinfo=None)

    with _FEEDBACK_LOCK:
        mem_events = list(_USER_FEEDBACK_STORE.get(uid, []))
        vocal_pref = _USER_VOCAL_PREF_STORE.get(uid)

    events: List[Dict[str, Any]] = list(mem_events)
    seen_event_ids: Set[str] = {str(e.get("event_id") or "") for e in mem_events if e.get("event_id")}

    # Optionally merge DB events strictly filtered by user_id == uid
    if db is not None:
        fb_model = _get_optional_model("PreferenceFeedbackEvent")
        if fb_model is not None:
            try:
                rows = db.query(fb_model).filter(fb_model.user_id == uid).all()
                for r in rows:
                    eid = str(getattr(r, "id", "") or "")
                    if eid and eid in seen_event_ids:
                        continue
                    feats = _parse_json_obj(getattr(r, "track_features_json", None))
                    events.append({
                        "event_id": eid,
                        "user_id": uid,
                        "signal_kind": getattr(r, "signal_kind", None),
                        "track_id": getattr(r, "track_id", None),
                        "track_name": getattr(r, "track_name", None),
                        "artist_name": getattr(r, "artist_name", None),
                        "vocal_preference": feats.get("vocal_preference"),
                        "track_features": feats,
                        "confidence": None,
                        "created_at": getattr(r, "created_at", None),
                    })
                    if feats.get("vocal_preference") in _VOCAL_PREFERENCES_5:
                        vocal_pref = str(feats["vocal_preference"])
            except Exception:
                pass

    target_ids = {str(tid).strip() for tid in (track_ids or ()) if str(tid).strip()}
    per_track: Dict[str, Dict[str, Any]] = {}
    artist_scores: Dict[str, float] = {}

    for ev in events:
        if str(ev.get("user_id") or "").strip() != uid:
            continue
        sig = str(ev.get("signal_kind") or "").strip().lower()
        cfg = _FEEDBACK_SIGNAL_CONFIG.get(sig)
        if cfg is None:
            continue

        if ev.get("vocal_preference") in _VOCAL_PREFERENCES_5:
            vocal_pref = str(ev["vocal_preference"])
        if sig == "vocal_preference":
            continue

        ev_dt = _parse_event_dt(ev.get("created_at"), ref_now)
        age_days = max(0.0, (ref_now - ev_dt).total_seconds() / 86400.0)
        half_life = float(cfg["half_life_days"])
        decay = math.exp(-math.log(2.0) * age_days / max(1.0, half_life))
        conf = _clamp01(ev.get("confidence"), cfg["confidence"])
        delta = float(cfg["weight"]) * conf * decay

        tid = str(ev.get("track_id") or "").strip()
        if tid:
            entry = per_track.setdefault(tid, {
                "score_delta": 0.0,
                "confidence_sum": 0.0,
                "event_count": 0,
                "skip_count": 0,
                "dislike_count": 0,
                "positive_count": 0,
                "signals": {},
            })
            entry["score_delta"] += delta
            entry["confidence_sum"] += conf * decay
            entry["event_count"] += 1
            entry["signals"][sig] = entry["signals"].get(sig, 0) + 1
            if sig == "skip":
                entry["skip_count"] += 1
            elif sig in {"dislike", "less_like_this"}:
                entry["dislike_count"] += 1
            elif cfg["weight"] > 0:
                entry["positive_count"] += 1

        art_key = str(ev.get("artist_name") or "").strip().lower()
        if art_key and art_key != "unknown artist":
            if sig != "skip":
                artist_scores[art_key] = max(-0.20, min(0.15, artist_scores.get(art_key, 0.0) + delta * 0.25))

    track_adjustments: Dict[str, Dict[str, Any]] = {}
    suppressed_ids: List[str] = []

    all_tids = target_ids | set(per_track.keys())
    for tid in all_tids:
        raw_entry = per_track.get(tid)
        if raw_entry is None:
            continue
        skips = raw_entry["skip_count"]
        dislikes = raw_entry["dislike_count"]
        positives = raw_entry["positive_count"]
        raw_delta = raw_entry["score_delta"]

        # Single skip NEVER permanently suppresses or buries a track
        if dislikes == 0 and skips == 1 and positives == 0:
            bounded_delta = max(-0.015, raw_delta)
            suppressed = False
        else:
            suppressed = bool(dislikes > 0 or (skips >= 3 and positives == 0 and raw_delta <= -0.03))
            bounded_delta = max(-0.60, min(0.35, raw_delta))

        if suppressed:
            suppressed_ids.append(tid)

        track_adjustments[tid] = {
            "score_delta": round(bounded_delta, 4),
            "confidence": round(min(1.0, raw_entry["confidence_sum"] / max(1, raw_entry["event_count"])), 4),
            "suppressed": suppressed,
            "skip_count": skips,
            "dislike_count": dislikes,
            "positive_count": positives,
            "signals": dict(raw_entry["signals"]),
        }

    return {
        "user_id": uid,
        "track_adjustments": track_adjustments,
        "artist_adjustments": {k: round(v, 4) for k, v in artist_scores.items()},
        "vocal_preference": vocal_pref,
        "suppressed_track_ids": sorted(suppressed_ids),
        "event_count": len(events),
    }


# ── 6-Stage Source-Independent Recommendation Ensemble (M11.3) ───────────────


def discover_candidates(
    sources: Sequence[Any] | Mapping[str, Sequence[Any]],
    *,
    query: Optional[str] = None,
    limit_per_source: int = 25,
    router: Optional[Any] = None,
    registry: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    Stage 1: Discover and gather raw candidate records from heterogeneous sources
    without applying any provider-based score or priority bias.
    """
    gathered: List[Dict[str, Any]] = []
    cap = max(1, int(limit_per_source or 25))

    if isinstance(sources, Mapping):
        for src_name, items in sources.items():
            for raw in list(items or ())[:cap]:
                coerced = _coerce_provider_dict(raw)
                if coerced is not None:
                    coerced.setdefault("provider_id", str(src_name))
                    coerced.setdefault("source_id", str(src_name))
                    gathered.append(coerced)
        return gathered

    # Sequence of track dicts OR provider_ids when `query` is provided
    provider_ids: List[str] = []
    for item in sources or ():
        if isinstance(item, str):
            provider_ids.append(item.strip())
        else:
            coerced = _coerce_provider_dict(item)
            if coerced is not None:
                gathered.append(coerced)

    if provider_ids and query:
        q_str = str(query).strip()
        if "local_catalog" in provider_ids:
            try:
                loaded = load_real_catalog(include_invalid=False, include_extended=True)
                for row in list(loaded.get("tracks") or [])[:cap]:
                    d = dict(row)
                    d.setdefault("provider_id", "local_catalog")
                    d.setdefault("source_id", "local_catalog")
                    gathered.append(d)
            except Exception:
                pass

        ext_pids = [p for p in provider_ids if p != "local_catalog"]
        if ext_pids:
            eff_router = router
            eff_registry = registry
            if eff_router is None and eff_registry is None:
                try:
                    import music_providers

                    r_get = getattr(music_providers, "get_default_router", None)
                    if callable(r_get):
                        eff_router = r_get()
                    else:
                        reg_get = getattr(music_providers, "get_default_registry", None)
                        if callable(reg_get):
                            eff_registry = reg_get()
                except Exception:
                    pass

            if eff_router is not None and callable(getattr(eff_router, "search", None)):
                try:
                    res = eff_router.search(q_str, limit=cap)
                    items = res.get("tracks", []) if isinstance(res, Mapping) else (getattr(res, "tracks", None) or res or [])
                    for it in items:
                        coerced = _coerce_provider_dict(it)
                        if coerced is not None:
                            gathered.append(coerced)
                except Exception:
                    pass
            elif eff_registry is not None and callable(getattr(eff_registry, "search_all", None)):
                try:
                    res = eff_registry.search_all(q_str, provider_ids=ext_pids, limit=cap)
                    items = res.get("tracks", []) if isinstance(res, Mapping) else (res or [])
                    for it in items:
                        coerced = _coerce_provider_dict(it)
                        if coerced is not None:
                            gathered.append(coerced)
                except Exception:
                    pass

    return gathered


def normalize_candidates(
    raw_candidates: Sequence[Any],
    *,
    vocal_classifier: Optional[Any] = None,
    version_detector: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    Stage 2: Normalize heterogeneous candidates into canonical 16D SonicDNA records,
    enforce 5-class vocal classification (never defaulting `unknown` to `instrumental`),
    detect recording versions, pin safe YouTube embed URLs, and deduplicate without
    collapsing distinct recording versions.
    """
    dedup_by_id: Dict[str, Dict[str, Any]] = {}
    dedup_by_key: Dict[Tuple[str, str, str], str] = {}

    for item in raw_candidates or ():
        raw = _coerce_provider_dict(item)
        if not raw or _is_spotify_contaminated_provider_track(raw):
            continue

        track_name = str(raw.get("track_name") or raw.get("title") or raw.get("name") or "").strip()
        artist_name = str(raw.get("artist_name") or raw.get("artist") or "Unknown Artist").strip()
        if not track_name:
            continue

        provider_name = str(
            raw.get("provider_id") or raw.get("provider") or raw.get("source_id") or "external_discovery"
        ).strip()
        ext_id = str(raw.get("external_id") or raw.get("video_id") or "").strip()
        track_id = str(
            raw.get("track_id")
            or raw.get("id")
            or (
                f"{provider_name}:{ext_id}"
                if ext_id
                else f"{provider_name}:{hashlib.sha1(f'{artist_name}:{track_name}'.encode('utf-8')).hexdigest()[:12]}"
            )
        ).strip()

        raw_dims = raw.get("dimensions_16d") or raw.get("dimensions")
        has_rich_features = bool(isinstance(raw_dims, Mapping) and raw_dims)
        if has_rich_features:
            dims_16d = {dim: _clamp01(raw_dims.get(dim, 0.5)) for dim in DIMENSION_NAMES}
        else:
            feats = dict(raw.get("audio_features") or raw.get("track_features") or {})
            if "energy" not in feats and raw.get("energy") is not None:
                feats["energy"] = raw.get("energy")
            if "valence" not in feats and raw.get("valence") is not None:
                feats["valence"] = raw.get("valence")
            if "tempo" not in feats and raw.get("tempo_bpm") is not None:
                feats["tempo"] = raw.get("tempo_bpm")
            has_rich_features = bool(feats)
            dims_16d = normalize_track_features_to_16d(feats)

        vocal_status = _classify_provider_vocal_status(raw, dims_16d, vocal_classifier=vocal_classifier)
        if vocal_status == "instrumental" and dims_16d.get("vocal_vs_instrumental", 0.5) > 0.28:
            dims_16d["vocal_vs_instrumental"] = 0.16
        elif vocal_status == "minimal_vocal" and dims_16d.get("vocal_vs_instrumental", 0.5) > 0.44:
            dims_16d["vocal_vs_instrumental"] = 0.36
        elif vocal_status == "vocal" and dims_16d.get("vocal_vs_instrumental", 0.5) < 0.58:
            dims_16d["vocal_vs_instrumental"] = 0.74

        if callable(version_detector):
            try:
                rec_version = str(version_detector(dict(raw)) or "original").strip().lower()
            except Exception:
                rec_version = _detect_recording_version_recs(raw)
        else:
            rec_version = _detect_recording_version_recs(raw)

        raw_embed_url = str(raw.get("embed_url") or "").strip()
        embed_match = re.match(
            r"^https://www\.(?:youtube-nocookie|youtube)\.com/embed/([A-Za-z0-9_-]{6,32})(?:[?#].*)?$",
            raw_embed_url,
        )
        embed_url = f"https://www.youtube-nocookie.com/embed/{embed_match.group(1)}" if embed_match else None
        external_url = str(raw.get("external_url") or raw.get("source_url") or "").strip() or None
        local_audio_url = str(raw.get("local_audio_url") or "").strip() or None
        direct_audio_url = str(raw.get("audio_url") or raw.get("playback_url") or raw.get("stream_url") or "").strip() or None

        playback_mode = str(raw.get("playback_mode") or "").strip() or (
            "direct_audio"
            if (local_audio_url or direct_audio_url)
            else ("youtube_embed" if embed_url else "external_handoff")
        )
        if playback_mode == "youtube_embed" and not embed_url:
            playback_mode = "external_handoff"

        avail_state = str(raw.get("availability_state") or "").strip() or (
            "verified_playable"
            if (playback_mode in {"youtube_embed", "direct_audio"} and (embed_url or local_audio_url or direct_audio_url))
            else "metadata_only"
        )
        is_playable = bool(
            raw.get("playable")
            if raw.get("playable") is not None
            else (playback_mode in {"youtube_embed", "direct_audio"} and bool(embed_url or local_audio_url or direct_audio_url))
        )

        # Feature/metadata confidence (strictly provider-independent)
        conf_signals = [
            1.0 if has_rich_features else 0.35,
            1.0 if vocal_status != "unknown" else 0.45,
            1.0 if raw.get("tempo_bpm") is not None or raw.get("bpm") is not None else 0.5,
            1.0 if raw.get("genre") else 0.5,
        ]
        metadata_confidence = round(sum(conf_signals) / len(conf_signals), 4)

        raw_bucket = str(raw.get("discovery_bucket") or "").strip().lower()
        if raw_bucket in _VALID_DISCOVERY_BUCKETS:
            discovery_bucket = raw_bucket
        elif raw.get("is_classic") or raw.get("song_category") == "classic_vocal_song":
            discovery_bucket = "classic"
        else:
            discovery_bucket = "standard"

        raw_reasons = raw.get("personalization_reasons")
        personalization_reasons: List[str] = [
            str(r).strip() for r in (raw_reasons or ()) if str(r).strip()
        ] if isinstance(raw_reasons, (list, tuple)) else []

        normalized: Dict[str, Any] = {
            "id": track_id,
            "track_id": track_id,
            "track_name": track_name,
            "artist_name": artist_name,
            "genre": str(raw.get("genre") or "indie").strip(),
            "subgenre": str(raw.get("subgenre") or raw.get("genre") or "indie").strip(),
            "album": raw.get("album"),
            "language": str(raw.get("language") or ("Instrumental" if vocal_status == "instrumental" else "Unspecified")),
            "vocal_status": vocal_status,
            "recording_version": rec_version,
            "song_category": raw.get("song_category"),
            "popularity_tier": raw.get("popularity_tier"),
            "release_year": raw.get("release_year"),
            "chart_position": raw.get("chart_position"),
            "popularity_score": raw.get("popularity_score"),
            "artwork_url": raw.get("artwork_url"),
            "mood_tags": list(raw.get("mood_tags") or []),
            "duration_sec": float(raw["duration_sec"]) if raw.get("duration_sec") is not None else None,
            "tempo_bpm": int(round(float(raw.get("tempo_bpm") or raw.get("bpm"))))
            if (raw.get("tempo_bpm") is not None or raw.get("bpm") is not None)
            else None,
            "provider": provider_name,
            "provider_id": provider_name,
            "source_id": str(raw.get("source_id") or provider_name),
            "video_id": _canonical_video_id(raw),
            "youtube_video_id": raw.get("youtube_video_id") or _canonical_video_id(raw),
            "provenance": str(raw.get("provenance") or f"{provider_name}_discovery"),
            "license_id": raw.get("license_id") or raw.get("license"),
            "license_url": raw.get("license_url"),
            "asset_class": raw.get("asset_class"),
            "availability_state": avail_state,
            "playback_mode": playback_mode,
            "embed_url": embed_url,
            "external_url": external_url,
            "local_audio_url": local_audio_url,
            "audio_url": direct_audio_url,
            "playback_url": direct_audio_url or local_audio_url,
            "playable": is_playable,
            "dimensions_16d": dims_16d,
            "dimensions": dict(dims_16d),
            "metadata_confidence": metadata_confidence,
            "discovery_bucket": discovery_bucket,
            "personalization_reasons": personalization_reasons,
            "hidden_gem_score": raw.get("hidden_gem_score"),
            "source": str(raw.get("source") or ("local_catalog" if provider_name == "local_catalog" else "external_discovery")),
        }

        name_key = (artist_name.lower(), track_name.lower(), rec_version)
        existing = dedup_by_id.get(track_id) or (
            dedup_by_id.get(dedup_by_key[name_key]) if name_key in dedup_by_key else None
        )
        if existing is not None:
            new_rank = (1 if normalized["playable"] else 0, normalized["metadata_confidence"])
            old_rank = (1 if existing.get("playable") else 0, existing.get("metadata_confidence", 0.0))
            if new_rank <= old_rank:
                continue
            dedup_by_id.pop(existing["track_id"], None)

        dedup_by_id[track_id] = normalized
        dedup_by_key[name_key] = track_id

    return list(dedup_by_id.values())


def _vocal_compatibility_score(vocal_status: str, vocal_preference: str) -> float:
    vs = str(vocal_status or "unknown").strip().lower()
    pref = str(vocal_preference or "any").strip().lower()
    if pref in {"", "any", "all"}:
        return 1.0
    table: Dict[str, Dict[str, float]] = {
        "vocal": {"vocal": 1.0, "mixed": 0.72, "unknown": 0.45, "minimal_vocal": 0.25, "instrumental": 0.05},
        "instrumental": {"instrumental": 1.0, "minimal_vocal": 0.40, "unknown": 0.35, "mixed": 0.15, "vocal": 0.05},
        "minimal_vocal": {"minimal_vocal": 1.0, "instrumental": 0.85, "mixed": 0.60, "unknown": 0.45, "vocal": 0.15},
        "mixed": {"mixed": 1.0, "vocal": 0.82, "instrumental": 0.82, "minimal_vocal": 0.75, "unknown": 0.50},
    }
    return table.get(pref, {}).get(vs, 0.50)


def score_musical_relevance(
    candidates: Sequence[Mapping[str, Any]],
    profile_dims: Optional[Mapping[str, Any]],
    *,
    mood: Optional[str] = None,
    genres: Sequence[str] = (),
    energy_target: Optional[float] = None,
    tempo_target: Optional[float] = None,
    vocal_preference: Optional[str] = "any",
    feedback_adjustments: Optional[Mapping[str, Any]] = None,
    seen_track_ids: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Stage 3: Strictly provider-independent musical relevance scoring.
    `provider_id` / `source_id` / `playback_mode` NEVER receive any musical score bonus.
    """
    norm_profile = _normalize_profile_dims_map(profile_dims)
    mood_norm = RecommendationService._normalize_mood(mood)
    req_genres = {str(g).strip().lower() for g in (genres or ()) if str(g).strip()}
    req_vocal = str(vocal_preference or "any").strip().lower() or "any"
    seen_set = {str(x).strip().lower() for x in (seen_track_ids or set()) if str(x).strip()}

    fb_tracks = (feedback_adjustments or {}).get("track_adjustments") or {}
    fb_artists = (feedback_adjustments or {}).get("artist_adjustments") or {}
    if req_vocal == "any" and (feedback_adjustments or {}).get("vocal_preference"):
        req_vocal = str(feedback_adjustments["vocal_preference"]).strip().lower()

    scored: List[Dict[str, Any]] = []
    for item in candidates or ():
        tr = dict(item)
        dims_16d = tr.get("dimensions_16d") or {d: 0.5 for d in DIMENSION_NAMES}

        # 1. 16D Sonic DNA similarity (0.55)
        sim_16d, dim_matches = RecommendationService._compute_16d_similarity(norm_profile, dims_16d)

        # 2. Mood / genre / tempo / energy / instrumentation fit (0.22)
        mood_fit_raw = RecommendationService._compute_mood_fit(tr, mood_norm) if mood_norm else 0.0
        mood_component = _clamp01(0.55 + mood_fit_raw)

        genre_blob = f"{tr.get('genre', '')} {tr.get('subgenre', '')}".lower()
        genre_component = 0.65
        if req_genres:
            genre_component = 1.0 if any(g in genre_blob for g in req_genres) else 0.30

        energy_component = 0.70
        if energy_target is not None:
            t_energy = _clamp01(dims_16d.get("energy", 0.5))
            energy_component = max(0.0, 1.0 - abs(t_energy - _clamp01(energy_target)))

        tempo_component = 0.70
        if tempo_target is not None and tr.get("tempo_bpm") is not None:
            bpm_diff = abs(float(tr["tempo_bpm"]) - float(tempo_target))
            tempo_component = max(0.0, 1.0 - (bpm_diff / 80.0))

        fit_component = (
            0.35 * mood_component
            + 0.25 * genre_component
            + 0.20 * energy_component
            + 0.20 * tempo_component
        )

        # 3. 5-class vocal compatibility (0.13)
        vocal_comp = _vocal_compatibility_score(tr.get("vocal_status", "unknown"), req_vocal)

        # 4. Novelty (0.05)
        tid = str(tr.get("track_id") or tr.get("id") or "").strip()
        novelty_comp = 0.25 if tid.lower() in seen_set else 0.85

        # 5. Confidence (0.05) — metadata completeness only, never provider_id
        conf_comp = _clamp01(tr.get("metadata_confidence", 0.65))

        # 6. User feedback adjustments
        fb_entry = fb_tracks.get(tid) or {}
        fb_delta = float(fb_entry.get("score_delta", 0.0))
        art_key = str(tr.get("artist_name") or "").strip().lower()
        art_delta = float(fb_artists.get(art_key, 0.0))

        musical_score = (
            0.55 * sim_16d
            + 0.22 * fit_component
            + 0.13 * vocal_comp
            + 0.05 * novelty_comp
            + 0.05 * conf_comp
            + fb_delta
            + art_delta
        )
        musical_score = max(0.0, min(1.0, musical_score))
        match_score = max(1, min(99, int(round(musical_score * 100))))

        tr["alignment_16d"] = round(sim_16d, 4)
        tr["musical_score"] = round(musical_score, 4)
        tr["match_score"] = match_score
        tr["vocal_compatibility"] = round(vocal_comp, 4)
        tr["matched_dimensions"] = [d for d, _ in dim_matches[:3]]
        tr["feedback_suppressed"] = bool(fb_entry.get("suppressed", False))
        scored.append(tr)

    scored.sort(
        key=lambda t: (
            t.get("musical_score", 0.0),
            t.get("alignment_16d", 0.0),
            t.get("track_name", ""),
        ),
        reverse=True,
    )
    return scored


def _apply_artist_cooldown(tracks: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """
    Reorder selected tracks greedily so consecutive items do not share the
    same artist when an alternative artist is available in the remaining pool.
    """
    remaining = [dict(t) for t in (tracks or ())]
    if len(remaining) <= 2:
        return remaining
    reordered: List[Dict[str, Any]] = []
    while remaining:
        last_art = str(reordered[-1].get("artist_name") or "").strip().lower() if reordered else ""
        pick_idx = 0
        if last_art and last_art != "unknown":
            for idx, cand in enumerate(remaining):
                cand_art = str(cand.get("artist_name") or "").strip().lower()
                if cand_art != last_art:
                    pick_idx = idx
                    break
        reordered.append(remaining.pop(pick_idx))
    return reordered


def select_diverse_candidates(
    scored_candidates: Sequence[Mapping[str, Any]],
    *,
    limit: int = 12,
    vocal_preference: Optional[str] = "any",
    max_per_artist: int = 2,
    max_per_subgenre: int = 3,
    max_per_genre: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Stage 4: Select diverse candidates enforcing strict per-artist repetition cap,
    genre/subgenre diversity balancing, and optional vocal/instrumental interleaving.
    """
    capped_limit = max(1, min(50, int(limit or 12)))
    req_vocal = str(vocal_preference or "any").strip().lower() or "any"
    eff_max_artist = max(1, int(max_per_artist or 2))
    eff_max_genre = max(2, int(max_per_genre)) if max_per_genre is not None else max(3, (capped_limit + 2) // 3)
    pool = [dict(c) for c in (scored_candidates or ()) if not c.get("feedback_suppressed")]

    selected: List[Dict[str, Any]] = []
    selected_ids: Set[str] = set()
    selected_video_ids: Set[str] = set()
    selected_pairs: Set[Tuple[str, str]] = set()
    artist_counts: Dict[str, int] = {}
    genre_counts: Dict[str, int] = {}
    subgenre_counts: Dict[str, int] = {}

    def _vocal_bucket(tr: Mapping[str, Any]) -> str:
        vs = str(tr.get("vocal_status") or "unknown").strip().lower()
        return "instrumental" if vs in {"instrumental", "minimal_vocal"} else "vocal"

    def _artist_key(tr: Mapping[str, Any]) -> str:
        art = str(tr.get("artist_name") or "").strip().lower()
        if not art or art in {"unknown", "unknown artist", "various artists"}:
            return f"__anon_{tr.get('track_id') or len(selected)}"
        return art

    def _try_pick(
        tr: Dict[str, Any],
        *,
        enforce_genre: bool = True,
        artist_cap: Optional[int] = None,
    ) -> bool:
        tid = str(tr.get("track_id") or "").strip()
        vid = _canonical_video_id(tr)
        pair = _norm_title_artist_pair(tr)
        if (tid and tid in selected_ids) or (vid and vid in selected_video_ids) or (pair != ("", "") and pair in selected_pairs):
            return False
        art_key = _artist_key(tr)
        cap = eff_max_artist if artist_cap is None else max(1, artist_cap)
        if artist_counts.get(art_key, 0) >= cap:
            return False
        gen_key = str(tr.get("genre") or tr.get("subgenre") or "indie").strip().lower()
        sub_key = str(tr.get("subgenre") or tr.get("genre") or "indie").strip().lower()
        if enforce_genre:
            if genre_counts.get(gen_key, 0) >= eff_max_genre:
                return False
            if subgenre_counts.get(sub_key, 0) >= max(1, max_per_subgenre):
                return False
        selected.append(tr)
        if tid:
            selected_ids.add(tid)
        if vid:
            selected_video_ids.add(vid)
        if pair != ("", ""):
            selected_pairs.add(pair)
        artist_counts[art_key] = artist_counts.get(art_key, 0) + 1
        genre_counts[gen_key] = genre_counts.get(gen_key, 0) + 1
        subgenre_counts[sub_key] = subgenre_counts.get(sub_key, 0) + 1
        return True

    if req_vocal in {"mixed", "both"}:
        voc = [t for t in pool if _vocal_bucket(t) == "vocal"]
        inst = [t for t in pool if _vocal_bucket(t) == "instrumental"]
        vi, ii = 0, 0
        while len(selected) < capped_limit and (vi < len(voc) or ii < len(inst)):
            if vi < len(voc):
                _try_pick(voc[vi], enforce_genre=True)
                vi += 1
            if len(selected) < capped_limit and ii < len(inst):
                _try_pick(inst[ii], enforce_genre=True)
                ii += 1

    # Pass 1: Strict artist + genre/subgenre diversity
    for tr in pool:
        if len(selected) >= capped_limit:
            break
        _try_pick(tr, enforce_genre=True)

    # Pass 2: Relax genre/subgenre cap when pool is narrow, keep strict artist cap
    if len(selected) < capped_limit:
        for tr in pool:
            if len(selected) >= capped_limit:
                break
            _try_pick(tr, enforce_genre=False)

    # Pass 3: If eff_max_artist == 1 was too strict for pool size, allow up to 2 per artist
    if len(selected) < capped_limit and eff_max_artist < 2:
        for tr in pool:
            if len(selected) >= capped_limit:
                break
            _try_pick(tr, enforce_genre=False, artist_cap=2)

    # Pass 4: Last resort only when catalog has fewer unique artists than needed
    if len(selected) < capped_limit:
        for tr in pool:
            if len(selected) >= capped_limit:
                break
            tid = str(tr.get("track_id") or "").strip()
            vid = _canonical_video_id(tr)
            pair = _norm_title_artist_pair(tr)
            if (tid and tid in selected_ids) or (vid and vid in selected_video_ids) or (pair != ("", "") and pair in selected_pairs):
                continue
            selected.append(tr)
            if tid:
                selected_ids.add(tid)
            if vid:
                selected_video_ids.add(vid)
            if pair != ("", ""):
                selected_pairs.add(pair)

    return selected


def filter_playback_eligibility(
    candidates: Sequence[Mapping[str, Any]],
    *,
    require_playable: bool = False,
    allow_external_handoff: bool = True,
    vocal_preference: Optional[str] = "any",
    strict_vocal_filter: bool = False,
    verify_embed: bool = False,
) -> List[Dict[str, Any]]:
    """
    Stage 5: Filter candidates by playback eligibility & vocal constraints using
    `playback_service.select_playback_route` (never masquerading unplayable tracks).
    """
    from playback_service import select_playback_route

    req_vocal = str(vocal_preference or "any").strip().lower() or "any"
    eligible: List[Dict[str, Any]] = []

    for item in candidates or ():
        tr = dict(item)
        if tr.get("feedback_suppressed"):
            continue

        if strict_vocal_filter and req_vocal not in {"any", "all", "mixed", "both"}:
            vs = str(tr.get("vocal_status") or "unknown").strip().lower()
            vvi = _clamp01((tr.get("dimensions_16d") or {}).get("vocal_vs_instrumental", 0.5))
            if req_vocal == "instrumental" and vs != "instrumental":
                continue
            if req_vocal == "minimal_vocal" and vs not in {"instrumental", "minimal_vocal"} and vvi > 0.44:
                continue
            if req_vocal == "vocal" and vs not in {"vocal", "mixed"}:
                continue

        route_info = select_playback_route(tr, verify_embed=verify_embed)
        route = route_info.get("route")
        if route_info.get("availability_state") in {"quarantined", "rights_unverified"}:
            continue
        if require_playable and not route_info.get("playable"):
            continue
        if not allow_external_handoff and route == "external_handoff":
            continue

        tr["playback_route"] = route
        tr["playable"] = bool(route_info.get("playable"))
        tr["playback_mode"] = route_info.get("playback_mode") or tr.get("playback_mode")
        tr["playback_url"] = route_info.get("playback_url")
        tr["embed_url"] = route_info.get("embed_url")
        tr["external_url"] = route_info.get("external_url") or tr.get("external_url")
        tr["availability_state"] = route_info.get("availability_state") or tr.get("availability_state")
        eligible.append(tr)

    return eligible


def deliver_recommendations(
    eligible_candidates: Sequence[Mapping[str, Any]],
    *,
    limit: int = 12,
    profile_dims: Optional[Mapping[str, Any]] = None,
    metadata: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Stage 6: Package final recommendation slate with observability distributions
    (source/route/vocal distributions are reported for diagnostics only).
    """
    capped_limit = max(1, min(50, int(limit or 12)))
    tracks: List[Dict[str, Any]] = []
    for t in list(eligible_candidates or ())[:capped_limit]:
        td = dict(t)
        bucket = str(td.get("discovery_bucket") or "").strip().lower()
        td["discovery_bucket"] = bucket if bucket in _VALID_DISCOVERY_BUCKETS else "standard"
        reasons = td.get("personalization_reasons")
        td["personalization_reasons"] = [
            str(r).strip() for r in (reasons or ()) if str(r).strip()
        ] if isinstance(reasons, (list, tuple)) else []
        tracks.append(td)

    source_dist: Dict[str, int] = {}
    route_dist: Dict[str, int] = {}
    vocal_dist: Dict[str, int] = {}
    bucket_dist: Dict[str, int] = {}
    for t in tracks:
        src = str(t.get("provider_id") or t.get("provider") or t.get("source") or "unknown")
        rt = str(t.get("playback_route") or t.get("playback_mode") or "unknown")
        vs = str(t.get("vocal_status") or "unknown")
        bk = str(t.get("discovery_bucket") or "standard")
        source_dist[src] = source_dist.get(src, 0) + 1
        route_dist[rt] = route_dist.get(rt, 0) + 1
        vocal_dist[vs] = vocal_dist.get(vs, 0) + 1
        bucket_dist[bk] = bucket_dist.get(bk, 0) + 1

    return {
        "tracks": tracks,
        "track_count": len(tracks),
        "shortfall": len(tracks) < capped_limit,
        "source_distribution": source_dist,
        "route_distribution": route_dist,
        "vocal_distribution": vocal_dist,
        "bucket_distribution": bucket_dist,
        "profile_dimensions_used": bool(profile_dims),
        "metadata": dict(metadata or {}),
    }


def merge_and_score_provider_tracks(
    provider_tracks: Sequence[Any],
    profile_dims: Optional[Mapping[str, Any]],
    vocal_preference: Optional[str] = None,
    limit: int = 12,
    *,
    song_type_preference: Optional[str] = None,
    allow_beats_and_backing: bool = False,
) -> List[Dict[str, Any]]:
    """
    Normalize external discovery tracks (`ProviderTrack` dicts) through SonicDNA's
    6-stage source-independent ensemble while preserving `availability_state`,
    `playback_mode`, `embed_url`, and `external_url`, then apply the M11.4
    default real-song-first ranking policy.
    """
    capped_limit = max(1, min(50, int(limit or 12)))
    req_vocal = str(vocal_preference or "any").strip().lower() or "any"
    eff_song_pref = str(
        song_type_preference
        or ("instrumental" if req_vocal == "instrumental" else ("any" if req_vocal in {"mixed", "both"} else "vocal"))
    ).strip().lower()

    normalized = normalize_candidates(provider_tracks)
    scored = score_musical_relevance(
        normalized,
        profile_dims,
        vocal_preference=req_vocal,
    )
    policy_ranked = apply_default_ranking_policy(
        scored,
        song_type_preference=eff_song_pref,
        allow_beats_and_backing=allow_beats_and_backing,
    )
    eligible = filter_playback_eligibility(
        policy_ranked,
        require_playable=False,
        allow_external_handoff=True,
        vocal_preference=req_vocal,
        strict_vocal_filter=(req_vocal != "any"),
    )
    diverse = select_diverse_candidates(
        eligible,
        limit=capped_limit,
        vocal_preference=req_vocal,
        max_per_artist=2,
    )
    delivered = deliver_recommendations(diverse, limit=capped_limit, profile_dims=profile_dims)
    return delivered["tracks"]


# ── M11.4 Default Real-Song-First Ranking Policy, Classics & 6 Feed Modes ────

_VALID_DISCOVERY_BUCKETS: frozenset[str] = frozenset({
    "latest_release",
    "hidden_gem",
    "core_match",
    "trending",
    "classic",
    "standard",
})

_VALID_SONG_CATEGORIES: frozenset[str] = frozenset({
    "mainstream_vocal_song",
    "popular_vocal_song",
    "classic_vocal_song",
    "independent_vocal_song",
    "instrumental_song",
    "instrumental_beat",
    "backing_track",
    "karaoke",
    "cover",
    "remix",
    "live_performance",
    "unknown",
})

_EXCLUDED_BY_DEFAULT_CATEGORIES: frozenset[str] = frozenset({
    "instrumental_beat",
    "backing_track",
    "karaoke",
})

_VOCAL_SONG_CATEGORIES: frozenset[str] = frozenset({
    "mainstream_vocal_song",
    "popular_vocal_song",
    "classic_vocal_song",
    "independent_vocal_song",
})

_KARAOKE_PATTERNS: Tuple[str, ...] = (
    "karaoke",
    "sing along",
    "sing-along",
    "vocal removed",
    "no vocals",
    "minus vocals",
)

_BACKING_TRACK_PATTERNS: Tuple[str, ...] = (
    "backing track",
    "jam track",
    "play along",
    "play-along",
    "accompaniment track",
    "minus one",
)

_BEAT_PATTERNS: Tuple[str, ...] = (
    "type beat",
    "free beat",
    "hip hop beat",
    "trap beat",
    "rap beat",
    "lofi beat",
    "lo-fi beat",
    "study beat",
    "beats to study",
    "instrumental beat",
    "prod. by",
    "beat tape",
    "drum loop",
    "riddim",
)

FEED_MODES: Tuple[str, ...] = (
    "for_you",
    "trending",
    "classics",
    "similar",
    "instrumentals",
    "independent",
)

_CLASSIC_ERAS: frozenset[str] = frozenset({
    "1970s",
    "1980s",
    "1990s",
    "2000s",
    "all",
})


@dataclass(frozen=True)
class DefaultRankingPolicy:
    """
    Real-song-first ranking policy for M11.4.
    - Strongly prefers vocal song categories (`mainstream_vocal_song`,
      `popular_vocal_song`, `classic_vocal_song`, `independent_vocal_song`).
    - Deprioritizes `unknown` and keeps `instrumental_song` secondary by default.
    - Excludes `instrumental_beat`, `backing_track`, and `karaoke` unless
      `allow_beats_and_backing=True` or explicit beat mode.
    """

    song_type_preference: str = "vocal"  # "vocal" | "instrumental" | "any"
    allow_beats_and_backing: bool = False
    prefer_mainstream_vocal: bool = True
    deprioritize_unknown: bool = True
    keep_instrumental_secondary: bool = True
    mode: Optional[str] = None


def _classify_song_category(raw: Mapping[str, Any]) -> str:
    """
    Classify a track into M11.4 song categories using duck-typed integration
    with `music_providers.classify_song_category` when available, with a
    clean standalone fallback.
    """
    explicit = str(raw.get("song_category") or "").strip().lower()
    if explicit in _VALID_SONG_CATEGORIES:
        return explicit

    try:
        import music_providers

        mp_cls = getattr(music_providers, "classify_song_category", None)
        if callable(mp_cls):
            res = mp_cls(
                title=str(raw.get("track_name") or raw.get("title") or raw.get("name") or ""),
                artist=str(raw.get("artist_name") or raw.get("artist") or ""),
                album=str(raw.get("album") or ""),
                tags=raw.get("tags") or raw.get("mood_tags"),
                genre=str(raw.get("genre") or ""),
                vocal_status=raw.get("vocal_status"),
                recording_version=raw.get("recording_version"),
                release_year=raw.get("release_year"),
                chart_position=raw.get("chart_position"),
                popularity_score=raw.get("popularity_score"),
                popularity_tier=raw.get("popularity_tier"),
                provider_id=raw.get("provider_id") or raw.get("provider"),
                is_independent=raw.get("is_independent"),
                lyrics=raw.get("lyrics"),
                is_catalog_song=bool(raw.get("is_catalog_song")),
            )
            val = str(res.get("song_category") if isinstance(res, Mapping) else res or "").strip().lower()
            if val in _VALID_SONG_CATEGORIES and val != "unknown":
                return val
    except Exception:
        pass

    text_blob = " ".join([
        str(raw.get("track_name") or raw.get("title") or raw.get("name") or ""),
        str(raw.get("subtitle") or raw.get("version_tag") or ""),
        str(raw.get("genre") or ""),
        str(raw.get("subgenre") or ""),
        " ".join(str(t) for t in (raw.get("mood_tags") or [])),
    ]).lower()

    rec_ver = str(raw.get("recording_version") or "").strip().lower()
    if any(kw in text_blob for kw in _KARAOKE_PATTERNS):
        return "karaoke"
    if any(kw in text_blob for kw in _BACKING_TRACK_PATTERNS):
        return "backing_track"
    if any(kw in text_blob for kw in _BEAT_PATTERNS):
        return "instrumental_beat"

    dims_16d = raw.get("dimensions_16d") or raw.get("dimensions") or {}
    vocal_status = _classify_provider_vocal_status(raw, dims_16d if isinstance(dims_16d, Mapping) else {})

    if vocal_status == "instrumental" or rec_ver == "instrumental":
        return "instrumental_song"

    if vocal_status in {"vocal", "mixed", "minimal_vocal"}:
        era_val = str(raw.get("era") or "").strip().lower()
        year_val = raw.get("release_year") or raw.get("year")
        is_classic_year = False
        try:
            if year_val is not None and int(year_val) < 2010:
                is_classic_year = True
        except (TypeError, ValueError):
            pass
        if (
            raw.get("is_classic")
            or era_val in {"1970s", "1980s", "1990s", "2000s"}
            or is_classic_year
            or "classic" in text_blob
            or "classic" in str(raw.get("provenance") or "").lower()
        ):
            return "classic_vocal_song"

        try:
            pop = float(raw.get("popularity") or 0)
        except (TypeError, ValueError):
            pop = 0.0
        if pop >= 72 or "mainstream" in text_blob or "chart" in text_blob:
            return "mainstream_vocal_song"
        if pop >= 55 or "popular" in text_blob or "trending" in text_blob or "viral" in text_blob:
            return "popular_vocal_song"
        return "independent_vocal_song"

    return "unknown"


def apply_default_ranking_policy(
    candidates: Sequence[Mapping[str, Any]],
    *,
    policy: Optional[DefaultRankingPolicy] = None,
    song_type_preference: Optional[str] = None,
    allow_beats_and_backing: Optional[bool] = None,
    mode: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Apply M11.4 Real-Song-First ranking policy to normalized/scored candidates.
    - Excludes `instrumental_beat`, `backing_track`, and `karaoke` by default.
    - Never lets instrumental audio feature similarity override an explicit or
      default vocal-song preference.
    """
    pol = policy or DefaultRankingPolicy()
    eff_pref = str(song_type_preference or pol.song_type_preference or "vocal").strip().lower()
    if eff_pref not in {"vocal", "instrumental", "any"}:
        eff_pref = "vocal"
    eff_allow_beats = pol.allow_beats_and_backing if allow_beats_and_backing is None else bool(allow_beats_and_backing)
    eff_mode = str(mode or pol.mode or "").strip().lower()

    include_beats_mode = eff_allow_beats or eff_mode in {"beats", "beat"}

    ranked: List[Dict[str, Any]] = []
    for item in candidates or ():
        tr = dict(item)
        cat = _classify_song_category(tr)
        tr["song_category"] = cat

        if cat in _EXCLUDED_BY_DEFAULT_CATEGORIES and not include_beats_mode:
            continue

        base_score = float(tr.get("musical_score") if tr.get("musical_score") is not None else 0.5)
        adj = 0.0

        if eff_pref == "vocal":
            if cat == "mainstream_vocal_song":
                adj = 0.22 if pol.prefer_mainstream_vocal else 0.18
            elif cat in {"popular_vocal_song", "classic_vocal_song"}:
                adj = 0.20 if pol.prefer_mainstream_vocal else 0.18
            elif cat == "independent_vocal_song":
                adj = 0.17
            elif cat == "unknown":
                adj = -0.14 if pol.deprioritize_unknown else 0.0
                if pol.deprioritize_unknown:
                    tr["metadata_confidence"] = round(min(float(tr.get("metadata_confidence") or 0.5), 0.45), 4)
            elif cat == "instrumental_song":
                adj = -0.26 if pol.keep_instrumental_secondary else -0.10
            elif cat in _EXCLUDED_BY_DEFAULT_CATEGORIES:
                adj = -0.30
        elif eff_pref == "instrumental":
            if cat == "instrumental_song":
                adj = 0.24
            elif cat == "instrumental_beat":
                adj = 0.08
            elif cat == "unknown":
                adj = -0.10
            elif cat in _VOCAL_SONG_CATEGORIES:
                adj = -0.26
            else:
                adj = -0.20
        else:  # "any"
            if cat in _VOCAL_SONG_CATEGORIES:
                adj = 0.16
            elif cat == "instrumental_song":
                adj = -0.10 if pol.keep_instrumental_secondary else 0.12
            elif cat == "unknown":
                adj = -0.18 if pol.deprioritize_unknown else 0.0
            elif cat in _EXCLUDED_BY_DEFAULT_CATEGORIES:
                adj = -0.25

        policy_score = max(0.0, min(1.0, base_score + adj))
        tr["policy_adjustment"] = round(adj, 4)
        tr["policy_score"] = round(policy_score, 4)
        ranked.append(tr)

    ranked.sort(
        key=lambda t: (
            t.get("policy_score", 0.0),
            t.get("musical_score", 0.0),
            t.get("alignment_16d", 0.0),
            t.get("track_name", ""),
        ),
        reverse=True,
    )
    return ranked


# ── Curated Iconic Classic Reference Pool (Metadata-Only, Zero Fabricated URLs) ─

def _build_classic_dims(
    *,
    energy: float = 0.6,
    valence: float = 0.6,
    acoustic_electronic: float = 0.35,
    danceability: float = 0.55,
    vocal_vs_instrumental: float = 0.85,
    melodic_complexity: float = 0.65,
    rhythmic_drive: float = 0.6,
    organic_warmth: float = 0.65,
    experimental_vs_mainstream: float = 0.25,
) -> Dict[str, float]:
    dims = {d: 0.5 for d in DIMENSION_NAMES}
    dims.update({
        "energy": energy,
        "valence": valence,
        "acoustic_vs_electronic": acoustic_electronic,
        "danceability": danceability,
        "vocal_vs_instrumental": vocal_vs_instrumental,
        "melodic_complexity": melodic_complexity,
        "rhythmic_drive": rhythmic_drive,
        "organic_warmth": organic_warmth,
        "experimental_vs_mainstream": experimental_vs_mainstream,
    })
    return dims


_CURATED_CLASSIC_CATALOG: Tuple[Dict[str, Any], ...] = (
    # International Classic Rock / Pop (1970s-2000s)
    {
        "track_id": "classic:queen:bohemian_rhapsody",
        "track_name": "Bohemian Rhapsody",
        "artist_name": "Queen",
        "genre": "rock",
        "subgenre": "classic rock",
        "era": "1970s",
        "release_year": 1975,
        "region": "international",
        "language": "English",
        "popularity": 92,
        "tempo_bpm": 72,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["dramatic", "anthemic", "iconic"],
        "dimensions_16d": _build_classic_dims(energy=0.72, valence=0.48, acoustic_electronic=0.35, melodic_complexity=0.88),
    },
    {
        "track_id": "classic:fleetwood_mac:dreams",
        "track_name": "Dreams",
        "artist_name": "Fleetwood Mac",
        "genre": "rock",
        "subgenre": "soft rock",
        "era": "1970s",
        "release_year": 1977,
        "region": "international",
        "language": "English",
        "popularity": 90,
        "tempo_bpm": 120,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["dreamy", "warm", "nostalgic"],
        "dimensions_16d": _build_classic_dims(energy=0.52, valence=0.58, acoustic_electronic=0.30, organic_warmth=0.82),
    },
    {
        "track_id": "classic:michael_jackson:billie_jean",
        "track_name": "Billie Jean",
        "artist_name": "Michael Jackson",
        "genre": "pop",
        "subgenre": "synth-pop",
        "era": "1980s",
        "release_year": 1982,
        "region": "international",
        "language": "English",
        "popularity": 95,
        "tempo_bpm": 117,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["groovy", "dance", "iconic"],
        "dimensions_16d": _build_classic_dims(energy=0.76, valence=0.66, acoustic_electronic=0.62, danceability=0.90),
    },
    {
        "track_id": "classic:depeche_mode:enjoy_the_silence",
        "track_name": "Enjoy the Silence",
        "artist_name": "Depeche Mode",
        "genre": "electronic",
        "subgenre": "synth-pop",
        "era": "1990s",
        "release_year": 1990,
        "region": "international",
        "language": "English",
        "popularity": 84,
        "tempo_bpm": 113,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["atmospheric", "melancholic", "electronic"],
        "dimensions_16d": _build_classic_dims(energy=0.68, valence=0.44, acoustic_electronic=0.78, danceability=0.72),
    },
    {
        "track_id": "classic:nirvana:smells_like_teen_spirit",
        "track_name": "Smells Like Teen Spirit",
        "artist_name": "Nirvana",
        "genre": "rock",
        "subgenre": "alternative rock",
        "era": "1990s",
        "release_year": 1991,
        "region": "international",
        "language": "English",
        "popularity": 91,
        "tempo_bpm": 117,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["raw", "energetic", "grunge"],
        "dimensions_16d": _build_classic_dims(energy=0.90, valence=0.38, acoustic_electronic=0.22, rhythmic_drive=0.84),
    },
    {
        "track_id": "classic:radiohead:creep",
        "track_name": "Creep",
        "artist_name": "Radiohead",
        "genre": "alternative",
        "subgenre": "alternative rock",
        "era": "1990s",
        "release_year": 1992,
        "region": "international",
        "language": "English",
        "popularity": 89,
        "tempo_bpm": 92,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["melancholic", "emotional", "guitar"],
        "dimensions_16d": _build_classic_dims(energy=0.56, valence=0.26, acoustic_electronic=0.28, organic_warmth=0.68),
    },
    {
        "track_id": "classic:daft_punk:around_the_world",
        "track_name": "Around the World",
        "artist_name": "Daft Punk",
        "genre": "electronic",
        "subgenre": "french house",
        "era": "1990s",
        "release_year": 1997,
        "region": "international",
        "language": "English",
        "popularity": 86,
        "tempo_bpm": 121,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["groovy", "electronic", "dance"],
        "dimensions_16d": _build_classic_dims(energy=0.78, valence=0.74, acoustic_electronic=0.88, danceability=0.92),
    },
    {
        "track_id": "classic:coldplay:yellow",
        "track_name": "Yellow",
        "artist_name": "Coldplay",
        "genre": "alternative",
        "subgenre": "britpop",
        "era": "2000s",
        "release_year": 2000,
        "region": "international",
        "language": "English",
        "popularity": 91,
        "tempo_bpm": 87,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["warm", "emotional", "guitar"],
        "dimensions_16d": _build_classic_dims(energy=0.58, valence=0.52, acoustic_electronic=0.30, organic_warmth=0.78),
    },
    {
        "track_id": "classic:gorillaz:feel_good_inc",
        "track_name": "Feel Good Inc.",
        "artist_name": "Gorillaz",
        "genre": "alternative",
        "subgenre": "electronic rock",
        "era": "2000s",
        "release_year": 2005,
        "region": "international",
        "language": "English",
        "popularity": 90,
        "tempo_bpm": 139,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["groovy", "alternative", "electronic"],
        "dimensions_16d": _build_classic_dims(energy=0.74, valence=0.60, acoustic_electronic=0.64, danceability=0.80),
    },
    # Hindi Classics (1970s-2000s)
    {
        "track_id": "classic:kishore_kumar:mere_sapnon_ki_rani",
        "track_name": "Mere Sapnon Ki Rani",
        "artist_name": "Kishore Kumar",
        "genre": "film",
        "subgenre": "hindi classic",
        "era": "1970s",
        "release_year": 1969,
        "region": "india",
        "language": "Hindi",
        "popularity": 86,
        "tempo_bpm": 112,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["joyful", "retro", "melodic"],
        "dimensions_16d": _build_classic_dims(energy=0.66, valence=0.82, acoustic_electronic=0.20, organic_warmth=0.84),
    },
    {
        "track_id": "classic:rd_burman:chura_liya_hai_tumne",
        "track_name": "Chura Liya Hai Tumne Jo Dil Ko",
        "artist_name": "Asha Bhosle & Mohammed Rafi",
        "genre": "film",
        "subgenre": "hindi classic",
        "era": "1970s",
        "release_year": 1973,
        "region": "india",
        "language": "Hindi",
        "popularity": 88,
        "tempo_bpm": 98,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["romantic", "acoustic", "retro"],
        "dimensions_16d": _build_classic_dims(energy=0.52, valence=0.74, acoustic_electronic=0.22, organic_warmth=0.86),
    },
    {
        "track_id": "classic:jagjit_singh:hothon_se_chhoo_lo_tum",
        "track_name": "Hothon Se Chhoo Lo Tum",
        "artist_name": "Jagjit Singh",
        "genre": "ghazal",
        "subgenre": "hindi ghazal",
        "era": "1980s",
        "release_year": 1981,
        "region": "india",
        "language": "Hindi",
        "popularity": 84,
        "tempo_bpm": 82,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["soulful", "intimate", "melancholic"],
        "dimensions_16d": _build_classic_dims(energy=0.36, valence=0.44, acoustic_electronic=0.14, organic_warmth=0.90),
    },
    {
        "track_id": "classic:ar_rahman:dil_se_re",
        "track_name": "Dil Se Re",
        "artist_name": "A.R. Rahman",
        "genre": "film",
        "subgenre": "hindi film",
        "era": "1990s",
        "release_year": 1998,
        "region": "india",
        "language": "Hindi",
        "popularity": 87,
        "tempo_bpm": 106,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["passionate", "cinematic", "sufi"],
        "dimensions_16d": _build_classic_dims(energy=0.74, valence=0.52, acoustic_electronic=0.46, melodic_complexity=0.82),
    },
    {
        "track_id": "classic:lucky_ali:o_sanam",
        "track_name": "O Sanam",
        "artist_name": "Lucky Ali",
        "genre": "indie",
        "subgenre": "indipop",
        "era": "1990s",
        "release_year": 1996,
        "region": "india",
        "language": "Hindi",
        "popularity": 86,
        "tempo_bpm": 96,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["nostalgic", "acoustic", "warm"],
        "dimensions_16d": _build_classic_dims(energy=0.48, valence=0.56, acoustic_electronic=0.22, organic_warmth=0.86),
    },
    {
        "track_id": "classic:atif_aslam:tera_hone_laga_hoon",
        "track_name": "Tera Hone Laga Hoon",
        "artist_name": "Atif Aslam",
        "genre": "pop",
        "subgenre": "hindi pop",
        "era": "2000s",
        "release_year": 2009,
        "region": "india",
        "language": "Hindi",
        "popularity": 89,
        "tempo_bpm": 104,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["romantic", "melodic", "pop"],
        "dimensions_16d": _build_classic_dims(energy=0.60, valence=0.72, acoustic_electronic=0.38, organic_warmth=0.74),
    },
    {
        "track_id": "classic:shankar_ehsaan_loy:kal_ho_naa_ho",
        "track_name": "Kal Ho Naa Ho",
        "artist_name": "Sonu Nigam",
        "genre": "film",
        "subgenre": "hindi film",
        "era": "2000s",
        "release_year": 2003,
        "region": "india",
        "language": "Hindi",
        "popularity": 90,
        "tempo_bpm": 94,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["emotional", "orchestral", "uplifting"],
        "dimensions_16d": _build_classic_dims(energy=0.56, valence=0.46, acoustic_electronic=0.25, melodic_complexity=0.80),
    },
    # Indian Regional Classics (Tamil, Telugu, Punjabi, Bengali)
    {
        "track_id": "classic:ilaiyaraaja:ilaya_nila",
        "track_name": "Ilaya Nila Pozhigirathe",
        "artist_name": "Ilaiyaraaja & S.P. Balasubrahmanyam",
        "genre": "film",
        "subgenre": "tamil classic",
        "era": "1980s",
        "release_year": 1982,
        "region": "india",
        "language": "Tamil",
        "popularity": 85,
        "tempo_bpm": 92,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["guitar", "melodic", "nostalgic"],
        "dimensions_16d": _build_classic_dims(energy=0.50, valence=0.72, acoustic_electronic=0.18, organic_warmth=0.88),
    },
    {
        "track_id": "classic:ar_rahman:roja_jaaneman",
        "track_name": "Roja Jaaneman",
        "artist_name": "A.R. Rahman & S.P. Balasubrahmanyam",
        "genre": "film",
        "subgenre": "tamil film",
        "era": "1990s",
        "release_year": 1992,
        "region": "india",
        "language": "Tamil",
        "popularity": 87,
        "tempo_bpm": 88,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["romantic", "cinematic", "soulful"],
        "dimensions_16d": _build_classic_dims(energy=0.46, valence=0.64, acoustic_electronic=0.32, melodic_complexity=0.84),
    },
    {
        "track_id": "classic:gurdas_maan:challa",
        "track_name": "Challa",
        "artist_name": "Gurdas Maan",
        "genre": "folk",
        "subgenre": "punjabi folk",
        "era": "1980s",
        "release_year": 1985,
        "region": "india",
        "language": "Punjabi",
        "popularity": 83,
        "tempo_bpm": 108,
        "vocal_status": "vocal",
        "song_category": "classic_vocal_song",
        "is_classic": True,
        "mood_tags": ["folk", "soulful", "rhythmic"],
        "dimensions_16d": _build_classic_dims(energy=0.64, valence=0.62, acoustic_electronic=0.15, organic_warmth=0.86),
    },
)


def _normalize_era_filter(era: Optional[str]) -> str:
    raw = str(era or "all").strip().lower()
    aliases = {
        "": "all",
        "all": "all",
        "70s": "1970s",
        "1970s": "1970s",
        "80s": "1980s",
        "1980s": "1980s",
        "90s": "1990s",
        "1990s": "1990s",
        "00s": "2000s",
        "2000s": "2000s",
    }
    if raw not in aliases:
        raise ValueError(f"Unsupported era '{era}'. Expected one of {sorted(_CLASSIC_ERAS)}")
    return aliases[raw]


def _query_external_providers(
    query_text: str,
    *,
    limit: int = 12,
    router: Optional[Any] = None,
    registry: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    eff_router = router
    eff_registry = registry
    if eff_router is None and eff_registry is None:
        try:
            import music_providers

            r_get = getattr(music_providers, "get_default_router", None)
            if callable(r_get):
                eff_router = r_get()
            else:
                reg_get = getattr(music_providers, "get_default_registry", None)
                if callable(reg_get):
                    eff_registry = reg_get()
        except Exception:
            return []

    items: List[Any] = []
    if eff_router is not None and callable(getattr(eff_router, "search", None)):
        try:
            res = eff_router.search(query_text, limit=limit)
            items = list(res.get("tracks", []) if isinstance(res, Mapping) else (getattr(res, "tracks", None) or res or []))
        except Exception:
            items = []
    elif eff_registry is not None and callable(getattr(eff_registry, "search_all", None)):
        try:
            res = eff_registry.search_all(query_text, limit=limit)
            items = list(res.get("tracks", []) if isinstance(res, Mapping) else (res or []))
        except Exception:
            items = []

    out: List[Dict[str, Any]] = []
    for it in items:
        d = _coerce_provider_dict(it)
        if d is not None:
            out.append(d)
    return out


def discover_classic_tracks(
    *,
    region: Optional[str] = None,
    language: Optional[str] = None,
    genre: Optional[str] = None,
    artist: Optional[str] = None,
    era: Optional[str] = "all",
    profile_dims: Optional[Mapping[str, Any]] = None,
    limit: int = 12,
    include_external: bool = True,
    router: Optional[Any] = None,
    registry: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Classic & Famous Song Discovery Pipeline (M11.4).
    Supports `region`, `language`, `genre`, `artist`, `era` (`1970s`, `1980s`,
    `1990s`, `2000s`, `all`), `profile_dims`, and `limit`, covering international
    classics, Hindi classics, Indian film/regional classics, classic pop/rock,
    and recognized electronic/alternative tracks personalized by SonicDNA.
    """
    eff_era = _normalize_era_filter(era)
    capped_limit = max(1, min(50, int(limit or 12)))

    reg_filter = str(region or "").strip().lower()
    if reg_filter in {"indian", "south_asia"}:
        reg_filter = "india"
    lang_filter = str(language or "").strip().lower()
    genre_filter = str(genre or "").strip().lower()
    artist_filter = str(artist or "").strip().lower()

    raw_pool: List[Dict[str, Any]] = []
    for entry in _CURATED_CLASSIC_CATALOG:
        row = dict(entry)
        row.setdefault("popularity_tier", "classic")
        row.setdefault("provider_id", "curated_classics")
        row.setdefault("source_id", "curated_classics")
        row.setdefault("source", "curated_classics")
        row.setdefault("provenance", "curated_classic_reference")
        row.setdefault("playback_mode", "external_handoff")
        row.setdefault("availability_state", "metadata_only")
        row.setdefault("playable", False)
        raw_pool.append(row)

    if include_external:
        q_parts = [p for p in (eff_era if eff_era != "all" else "", language, genre, artist, "classic songs") if p]
        q_str = " ".join(str(x).strip() for x in q_parts if str(x).strip())
        ext_items = _query_external_providers(q_str, limit=capped_limit, router=router, registry=registry)
        for ext in ext_items:
            ext.setdefault("is_classic", True)
            if eff_era != "all":
                ext.setdefault("era", eff_era)
            if language and not ext.get("language"):
                ext["language"] = language
            if region and not ext.get("region"):
                ext["region"] = region
            raw_pool.append(ext)

    # Filter before normalization while preserving era/region/release_year metadata
    meta_by_id: Dict[str, Dict[str, Any]] = {}
    filtered_raw: List[Dict[str, Any]] = []
    for item in raw_pool:
        item_era = str(item.get("era") or "").strip().lower()
        if eff_era != "all" and item_era != eff_era:
            continue

        item_reg = str(item.get("region") or "").strip().lower()
        if reg_filter:
            if reg_filter == "india" and item_reg not in {"india", "indian", "indian_regional"}:
                continue
            if reg_filter != "india" and reg_filter not in item_reg:
                continue

        item_lang = str(item.get("language") or "").strip().lower()
        if lang_filter and lang_filter != item_lang:
            continue

        item_genre_blob = f"{item.get('genre', '')} {item.get('subgenre', '')}".lower()
        if genre_filter and genre_filter not in item_genre_blob:
            continue

        item_artist = str(item.get("artist_name") or item.get("artist") or "").strip().lower()
        if artist_filter and artist_filter not in item_artist:
            continue

        tid = str(item.get("track_id") or "").strip()
        if tid:
            meta_by_id[tid] = {
                "era": item.get("era"),
                "release_year": item.get("release_year"),
                "region": item.get("region"),
                "popularity": item.get("popularity"),
                "is_classic": True,
                "song_category": item.get("song_category") or "classic_vocal_song",
            }
        filtered_raw.append(item)

    normalized = normalize_candidates(filtered_raw)
    for tr in normalized:
        extra = meta_by_id.get(str(tr.get("track_id") or ""))
        if extra:
            tr.update(extra)

    scored = score_musical_relevance(
        normalized,
        profile_dims,
        genres=[genre_filter] if genre_filter else (),
        vocal_preference="vocal",
    )
    policy_ranked = apply_default_ranking_policy(
        scored,
        song_type_preference="vocal",
        allow_beats_and_backing=False,
        mode="classics",
    )
    diverse = _apply_artist_cooldown(
        select_diverse_candidates(
            policy_ranked,
            limit=capped_limit,
            vocal_preference="vocal",
            max_per_artist=2,
        )
    )

    return {
        "mode": "classics",
        "era": eff_era,
        "filters": {
            "region": region,
            "language": language,
            "genre": genre,
            "artist": artist,
            "era": eff_era,
        },
        "tracks": diverse,
        "track_count": len(diverse),
        "shortfall": len(diverse) < capped_limit,
    }


# ── M11.5 Personalized Compatible Artists, Hidden Gems & For-You Blending ──

def _build_artist_dims(
    *,
    energy: float = 0.55,
    emotional_valence: float = 0.55,
    acoustic_vs_electronic: float = 0.50,
    vocal_vs_instrumental: float = 0.85,
    rhythmic_complexity: float = 0.55,
    melodic_complexity: float = 0.65,
    tempo_preference: float = 0.55,
    lyrical_importance: float = 0.65,
    cultural_openness: float = 0.55,
    novelty_tolerance: float = 0.50,
    atmospheric_preference: float = 0.55,
    production_density: float = 0.55,
) -> Dict[str, float]:
    dims = {d: 0.5 for d in DIMENSION_NAMES}
    dims.update({
        "energy": energy,
        "emotional_valence": emotional_valence,
        "acoustic_vs_electronic": acoustic_vs_electronic,
        "vocal_vs_instrumental": vocal_vs_instrumental,
        "rhythmic_complexity": rhythmic_complexity,
        "melodic_complexity": melodic_complexity,
        "tempo_preference": tempo_preference,
        "lyrical_importance": lyrical_importance,
        "cultural_openness": cultural_openness,
        "novelty_tolerance": novelty_tolerance,
        "atmospheric_preference": atmospheric_preference,
        "production_density": production_density,
    })
    return dims


_FAMOUS_ARTIST_PROFILES: Tuple[Dict[str, Any], ...] = (
    # Hindi / Bollywood / Indian Indie
    {
        "artist": "Arijit Singh",
        "languages": ("hindi",),
        "genres": ("bollywood", "romantic", "acoustic", "pop"),
        "dims": _build_artist_dims(energy=0.42, emotional_valence=0.40, acoustic_vs_electronic=0.22, melodic_complexity=0.78, tempo_preference=0.40, lyrical_importance=0.86, cultural_openness=0.75, atmospheric_preference=0.68, production_density=0.40),
    },
    {
        "artist": "A. R. Rahman",
        "languages": ("hindi", "tamil", "telugu"),
        "genres": ("bollywood", "soundtrack", "world", "electronic", "sufi"),
        "dims": _build_artist_dims(energy=0.62, emotional_valence=0.58, acoustic_vs_electronic=0.48, melodic_complexity=0.88, rhythmic_complexity=0.74, cultural_openness=0.90, atmospheric_preference=0.78, production_density=0.72),
    },
    {
        "artist": "Shreya Ghoshal",
        "languages": ("hindi", "bengali", "tamil"),
        "genres": ("bollywood", "romantic", "classical", "melodic"),
        "dims": _build_artist_dims(energy=0.40, emotional_valence=0.52, acoustic_vs_electronic=0.20, melodic_complexity=0.86, tempo_preference=0.38, lyrical_importance=0.84, cultural_openness=0.78, production_density=0.38),
    },
    {
        "artist": "Prateek Kuhad",
        "languages": ("hindi", "english"),
        "genres": ("indie", "acoustic", "folk", "singer-songwriter"),
        "dims": _build_artist_dims(energy=0.32, emotional_valence=0.42, acoustic_vs_electronic=0.14, melodic_complexity=0.68, tempo_preference=0.34, lyrical_importance=0.88, novelty_tolerance=0.60, atmospheric_preference=0.72, production_density=0.24),
    },
    {
        "artist": "The Local Train",
        "languages": ("hindi",),
        "genres": ("indie rock", "rock", "alternative", "hindi rock"),
        "dims": _build_artist_dims(energy=0.74, emotional_valence=0.48, acoustic_vs_electronic=0.32, melodic_complexity=0.70, tempo_preference=0.66, lyrical_importance=0.80, cultural_openness=0.70, production_density=0.62),
    },
    # Regional Indian (Punjabi / Tamil / Telugu)
    {
        "artist": "Diljit Dosanjh",
        "languages": ("punjabi", "hindi"),
        "genres": ("punjabi", "pop", "bhangra", "hip-hop", "dance"),
        "dims": _build_artist_dims(energy=0.84, emotional_valence=0.80, acoustic_vs_electronic=0.64, rhythmic_complexity=0.72, tempo_preference=0.78, cultural_openness=0.78, production_density=0.72),
    },
    {
        "artist": "AP Dhillon",
        "languages": ("punjabi", "hindi"),
        "genres": ("punjabi", "synth-pop", "hip-hop", "r&b"),
        "dims": _build_artist_dims(energy=0.72, emotional_valence=0.52, acoustic_vs_electronic=0.76, tempo_preference=0.68, atmospheric_preference=0.68, novelty_tolerance=0.64, production_density=0.66),
    },
    {
        "artist": "Anirudh Ravichander",
        "languages": ("tamil", "telugu", "hindi"),
        "genres": ("kollywood", "electronic", "pop", "dance"),
        "dims": _build_artist_dims(energy=0.88, emotional_valence=0.74, acoustic_vs_electronic=0.74, rhythmic_complexity=0.78, tempo_preference=0.82, cultural_openness=0.84, production_density=0.80),
    },
    # Electronic / Synth-Pop / Dance
    {
        "artist": "Daft Punk",
        "languages": ("english",),
        "genres": ("electronic", "house", "synth-pop", "dance"),
        "dims": _build_artist_dims(energy=0.84, emotional_valence=0.66, acoustic_vs_electronic=0.92, vocal_vs_instrumental=0.58, rhythmic_complexity=0.76, tempo_preference=0.80, novelty_tolerance=0.72, atmospheric_preference=0.64, production_density=0.82),
    },
    {
        "artist": "Fred again..",
        "languages": ("english",),
        "genres": ("electronic", "house", "uk garage", "indie electronic"),
        "dims": _build_artist_dims(energy=0.82, emotional_valence=0.56, acoustic_vs_electronic=0.88, rhythmic_complexity=0.78, tempo_preference=0.78, novelty_tolerance=0.80, atmospheric_preference=0.76, production_density=0.76),
    },
    {
        "artist": "Disclosure",
        "languages": ("english",),
        "genres": ("electronic", "house", "dance", "pop"),
        "dims": _build_artist_dims(energy=0.82, emotional_valence=0.70, acoustic_vs_electronic=0.88, rhythmic_complexity=0.76, tempo_preference=0.78, novelty_tolerance=0.66, production_density=0.76),
    },
    {
        "artist": "ODESZA",
        "languages": ("english",),
        "genres": ("electronic", "indie electronic", "chillwave", "ambient"),
        "dims": _build_artist_dims(energy=0.72, emotional_valence=0.62, acoustic_vs_electronic=0.84, vocal_vs_instrumental=0.55, atmospheric_preference=0.88, novelty_tolerance=0.72, production_density=0.78),
    },
    # Indie / Alternative / Acoustic
    {
        "artist": "Tame Impala",
        "languages": ("english",),
        "genres": ("indie", "psychedelic", "electronic", "alternative"),
        "dims": _build_artist_dims(energy=0.70, emotional_valence=0.54, acoustic_vs_electronic=0.70, melodic_complexity=0.74, rhythmic_complexity=0.68, novelty_tolerance=0.82, atmospheric_preference=0.84, production_density=0.76),
    },
    {
        "artist": "Phoebe Bridgers",
        "languages": ("english",),
        "genres": ("indie", "folk", "acoustic", "singer-songwriter"),
        "dims": _build_artist_dims(energy=0.28, emotional_valence=0.26, acoustic_vs_electronic=0.18, melodic_complexity=0.70, tempo_preference=0.32, lyrical_importance=0.92, novelty_tolerance=0.68, atmospheric_preference=0.82, production_density=0.28),
    },
    {
        "artist": "Arctic Monkeys",
        "languages": ("english",),
        "genres": ("indie rock", "rock", "alternative"),
        "dims": _build_artist_dims(energy=0.76, emotional_valence=0.52, acoustic_vs_electronic=0.32, rhythmic_complexity=0.70, tempo_preference=0.72, lyrical_importance=0.78, novelty_tolerance=0.64, production_density=0.62),
    },
    {
        "artist": "Bon Iver",
        "languages": ("english",),
        "genres": ("indie", "folk", "ambient", "acoustic"),
        "dims": _build_artist_dims(energy=0.34, emotional_valence=0.38, acoustic_vs_electronic=0.34, melodic_complexity=0.76, lyrical_importance=0.82, novelty_tolerance=0.84, atmospheric_preference=0.90, production_density=0.44),
    },
    # Classic Rock
    {
        "artist": "Queen",
        "languages": ("english",),
        "genres": ("classic rock", "rock", "pop rock"),
        "dims": _build_artist_dims(energy=0.78, emotional_valence=0.62, acoustic_vs_electronic=0.32, melodic_complexity=0.88, lyrical_importance=0.78, production_density=0.74),
    },
    {
        "artist": "Fleetwood Mac",
        "languages": ("english",),
        "genres": ("classic rock", "soft rock", "folk rock"),
        "dims": _build_artist_dims(energy=0.52, emotional_valence=0.58, acoustic_vs_electronic=0.26, melodic_complexity=0.74, lyrical_importance=0.80, atmospheric_preference=0.66, production_density=0.50),
    },
    {
        "artist": "Pink Floyd",
        "languages": ("english",),
        "genres": ("classic rock", "progressive rock", "psychedelic"),
        "dims": _build_artist_dims(energy=0.48, emotional_valence=0.36, acoustic_vs_electronic=0.46, melodic_complexity=0.84, novelty_tolerance=0.82, atmospheric_preference=0.92, production_density=0.70),
    },
    # International Pop / R&B / Hip-Hop
    {
        "artist": "The Weeknd",
        "languages": ("english",),
        "genres": ("pop", "r&b", "synth-pop"),
        "dims": _build_artist_dims(energy=0.72, emotional_valence=0.46, acoustic_vs_electronic=0.76, tempo_preference=0.68, atmospheric_preference=0.74, production_density=0.72),
    },
    {
        "artist": "Dua Lipa",
        "languages": ("english",),
        "genres": ("pop", "dance", "disco", "electronic"),
        "dims": _build_artist_dims(energy=0.84, emotional_valence=0.78, acoustic_vs_electronic=0.74, tempo_preference=0.78, production_density=0.72),
    },
    {
        "artist": "Billie Eilish",
        "languages": ("english",),
        "genres": ("pop", "indie pop", "alternative", "electronic"),
        "dims": _build_artist_dims(energy=0.38, emotional_valence=0.32, acoustic_vs_electronic=0.62, lyrical_importance=0.84, novelty_tolerance=0.74, atmospheric_preference=0.82, production_density=0.44),
    },
    {
        "artist": "Taylor Swift",
        "languages": ("english",),
        "genres": ("pop", "singer-songwriter", "acoustic", "indie pop"),
        "dims": _build_artist_dims(energy=0.58, emotional_valence=0.62, acoustic_vs_electronic=0.40, melodic_complexity=0.72, lyrical_importance=0.90, production_density=0.54),
    },
    {
        "artist": "Kendrick Lamar",
        "languages": ("english",),
        "genres": ("hip-hop", "rap", "jazz rap"),
        "dims": _build_artist_dims(energy=0.78, emotional_valence=0.44, acoustic_vs_electronic=0.56, rhythmic_complexity=0.88, lyrical_importance=0.94, novelty_tolerance=0.76, production_density=0.68),
    },
)


def _extract_profile_16d_vector(profile_dims: Optional[Mapping[str, Any]]) -> Dict[str, float]:
    """Normalize flat or nested `{dim: {'value': x}}` SonicDNA 16D dicts."""
    if not isinstance(profile_dims, Mapping) or not profile_dims:
        return {d: 0.5 for d in DIMENSION_NAMES}
    raw = profile_dims.get("dimensions") if isinstance(profile_dims.get("dimensions"), Mapping) else profile_dims
    vec: Dict[str, float] = {}
    for d in DIMENSION_NAMES:
        val = raw.get(d, 0.5)
        if isinstance(val, Mapping):
            val = val.get("value", 0.5)
        vec[d] = _clamp01(val, 0.5)
    return vec


def _sonicdna_16d_similarity(vec_a: Mapping[str, float], vec_b: Mapping[str, float]) -> float:
    """Compute bounded [0, 1] similarity between two 16D SonicDNA vectors."""
    if not vec_a or not vec_b:
        return 0.5
    total_diff = 0.0
    for d in DIMENSION_NAMES:
        total_diff += abs(_clamp01(vec_a.get(d, 0.5)) - _clamp01(vec_b.get(d, 0.5)))
    return max(0.0, min(1.0, 1.0 - (total_diff / max(1, len(DIMENSION_NAMES)))))


def select_compatible_famous_artists(
    profile_dims: Optional[Mapping[str, Any]],
    *,
    preferred_genres: Optional[Sequence[str]] = None,
    preferred_languages: Optional[Sequence[str]] = None,
    seed_artists: Optional[Sequence[str]] = None,
    limit: int = 6,
) -> List[str]:
    """
    Map a user's SonicDNA 16D test results plus language/genre affinity to
    recognizable famous artists across international, Hindi, regional Indian,
    electronic, classic rock, and indie catalogs.
    """
    capped_limit = max(1, min(20, int(limit or 6)))
    user_vec = _extract_profile_16d_vector(profile_dims)

    pref_langs = {
        str(x).strip().lower()
        for x in (preferred_languages or ())
        if str(x).strip() and str(x).strip().lower() not in {"unspecified", "any", "all"}
    }
    pref_genres = {
        str(x).strip().lower()
        for x in (preferred_genres or ())
        if str(x).strip()
    }
    seed_list = [str(x).strip() for x in (seed_artists or ()) if str(x).strip()]
    seed_low = {s.lower() for s in seed_list}

    elec_bias = user_vec.get("acoustic_vs_electronic", 0.5)
    energy_bias = user_vec.get("energy", 0.5)
    cultural_open = user_vec.get("cultural_openness", 0.5)
    lang_pref = user_vec.get("language_preference", 0.5)

    scored_artists: List[Tuple[float, str]] = []
    for entry in _FAMOUS_ARTIST_PROFILES:
        artist_name = str(entry["artist"])
        art_langs = set(entry["languages"])
        art_genres = set(entry["genres"])
        sim = _sonicdna_16d_similarity(user_vec, entry["dims"])

        lang_adj = 0.0
        if pref_langs:
            if art_langs & pref_langs:
                lang_adj = 0.34
            elif "english" in art_langs and cultural_open >= 0.65:
                lang_adj = 0.02
            else:
                lang_adj = -0.18
        else:
            if lang_pref >= 0.68 and ("hindi" in art_langs or "punjabi" in art_langs or "tamil" in art_langs):
                lang_adj = 0.10
            elif lang_pref <= 0.32 and "english" in art_langs:
                lang_adj = 0.08

        genre_adj = 0.0
        if pref_genres:
            overlap = sum(1 for pg in pref_genres if any(pg in ag or ag in pg for ag in art_genres))
            genre_adj = 0.24 if overlap > 0 else -0.06
        else:
            if elec_bias >= 0.68 and ({"electronic", "house", "synth-pop", "dance"} & art_genres):
                genre_adj += 0.12
            elif elec_bias <= 0.34 and ({"acoustic", "folk", "romantic", "singer-songwriter"} & art_genres):
                genre_adj += 0.12
            if energy_bias <= 0.38 and ({"indie", "acoustic", "romantic", "folk"} & art_genres):
                genre_adj += 0.08

        seed_adj = 0.28 if artist_name.lower() in seed_low else 0.0
        total = sim + lang_adj + genre_adj + seed_adj
        scored_artists.append((total, artist_name))

    scored_artists.sort(key=lambda pair: (-pair[0], pair[1]))

    selected: List[str] = []
    seen_low: set[str] = set()
    for s in seed_list:
        if s.lower() not in seen_low:
            selected.append(s)
            seen_low.add(s.lower())
    for _, name in scored_artists:
        if len(selected) >= capped_limit:
            break
        if name.lower() not in seen_low:
            selected.append(name)
            seen_low.add(name.lower())
    return selected[:capped_limit]


def score_hidden_gem_candidate(
    track: Mapping[str, Any],
    profile_dims: Optional[Mapping[str, Any]],
) -> float:
    """
    Score a candidate track [0.0, 1.0] as a personalized hidden gem:
      - High 16D SonicDNA compatibility
      - Moderate/lower popularity or indie/regional provenance
      - Non-beat real-song classification
    """
    if not isinstance(track, Mapping):
        return 0.0

    cat = _classify_song_category(track)
    if cat in _EXCLUDED_BY_DEFAULT_CATEGORIES:
        return 0.0

    vocal_status = str(track.get("vocal_status") or "unknown").strip().lower()
    if vocal_status == "instrumental":
        vocal_factor = 0.25
    elif vocal_status in {"vocal", "mixed"}:
        vocal_factor = 1.0
    elif vocal_status == "minimal_vocal":
        vocal_factor = 0.55
    else:
        vocal_factor = 0.65

    user_vec = _extract_profile_16d_vector(profile_dims)
    raw_dims = track.get("dimensions_16d") or track.get("dimensions")
    if isinstance(raw_dims, Mapping) and raw_dims:
        track_vec = _extract_profile_16d_vector(raw_dims)
    else:
        feats = dict(track.get("audio_features") or track.get("track_features") or {})
        if "energy" not in feats and track.get("energy") is not None:
            feats["energy"] = track.get("energy")
        if "valence" not in feats and track.get("valence") is not None:
            feats["valence"] = track.get("valence")
        if "tempo" not in feats and track.get("tempo_bpm") is not None:
            feats["tempo"] = track.get("tempo_bpm")
        track_vec = normalize_track_features_to_16d(feats)

    sim_16d = _sonicdna_16d_similarity(user_vec, track_vec)

    raw_pop = track.get("popularity_score") if track.get("popularity_score") is not None else track.get("popularity")
    pop_tier = str(track.get("popularity_tier") or "").strip().lower()
    if raw_pop is not None:
        try:
            pop_val = float(raw_pop)
            if pop_val <= 1.0:
                pop_val *= 100.0
        except (TypeError, ValueError):
            pop_val = 45.0
        if 15.0 <= pop_val <= 68.0:
            obscurity_score = 0.92
        elif pop_val < 15.0:
            obscurity_score = 0.78
        elif pop_val <= 82.0:
            obscurity_score = 0.55
        else:
            obscurity_score = 0.25
    elif pop_tier in {"hidden_gem", "indie", "emerging", "underground"}:
        obscurity_score = 0.95
    elif pop_tier in {"mid_tier", "regional"}:
        obscurity_score = 0.80
    elif pop_tier in {"mainstream", "mega_hit"}:
        obscurity_score = 0.25
    else:
        obscurity_score = 0.70

    provider_id = str(track.get("provider_id") or track.get("provider") or track.get("source_id") or "").strip().lower()
    provenance = str(track.get("provenance") or "").strip().lower()
    is_indie_prov = (
        provider_id in {"jamendo", "local_catalog", "archive_org", "bandcamp", "hidden_gems"}
        or "indie" in provenance
        or "cc" in provenance
        or cat == "independent_vocal_song"
    )
    prov_bonus = 0.92 if is_indie_prov else 0.55

    raw_score = (0.50 * sim_16d + 0.30 * obscurity_score + 0.20 * prov_bonus) * vocal_factor
    return round(max(0.0, min(1.0, raw_score)), 4)


def _derive_seed_centroid(seed_tracks: Sequence[Mapping[str, Any]]) -> Dict[str, float]:
    if not seed_tracks:
        return {d: 0.5 for d in DIMENSION_NAMES}
    acc = {d: 0.0 for d in DIMENSION_NAMES}
    count = 0
    for st in seed_tracks:
        raw_dims = st.get("dimensions_16d") or st.get("dimensions")
        if isinstance(raw_dims, Mapping) and raw_dims:
            dims = {d: _clamp01(raw_dims.get(d, 0.5)) for d in DIMENSION_NAMES}
        else:
            dims = normalize_track_features_to_16d(st.get("audio_features") or st.get("track_features") or st)
        for d in DIMENSION_NAMES:
            acc[d] += dims[d]
        count += 1
    return {d: round(acc[d] / max(1, count), 4) for d in DIMENSION_NAMES}


def generate_discovery_feed(
    *,
    mode: str = "for_you",
    user_id: Optional[str] = None,
    profile_dims: Optional[Mapping[str, Any]] = None,
    seed_tracks: Sequence[Mapping[str, Any]] = (),
    seed_artists: Optional[Sequence[str]] = None,
    preferred_genres: Optional[Sequence[str]] = None,
    preferred_languages: Optional[Sequence[str]] = None,
    region: Optional[str] = None,
    language: Optional[str] = None,
    genre: Optional[str] = None,
    era: Optional[str] = "all",
    limit: int = 12,
    include_external: bool = True,
    allow_beats_and_backing: bool = False,
    allow_multilingual: bool = False,
    allow_instrumental: bool = True,
    router: Optional[Any] = None,
    registry: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Generate one of 6 distinct discovery feed modes (`for_you`, `trending`,
    `classics`, `similar`, `instrumentals`, `independent`).
    Each mode uses a genuinely distinct candidate-generation pipeline.
    """
    eff_mode = str(mode or "for_you").strip().lower()
    if eff_mode not in FEED_MODES:
        raise ValueError(f"Unsupported feed mode '{mode}'. Expected one of {FEED_MODES}")

    capped_limit = max(1, min(50, int(limit or 12)))

    if eff_mode == "classics":
        return discover_classic_tracks(
            region=region,
            language=language,
            genre=genre,
            era=era,
            profile_dims=profile_dims,
            limit=capped_limit,
            include_external=include_external,
            router=router,
            registry=registry,
        )

    fb_adjustments = get_user_feedback_adjustments(user_id) if user_id else None
    loaded_catalog = load_real_catalog(include_invalid=False, include_extended=True)
    local_tracks = list(loaded_catalog.get("tracks") or [])
    raw_candidates: List[Dict[str, Any]] = []
    eff_song_pref = "vocal"
    eff_vocal_pref = "vocal"
    compatible_artists: List[str] = []

    if eff_mode == "for_you":
        eff_genres = list(preferred_genres or ()) or ([genre] if genre else [])
        eff_langs = list(preferred_languages or ()) or ([language] if language else [])
        compatible_artists = select_compatible_famous_artists(
            profile_dims,
            preferred_genres=eff_genres,
            preferred_languages=eff_langs,
            seed_artists=seed_artists,
            limit=6,
        )

        # (a) Latest Releases of Famous/Compatible Artists
        latest_fn = None
        hidden_gems_fn = None
        try:
            import music_providers

            latest_fn = getattr(music_providers, "get_latest_tracks_by_artists", None)
            hidden_gems_fn = getattr(music_providers, "discover_hidden_gems_candidates", None)
        except Exception:
            latest_fn = None
            hidden_gems_fn = None

        latest_added = 0
        if include_external and callable(latest_fn) and compatible_artists:
            try:
                try:
                    l_res = latest_fn(compatible_artists, limit=max(6, capped_limit // 2))
                except TypeError:
                    l_res = latest_fn(artists=compatible_artists, limit=max(6, capped_limit // 2))
                l_items = (l_res.get("tracks") if isinstance(l_res, Mapping) else getattr(l_res, "tracks", None)) or (
                    l_res if isinstance(l_res, (list, tuple)) else ()
                )
                for item in l_items:
                    coerced = _coerce_provider_dict(item)
                    if coerced is not None:
                        coerced["discovery_bucket"] = "latest_release"
                        reasons = list(coerced.get("personalization_reasons") or ())
                        art = str(coerced.get("artist_name") or "compatible artist")
                        if not reasons:
                            reasons = [f"Latest release from {art}", "Matches your SonicDNA taste profile"]
                        coerced["personalization_reasons"] = reasons
                        raw_candidates.append(coerced)
                        latest_added += 1
            except (RuntimeError, ValueError, OSError, LookupError):
                pass

        if include_external and latest_added == 0 and compatible_artists:
            for art in compatible_artists[:3]:
                ext_latest = _query_external_providers(
                    f"{art} latest song",
                    limit=3,
                    router=router,
                    registry=registry,
                )
                for item in ext_latest:
                    item["discovery_bucket"] = "latest_release"
                    item["personalization_reasons"] = [
                        f"Latest release from {item.get('artist_name') or art}",
                        "Matches your SonicDNA taste profile",
                    ]
                    raw_candidates.append(item)

        # (b) Hidden Gems (provider hidden gems + compatible vocal local_catalog / jamendo indie)
        if include_external and callable(hidden_gems_fn):
            try:
                hg_query = " ".join(
                    str(x).strip()
                    for x in (eff_genres[:2] + [language or "", "indie hidden gems"])
                    if str(x).strip()
                )
                try:
                    hg_res = hidden_gems_fn(
                        hg_query,
                        region=region or "IN",
                        limit=max(6, capped_limit // 2),
                        genres=eff_genres,
                        language=language,
                        profile_dims=profile_dims,
                    )
                except TypeError:
                    hg_res = hidden_gems_fn(hg_query, limit=max(6, capped_limit // 2))
                hg_items = (hg_res.get("tracks") if isinstance(hg_res, Mapping) else getattr(hg_res, "tracks", None)) or (
                    hg_res if isinstance(hg_res, (list, tuple)) else ()
                )
                for item in hg_items:
                    coerced = _coerce_provider_dict(item)
                    if coerced is not None:
                        coerced["discovery_bucket"] = "hidden_gem"
                        coerced["hidden_gem_score"] = score_hidden_gem_candidate(coerced, profile_dims)
                        reasons = list(coerced.get("personalization_reasons") or ())
                        if not reasons:
                            reasons = ["Hidden gem aligned with your SonicDNA profile"]
                        coerced["personalization_reasons"] = reasons
                        raw_candidates.append(coerced)
            except (RuntimeError, ValueError, OSError, LookupError):
                pass

        gem_local_pool: List[Tuple[float, Dict[str, Any]]] = []
        for tr in local_tracks:
            if str(tr.get("vocal_status") or "").lower() in {"vocal", "mixed"}:
                row = dict(tr)
                row.setdefault("provider_id", "local_catalog")
                row.setdefault("source_id", "local_catalog")
                row.setdefault("song_category", "independent_vocal_song")
                g_score = score_hidden_gem_candidate(row, profile_dims)
                row["hidden_gem_score"] = g_score
                row["discovery_bucket"] = "hidden_gem"
                row["personalization_reasons"] = [
                    "Hidden gem aligned with your SonicDNA profile",
                    f"Independent {row.get('genre') or 'vocal'} discovery",
                ]
                gem_local_pool.append((g_score, row))
        gem_local_pool.sort(key=lambda pair: -pair[0])
        for _, g_row in gem_local_pool[:max(6, capped_limit // 2)]:
            raw_candidates.append(g_row)

        # (c) Core SonicDNA Compatible Vocal Songs
        if include_external:
            q_bits = [p for p in (genre, language, region, "vocal songs") if p]
            for item in _query_external_providers(
                " ".join(str(x) for x in q_bits),
                limit=max(capped_limit, 12),
                router=router,
                registry=registry,
            ):
                item.setdefault("discovery_bucket", "core_match")
                if not item.get("personalization_reasons"):
                    item["personalization_reasons"] = ["Core SonicDNA vocal match"]
                raw_candidates.append(item)
        for entry in _CURATED_CLASSIC_CATALOG:
            row = dict(entry)
            row.setdefault("provider_id", "curated_classics")
            row.setdefault("source_id", "curated_classics")
            row.setdefault("playback_mode", "external_handoff")
            row.setdefault("availability_state", "metadata_only")
            row.setdefault("playable", False)
            row["discovery_bucket"] = "core_match"
            row["personalization_reasons"] = ["Core SonicDNA vocal match"]
            raw_candidates.append(row)
        for _, g_row in gem_local_pool[max(6, capped_limit // 2):]:
            c_row = dict(g_row)
            c_row["discovery_bucket"] = "core_match"
            c_row["personalization_reasons"] = ["Core SonicDNA vocal match"]
            raw_candidates.append(c_row)

    elif eff_mode == "trending":
        # Trending / popular songs via get_trending_tracks (Workstream A) or trending queries
        trending_fn = None
        try:
            import music_providers

            trending_fn = getattr(music_providers, "get_trending_tracks", None)
        except Exception:
            trending_fn = None

        if include_external and callable(trending_fn):
            try:
                t_res = trending_fn(region=region or "IN", limit=max(capped_limit, 12))
                for item in (t_res.get("tracks") if isinstance(t_res, Mapping) else t_res) or ():
                    coerced = _coerce_provider_dict(item)
                    if coerced is not None:
                        if language and coerced.get("language") and str(coerced.get("language")).strip().lower() not in {"unknown", str(language).strip().lower()}:
                            continue
                        coerced.setdefault("popularity", 85)
                        raw_candidates.append(coerced)
            except (RuntimeError, ValueError, OSError, LookupError):
                pass

        if include_external and not raw_candidates:
            q_bits = [p for p in ("top trending", language, genre, "hit songs") if p]
            ext_t = _query_external_providers(
                " ".join(str(x) for x in q_bits),
                limit=max(capped_limit, 12),
                router=router,
                registry=registry,
            )
            for item in ext_t:
                item.setdefault("popularity", 80)
                raw_candidates.append(item)

        # Fallback / supplement with high-popularity vocal tracks (distinct from independent/instrumental)
        for entry in _CURATED_CLASSIC_CATALOG:
            if int(entry.get("popularity") or 0) >= 88:
                row = dict(entry)
                row["song_category"] = "popular_vocal_song"
                row.setdefault("provider_id", "trending_reference")
                row.setdefault("source_id", "trending_reference")
                row.setdefault("playback_mode", "external_handoff")
                row.setdefault("availability_state", "metadata_only")
                row.setdefault("playable", False)
                raw_candidates.append(row)

    elif eff_mode == "similar":
        # Seed-track or SonicDNA nearest-neighbor similarity
        seed_ids = {str(s.get("track_id") or s.get("id") or "").strip().lower() for s in (seed_tracks or ())}
        target_dims = _derive_seed_centroid(seed_tracks) if seed_tracks else profile_dims
        if include_external:
            seed_genres = [str(s.get("genre") or "") for s in (seed_tracks or ()) if s.get("genre")]
            seed_artists = [str(s.get("artist_name") or "") for s in (seed_tracks or ()) if s.get("artist_name")]
            q_parts = [str(x).strip() for x in (seed_artists[:1] + seed_genres[:2] + [genre or ""]) if str(x).strip()]
            q_str = " ".join(q_parts).strip() or "similar vocal songs"
            if seed_artists or seed_genres:
                q_str = f"similar to {' '.join(seed_artists[:1] + seed_genres[:2])}".strip()
            raw_candidates.extend(
                _query_external_providers(q_str, limit=max(capped_limit, 12), router=router, registry=registry)
            )
        for tr in local_tracks:
            tid = str(tr.get("track_id") or tr.get("id") or "").strip().lower()
            if tid and tid in seed_ids:
                continue
            row = dict(tr)
            row.setdefault("provider_id", "local_catalog")
            row.setdefault("source_id", "local_catalog")
            raw_candidates.append(row)
        for entry in _CURATED_CLASSIC_CATALOG:
            tid = str(entry.get("track_id") or "").strip().lower()
            if tid and tid in seed_ids:
                continue
            row = dict(entry)
            row.setdefault("provider_id", "curated_classics")
            row.setdefault("source_id", "curated_classics")
            row.setdefault("playback_mode", "external_handoff")
            row.setdefault("availability_state", "metadata_only")
            row.setdefault("playable", False)
            raw_candidates.append(row)
        profile_dims = target_dims

    elif eff_mode == "instrumentals":
        # Explicit instrumental composition discovery
        eff_song_pref = "instrumental"
        eff_vocal_pref = "instrumental"
        if include_external:
            q_bits = [p for p in (genre, "instrumental music acoustic guitar ambient") if p]
            raw_candidates.extend(
                _query_external_providers(
                    " ".join(str(x) for x in q_bits),
                    limit=max(capped_limit, 12),
                    router=router,
                    registry=registry,
                )
            )
        for tr in local_tracks:
            if str(tr.get("vocal_status") or "").lower() == "instrumental":
                row = dict(tr)
                row.setdefault("provider_id", "local_catalog")
                row.setdefault("source_id", "local_catalog")
                raw_candidates.append(row)

    elif eff_mode == "independent":
        # Independent / Creative Commons / indie-artist vocal discovery
        if include_external:
            raw_candidates.extend(
                _query_external_providers(
                    f"independent indie {genre or ''} vocal".strip(),
                    limit=max(capped_limit, 12),
                    router=router,
                    registry=registry,
                )
            )
        for tr in local_tracks:
            if str(tr.get("vocal_status") or "").lower() in {"vocal", "mixed"}:
                row = dict(tr)
                row["song_category"] = "independent_vocal_song"
                row.setdefault("provider_id", "local_catalog")
                row.setdefault("source_id", "local_catalog")
                raw_candidates.append(row)

    eff_lang_constraint = _resolve_language(region=region, language=language)
    if eff_lang_constraint:
        raw_candidates = [
            c for c in raw_candidates
            if _matches_language_constraint(
                c,
                eff_lang_constraint,
                allow_multilingual=bool(allow_multilingual),
                allow_instrumental=bool(allow_instrumental),
            )[0]
        ]
    elif not allow_instrumental:
        raw_candidates = [
            c for c in raw_candidates
            if not _classify_track_language(c)["is_instrumental"]
        ]
    if genre:
        g_low = str(genre).strip().lower()
        filtered_g = [
            c for c in raw_candidates
            if g_low in f"{c.get('genre', '')} {c.get('subgenre', '')}".lower()
        ]
        if filtered_g:
            raw_candidates = filtered_g

    normalized = normalize_candidates(raw_candidates)
    scored = score_musical_relevance(
        normalized,
        profile_dims,
        genres=[genre] if genre else (),
        vocal_preference=eff_vocal_pref,
        feedback_adjustments=fb_adjustments,
    )
    policy_ranked = apply_default_ranking_policy(
        scored,
        song_type_preference=eff_song_pref,
        allow_beats_and_backing=allow_beats_and_backing,
        mode=eff_mode,
    )
    diverse = select_diverse_candidates(
        policy_ranked,
        limit=capped_limit,
        vocal_preference=eff_vocal_pref,
        max_per_artist=2,
    )
    if eff_mode == "for_you" and len(policy_ranked) > 1:
        # Blend latest_release, hidden_gem, and core_match round-robin so all
        # available personalized buckets appear in `for_you`.
        latest_rows = [t for t in policy_ranked if t.get("discovery_bucket") == "latest_release"]
        gem_rows = sorted(
            [t for t in policy_ranked if t.get("discovery_bucket") == "hidden_gem"],
            key=lambda t: (float(t.get("hidden_gem_score") or 0.0), float(t.get("policy_score") or 0.0)),
            reverse=True,
        )
        core_rows = [
            t for t in policy_ranked
            if t.get("discovery_bucket") not in {"latest_release", "hidden_gem"}
        ]
        bucket_queues = [q for q in (latest_rows, gem_rows, core_rows) if q]
        if len(bucket_queues) > 1:
            blended_fy: List[Dict[str, Any]] = []
            max_q = max(len(q) for q in bucket_queues)
            for idx in range(max_q):
                for q in bucket_queues:
                    if idx < len(q):
                        blended_fy.append(q[idx])
            diverse = select_diverse_candidates(
                blended_fy,
                limit=capped_limit,
                vocal_preference=eff_vocal_pref,
                max_per_artist=2,
            )
    diverse = _apply_artist_cooldown(diverse)

    bucket_dist: Dict[str, int] = {}
    for tr in diverse:
        bk = str(tr.get("discovery_bucket") or "standard")
        bucket_dist[bk] = bucket_dist.get(bk, 0) + 1

    return {
        "mode": eff_mode,
        "tracks": diverse,
        "track_count": len(diverse),
        "shortfall": len(diverse) < capped_limit,
        "song_type_preference": eff_song_pref,
        "bucket_distribution": bucket_dist,
        "compatible_artists": compatible_artists,
    }


# ── M11.6 Unified Music Intelligence Engine ──────────────────────────────────

_ACOUSTIC_SUBSPACE_DIMS: Tuple[str, ...] = (
    "energy",
    "acoustic_vs_electronic",
    "tempo_preference",
    "timbre",
    "production_density",
    "atmospheric_preference",
    "rhythmic_complexity",
)


def _resolve_evolving_profile_dims(
    user_id: Optional[str],
    profile_dims: Optional[Mapping[str, Any]],
) -> Tuple[Dict[str, float], bool]:
    """
    Resolve effective 16D taste dimensions by safely consulting
    `taste_evolution.get_evolving_taste_profile` when available, with clean
    fallback to `profile_dims` or neutral 16D.
    """
    explicit_norm = _normalize_profile_dims_map(profile_dims) if profile_dims else None
    evolving_norm: Optional[Dict[str, float]] = None

    if user_id:
        try:
            import taste_evolution

            evo_fn = getattr(taste_evolution, "get_evolving_taste_profile", None)
            if callable(evo_fn):
                evo_res = evo_fn(user_id)
                raw_evo = None
                if isinstance(evo_res, Mapping):
                    raw_evo = evo_res.get("dimensions") or evo_res.get("dimensions_16d") or evo_res
                elif evo_res is not None:
                    raw_evo = getattr(evo_res, "dimensions", None) or getattr(evo_res, "dimensions_16d", None)
                if isinstance(raw_evo, Mapping) and raw_evo:
                    evolving_norm = _normalize_profile_dims_map(raw_evo)
        except Exception:
            evolving_norm = None

    if explicit_norm is not None and evolving_norm is not None:
        blended = {
            d: _clamp01(0.70 * explicit_norm.get(d, 0.5) + 0.30 * evolving_norm.get(d, 0.5))
            for d in DIMENSION_NAMES
        }
        return blended, True
    if evolving_norm is not None:
        return evolving_norm, True
    if explicit_norm is not None:
        return explicit_norm, False
    return _normalize_profile_dims_map(None), False


def _compute_track_acoustic_similarity(
    track: Mapping[str, Any],
    reference_features: Optional[Mapping[str, Any]],
    reference_16d: Mapping[str, float],
) -> float:
    """
    Compute acoustic/DSP similarity in [0.0, 1.0] using
    `audio_feature_extractor.compute_acoustic_similarity` when available,
    falling back cleanly to 16D acoustic-subspace similarity.
    """
    track_feats: Dict[str, Any] = {}
    if isinstance(track.get("track_features"), Mapping):
        track_feats.update(track["track_features"])
    dims_16d = track.get("dimensions_16d") if isinstance(track.get("dimensions_16d"), Mapping) else {}
    for k in _ACOUSTIC_SUBSPACE_DIMS:
        if k not in track_feats and k in dims_16d:
            track_feats[k] = dims_16d[k]
    if "bpm" not in track_feats and track.get("tempo_bpm") is not None:
        track_feats["bpm"] = track.get("tempo_bpm")

    if reference_features:
        try:
            import audio_feature_extractor

            sim_fn = getattr(audio_feature_extractor, "compute_acoustic_similarity", None)
            if callable(sim_fn):
                res = sim_fn(track_feats, reference_features)
                if isinstance(res, Mapping):
                    for key in ("similarity", "acoustic_similarity", "score"):
                        if key in res and res[key] is not None:
                            return _clamp01(res[key])
                elif res is not None:
                    return _clamp01(res)
        except Exception:
            pass

    if not dims_16d:
        return 0.5
    diffs = [
        abs(_clamp01(dims_16d.get(d, 0.5)) - _clamp01(reference_16d.get(d, 0.5)))
        for d in _ACOUSTIC_SUBSPACE_DIMS
    ]
    return _clamp01(1.0 - (sum(diffs) / max(1, len(diffs))))


def _build_accurate_personalization_reasons(
    *,
    breakdown: Mapping[str, float],
    existing_reasons: Sequence[Any],
    has_personal_profile: bool,
    eff_mode: str,
    bucket: str,
    eff_mood: Optional[str],
    eff_language: Optional[str],
    eff_exploration: float,
    is_discovery: bool,
    art_low: str,
    compat_artist_lows: Set[str],
    track: Mapping[str, Any],
) -> List[str]:
    """
    Build `personalization_reasons` that strictly reflect active, non-zero
    signals in `intelligence_breakdown` without emitting misleading claims.
    """
    dna_val = float(breakdown.get("sonic_dna_match") or 0.0)
    ac_val = float(breakdown.get("acoustic_similarity") or 0.0)
    fb_val = float(breakdown.get("feedback_affinity") or 0.0)
    nov_val = float(breakdown.get("novelty_balance") or 0.0)
    ctx_val = float(breakdown.get("context_match") or 0.0)

    def _reason_is_supported(text: str) -> bool:
        low = text.lower()
        if any(k in low for k in ("sonicdna", "taste profile", "core sonicdna", "vocal match")):
            return has_personal_profile and dna_val >= 0.45
        if any(k in low for k in ("acoustic", "dsp", "texture")):
            return ac_val >= 0.65
        if any(k in low for k in ("feedback", "liked")):
            return fb_val > 0.52
        if any(k in low for k in ("affinity", "affinities")):
            return fb_val > 0.52 or (has_personal_profile and art_low in compat_artist_lows and dna_val >= 0.45)
        if any(k in low for k in ("mood", "context")):
            return bool(eff_mood) and ctx_val >= 0.60
        if any(k in low for k in ("exploration", "novelty")):
            return nov_val >= 0.50 and eff_exploration >= 0.45
        if "language match" in low:
            norm_req = normalize_language(eff_language)
            if not norm_req:
                return False
            t_info = _classify_track_language(track)
            return bool(t_info["language"] == norm_req and not t_info["conflict"] and ctx_val > 0.0)
        return True

    reasons: List[str] = []
    for raw_r in existing_reasons or ():
        rs = str(raw_r).strip()
        if rs and _reason_is_supported(rs):
            reasons.append(rs)

    if has_personal_profile and dna_val >= 0.60:
        if bucket == "hidden_gem":
            reasons.append("Hidden gem aligned with your SonicDNA profile")
        else:
            reasons.append("Aligned with your SonicDNA profile")
    elif bucket == "hidden_gem":
        reasons.append("Hidden gem real-song discovery")

    if bucket == "latest_release":
        reasons.append(f"Latest release from {track.get('artist_name') or 'compatible artist'}")

    if eff_mood and ctx_val >= 0.65:
        reasons.append(f"Fits {eff_mood} mood & context")
    if eff_language:
        norm_eff_lang = normalize_language(eff_language)
        tr_lang_info = _classify_track_language(track)
        if (
            norm_eff_lang
            and tr_lang_info["language"] == norm_eff_lang
            and not tr_lang_info["conflict"]
            and ctx_val > 0.0
        ):
            reasons.append(f"{eff_language} language match")
    if ac_val >= 0.72:
        reasons.append("Strong acoustic/DSP texture match")
    if fb_val > 0.55:
        reasons.append("Boosted by your positive listening feedback")
    if is_discovery and eff_exploration >= 0.5 and nov_val >= 0.50:
        reasons.append("Surfaced for exploration balance")
    elif has_personal_profile and art_low in compat_artist_lows and fb_val > 0.50 and len(reasons) < 3:
        reasons.append("Compatible with your top artist affinities")

    if not reasons:
        mode_fallbacks = {
            "trending": "Trending real-song selection",
            "classics": "Classic era vocal selection",
            "instrumentals": "Instrumental composition discovery",
            "independent": "Independent vocal discovery",
            "similar": "Musically similar real-song selection",
            "for_you": "Curated real-song discovery",
        }
        reasons.append(mode_fallbacks.get(eff_mode, "Curated real-song discovery"))

    seen_r: Set[str] = set()
    clean_reasons: List[str] = []
    for r in reasons:
        rs = str(r).strip()
        if rs and rs.lower() not in seen_r:
            seen_r.add(rs.lower())
            clean_reasons.append(rs)
    return clean_reasons[:4]


class UnifiedMusicIntelligenceEngine:
    """
    M11.6 Unified Music Intelligence Engine consolidating:
    - All 6 discovery modes (`for_you`, `trending`, `classics`, `similar`,
      `instrumentals`, `independent`)
    - Evolving 16D SonicDNA taste + user feedback affinity
    - Acoustic/DSP similarity (`audio_feature_extractor` + 16D fallback)
    - Multi-facet metadata & context matching (mood, situation, instruments,
      language, region, era, seed artists, tempo/energy)
    - Familiar vs. discovery balancing (`exploration_ratio`)
    - Anti-repetition (`exclude_track_ids` + artist cooldown)
    - Real-song-first `apply_default_ranking_policy`
    - Transparent `intelligence_breakdown` and `personalization_reasons`
    """

    SUPPORTED_MODES: Tuple[str, ...] = FEED_MODES

    def recommend(
        self,
        *,
        mode: str = "for_you",
        user_id: Optional[str] = None,
        profile_dims: Optional[Mapping[str, Any]] = None,
        seed_tracks: Sequence[Mapping[str, Any]] = (),
        seed_artists: Optional[Sequence[str]] = None,
        preferred_genres: Optional[Sequence[str]] = None,
        preferred_languages: Optional[Sequence[str]] = None,
        region: Optional[str] = None,
        language: Optional[str] = None,
        genre: Optional[str] = None,
        era: Optional[str] = "all",
        mood: Optional[str] = None,
        vocal_preference: Optional[str] = None,
        energy_target: Optional[float] = None,
        tempo_target: Optional[float] = None,
        facets: Optional[Mapping[str, Any]] = None,
        exploration_ratio: float = 0.35,
        exclude_track_ids: Optional[Sequence[str]] = None,
        disliked_tracks: Optional[Sequence[str]] = None,
        disliked_artists: Optional[Sequence[str]] = None,
        limit: int = 12,
        include_external: bool = True,
        allow_beats_and_backing: bool = False,
        allow_multilingual: bool = False,
        allow_instrumental: bool = True,
        router: Optional[Any] = None,
        registry: Optional[Any] = None,
    ) -> Dict[str, Any]:
        eff_mode = str(mode or "for_you").strip().lower()
        if eff_mode not in self.SUPPORTED_MODES:
            raise ValueError(f"Unsupported mode '{mode}'. Expected one of {self.SUPPORTED_MODES}")

        capped_limit = max(1, min(50, int(limit or 12)))
        eff_exploration = _clamp01(exploration_ratio, 0.35)
        facet_map = dict(facets or {})

        eff_mood = mood or facet_map.get("mood")
        eff_language = _resolve_language(
            region=region,
            language=language or facet_map.get("language"),
        )
        eff_allow_multilingual = bool(allow_multilingual or facet_map.get("allow_multilingual", False))
        eff_allow_instrumental = bool(allow_instrumental if "allow_instrumental" not in facet_map else facet_map.get("allow_instrumental"))
        eff_era = era if (era and str(era).lower() != "all") else (facet_map.get("era") or "all")
        eff_seed_artists = list(seed_artists or ()) or [
            str(a).strip() for a in (facet_map.get("seed_artists") or ()) if str(a).strip()
        ]
        eff_instruments = [
            str(i).strip().lower() for i in (facet_map.get("instruments") or ()) if str(i).strip()
        ]
        eff_situation = str(facet_map.get("situation") or "").strip().lower()
        eff_tempo_pref = str(facet_map.get("tempo_preference") or "").strip().lower()
        eff_energy_pref = str(facet_map.get("energy_preference") or "").strip().lower()

        if energy_target is None and eff_energy_pref:
            energy_target = {"low": 0.28, "medium": 0.55, "high": 0.84}.get(eff_energy_pref)
        if tempo_target is None and eff_tempo_pref:
            tempo_target = {"slow": 76.0, "medium": 108.0, "fast": 138.0}.get(eff_tempo_pref)

        eff_vocal_pref = str(
            vocal_preference
            or facet_map.get("vocal_preference")
            or ("instrumental" if eff_mode == "instrumentals" else "vocal")
        ).strip().lower()
        eff_song_pref = (
            "instrumental"
            if eff_vocal_pref == "instrumental"
            else ("any" if eff_vocal_pref in {"mixed", "both"} else "vocal")
        )

        # 1. Resolve evolving 16D taste + feedback adjustments
        eff_profile_16d, used_evolving_taste = _resolve_evolving_profile_dims(user_id, profile_dims)
        if eff_mode == "similar" and seed_tracks:
            eff_profile_16d = _derive_seed_centroid(seed_tracks)
        fb_adjustments = get_user_feedback_adjustments(user_id) if user_id else {}
        has_personal_profile = bool(
            profile_dims
            or used_evolving_taste
            or seed_tracks
            or preferred_genres
            or preferred_languages
            or eff_seed_artists
        )

        # Reference acoustic features for DSP/acoustic similarity
        ref_features: Optional[Dict[str, Any]] = None
        if seed_tracks:
            first_seed = seed_tracks[0]
            ref_features = dict(first_seed.get("track_features") or first_seed.get("dimensions_16d") or {})
            if "bpm" not in ref_features and first_seed.get("tempo_bpm") is not None:
                ref_features["bpm"] = first_seed.get("tempo_bpm")
        else:
            ref_features = dict(eff_profile_16d)

        # 2. Candidate generation via mode pipeline + optional multi-facet external queries
        fetch_limit = min(50, max(capped_limit * 2, 18))
        base_feed = generate_discovery_feed(
            mode=eff_mode,
            user_id=user_id,
            profile_dims=eff_profile_16d,
            seed_tracks=seed_tracks,
            seed_artists=eff_seed_artists,
            preferred_genres=preferred_genres,
            preferred_languages=preferred_languages,
            region=region,
            language=eff_language,
            genre=genre,
            era=eff_era,
            limit=fetch_limit,
            include_external=include_external,
            allow_beats_and_backing=allow_beats_and_backing,
            allow_multilingual=eff_allow_multilingual,
            allow_instrumental=eff_allow_instrumental,
            router=router,
            registry=registry,
        )
        raw_candidates: List[Dict[str, Any]] = [dict(t) for t in (base_feed.get("tracks") or ())]

        if include_external and facet_map:
            try:
                import music_providers

                q_builder = getattr(music_providers, "build_multi_facet_search_queries", None)
                if callable(q_builder):
                    facet_queries = q_builder(facets=facet_map, max_queries=3)
                    for fq in facet_queries:
                        for ext_item in _query_external_providers(
                            fq,
                            limit=max(6, capped_limit),
                            router=router,
                            registry=registry,
                        ):
                            raw_candidates.append(ext_item)
            except Exception:
                pass

        # 3. Anti-repetition, language constraint & explicit dislike filtering
        exclude_set = {str(x).strip().lower() for x in (exclude_track_ids or ()) if str(x).strip()}
        disliked_t_set = {str(x).strip().lower() for x in (disliked_tracks or ()) if str(x).strip()}
        disliked_a_set = {str(x).strip().lower() for x in (disliked_artists or ()) if str(x).strip()}

        filtered_candidates: List[Dict[str, Any]] = []
        seen_vids: Set[str] = set()
        seen_pairs: Set[Tuple[str, str]] = set()
        for cand in raw_candidates:
            tid = str(cand.get("track_id") or cand.get("id") or "").strip().lower()
            tname = str(cand.get("track_name") or cand.get("name") or "").strip().lower()
            aname = str(cand.get("artist_name") or cand.get("artist") or "").strip().lower()
            if tid and (tid in exclude_set or tid in disliked_t_set):
                continue
            if tname and tname in disliked_t_set:
                continue
            if aname and aname in disliked_a_set:
                continue
            if eff_language:
                lang_ok, _ = _matches_language_constraint(
                    cand,
                    eff_language,
                    allow_multilingual=eff_allow_multilingual,
                    allow_instrumental=eff_allow_instrumental,
                )
                if not lang_ok:
                    continue
            elif not eff_allow_instrumental and _classify_track_language(cand)["is_instrumental"]:
                continue
            vid = _canonical_video_id(cand)
            pair = _norm_title_artist_pair(cand)
            if (vid and vid in seen_vids) or (pair != ("", "") and pair in seen_pairs):
                continue
            if vid:
                seen_vids.add(vid)
            if pair != ("", ""):
                seen_pairs.add(pair)
            filtered_candidates.append(cand)

        # 4. Normalize, score musical relevance, and apply M11.4 real-song-first policy
        normalized = normalize_candidates(filtered_candidates)
        scored = score_musical_relevance(
            normalized,
            eff_profile_16d,
            mood=eff_mood,
            genres=list(preferred_genres or ()) or ([genre] if genre else ()),
            energy_target=energy_target,
            tempo_target=tempo_target,
            vocal_preference=eff_vocal_pref,
            feedback_adjustments=fb_adjustments,
            seen_track_ids=exclude_set,
        )
        policy_ranked = apply_default_ranking_policy(
            scored,
            song_type_preference=eff_song_pref,
            allow_beats_and_backing=allow_beats_and_backing,
            mode=eff_mode,
        )

        # 5. Unified Intelligence Scoring + Transparent Breakdown
        fb_tracks = fb_adjustments.get("track_adjustments") or {}
        fb_artists = fb_adjustments.get("artist_adjustments") or {}
        seed_artist_lows = {a.lower() for a in eff_seed_artists}
        compat_artist_lows = {str(a).strip().lower() for a in (base_feed.get("compatible_artists") or ())}

        w_dna = 0.40 - 0.14 * eff_exploration
        w_novelty = 0.08 + 0.22 * eff_exploration
        w_acoustic = 0.16
        w_context = 0.22
        w_feedback = 0.14

        enriched: List[Dict[str, Any]] = []
        for tr in policy_ranked:
            tid = str(tr.get("track_id") or tr.get("id") or "").strip()
            art_low = str(tr.get("artist_name") or "").strip().lower()

            sonic_dna_match = _clamp01(tr.get("alignment_16d", 0.5))
            acoustic_similarity = _compute_track_acoustic_similarity(tr, ref_features, eff_profile_16d)

            fb_delta = float((fb_tracks.get(tid) or {}).get("score_delta", 0.0))
            art_delta = float(fb_artists.get(art_low, 0.0))
            feedback_affinity = _clamp01(0.5 + fb_delta + art_delta)

            # Determine familiar vs. discovery leaning
            bucket = str(tr.get("discovery_bucket") or "standard").strip().lower()
            cat = str(tr.get("song_category") or "unknown").strip().lower()
            pop_val = float(tr.get("popularity") or tr.get("popularity_score") or 50.0)
            is_familiar_bucket = bucket in {"latest_release", "core_match", "trending", "classic"} or cat in {
                "mainstream_vocal_song",
                "popular_vocal_song",
                "classic_vocal_song",
            }
            is_discovery = (
                bucket == "hidden_gem"
                or cat == "independent_vocal_song"
                or (not is_familiar_bucket and pop_val < 65.0 and art_low not in seed_artist_lows)
            )
            if is_discovery:
                novelty_balance = _clamp01(0.35 + 0.65 * eff_exploration)
            else:
                novelty_balance = _clamp01(0.35 + 0.65 * (1.0 - eff_exploration))

            # Context match across mood, language, era, instruments, situation, artist
            text_blob = " ".join([
                str(tr.get("track_name") or ""),
                str(tr.get("artist_name") or ""),
                str(tr.get("genre") or ""),
                str(tr.get("subgenre") or ""),
                " ".join(str(m) for m in (tr.get("mood_tags") or ())),
                str(tr.get("language") or ""),
                str(tr.get("region") or ""),
            ]).lower()

            ctx_signals: List[float] = [
                _clamp01(0.55 + RecommendationService._compute_mood_fit(tr, RecommendationService._normalize_mood(eff_mood)))
                if eff_mood else 0.70
            ]
            if eff_language and eff_language.lower() != "instrumental":
                tr_lang_info = _classify_track_language(tr)
                tr_lang = tr_lang_info["language"]
                if tr_lang_info["conflict"] and tr_lang != eff_language.lower():
                    ctx_signals.append(0.05)
                elif tr_lang == eff_language.lower():
                    ctx_signals.append(1.0)
                elif tr_lang_info["is_instrumental"]:
                    ctx_signals.append(0.65 if eff_vocal_pref != "vocal" else 0.45)
                elif not tr_lang:
                    ctx_signals.append(0.50)
                else:
                    ctx_signals.append(0.10)
            if eff_era and str(eff_era).lower() != "all":
                tr_era = str(tr.get("era") or "").strip().lower()
                tr_year = tr.get("release_year")
                era_hit = tr_era == str(eff_era).lower()
                if not era_hit and tr_year is not None:
                    try:
                        y = int(tr_year)
                        decade = f"{(y // 10) * 10}s"
                        era_hit = decade == str(eff_era).lower()
                    except (TypeError, ValueError):
                        pass
                ctx_signals.append(1.0 if era_hit else 0.45)
            if eff_instruments:
                inst_hits = sum(1 for inst in eff_instruments if inst in text_blob)
                ctx_signals.append(1.0 if inst_hits > 0 else 0.45)
            if eff_situation:
                sit_words = [w for w in eff_situation.replace("_", " ").split() if len(w) > 2]
                sit_hit = any(w in text_blob for w in sit_words)
                ctx_signals.append(0.95 if sit_hit else 0.55)
            if seed_artist_lows:
                ctx_signals.append(1.0 if any(sa in art_low for sa in seed_artist_lows) else 0.50)

            context_match = _clamp01(sum(ctx_signals) / max(1, len(ctx_signals)))

            source_priority_tier = _is_ytmusic_or_real_candidate(tr)
            source_bonus = 0.08 if source_priority_tier == 3 else (0.04 if source_priority_tier == 2 else (-0.04 if source_priority_tier == 0 else 0.0))

            unified_score = _clamp01(
                w_dna * sonic_dna_match
                + w_acoustic * acoustic_similarity
                + w_feedback * feedback_affinity
                + w_novelty * novelty_balance
                + w_context * context_match
                + 0.08 * float(tr.get("policy_adjustment") or 0.0)
                + source_bonus
            )

            tr["unified_score"] = round(unified_score, 4)
            tr["match_score"] = max(1, min(99, int(round(unified_score * 100))))
            tr["intelligence_breakdown"] = {
                "sonic_dna_match": round(sonic_dna_match, 4),
                "acoustic_similarity": round(acoustic_similarity, 4),
                "feedback_affinity": round(feedback_affinity, 4),
                "novelty_balance": round(novelty_balance, 4),
                "context_match": round(context_match, 4),
            }

            tr["personalization_reasons"] = _build_accurate_personalization_reasons(
                breakdown=tr["intelligence_breakdown"],
                existing_reasons=list(tr.get("personalization_reasons") or ()),
                has_personal_profile=has_personal_profile,
                eff_mode=eff_mode,
                bucket=bucket,
                eff_mood=eff_mood,
                eff_language=eff_language,
                eff_exploration=eff_exploration,
                is_discovery=is_discovery,
                art_low=art_low,
                compat_artist_lows=compat_artist_lows,
                track=tr,
            )
            enriched.append(tr)

        enriched.sort(
            key=lambda t: (
                t.get("unified_score", 0.0),
                t.get("policy_score", 0.0),
                t.get("track_name", ""),
            ),
            reverse=True,
        )

        # 6. Anti-repetition artist cooldown & diverse selection
        max_per_artist = 1 if len(enriched) >= capped_limit + 2 else 2
        selected = _apply_artist_cooldown(
            select_diverse_candidates(
                enriched,
                limit=capped_limit,
                vocal_preference=eff_vocal_pref,
                max_per_artist=max_per_artist,
            )
        )

        bucket_dist: Dict[str, int] = {}
        for tr in selected:
            bk = str(tr.get("discovery_bucket") or "standard")
            bucket_dist[bk] = bucket_dist.get(bk, 0) + 1

        return {
            "mode": eff_mode,
            "tracks": selected,
            "track_count": len(selected),
            "shortfall": len(selected) < capped_limit,
            "exploration_ratio": eff_exploration,
            "used_evolving_taste": used_evolving_taste,
            "song_type_preference": eff_song_pref,
            "bucket_distribution": bucket_dist,
            "compatible_artists": base_feed.get("compatible_artists") or [],
            "facets_applied": facet_map,
        }


_UNIFIED_ENGINE_LOCK = threading.Lock()
_UNIFIED_ENGINE: Optional[UnifiedMusicIntelligenceEngine] = None


def get_unified_intelligence_engine() -> UnifiedMusicIntelligenceEngine:
    """Return the process-wide singleton `UnifiedMusicIntelligenceEngine`."""
    global _UNIFIED_ENGINE
    with _UNIFIED_ENGINE_LOCK:
        if _UNIFIED_ENGINE is None:
            _UNIFIED_ENGINE = UnifiedMusicIntelligenceEngine()
        return _UNIFIED_ENGINE
