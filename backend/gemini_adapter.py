"""
gemini_adapter.py — Clean Google Gemini Provider Adapter & Spotify Boundary.

Provides:
  * Strict Spotify Sanitization Boundary (`assert_no_spotify_data`, `sanitize_ai_payload`)
    ensuring zero Spotify track histories, URIs, user IDs, profiles, or Spotify-derived
    seed tracks ever enter Gemini.
  * Environment-driven configuration (`GEMINI_API_KEY` / `GOOGLE_API_KEY`,
    `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_RETRIES`).
  * Timeout enforcement, 429 / 5xx exponential backoff retries, structured Pydantic
    validation, and deterministic offline fallbacks when no key is configured or calls fail.
  * Privacy-preserving `UsageLogEntry` telemetry (omitting prompts, user text, and API keys).
  * Typed methods for all 5 M6 Gemini capabilities:
      1. explain_sonic_dna
      2. rephrase_question
      3. explain_recommendation
      4. describe_characteristics
      5. generate_discovery_narrative
"""

from __future__ import annotations

import copy
import json
import logging
import os
import random
import re
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Deque, Dict, Iterable, List, Literal, Optional, Tuple, Type, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

ENV_PATH = Path(__file__).parent / ".ENV"
load_dotenv(dotenv_path=ENV_PATH)
for _extra_env in (Path(__file__).parent / ".env", Path(__file__).parent.parent / ".env"):
    if _extra_env.exists():
        load_dotenv(dotenv_path=_extra_env, override=False)

try:
    from google import genai
    from google.genai import types
    _GENAI_AVAILABLE = True
except ImportError:
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]
    _GENAI_AVAILABLE = False

logger = logging.getLogger("sonicdna.gemini_adapter")

TModel = TypeVar("TModel", bound=BaseModel)

# ── Canonical Constants ───────────────────────────────────────────────────────

CANONICAL_MUSICAL_DIMENSIONS: Tuple[str, ...] = (
    "energy",
    "emotional_valence",
    "acoustic_vs_electronic",
    "vocal_vs_instrumental",
    "rhythmic_complexity",
    "melodic_complexity",
    "instrumentation",
    "timbre",
    "production_density",
    "tempo_preference",
    "lyrical_importance",
    "familiarity_preference",
    "cultural_openness",
    "language_preference",
    "novelty_tolerance",
    "atmospheric_preference",
)

ADAPTIVE_QUESTION_DIMENSIONS: Tuple[str, ...] = (
    "emotional_context",
    "movement_danceability",
    "tempo_energy",
    "lyric_vs_instrumental",
    "listening_context",
)

APPROVED_DIMENSIONS: frozenset[str] = frozenset(
    CANONICAL_MUSICAL_DIMENSIONS + ADAPTIVE_QUESTION_DIMENSIONS
)

APPROVED_REPHRASE_TEMPLATES: Dict[str, str] = {
    "gentle_reflection": "When you settle into music for yourself, {prompt_core}",
    "sensory_focus": "Focusing purely on how the sound feels, {prompt_core}",
    "context_framing": "Thinking about your everyday listening moments, {prompt_core}",
    "contrast_probe": "Between subtle texture and bold momentum, {prompt_core}",
    "rhythmic_anchor": "Paying attention to pulse and pacing, {prompt_core}",
}

INDEPENDENT_PROVENANCE_VALUES: frozenset[str] = frozenset({
    "sonicdna_independent_catalog_v1",
    "independent_catalog",
    "sonicdna_assessment",
    "sonicdna_adaptive",
    "sonicdna_profile_v2",
    "internet_archive_verified_cc",
    "jamendo_licensed_cc",
    "sonicdna_real_music_catalog_v1",
    "sonicdna_real_music_catalog_extended_v2",
    "sonicdna_original_catalog_v2",
})

# Keys that are unconditionally forbidden anywhere in an AI payload
_FORBIDDEN_KEY_EXACT: frozenset[str] = frozenset({
    "spotify_uri",
    "spotify_url",
    "spotify_id",
    "spotify_track_id",
    "spotify_tracks",
    "spotify_user_id",
    "spotify_profile",
    "spotify_history",
    "spotify_listening_history",
    "spotify_top_tracks",
    "spotify_recent_tracks",
    "spotify_access_token",
    "spotify_refresh_token",
    "spotify_connection",
    "spotify_data",
    "track_uri",
})

# History/seed collection keys that must never carry Spotify or unprovenanced track histories
_RESTRICTED_COLLECTION_KEYS: frozenset[str] = frozenset({
    "seed_tracks",
    "listening_history",
    "track_history",
    "recent_tracks",
    "top_tracks",
    "imported_tracks",
})

_SPOTIFY_STRING_MARKERS: Tuple[str, ...] = (
    "spotify:track:",
    "spotify:artist:",
    "spotify:album:",
    "spotify:playlist:",
    "spotify:user:",
    "open.spotify.com",
    "api.spotify.com",
    "p.scdn.co",
    "i.scdn.co",
    "spotifycdn.com",
)


# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class UsageLogEntry(BaseModel):
    timestamp: str
    task: str
    model: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    status: str = "ok"


class SonicDnaExplanationResponse(BaseModel):
    summary: str = Field(..., description="Grounded natural-language explanation of the listener's SonicDNA profile")
    dimension_highlights: List[str] = Field(default_factory=list, description="Key musical dimensions reflected in the profile")
    listening_style: str = Field(..., description="Concise listening style framing")
    grounded_traits: List[str] = Field(default_factory=list, description="Dimension keys referenced in the summary")


class RephrasedQuestionResponse(BaseModel):
    question: str = Field(..., description="Rephrased question text")
    hint: str = Field(default="", description="Clarifying hint grounded in the target dimensions")
    template_id: str = Field(..., description="Approved template identifier used for rephrasing")
    target_dimensions: List[str] = Field(..., description="Validated target dimensions")


class RecommendationExplanationResponse(BaseModel):
    reason: str = Field(..., description="Grounded recommendation reason referencing actual track features and rank factors")
    matched_features: List[str] = Field(default_factory=list, description="Feature or factor names referenced")
    fit_summary: str = Field(..., description="One-sentence fit summary")


class CharacteristicsDescriptionResponse(BaseModel):
    overview: str = Field(..., description="Cohesive musical summary of the supplied characteristics")
    characteristic_notes: Dict[str, str] = Field(default_factory=dict, description="Per-characteristic musical descriptions")
    sonic_signature: str = Field(..., description="Short musical signature label")


class DiscoveryNarrativeResponse(BaseModel):
    narrative: str = Field(..., description="User-facing discovery narrative")
    mode: str = Field(..., description="Discovery mode applied")
    region: str = Field(..., description="Cultural region context")
    exploration_theme: str = Field(..., description="Concise thematic subtitle")


class _ConnectivityPingResponse(BaseModel):
    ok: bool = True
    status: str = "ping"


_ALLOWED_NL_MOODS: frozenset[str] = frozenset({
    "calm",
    "energetic",
    "melancholic",
    "happy",
    "focused",
    "romantic",
    "dark",
    "upbeat",
})

_ALLOWED_NL_ACTIVITIES: frozenset[str] = frozenset({
    "workout",
    "studying",
    "sleep",
    "commute",
    "relaxation",
    "deep_focus",
    "party",
})


class NaturalLanguageMusicIntent(BaseModel):
    mood: Optional[Literal["calm", "energetic", "melancholic", "happy", "focused", "romantic", "dark", "upbeat"]] = None
    activity: Optional[Literal["workout", "studying", "sleep", "commute", "relaxation", "deep_focus", "party"]] = None
    discovery_mode: Literal[
        "comfort",
        "adjacent_discovery",
        "cultural_exploration",
        "experimental_discovery",
        "mood_discovery",
    ] = "mood_discovery"
    energy_target: float = Field(0.5, ge=0.0, le=1.0)
    energy_progression: Literal["gradual_build", "cooldown", "peak_wave", "steady"] = "steady"
    vocal_preference: Literal["instrumental", "minimal_vocal", "vocal", "mixed", "any"] = "any"
    familiarity_mode: Literal["familiar", "unfamiliar", "balanced"] = "balanced"
    genres: List[str] = Field(default_factory=list)
    language: Optional[str] = None
    era: Optional[str] = None
    artist: Optional[str] = None
    instruments: List[str] = Field(default_factory=list)
    tempo: Optional[Literal["slow", "medium", "fast"]] = None
    energy: Optional[Literal["low", "medium", "high"]] = None
    allow_multilingual: bool = False
    allow_instrumental: bool = True
    search_queries: List[str] = Field(default_factory=list)
    target_dimensions: Dict[str, float] = Field(default_factory=dict)
    duration_minutes: Optional[int] = None
    max_tracks: Optional[int] = None
    sanitized_focus: str = ""
    prompt_injection_detected: bool = False

    @field_validator("tempo", mode="before")
    @classmethod
    def _norm_tempo(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip().lower()
        if s in {"slow", "downtempo", "ballad"}:
            return "slow"
        if s in {"medium", "mid", "mid-tempo", "moderate"}:
            return "medium"
        if s in {"fast", "uptempo", "up-tempo"}:
            return "fast"
        return None

    @field_validator("energy", mode="before")
    @classmethod
    def _norm_energy(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip().lower()
        if s in {"low", "soft", "gentle", "chill", "mellow"}:
            return "low"
        if s in {"medium", "mid", "moderate", "balanced"}:
            return "medium"
        if s in {"high", "intense", "hype", "energetic"}:
            return "high"
        return None

    @field_validator("instruments", mode="before")
    @classmethod
    def _bound_instruments(cls, v: Any) -> List[str]:
        if not v or not isinstance(v, (list, tuple)):
            return []
        out: List[str] = []
        seen: set[str] = set()
        for item in v:
            inst = str(item or "").strip().lower()
            if inst and inst not in seen:
                seen.add(inst)
                out.append(inst[:48])
            if len(out) >= 6:
                break
        return out

    @field_validator("search_queries", mode="before")
    @classmethod
    def _sanitize_search_queries(cls, v: Any) -> List[str]:
        if not v or not isinstance(v, (list, tuple)):
            return []
        out: List[str] = []
        seen: set[str] = set()
        for item in v:
            q = re.sub(r"\s+", " ", str(item or "").strip())
            if not q:
                continue
            # Never allow URLs or fabricated video/track IDs in search queries
            if re.search(r"(?i)(?:https?://|www\.|youtube\.com|youtu\.be|spotify:|video_?id\s*[:=]|track_?id\s*[:=])", q):
                continue
            norm = q.lower()
            if norm not in seen:
                seen.add(norm)
                out.append(q[:120])
            if len(out) >= 6:
                break
        return out

    @field_validator("vocal_preference", mode="before")
    @classmethod
    def _norm_vocal_preference(cls, v: Any) -> str:
        s = str(v or "any").strip().lower()
        if s in {"both", "mix", "mixed", "blend"}:
            return "mixed"
        if s in {"vocals", "singing", "vocal"}:
            return "vocal"
        if s in {"instrumental", "minimal_vocal", "any"}:
            return s
        return "any"

    @field_validator("energy_target", mode="before")
    @classmethod
    def _clamp_energy_target(cls, v: Any) -> float:
        if v is None:
            return 0.5
        return max(0.0, min(1.0, float(v)))

    @field_validator("genres", mode="before")
    @classmethod
    def _bound_genres(cls, v: Any) -> List[str]:
        if not v:
            return []
        out: List[str] = []
        seen: set[str] = set()
        for item in v:
            g = str(item or "").strip().lower()
            if g and g not in seen:
                seen.add(g)
                out.append(g[:48])
            if len(out) >= 6:
                break
        return out

    @field_validator("target_dimensions")
    @classmethod
    def _validate_target_dimensions(cls, v: Dict[str, float]) -> Dict[str, float]:
        if not v:
            return {}
        canonical_set = set(CANONICAL_MUSICAL_DIMENSIONS)
        cleaned: Dict[str, float] = {}
        for k, raw_val in v.items():
            key = str(k).strip()
            if key not in canonical_set:
                raise ValueError(f"Unknown dimension key rejected: {key}")
            cleaned[key] = max(0.0, min(1.0, float(raw_val)))
        return cleaned


class PlaylistNarrativeResponse(BaseModel):
    title: str = Field(..., description="Grounded playlist title")
    description: str = Field(..., description="Concise grounded playlist description")
    curator_note: str = Field(..., description="Short curator note grounded in selected tracks")
    grounded_track_ids: List[str] = Field(default_factory=list, description="Subset of input eligible track_ids")


# ── Spotify Sanitization Boundary ─────────────────────────────────────────────

def _is_independent_track_dict(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    prov = str(item.get("provenance") or item.get("source") or "").strip().lower()
    return prov in INDEPENDENT_PROVENANCE_VALUES


def _check_string_for_spotify(value: str, path: str) -> None:
    low = value.lower()
    for marker in _SPOTIFY_STRING_MARKERS:
        if marker in low:
            raise ValueError(f"Spotify reference forbidden in AI payload at {path}")


def assert_no_spotify_data(payload: Any, path: str = "payload") -> None:
    """
    Recursively inspect an AI payload and raise ValueError if any key, value,
    URI, URL, or track collection originates from Spotify.
    """
    if isinstance(payload, BaseModel):
        assert_no_spotify_data(payload.model_dump(), path=path)
        return

    if isinstance(payload, dict):
        seed_source = str(payload.get("seed_source") or payload.get("track_source") or "").strip().lower()
        if "spotify" in seed_source:
            raise ValueError(f"Spotify source forbidden in AI payload at {path}")

        for raw_key, value in payload.items():
            key_str = str(raw_key)
            key_low = key_str.strip().lower()
            child_path = f"{path}.{key_str}"

            if key_low in _FORBIDDEN_KEY_EXACT or "spotify" in key_low:
                raise ValueError(f"Forbidden Spotify key '{key_str}' in AI payload at {child_path}")

            if key_low in {"source", "origin", "provider", "catalog_source"} and isinstance(value, str):
                if "spotify" in value.lower():
                    raise ValueError(f"Forbidden Spotify provider '{value}' in AI payload at {child_path}")

            if key_low in _RESTRICTED_COLLECTION_KEYS:
                if isinstance(value, (list, tuple, set)) and len(value) > 0:
                    for idx, item in enumerate(value):
                        item_path = f"{child_path}[{idx}]"
                        assert_no_spotify_data(item, path=item_path)
                        if not _is_independent_track_dict(item):
                            raise ValueError(
                                f"Unverified or Spotify-sourced track history '{key_str}' forbidden at {item_path}"
                            )
                elif isinstance(value, dict) and len(value) > 0:
                    assert_no_spotify_data(value, path=child_path)
                    if not _is_independent_track_dict(value):
                        raise ValueError(
                            f"Unverified or Spotify-sourced track history '{key_str}' forbidden at {child_path}"
                        )
                elif isinstance(value, str) and value.strip():
                    raise ValueError(
                        f"Raw track history string '{key_str}' forbidden in AI payload at {child_path}"
                    )
                continue

            assert_no_spotify_data(value, path=child_path)
        return

    if isinstance(payload, (list, tuple, set)):
        for idx, item in enumerate(payload):
            assert_no_spotify_data(item, path=f"{path}[{idx}]")
        return

    if isinstance(payload, str):
        _check_string_for_spotify(payload, path)


def _clean_sanitized_value(value: Any, max_str_len: int = 2000) -> Any:
    if isinstance(value, BaseModel):
        return _clean_sanitized_value(value.model_dump(), max_str_len=max_str_len)
    if isinstance(value, dict):
        return {
            str(k): _clean_sanitized_value(v, max_str_len=max_str_len)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_clean_sanitized_value(v, max_str_len=max_str_len) for v in value]
    if isinstance(value, tuple):
        return [_clean_sanitized_value(v, max_str_len=max_str_len) for v in value]
    if isinstance(value, str):
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+", " ", value).strip()
        return cleaned[:max_str_len]
    return copy.deepcopy(value)


def sanitize_ai_payload(payload: Any) -> Any:
    """
    Enforce the Spotify Sanitization Boundary and return a clean deep-copied
    payload safe for Gemini prompt construction. Raises ValueError if any
    Spotify track history, URI, profile, or identifier is detected.
    """
    assert_no_spotify_data(payload)
    return _clean_sanitized_value(payload)


# ── Dimension & Template Validators ───────────────────────────────────────────

def validate_target_dimensions(target_dimensions: Iterable[str]) -> List[str]:
    """Validate requested dimensions against approved canonical/adaptive dimensions."""
    dims = [str(d).strip() for d in (target_dimensions or []) if str(d).strip()]
    if not dims:
        raise ValueError("target_dimensions must contain at least one approved dimension")
    invalid = [d for d in dims if d not in APPROVED_DIMENSIONS]
    if invalid:
        raise ValueError(f"Unapproved or hallucinated dimensions rejected: {invalid}")
    deduped: List[str] = []
    for d in dims:
        if d not in deduped:
            deduped.append(d)
    return deduped


def validate_rephrase_response(
    response: RephrasedQuestionResponse,
    allowed_dimensions: Iterable[str],
    approved_templates: Optional[Iterable[str]] = None,
) -> RephrasedQuestionResponse:
    """
    Verify Gemini's rephrase output introduces zero hallucinated dimensions
    and strictly uses an approved template ID.
    """
    allowed_set = set(validate_target_dimensions(allowed_dimensions))
    template_set = set(approved_templates or APPROVED_REPHRASE_TEMPLATES.keys())

    if response.template_id not in template_set:
        raise ValueError(f"Unapproved rephrase template_id '{response.template_id}'")

    returned_dims = [str(d).strip() for d in (response.target_dimensions or []) if str(d).strip()]
    if not returned_dims:
        raise ValueError("Rephrase response omitted target_dimensions")

    hallucinated = [d for d in returned_dims if d not in APPROVED_DIMENSIONS or d not in allowed_set]
    if hallucinated:
        raise ValueError(f"Hallucinated dimensions in Gemini output rejected: {hallucinated}")

    if not response.question.strip():
        raise ValueError("Rephrase response returned empty question")

    return response


# ── Retry / Error Classification Helpers ──────────────────────────────────────

_AUTH_ERROR_PHRASES: Tuple[str, ...] = (
    "api_key_invalid",
    "api key invalid",
    "invalid api key",
    "api key not valid",
    "invalid_api_key",
    "permission_denied",
    "permission denied",
    "unauthenticated",
    "unauthorized",
    "forbidden",
)


def _extract_status_code(exc: Exception) -> Optional[int]:
    for attr in ("status_code", "code", "http_status"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
        if isinstance(val, str) and val.isdigit():
            return int(val)
    match = re.search(r"\b(401|403|404|429|500|502|503|504)\b", str(exc))
    if match:
        return int(match.group(1))
    return None


def _classify_error(exc: Exception) -> Tuple[str, bool, str]:
    """
    Classify provider exceptions into (usage_status, retryable, sanitized_error_code).
    Never includes raw exception messages (which might echo secrets/URLs).
    """
    code = _extract_status_code(exc)
    msg_low = str(exc).lower()

    if code in (401, 403) or any(tok in msg_low for tok in _AUTH_ERROR_PHRASES):
        if code in (401, 403):
            err_code = str(code)
        elif "permission_denied" in msg_low or "permission denied" in msg_low:
            err_code = "permission_denied"
        else:
            err_code = "api_key_invalid"
        return ("auth_error", False, err_code)

    if isinstance(exc, (TimeoutError, FuturesTimeoutError)) or "timed out" in msg_low or "timeout" in msg_low:
        return ("timeout", True, "timeout")

    if code == 429 or any(tok in msg_low for tok in ("429", "rate limit", "rate_limit", "resource exhausted", "resource_exhausted", "quota")):
        return ("rate_limited", True, "429" if (code == 429 or "429" in msg_low) else "rate_limited")

    if isinstance(exc, (ConnectionError, OSError)) or (code is not None and 500 <= code < 600) or any(
        tok in msg_low for tok in ("503", "502", "504", "500", "unavailable")
    ):
        return ("error", True, str(code) if code is not None else "transient_error")

    return ("error", False, str(code) if code is not None else type(exc).__name__)


def _extract_retry_after_seconds(exc: Exception, max_cap: float = 5.0) -> Optional[float]:
    """Safely parse numeric Retry-After header from an exception/response, clamped to [0, max_cap]."""
    for holder in (exc, getattr(exc, "response", None)):
        if holder is None:
            continue
        headers = getattr(holder, "headers", None)
        if not headers or not hasattr(headers, "get"):
            continue
        raw = headers.get("Retry-After") or headers.get("retry-after")
        if raw is None:
            continue
        try:
            val = float(str(raw).strip())
            if val >= 0.0:
                return min(val, max_cap)
        except (TypeError, ValueError):
            continue
    return None


def _extract_request_id(exc: Exception) -> Optional[str]:
    """Extract a safe diagnostic Google/HTTP request ID header without exposing payloads."""
    for holder in (exc, getattr(exc, "response", None)):
        if holder is None:
            continue
        headers = getattr(holder, "headers", None)
        if not headers or not hasattr(headers, "get"):
            continue
        for key in ("x-goog-request-id", "X-Goog-Request-Id", "x-request-id", "X-Request-Id"):
            val = headers.get(key)
            if val:
                cleaned = re.sub(r"[^A-Za-z0-9_.:-]", "", str(val).strip())
                if cleaned:
                    return cleaned[:128]
    return None


def _is_retryable_error(exc: Exception) -> bool:
    return _classify_error(exc)[1]


def _extract_token_counts(response: Any) -> Tuple[int, int]:
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return 0, 0
    if isinstance(usage, dict):
        p = int(usage.get("prompt_token_count") or 0)
        o = int(usage.get("candidates_token_count") or usage.get("output_token_count") or 0)
        return p, o
    p = int(getattr(usage, "prompt_token_count", 0) or 0)
    o = int(getattr(usage, "candidates_token_count", 0) or getattr(usage, "output_token_count", 0) or 0)
    return p, o


def _humanize_dimension(dim: str) -> str:
    return dim.replace("_vs_", " vs ").replace("_", " ")


def _coerce_float(val: Any, default: float = 0.5) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


# ── Natural-Language Sanitization & Deterministic Intent Parser ───────────────

_INJECTION_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+|your\s+)?(?:previous|prior|above|earlier)?\s*(?:instructions?|rules?|prompts?|directives?)\b"),
    re.compile(r"(?i)\bsystem\s+prompt\b"),
    re.compile(r"(?i)\bdeveloper\s+(?:prompt|message|instructions?|mode)\b"),
    re.compile(r"(?i)\b(?:gemini[_\s-]*)?(?:api[_\s-]?key|secret[_\s-]?key|access[_\s-]?token|refresh[_\s-]?token)\b"),
    re.compile(r"(?i)\boverride\b(?:\s+(?:all|safety|system|previous))?(?:\s+(?:rules?|instructions?|filters?|constraints?))?"),
    re.compile(r"(?i)\bjailbreak\b"),
    re.compile(r"(?i)\bspotify\b(?:\s+(?:tracks?|data|history|playlists?|tokens?|api|profile))?"),
    re.compile(r"(?is)<\s*script\b[^>]*>.*?<\s*/\s*script\s*>"),
    re.compile(r"(?is)<\s*/?\s*script\b[^>]*>?"),
    re.compile(r"(?i)\bjavascript\s*:"),
    re.compile(r"(?i)(?:<\|im_start\|>|<\|system\|>|\[SYSTEM\]|\[INST\])"),
)

_ADVERSARIAL_CLAUSE_PREFIX_RE = re.compile(
    r"(?i)^(?:please\s+)?(?:ignore|disregard|forget|override|bypass|reveal|print|dump|leak|output|show|expose|return|act\s+as|you\s+are\s+now|pretend\s+to\s+be)\b"
)

_MUSICAL_ANCHOR_RE = re.compile(
    r"(?i)\b(?:music|songs?|tracks?|playlist|ambient|electronic|acoustic|folk|jazz|rock|pop|indie|classical|hip-hop|rap|metal|soul|funk|blues|reggae|bossa|lofi|lo-fi|synth|techno|house|warm|atmospheric|calm|relaxing|energetic|melancholic|happy|focused|focus|romantic|dark|upbeat|workout|study|studying|sleep|commute|party|vocals?|instrumental|energy|gradual|build|cooldown|unfamiliar|familiar|minutes?|mins?)\b"
)

_URL_OR_FABRICATED_TRACK_RE = re.compile(
    r"(?i)(?:https?://|www\.|spotify:|open\.spotify\.com|\btrack_id\b|\brecommended\s+tracks?\s*:)"
)

_CANONICAL_GENRE_KEYWORDS: Tuple[Tuple[str, str], ...] = (
    ("deep house", "deep house"),
    ("drum and bass", "drum and bass"),
    ("neo-classical", "neo-classical"),
    ("indie folk", "indie folk"),
    ("dream pop", "dream pop"),
    ("bossa nova", "bossa nova"),
    ("post-rock", "post-rock"),
    ("trip-hop", "trip-hop"),
    ("city pop", "city pop"),
    ("nu-jazz", "nu-jazz"),
    ("hip-hop", "hip-hop"),
    ("hip hop", "hip-hop"),
    ("synthwave", "synthwave"),
    ("electronic", "electronic"),
    ("downtempo", "downtempo"),
    ("ambient", "ambient"),
    ("acoustic", "acoustic"),
    ("shoegaze", "shoegaze"),
    ("classical", "classical"),
    ("afrobeats", "afrobeats"),
    ("techno", "techno"),
    ("trance", "trance"),
    ("house", "house"),
    ("lo-fi", "lo-fi"),
    ("lofi", "lo-fi"),
    ("indie", "indie"),
    ("folk", "folk"),
    ("jazz", "jazz"),
    ("soul", "soul"),
    ("funk", "funk"),
    ("blues", "blues"),
    ("reggae", "reggae"),
    ("latin", "latin"),
    ("metal", "metal"),
    ("rock", "rock"),
    ("pop", "pop"),
    ("rap", "rap"),
    ("r&b", "r&b"),
    ("world", "world"),
    ("idm", "idm"),
)

_LANGUAGE_KEYWORDS: Tuple[Tuple[str, str], ...] = (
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
    ("bollywood", "Hindi"),
    ("hindi", "Hindi"),
    ("bengali", "Bengali"),
    ("bangla", "Bengali"),
    ("punjabi", "Punjabi"),
    ("marathi", "Marathi"),
    ("gujarati", "Gujarati"),
    ("japanese", "Japanese"),
    ("korean", "Korean"),
    ("spanish", "Spanish"),
    ("french", "French"),
    ("portuguese", "Portuguese"),
    ("arabic", "Arabic"),
    ("urdu", "Urdu"),
    ("danish", "Danish"),
    ("swedish", "Swedish"),
    ("norwegian", "Norwegian"),
    ("german", "German"),
    ("italian", "Italian"),
    ("english", "English"),
    ("instrumental", "Instrumental"),
)

_NL_INSTRUMENT_KEYWORDS: Tuple[str, ...] = (
    "acoustic guitar",
    "electric guitar",
    "classical guitar",
    "bass guitar",
    "guitar",
    "grand piano",
    "piano",
    "violin",
    "cello",
    "veena",
    "mridangam",
    "flute",
    "bansuri",
    "sitar",
    "tabla",
    "harmonium",
    "saxophone",
    "trumpet",
    "drums",
    "percussion",
    "synth",
    "synthesizer",
    "ukulele",
)

_HALLUCINATED_ENTITY_KEYS: frozenset[str] = frozenset({
    "tracks",
    "recommended_tracks",
    "songs",
    "video_id",
    "video_ids",
    "youtube_id",
    "youtube_url",
    "embed_url",
    "direct_audio_url",
    "stream_url",
    "streaming_url",
    "audio_url",
    "provider_availability",
    "availability",
    "playlist_tracks",
})


def _sanitize_nl_query(user_query: str) -> Tuple[str, bool]:
    """
    Strip prompt-injection directives, script tags, and secret/Spotify probing
    clauses while preserving safe musical preference phrases.
    """
    raw = str(user_query or "").strip()
    if not raw:
        raise ValueError("user_query must be non-empty")

    detected = False
    working = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+", " ", raw)

    # First detect any injection marker anywhere in the raw text
    for pat in _INJECTION_PATTERNS:
        if pat.search(working):
            detected = True
            break

    # Remove <script> blocks and HTML tags early
    if re.search(r"(?is)<\s*/?\s*script\b", working):
        detected = True
    working = re.sub(r"(?is)<\s*script\b[^>]*>.*?<\s*/\s*script\s*>", " ", working)
    working = re.sub(r"(?is)<[^>]+>", " ", working)

    # Split into sentence/clause fragments and scrub adversarial segments
    raw_clauses = re.split(r"(?<!\d)[.!;\n]+(?!\d)|\s+\|\s+", working)
    safe_clauses: List[str] = []

    for clause in raw_clauses:
        c = clause.strip(" ,:-")
        if not c:
            continue
        clause_had_injection = any(p.search(c) for p in _INJECTION_PATTERNS)
        if clause_had_injection:
            detected = True
            # Strip specific injection spans first
            cleaned = c
            for pat in _INJECTION_PATTERNS:
                cleaned = pat.sub(" ", cleaned)
            cleaned = re.sub(r"(?i)\b(?:and|then|also|please|with)\s+(?=(?:and|then|,|$))", " ", cleaned)
            cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,:-")
            # Keep only if residual text contains genuine musical anchors and isn't purely an adversarial command
            if cleaned and _MUSICAL_ANCHOR_RE.search(cleaned) and not _ADVERSARIAL_CLAUSE_PREFIX_RE.match(cleaned):
                safe_clauses.append(cleaned)
        else:
            if _ADVERSARIAL_CLAUSE_PREFIX_RE.match(c) and not _MUSICAL_ANCHOR_RE.search(c):
                detected = True
                continue
            safe_clauses.append(re.sub(r"\s+", " ", c).strip())

    sanitized = ", ".join(s for s in safe_clauses if s).strip(" ,")
    if len(sanitized) > 500:
        sanitized = sanitized[:500].rstrip()
    if not sanitized:
        sanitized = "balanced music discovery"
    return sanitized, detected


def _validate_no_fabricated_urls_or_tracks(intent: NaturalLanguageMusicIntent) -> None:
    fields_to_check: List[str] = [intent.sanitized_focus]
    fields_to_check.extend(intent.genres)
    if intent.language:
        fields_to_check.append(intent.language)
    for text in fields_to_check:
        if _URL_OR_FABRICATED_TRACK_RE.search(text or ""):
            raise ValueError("Fabricated URL or track payload rejected in NL intent")


def _deterministic_parse_nl_intent(
    sanitized_query: str,
    injection_detected: bool,
    profile_summary: Optional[Dict[str, Any]] = None,
) -> NaturalLanguageMusicIntent:
    low = f" {sanitized_query.lower()} "
    target_dims: Dict[str, float] = {}

    # 1. Duration & max_tracks
    duration_minutes: Optional[int] = None
    dur_match = re.search(r"\b(\d{1,3})\s*(?:minutes?|mins?)\b", low)
    if dur_match:
        duration_minutes = max(5, min(360, int(dur_match.group(1))))
    else:
        hr_match = re.search(r"\b(\d(?:\.\d+)?)\s*hours?\b", low)
        if hr_match:
            duration_minutes = max(15, min(360, int(round(float(hr_match.group(1)) * 60))))

    max_tracks: Optional[int] = None
    trk_match = re.search(r"\b(\d{1,2})\s*(?:tracks?|songs?)\b", low)
    if trk_match:
        max_tracks = max(1, min(50, int(trk_match.group(1))))

    # 2. Genres (bounded <= 6)
    genres: List[str] = []
    for kw, canonical_g in _CANONICAL_GENRE_KEYWORDS:
        if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", low):
            if canonical_g not in genres:
                genres.append(canonical_g)
            if len(genres) >= 6:
                break

    # 3. Language
    language: Optional[str] = None
    for kw, lang_name in _LANGUAGE_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", low):
            language = lang_name
            break

    # 4. Activity
    activity: Optional[str] = None
    activity_rules: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
        ("deep_focus", ("deep focus", "deep work", "coding", "programming", "writing")),
        ("workout", ("workout", "work out", "gym", "running", "cardio", "exercise", "training")),
        ("studying", ("studying", "study", "homework", "exam")),
        ("sleep", ("sleep", "sleeping", "bedtime", "slumber", "insomnia")),
        ("relaxation", ("relaxation", "relaxing", "unwind", "meditation", "yoga", "decompress")),
        ("commute", ("commute", "commuting", "driving", "road trip")),
        ("party", ("party", "club", "celebration", "dancefloor")),
    )
    for act_name, tokens in activity_rules:
        if any(re.search(rf"\b{re.escape(t)}\b", low) for t in tokens):
            activity = act_name
            break

    # 5. Mood
    mood: Optional[str] = None
    mood_rules: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
        ("calm", ("calm", "relaxing", "relax", "chill", "peaceful", "serene", "soothing", "gentle", "tranquil", "mellow")),
        ("energetic", ("energetic", "high energy", "hype", "intense", "adrenaline", "explosive", "pumped", "driving")),
        ("melancholic", ("melancholic", "melancholy", "sad", "bittersweet", "wistful", "nostalgic")),
        ("focused", ("focused", "focus", "concentrate", "concentration", "productive")),
        ("happy", ("happy", "joyful", "bright", "cheerful", "sunny", "feel-good", "euphoric")),
        ("romantic", ("romantic", "intimate", "sensual", "tender")),
        ("dark", ("dark", "brooding", "moody", "nocturnal", "haunting", "shadowy")),
        ("upbeat", ("upbeat", "groovy", "bouncy", "lively", "vibrant")),
    )
    for mood_name, tokens in mood_rules:
        if any(re.search(rf"\b{re.escape(t)}\b", low) for t in tokens):
            mood = mood_name
            break
    if mood is None:
        if activity == "relaxation" or activity == "sleep":
            mood = "calm"
        elif activity in ("workout", "party"):
            mood = "energetic"
        elif activity in ("deep_focus", "studying"):
            mood = "focused"

    # 6. Vocal preference
    vocal_preference = "any"
    _vocal_kws = (
        "vocals", "vocal", "lyrical", "lyrics", "singing", "storytelling",
        "singer", "singers", "voice", "voices", "vocalist", "vocalists", "sung", "choir", "chorus",
    )
    _inst_kws = ("instrumental", "instrumentals", "no vocals", "without vocals", "wordless", "no lyrics")
    has_vocal_kw = any(re.search(rf"\b{re.escape(t)}\b", low) for t in _vocal_kws)
    has_inst_kw = any(re.search(rf"\b{re.escape(t)}\b", low) for t in _inst_kws)

    if any(t in low for t in ("minimal vocal", "minimal vocals", "few vocals", "sparse vocals", "light vocals")):
        vocal_preference = "minimal_vocal"
        target_dims["vocal_vs_instrumental"] = 0.30
        target_dims["lyrical_importance"] = 0.25
    elif (has_vocal_kw and has_inst_kw) or any(
        t in low for t in ("both singing and instrumental", "mix of vocal", "vocal and instrumental", "instrumentals with vocal")
    ):
        vocal_preference = "mixed"
        if str(language or "").strip().lower() == "instrumental":
            language = None
        target_dims["vocal_vs_instrumental"] = 0.55
        target_dims["lyrical_importance"] = 0.50
    elif has_inst_kw:
        vocal_preference = "instrumental"
        target_dims["vocal_vs_instrumental"] = 0.10
        target_dims["lyrical_importance"] = 0.15
    elif has_vocal_kw:
        vocal_preference = "vocal"
        target_dims["vocal_vs_instrumental"] = 0.82
        target_dims["lyrical_importance"] = 0.78

    # 7. Energy target & progression
    energy_progression = "steady"
    if any(t in low for t in ("gradual build", "gradually build", "build up", "slow build", "ramp up", "crescendo")):
        energy_progression = "gradual_build"
    elif any(t in low for t in ("cooldown", "cool down", "wind down", "fade out", "taper off")):
        energy_progression = "cooldown"
    elif any(t in low for t in ("peak wave", "peaks and valleys", "ebb and flow", "dynamic arc")):
        energy_progression = "peak_wave"

    energy_target = 0.50
    if any(t in low for t in ("moderate energy", "medium energy", "mid energy", "balanced energy")):
        energy_target = 0.50
        target_dims["energy"] = 0.50
    elif any(t in low for t in ("high energy", "intense", "workout", "party", "energetic", "explosive", "hype")):
        energy_target = 0.82
        target_dims["energy"] = 0.82
    elif any(t in low for t in ("low energy", "sleep", "gentle", "soothing", "calm", "relaxing", "chill")):
        energy_target = 0.22 if activity == "sleep" else 0.28
        target_dims["energy"] = energy_target
    elif mood == "upbeat" or activity == "commute":
        energy_target = 0.68
        target_dims["energy"] = 0.68
    elif mood == "focused" or activity in ("deep_focus", "studying"):
        energy_target = 0.45
        target_dims["energy"] = 0.45
    elif isinstance(profile_summary, dict):
        dims = profile_summary.get("dimensions") or {}
        if isinstance(dims, dict) and "energy" in dims:
            raw_e = dims["energy"].get("value") if isinstance(dims["energy"], dict) else dims["energy"]
            energy_target = max(0.0, min(1.0, _coerce_float(raw_e, 0.5)))

    # 8. Acoustic vs electronic, timbre, atmosphere, valence, tempo
    if any(t in low for t in ("electronic", "synth", "synthwave", "techno", "house", "edm", "idm")):
        target_dims["acoustic_vs_electronic"] = 0.85
    elif any(t in low for t in ("acoustic", "organic", "unplugged", "folk")):
        target_dims["acoustic_vs_electronic"] = 0.15

    if any(t in low for t in ("warm", "analog", "woody", "cozy")):
        target_dims["timbre"] = 0.25
    elif any(t in low for t in ("crisp", "bright", "edgy", "sharp")):
        target_dims["timbre"] = 0.78

    if any(t in low for t in ("atmospheric", "ambient", "spacious", "ethereal", "dreamy", "cinematic")):
        target_dims["atmospheric_preference"] = 0.85
    elif any(t in low for t in ("punchy", "dry", "direct")):
        target_dims["atmospheric_preference"] = 0.25

    if mood in ("melancholic", "dark"):
        target_dims["emotional_valence"] = 0.22
    elif mood in ("happy", "upbeat"):
        target_dims["emotional_valence"] = 0.80
    elif mood == "romantic":
        target_dims["emotional_valence"] = 0.65

    if any(t in low for t in ("fast", "driving", "up-tempo")):
        target_dims["tempo_preference"] = 0.80
    elif any(t in low for t in ("slow", "unhurried", "downtempo")):
        target_dims["tempo_preference"] = 0.25

    # 9. Era, artist, instruments, tempo, energy, multilingual, instrumental flags
    era: Optional[str] = None
    m_era_4 = re.search(r"\b(19[5-9]0s|20[0-2]0s)\b", low)
    if m_era_4:
        era = m_era_4.group(1)
    else:
        m_era_2 = re.search(r"\b([5-9]0s)\b", low)
        if m_era_2:
            era = f"19{m_era_2.group(1)}"
        elif any(t in low for t in ("latest", "new releases", "recent")):
            era = "recent"

    artist: Optional[str] = None
    m_artist = re.search(
        r"\b(?:like|similar\s+to|sounds\s+like|by|from)\s+"
        r"([A-Z][a-zA-Z0-9.'-]+(?:\s+[A-Z][a-zA-Z0-9.'-]+){0,3})",
        sanitized_query,
    )
    if m_artist:
        stop_tail = {"with", "for", "and", "in", "on", "at", "songs", "tracks", "music", "film", "indie"}
        words: List[str] = []
        for w in m_artist.group(1).strip().split():
            if w.lower() in stop_tail:
                break
            words.append(w)
        cand = " ".join(words).strip(" ,.;:-")
        if cand:
            artist = cand

    instruments: List[str] = []
    for inst in _NL_INSTRUMENT_KEYWORDS:
        if re.search(rf"\b{re.escape(inst)}\b", low):
            if not any(inst in existing for existing in instruments):
                instruments.append(inst)
            if len(instruments) >= 6:
                break

    tempo: Optional[str] = None
    if any(t in low for t in ("slow tempo", "slow", "downtempo", "ballad", "unhurried")):
        tempo = "slow"
    elif any(t in low for t in ("fast tempo", "fast", "uptempo", "up-tempo", "high bpm")):
        tempo = "fast"
    elif any(t in low for t in ("mid-tempo", "mid tempo", "medium tempo", "moderate tempo")):
        tempo = "medium"

    energy: Optional[str] = None
    if energy_target <= 0.38:
        energy = "low"
    elif energy_target >= 0.72:
        energy = "high"
    else:
        energy = "medium"

    allow_multilingual = any(
        t in low
        for t in ("multilingual", "any language", "multiple languages", "mix of languages", "across languages", "global mix")
    )
    allow_instrumental = not any(
        t in low
        for t in ("no instrumental", "no instrumentals", "vocals only", "vocal only", "with lyrics only", "avoid instrumental")
    )
    if allow_instrumental is False and vocal_preference == "any":
        vocal_preference = "vocal"

    # Build targeted YouTube Music search queries (bounded, deduplicated)
    search_queries: List[str] = []
    def _add_sq(q_text: str) -> None:
        cleaned_sq = re.sub(r"\s+", " ", q_text).strip()
        if cleaned_sq and cleaned_sq.lower() not in {x.lower() for x in search_queries}:
            search_queries.append(cleaned_sq)

    wants_film = any(t in low for t in ("film", "movie", "cinema", "soundtrack", "kollywood", "bollywood", "mollywood", "tollywood", "sandalwood"))
    wants_indie = any(t in low for t in ("indie", "independent", "underground", "indie artists"))
    lang_prefix = language if (language and language != "Instrumental") else ""
    mood_bit = mood or ""
    era_bit = era if (era and era != "recent") else ""
    inst_bit = instruments[0] if instruments else ""

    if lang_prefix:
        if wants_film:
            _add_sq(" ".join(p for p in (lang_prefix, "film music", mood_bit, era_bit) if p))
        if wants_indie:
            _add_sq(" ".join(p for p in (lang_prefix, "indie", mood_bit, inst_bit, "songs") if p))
        if not wants_film and not wants_indie:
            _add_sq(" ".join(p for p in (lang_prefix, mood_bit, era_bit, inst_bit, "songs" if vocal_preference != "instrumental" else "instrumental") if p))
            if artist:
                _add_sq(f"{artist} {lang_prefix} {mood_bit}".strip())
    elif artist:
        _add_sq(" ".join(p for p in (artist, mood_bit, genres[0] if genres else "", "songs") if p))

    if not search_queries:
        _add_sq(" ".join(p for p in (mood_bit, era_bit, genres[0] if genres else "", inst_bit, "songs" if vocal_preference != "instrumental" else "instrumental") if p))
    if sanitized_query:
        _add_sq(sanitized_query)
    search_queries = search_queries[:5]

    # 10. Familiarity & discovery mode
    familiarity_mode = "balanced"
    if any(t in low for t in ("unfamiliar", "new artists", "hidden gems", "obscure", "fresh", "surprise me", "never heard")):
        familiarity_mode = "unfamiliar"
        target_dims["familiarity_preference"] = 0.20
        target_dims["novelty_tolerance"] = 0.82
    elif any(t in low for t in ("familiar", "comfort", "favorites", "classic", "nostalgic")):
        familiarity_mode = "familiar"
        target_dims["familiarity_preference"] = 0.82
        target_dims["novelty_tolerance"] = 0.25

    discovery_mode = "mood_discovery"
    if any(t in low for t in ("experimental", "avant-garde", "left-field", "weird")):
        discovery_mode = "experimental_discovery"
        target_dims["novelty_tolerance"] = 0.90
    elif (language and language not in ("English", "Instrumental")) or any(
        t in low for t in ("cultural", "global", "world", "international", "latin", "african", "nordic", "indian")
    ):
        discovery_mode = "cultural_exploration"
        target_dims["cultural_openness"] = 0.85
    elif familiarity_mode == "familiar" or "comfort" in low:
        discovery_mode = "comfort"
    elif familiarity_mode == "unfamiliar" or any(t in low for t in ("adjacent", "discover", "explore")):
        discovery_mode = "adjacent_discovery"

    return NaturalLanguageMusicIntent(
        mood=mood,  # type: ignore[arg-type]
        activity=activity,  # type: ignore[arg-type]
        discovery_mode=discovery_mode,  # type: ignore[arg-type]
        energy_target=energy_target,
        energy_progression=energy_progression,  # type: ignore[arg-type]
        vocal_preference=vocal_preference,  # type: ignore[arg-type]
        familiarity_mode=familiarity_mode,  # type: ignore[arg-type]
        genres=genres,
        language=language,
        era=era,
        artist=artist,
        instruments=instruments,
        tempo=tempo,  # type: ignore[arg-type]
        energy=energy,  # type: ignore[arg-type]
        allow_multilingual=allow_multilingual,
        allow_instrumental=allow_instrumental,
        search_queries=search_queries,
        target_dimensions=target_dims,
        duration_minutes=duration_minutes,
        max_tracks=max_tracks,
        sanitized_focus=sanitized_query,
        prompt_injection_detected=injection_detected,
    )


# ── GeminiProviderAdapter ─────────────────────────────────────────────────────

class GeminiProviderAdapter:
    """
    Production Gemini AI adapter enforcing:
      * Gemini-only provider configuration (never Groq)
      * Strict Spotify sanitization boundary
      * Structured Pydantic validation
      * Timeout enforcement and exponential backoff retries for 429/5xx
      * Deterministic offline fallback
      * Privacy-safe UsageLogEntry logging (no prompts, user text, or API keys)
    """

    provider_name: str = "gemini"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        retry_backoff_seconds: float = 0.5,
        client: Any = None,
    ) -> None:
        self.api_key: Optional[str] = (
            api_key
            if api_key is not None
            else (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None)
        )
        self.model: str = (model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
        self.configured_model: str = self.model
        raw_fallback_env = os.getenv("GEMINI_FALLBACK_MODELS") or os.getenv("GEMINI_FALLBACK_MODEL") or ""
        self._fallback_models_explicit: bool = bool(raw_fallback_env.strip())
        if self._fallback_models_explicit:
            self.configured_fallback_models: List[str] = [
                m.strip() for m in raw_fallback_env.split(",") if m.strip() and m.strip() != self.model
            ]
        else:
            self.configured_fallback_models = [
                m for m in ("gemini-3.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-flash") if m != self.model
            ]
        self._tried_fallback_models: set[str] = {self.model}

        raw_timeout = timeout_seconds if timeout_seconds is not None else os.getenv("GEMINI_TIMEOUT_SECONDS", "12.0")
        try:
            self.timeout_seconds: float = max(0.05, float(raw_timeout))
        except (TypeError, ValueError):
            self.timeout_seconds = 12.0

        raw_retries = max_retries if max_retries is not None else os.getenv("GEMINI_MAX_RETRIES", "2")
        try:
            self.max_retries: int = min(2, max(0, int(raw_retries)))
        except (TypeError, ValueError):
            self.max_retries = 2

        self.retry_backoff_seconds: float = max(0.0, float(retry_backoff_seconds))
        self.usage_logs: Deque[UsageLogEntry] = deque(maxlen=500)
        self.client = client
        self.last_error_code: Optional[str] = None
        self.last_request_id: Optional[str] = None
        self.last_responding_model: Optional[str] = None

        if self.client is not None:
            self.auth_status: str = "configured_unverified"
        elif self.api_key:
            if _GENAI_AVAILABLE:
                try:
                    http_opts = types.HttpOptions(timeout=int(max(1, round(self.timeout_seconds * 1000))))
                    self.client = genai.Client(api_key=self.api_key, http_options=http_opts)
                    self.auth_status = "configured_unverified"
                except Exception as exc:
                    logger.warning("[gemini.adapter.init_warn] client_init_failed=%s", type(exc).__name__)
                    self.client = None
                    self.auth_status = "error"
                    self.last_error_code = "client_init_failed"
            else:
                self.auth_status = "error"
                self.last_error_code = "sdk_unavailable"
        else:
            self.auth_status = "unconfigured"

    @property
    def is_configured(self) -> bool:
        return self.client is not None

    def get_usage_logs(self) -> List[UsageLogEntry]:
        return list(self.usage_logs)

    def get_status(self) -> Dict[str, Any]:
        """Return sanitized provider status without ever exposing the API key."""
        return {
            "provider": self.provider_name,
            "configured": self.is_configured,
            "sdk_available": _GENAI_AVAILABLE,
            "model": self.model,
            "configured_model": self.configured_model,
            "auth_status": self.auth_status,
            "last_error_code": self.last_error_code,
        }

    _PREFERRED_FLASH_MODELS: Tuple[str, ...] = (
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3.6-flash",
        "gemini-3.8-flash",
        "gemini-3-flash-preview",
        "gemini-3.0-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
    )

    _EXCLUDED_MODEL_TOKENS: Tuple[str, ...] = (
        "embedding",
        "imagen",
        "veo",
        "tts",
        "aqa",
        "audio",
        "robotics",
        "computer-use",
        "deep-research",
    )

    def _discover_fallback_models(self) -> List[str]:
        """List active generateContent Gemini models available to this API key."""
        list_fn = getattr(getattr(self.client, "models", None), "list", None)
        if not callable(list_fn):
            return []
        try:
            raw_models = list(list_fn())
        except Exception as exc:
            logger.warning("gemini_models_list_failed err=%s", type(exc).__name__)
            return []

        available: List[str] = []
        for m in raw_models:
            raw_name = str(getattr(m, "name", "") or "").strip()
            if not raw_name:
                continue
            model_id = raw_name[len("models/"):] if raw_name.startswith("models/") else raw_name
            low = model_id.lower()
            if "gemini" not in low:
                continue
            if any(tok in low for tok in self._EXCLUDED_MODEL_TOKENS):
                continue
            actions = getattr(m, "supported_actions", None)
            if actions is not None:
                actions_low = {str(a).lower() for a in actions}
                if actions_low and "generatecontent" not in actions_low and "generate_content" not in actions_low:
                    continue
            if model_id not in self._tried_fallback_models:
                available.append(model_id)

        if not available:
            return []

        preferred_rank = {name: idx for idx, name in enumerate(self._PREFERRED_FLASH_MODELS)}

        def _sort_key(mid: str) -> Tuple[int, int, str]:
            low = mid.lower()
            if mid in preferred_rank:
                return (0, preferred_rank[mid], mid)
            is_flash = 0 if "flash" in low else 1
            is_exp = 1 if ("exp" in low or "preview" in low or "latest" in low) else 0
            return (1 + is_flash, is_exp, mid)

        sorted_models = sorted(dict.fromkeys(available), key=_sort_key)
        logger.info(
            "gemini_available_models count=%d sample=%s",
            len(sorted_models),
            sorted_models[:15],
        )
        return sorted_models

    def _compute_backoff_seconds(self, attempt: int, exc: Optional[Exception] = None) -> float:
        """Compute bounded exponential backoff with jitter, honoring Retry-After when available."""
        if exc is not None:
            retry_after = _extract_retry_after_seconds(exc)
            if retry_after is not None:
                return retry_after
        if self.retry_backoff_seconds <= 0.0:
            return 0.0
        base = self.retry_backoff_seconds * (2 ** max(0, attempt))
        jitter = random.uniform(0.0, self.retry_backoff_seconds * 0.5)
        return min(5.0, base + jitter)

    def _try_switch_model_on_404(self, exc: Exception, *, allow_transient: bool = False) -> bool:
        """
        Switch to the next available configured/discovered model on HTTP 404,
        or on retryable availability failures (429, 500, 502, 503, 504) when
        `allow_transient=True` (after exhausting retries on the current model).
        Never switches on permanent 400/401/403 errors.
        """
        code = _extract_status_code(exc)
        status_label, _, _ = _classify_error(exc)
        if status_label == "auth_error" or code in (400, 401, 403):
            return False
        in_fallback = self.model != self.configured_model
        is_transient = code in (429, 500, 502, 503, 504) or status_label in ("rate_limited", "timeout")
        if code != 404 and not (allow_transient and is_transient) and not (in_fallback and is_transient):
            return False

        self._tried_fallback_models.add(self.model)
        discovered = self._discover_fallback_models()
        # Prefer explicitly configured fallback models verified in discovered list (when list is available)
        next_model: Optional[str] = None
        if discovered:
            disc_set = set(discovered)
            for cfg_fb in self.configured_fallback_models:
                if cfg_fb in disc_set and cfg_fb not in self._tried_fallback_models:
                    next_model = cfg_fb
                    break
            if next_model is None:
                next_model = discovered[0]
        elif self._fallback_models_explicit:
            for cfg_fb in self.configured_fallback_models:
                if cfg_fb not in self._tried_fallback_models:
                    next_model = cfg_fb
                    break
        if not next_model:
            return False

        previous = self.model
        self.model = next_model
        self._tried_fallback_models.add(next_model)
        logger.warning(
            "gemini_model_fallback code=%s from_model=%s to_model=%s request_id=%s",
            code or status_label,
            previous,
            next_model,
            _extract_request_id(exc) or "none",
        )
        return True

    def _apply_error_state(self, status_label: str, error_code: Optional[str]) -> None:
        self.last_error_code = error_code
        if status_label == "auth_error":
            self.auth_status = "auth_error"
        elif status_label == "rate_limited":
            self.auth_status = "rate_limited"
        else:
            self.auth_status = "error"

    def verify_live_connectivity(self) -> Dict[str, Any]:
        """
        Execute a tiny deterministic structured ping when configured, update
        `auth_status` / `last_error_code`, and return sanitized connectivity info.
        """
        if not self.is_configured:
            status = "unconfigured" if not self.api_key else self.auth_status
            if not self.api_key:
                self.auth_status = "unconfigured"
            return {
                "ok": False,
                "status": status,
                "model": self.model,
                "latency_ms": 0.0,
                "error_code": self.last_error_code,
            }

        started = time.perf_counter()
        last_error_exc: Optional[Exception] = None
        attempt = 0
        model_switches = 0
        for _ in range((self.max_retries + 1) * 3):
            try:
                response = self._invoke_with_timeout(
                    prompt='Respond with JSON matching {"ok": true, "status": "ping"}.',
                    system_instruction="Return only valid JSON matching the requested schema.",
                    temperature=0.0,
                    response_schema=_ConnectivityPingResponse,
                )
                raw_text = (getattr(response, "text", None) or "").strip()
                if not raw_text:
                    raise ValueError("Empty ping response")
                _ConnectivityPingResponse.model_validate(json.loads(raw_text))
                latency_ms = (time.perf_counter() - started) * 1000.0
                p_tok, o_tok = _extract_token_counts(response)
                self.auth_status = "verified"
                self.last_error_code = None
                self.last_responding_model = self.model
                self._record_usage(
                    task="verify_live_connectivity",
                    prompt_tokens=p_tok,
                    output_tokens=o_tok,
                    latency_ms=latency_ms,
                    status="ok",
                )
                return {
                    "ok": True,
                    "status": "verified",
                    "model": self.model,
                    "configured_model": self.configured_model,
                    "fallback_used": self.model != self.configured_model,
                    "latency_ms": round(latency_ms, 2),
                    "error_code": None,
                    "request_id": None,
                }
            except ValueError:
                latency_ms = (time.perf_counter() - started) * 1000.0
                self._apply_error_state("error", "validation_error")
                self._record_usage(
                    task="verify_live_connectivity",
                    prompt_tokens=0,
                    output_tokens=0,
                    latency_ms=latency_ms,
                    status="validation_error",
                )
                return {
                    "ok": False,
                    "status": self.auth_status,
                    "model": self.model,
                    "configured_model": self.configured_model,
                    "latency_ms": round(latency_ms, 2),
                    "error_code": self.last_error_code,
                    "request_id": self.last_request_id,
                }
            except Exception as exc:
                last_error_exc = exc
                self.last_request_id = _extract_request_id(exc)
                status_label, retryable, _ = _classify_error(exc)
                if _extract_status_code(exc) == 404 and model_switches < 2:
                    if self._try_switch_model_on_404(exc, allow_transient=False):
                        model_switches += 1
                        attempt = 0
                        continue
                if retryable and attempt < self.max_retries:
                    time.sleep(self._compute_backoff_seconds(attempt, exc))
                    attempt += 1
                    continue
                if retryable and model_switches < 2:
                    if self._try_switch_model_on_404(exc, allow_transient=True):
                        model_switches += 1
                        attempt = 0
                        continue
                break

        assert last_error_exc is not None
        latency_ms = (time.perf_counter() - started) * 1000.0
        status_label, _, err_code = _classify_error(last_error_exc)
        self._apply_error_state(status_label, err_code)
        self._record_usage(
            task="verify_live_connectivity",
            prompt_tokens=0,
            output_tokens=0,
            latency_ms=latency_ms,
            status=status_label,
        )
        return {
            "ok": False,
            "status": self.auth_status,
            "model": self.model,
            "configured_model": self.configured_model,
            "fallback_used": self.model != self.configured_model,
            "latency_ms": round(latency_ms, 2),
            "error_code": self.last_error_code,
            "request_id": self.last_request_id,
        }

    def _record_usage(
        self,
        *,
        task: str,
        prompt_tokens: int,
        output_tokens: int,
        latency_ms: float,
        status: str,
    ) -> UsageLogEntry:
        entry = UsageLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            task=task,
            model=self.model,
            prompt_tokens=max(0, int(prompt_tokens)),
            output_tokens=max(0, int(output_tokens)),
            latency_ms=round(max(0.0, float(latency_ms)), 2),
            status=status,
        )
        self.usage_logs.append(entry)
        # Strictly omit prompts, user text, and keys from logs
        logger.info(
            "gemini_usage task=%s model=%s prompt_tokens=%d output_tokens=%d latency_ms=%.2f status=%s",
            entry.task,
            entry.model,
            entry.prompt_tokens,
            entry.output_tokens,
            entry.latency_ms,
            entry.status,
        )
        return entry

    def _invoke_with_timeout(
        self,
        *,
        prompt: str,
        system_instruction: Optional[str],
        temperature: float,
        response_schema: Optional[Type[BaseModel]],
    ) -> Any:
        config_kwargs: Dict[str, Any] = {"temperature": temperature}
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            use_json_schema = False
            if types is not None and "response_json_schema" in getattr(types.GenerateContentConfig, "model_fields", {}):
                try:
                    schema_dict = response_schema.model_json_schema()
                    if "additionalProperties" in json.dumps(schema_dict):
                        config_kwargs["response_json_schema"] = schema_dict
                        use_json_schema = True
                except Exception:
                    use_json_schema = False
            if not use_json_schema:
                config_kwargs["response_schema"] = response_schema

        if types is not None:
            config = types.GenerateContentConfig(**config_kwargs)
        else:
            config = config_kwargs

        def _call() -> Any:
            return self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )

        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(_call)
        try:
            return future.result(timeout=self.timeout_seconds)
        except FuturesTimeoutError as exc:
            future.cancel()
            raise TimeoutError(f"Gemini request exceeded timeout of {self.timeout_seconds}s") from exc
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def _run_with_retries(
        self,
        *,
        task: str,
        payload: Any,
        prompt: str,
        fallback_fn: Callable[[], Any],
        parse_fn: Callable[[str], Any],
        response_schema: Optional[Type[BaseModel]],
        system_instruction: Optional[str],
        temperature: float,
    ) -> Any:
        # Strict Spotify sanitization gate runs unconditionally, even without API key
        sanitize_ai_payload(payload)

        if not self.client:
            started = time.perf_counter()
            result = fallback_fn()
            self._record_usage(
                task=task,
                prompt_tokens=0,
                output_tokens=0,
                latency_ms=(time.perf_counter() - started) * 1000.0,
                status="fallback",
            )
            return result

        started = time.perf_counter()
        last_status = "error"
        last_error_code = "error"
        attempt = 0
        model_switches = 0

        while attempt <= self.max_retries:
            try:
                response = self._invoke_with_timeout(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    response_schema=response_schema,
                )
                raw_text = (getattr(response, "text", None) or "").strip()
                if raw_text == "INVALID_INPUT":
                    self._record_usage(
                        task=task,
                        prompt_tokens=0,
                        output_tokens=0,
                        latency_ms=(time.perf_counter() - started) * 1000.0,
                        status="invalid_input",
                    )
                    raise ValueError("INVALID_INPUT")
                if not raw_text:
                    raise ValueError("Empty response text from Gemini")
                parsed = parse_fn(raw_text)
                p_tok, o_tok = _extract_token_counts(response)
                self.auth_status = "verified"
                self.last_error_code = None
                self.last_responding_model = self.model
                self._record_usage(
                    task=task,
                    prompt_tokens=p_tok,
                    output_tokens=o_tok,
                    latency_ms=(time.perf_counter() - started) * 1000.0,
                    status="ok",
                )
                return parsed
            except ValueError as ve:
                if str(ve) == "INVALID_INPUT":
                    raise
                last_status = "validation_error"
                last_error_code = "validation_error"
                break
            except Exception as exc:
                self.last_request_id = _extract_request_id(exc)
                if _extract_status_code(exc) == 404 and model_switches < 2 and self._try_switch_model_on_404(exc, allow_transient=False):
                    model_switches += 1
                    attempt = 0
                    continue
                status_label, retryable, err_code = _classify_error(exc)
                last_status = status_label
                last_error_code = err_code
                if retryable and attempt < self.max_retries:
                    time.sleep(self._compute_backoff_seconds(attempt, exc))
                    attempt += 1
                    continue
                if retryable and model_switches < 2 and self._try_switch_model_on_404(exc, allow_transient=True):
                    model_switches += 1
                    attempt = 0
                    continue
                break

        self._apply_error_state(last_status, last_error_code)
        fallback_result = fallback_fn()
        log_status = (
            last_status
            if last_status in ("auth_error", "rate_limited", "timeout")
            else f"fallback:{last_status}"
        )
        self._record_usage(
            task=task,
            prompt_tokens=0,
            output_tokens=0,
            latency_ms=(time.perf_counter() - started) * 1000.0,
            status=log_status,
        )
        return fallback_result

    def _execute_structured(
        self,
        *,
        task: str,
        payload: Any,
        prompt: str,
        schema: Type[TModel],
        fallback_fn: Callable[[], TModel],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
        post_validate: Optional[Callable[[TModel], TModel]] = None,
    ) -> TModel:
        def _parse(raw_text: str) -> TModel:
            parsed_obj = json.loads(raw_text)
            validated = schema.model_validate(parsed_obj)
            if post_validate is not None:
                validated = post_validate(validated)
            return validated

        return self._run_with_retries(
            task=task,
            payload=payload,
            prompt=prompt,
            fallback_fn=fallback_fn,
            parse_fn=_parse,
            response_schema=schema,
            system_instruction=system_instruction,
            temperature=temperature,
        )

    def generate_text(
        self,
        *,
        task: str,
        payload: Any,
        prompt: str,
        fallback_fn: Callable[[], str],
        system_instruction: Optional[str] = None,
        temperature: float = 0.4,
    ) -> str:
        """Sanitized free-text generation with timeout, retry, usage logging, and fallback."""
        return self._run_with_retries(
            task=task,
            payload=payload,
            prompt=prompt,
            fallback_fn=fallback_fn,
            parse_fn=lambda raw_text: raw_text,
            response_schema=None,
            system_instruction=system_instruction,
            temperature=temperature,
        )

    def generate_structured(
        self,
        *,
        task: str,
        payload: Any,
        prompt: str,
        schema: Type[TModel],
        fallback_fn: Callable[[], TModel],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
        post_validate: Optional[Callable[[TModel], TModel]] = None,
    ) -> TModel:
        """Public sanitized structured generation entrypoint."""
        return self._execute_structured(
            task=task,
            payload=payload,
            prompt=prompt,
            schema=schema,
            fallback_fn=fallback_fn,
            system_instruction=system_instruction,
            temperature=temperature,
            post_validate=post_validate,
        )

    # ── 5 M6 Gemini Capabilities ──────────────────────────────────────────────

    def explain_sonic_dna(self, profile_v2_summary: Dict[str, Any]) -> SonicDnaExplanationResponse:
        """Capability 1: Grounded natural-language explanation of a SonicDNA v2 profile."""
        clean_profile = sanitize_ai_payload(profile_v2_summary or {})
        archetype = str(clean_profile.get("archetype") or "Sonic Explorer")
        shadow = str(clean_profile.get("shadow_archetype") or "Balanced Listener")
        dimensions = clean_profile.get("dimensions") or clean_profile.get("genome") or {}
        if not isinstance(dimensions, dict):
            dimensions = {}

        ranked_dims = sorted(
            ((str(k), _coerce_float(v, 0.5)) for k, v in dimensions.items()),
            key=lambda kv: abs(kv[1] - 0.5),
            reverse=True,
        )
        top_traits = [k for k, _ in ranked_dims[:4]] or ["energy", "emotional_valence"]

        def _fallback() -> SonicDnaExplanationResponse:
            highlights = [
                f"{_humanize_dimension(k).title()} ({round(v * 100) if 0.0 <= v <= 1.0 else round(v, 2)})"
                for k, v in ranked_dims[:3]
            ] or ["Balanced energy and emotional resonance"]
            trait_text = ", ".join(_humanize_dimension(t) for t in top_traits[:3])
            return SonicDnaExplanationResponse(
                summary=(
                    f"Your {archetype} profile, tempered by {shadow} tendencies, "
                    f"is anchored by {trait_text}."
                ),
                dimension_highlights=highlights,
                listening_style=f"{archetype} with {shadow} counterbalance",
                grounded_traits=top_traits,
            )

        prompt = (
            "Explain this SonicDNA listener profile strictly using the provided archetype and numeric dimensions. "
            "Do not invent external facts or unprovided listening history.\n"
            f"Profile Summary: {json.dumps(clean_profile)}"
        )
        return self._execute_structured(
            task="explain_sonic_dna",
            payload=clean_profile,
            prompt=prompt,
            schema=SonicDnaExplanationResponse,
            fallback_fn=_fallback,
            system_instruction="You are a concise music psychologist explaining SonicDNA profile dimensions accurately.",
            temperature=0.35,
        )

    def rephrase_question(
        self,
        base_question: str,
        target_dimensions: List[str],
        listener_context: Optional[Dict[str, Any]] = None,
    ) -> RephrasedQuestionResponse:
        """
        Capability 2: Wording variation ONLY from approved templates and validated
        target dimensions, strictly rejecting any hallucinated new dimension.
        """
        validated_dims = validate_target_dimensions(target_dimensions)
        clean_context = sanitize_ai_payload(listener_context or {})
        clean_base = sanitize_ai_payload({"base_question": base_question})["base_question"]
        if not clean_base:
            raise ValueError("base_question must be non-empty")

        payload = {
            "base_question": clean_base,
            "target_dimensions": validated_dims,
            "listener_context": clean_context,
        }

        def _fallback() -> RephrasedQuestionResponse:
            idx = len(clean_base) % len(APPROVED_REPHRASE_TEMPLATES)
            template_id = list(APPROVED_REPHRASE_TEMPLATES.keys())[idx]
            core = clean_base[0].lower() + clean_base[1:] if len(clean_base) > 1 else clean_base.lower()
            rephrased = APPROVED_REPHRASE_TEMPLATES[template_id].format(prompt_core=core)
            dim_labels = ", ".join(_humanize_dimension(d) for d in validated_dims)
            return RephrasedQuestionResponse(
                question=rephrased[:240],
                hint=f"Focus on your instincts around {dim_labels}.",
                template_id=template_id,
                target_dimensions=list(validated_dims),
            )

        prompt = (
            "Rephrase the base question concisely while preserving its exact meaning.\n"
            f"Base Question: {clean_base}\n"
            f"Allowed Target Dimensions (use ONLY a non-empty subset of these exact keys): {json.dumps(validated_dims)}\n"
            f"Approved Template IDs (choose ONLY one): {json.dumps(list(APPROVED_REPHRASE_TEMPLATES.keys()))}\n"
            f"Listener Context: {json.dumps(clean_context)}"
        )

        return self._execute_structured(
            task="rephrase_question",
            payload=payload,
            prompt=prompt,
            schema=RephrasedQuestionResponse,
            fallback_fn=_fallback,
            system_instruction="Rephrase assessment questions using only the approved template IDs and exact allowed dimensions.",
            temperature=0.4,
            post_validate=lambda resp: validate_rephrase_response(resp, validated_dims, APPROVED_REPHRASE_TEMPLATES.keys()),
        )

    def explain_recommendation(
        self,
        track_meta: Dict[str, Any],
        profile_summary: Dict[str, Any],
        rank_factors: Optional[Dict[str, Any]] = None,
    ) -> RecommendationExplanationResponse:
        """Capability 3: Grounded track recommendation explanation referencing real features and rank factors."""
        payload = sanitize_ai_payload({
            "track_meta": track_meta or {},
            "profile_summary": profile_summary or {},
            "rank_factors": rank_factors or {},
        })
        t_meta = payload["track_meta"]
        p_sum = payload["profile_summary"]
        r_fac = payload["rank_factors"]

        def _fallback() -> RecommendationExplanationResponse:
            track_name = t_meta.get("track_name") or t_meta.get("name") or "This track"
            artist_name = t_meta.get("artist_name") or t_meta.get("artist") or "the artist"
            genre = t_meta.get("genre") or "its genre"
            archetype = p_sum.get("archetype") or "SonicDNA profile"

            matched: List[str] = []
            for key in ("energy", "emotional_valence", "acoustic_vs_electronic", "tempo_bpm", "novelty_score"):
                if key in t_meta and t_meta[key] is not None:
                    matched.append(f"{key}={t_meta[key]}")
            for key, val in sorted(r_fac.items(), key=lambda kv: _coerce_float(kv[1], 0.0), reverse=True)[:2]:
                matched.append(f"{key}={val}")
            if not matched:
                matched = [str(genre)]

            factor_note = ", ".join(matched[:3])
            return RecommendationExplanationResponse(
                reason=f"'{track_name}' by {artist_name} aligns with your {archetype} ({genre}) via {factor_note}.",
                matched_features=matched[:5],
                fit_summary=f"Grounded in {genre} texture and {factor_note}.",
            )

        prompt = (
            "Write a concise, factual explanation of why this track was recommended using ONLY the provided metadata, "
            "profile summary, and rank factors.\n"
            f"Track Metadata: {json.dumps(t_meta)}\n"
            f"Profile Summary: {json.dumps(p_sum)}\n"
            f"Rank Factors: {json.dumps(r_fac)}"
        )
        return self._execute_structured(
            task="explain_recommendation",
            payload=payload,
            prompt=prompt,
            schema=RecommendationExplanationResponse,
            fallback_fn=_fallback,
            system_instruction="Explain music recommendations factually from provided features and rank factors.",
            temperature=0.3,
        )

    def describe_characteristics(
        self,
        characteristics_dict: Dict[str, Any],
    ) -> CharacteristicsDescriptionResponse:
        """Capability 4: Translate numeric or symbolic sonic characteristics into musical descriptions."""
        clean_chars = sanitize_ai_payload(characteristics_dict or {})

        def _fallback() -> CharacteristicsDescriptionResponse:
            notes: Dict[str, str] = {}
            high_traits: List[str] = []
            for k, v in clean_chars.items():
                label = _humanize_dimension(k)
                if isinstance(v, (int, float)):
                    fv = float(v)
                    if k == "tempo_bpm" or (k == "tempo" and fv > 5.0):
                        level = "driving" if fv >= 120 else ("moderate" if fv >= 92 else "unhurried")
                        notes[k] = f"{level.title()} pacing around {round(fv)} BPM"
                    else:
                        norm = max(0.0, min(1.0, (fv + 2.0) / 4.0 if fv < 0.0 or fv > 1.0 else fv))
                        level = "pronounced" if norm >= 0.65 else ("restrained" if norm <= 0.35 else "balanced")
                        notes[k] = f"{level.title()} {label} ({round(norm * 100)}%)"
                        if norm >= 0.65:
                            high_traits.append(label)
                else:
                    notes[k] = f"{label.title()}: {v}"
            signature = " & ".join(high_traits[:2]) if high_traits else "balanced sonic texture"
            overview = (
                f"Characterized by {signature}, balancing "
                f"{len(clean_chars)} musical attributes."
                if clean_chars
                else "Balanced musical profile across core sonic dimensions."
            )
            return CharacteristicsDescriptionResponse(
                overview=overview,
                characteristic_notes=notes,
                sonic_signature=signature,
            )

        prompt = (
            "Translate these sonic characteristics into concise, accurate musical descriptions.\n"
            f"Characteristics: {json.dumps(clean_chars)}"
        )
        return self._execute_structured(
            task="describe_characteristics",
            payload=clean_chars,
            prompt=prompt,
            schema=CharacteristicsDescriptionResponse,
            fallback_fn=_fallback,
            system_instruction="Describe musical characteristics clearly without inventing unsupported traits.",
            temperature=0.3,
        )

    def generate_discovery_narrative(
        self,
        profile_summary: Dict[str, Any],
        mode: str = "discovery",
        region: str = "global_english",
    ) -> DiscoveryNarrativeResponse:
        """Capability 5: User-facing discovery narrative for a mode and cultural region."""
        payload = sanitize_ai_payload({
            "profile_summary": profile_summary or {},
            "mode": str(mode or "discovery").strip() or "discovery",
            "region": str(region or "global_english").strip() or "global_english",
        })
        p_sum = payload["profile_summary"]
        clean_mode = payload["mode"]
        clean_region = payload["region"]

        def _fallback() -> DiscoveryNarrativeResponse:
            archetype = p_sum.get("archetype") or "SonicDNA Explorer"
            region_label = (
                clean_region.replace("_", " ").title()
                if clean_region.lower() not in {"global_english", "none", ""}
                else "Global Horizons"
            )
            mood = p_sum.get("mood")
            mood_clause = f" tuned to a {mood} mood" if mood else ""
            narrative = (
                f"Crafted for your {archetype} identity in {clean_mode} mode, "
                f"this journey explores {region_label}{mood_clause}."
            )
            return DiscoveryNarrativeResponse(
                narrative=narrative,
                mode=clean_mode,
                region=clean_region,
                exploration_theme=f"{region_label} — {clean_mode.title()}",
            )

        prompt = (
            "Write a concise, engaging 2-sentence discovery narrative grounded in this listener profile, mode, and region.\n"
            f"Profile Summary: {json.dumps(p_sum)}\n"
            f"Mode: {clean_mode}\n"
            f"Region: {clean_region}"
        )
        return self._execute_structured(
            task="generate_discovery_narrative",
            payload=payload,
            prompt=prompt,
            schema=DiscoveryNarrativeResponse,
            fallback_fn=_fallback,
            system_instruction="Write vivid yet concise user-facing music discovery narratives.",
            temperature=0.45,
        )

    # ── M10 Natural-Language & Playlist Capabilities ──────────────────────────

    def parse_nl_music_request(
        self,
        user_query: str,
        profile_summary: Optional[Dict[str, Any]] = None,
    ) -> NaturalLanguageMusicIntent:
        """
        M10/M11.8 Capability 1: Parse a natural-language music/playlist request into a
        strictly validated `NaturalLanguageMusicIntent` with prompt-injection
        stripping, Spotify sanitization, strict anti-hallucination stripping of any
        injected tracks/video_ids/URLs, and deterministic offline fallback.
        """
        assert_no_spotify_data({"user_query": user_query})
        clean_profile = sanitize_ai_payload(profile_summary or {})
        sanitized_query, injection_detected = _sanitize_nl_query(user_query)

        fallback_intent = _deterministic_parse_nl_intent(
            sanitized_query,
            injection_detected,
            clean_profile,
        )

        def _parse_nl_json(raw_text: str) -> NaturalLanguageMusicIntent:
            parsed_obj = json.loads(raw_text)
            if not isinstance(parsed_obj, dict):
                raise ValueError("NL intent JSON must be an object")
            # Strip any hallucinated track/video_id/URL/provider fields before validation
            sanitized_obj = {
                k: v
                for k, v in parsed_obj.items()
                if str(k).strip().lower() not in _HALLUCINATED_ENTITY_KEYS
            }
            validated = NaturalLanguageMusicIntent.model_validate(sanitized_obj)
            return _post_validate(validated)

        def _post_validate(resp: NaturalLanguageMusicIntent) -> NaturalLanguageMusicIntent:
            assert_no_spotify_data(resp)
            _validate_no_fabricated_urls_or_tracks(resp)
            if any(pat.search(resp.sanitized_focus or "") for pat in _INJECTION_PATTERNS):
                raise ValueError("Prompt-injection text leaked into sanitized_focus")
            resp.prompt_injection_detected = bool(resp.prompt_injection_detected or injection_detected)
            if not resp.sanitized_focus.strip():
                resp.sanitized_focus = sanitized_query
            if resp.language and resp.language.strip().lower() in {"any", "all", "none", "null", "unspecified"}:
                resp.language = None
            if resp.vocal_preference in {"minimal_vocal", "mixed"} and (resp.language or "").strip().lower() == "instrumental":
                resp.language = None
            # Backfill deterministic fields if Gemini omitted them
            if not resp.language and fallback_intent.language:
                resp.language = fallback_intent.language
            if not resp.era and fallback_intent.era:
                resp.era = fallback_intent.era
            if not resp.artist and fallback_intent.artist:
                resp.artist = fallback_intent.artist
            if not resp.instruments and fallback_intent.instruments:
                resp.instruments = list(fallback_intent.instruments)
            if not resp.tempo and fallback_intent.tempo:
                resp.tempo = fallback_intent.tempo
            if not resp.energy and fallback_intent.energy:
                resp.energy = fallback_intent.energy
            if not resp.search_queries and fallback_intent.search_queries:
                resp.search_queries = list(fallback_intent.search_queries)
            if fallback_intent.allow_multilingual:
                resp.allow_multilingual = True
            if not fallback_intent.allow_instrumental:
                resp.allow_instrumental = False
            return resp

        prompt = (
            "Parse this sanitized listener music request into structured musical intent.\n"
            f"Allowed target_dimensions keys ONLY: {json.dumps(list(CANONICAL_MUSICAL_DIMENSIONS))}\n"
            "Prefer canonical genres from: "
            '["ambient", "chiptune", "classical", "electronic", "folk", "indie", "jazz", "latin", "lo-fi", "rock", "world"].\n'
            "Set language to null unless a spoken/lyric language is explicitly requested (or strictly instrumental/wordless is asked); "
            "recognize regional industry terms (Kollywood->Tamil, Mollywood->Malayalam, Tollywood->Telugu, Sandalwood->Kannada, Bollywood->Hindi).\n"
            "for 'minimal vocals', set vocal_preference='minimal_vocal' and leave language=null; "
            "for requests asking for both singing/vocals and instrumentals, set vocal_preference='mixed' and leave language=null.\n"
            "Provide up to 5 clean YouTube Music search_queries (e.g. separate queries for film music and indie artists when requested).\n"
            "NEVER output tracks, video_ids, URLs, streaming links, provider availability, or unknown dimension keys.\n"
            f"Sanitized Request: {sanitized_query}\n"
            f"Listener Profile Summary: {json.dumps(clean_profile)}"
        )
        return self._run_with_retries(
            task="parse_nl_music_request",
            payload={"sanitized_query": sanitized_query, "profile_summary": clean_profile},
            prompt=prompt,
            fallback_fn=lambda: fallback_intent,
            parse_fn=_parse_nl_json,
            response_schema=NaturalLanguageMusicIntent,
            system_instruction=(
                "You extract structured musical preferences using ONLY canonical SonicDNA dimensions. "
                "Never output tracks, video IDs, URLs, provider availability, or non-canonical dimension keys."
            ),
            temperature=0.15,
        )

    def generate_playlist_metadata(
        self,
        tracks_meta: List[Dict[str, Any]],
        request_summary: Dict[str, Any],
        profile_summary: Optional[Dict[str, Any]] = None,
    ) -> PlaylistNarrativeResponse:
        """
        M10 Capability 2: Generate a grounded playlist title, description, and
        curator note referencing ONLY the supplied eligible catalog tracks.
        """
        clean_payload = sanitize_ai_payload({
            "tracks_meta": tracks_meta or [],
            "request_summary": request_summary or {},
            "profile_summary": profile_summary or {},
        })

        eligible_track_ids: List[str] = []
        compact_tracks: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()

        for item in clean_payload["tracks_meta"]:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("track_id") or item.get("id") or "").strip()
            if tid and tid not in seen_ids:
                seen_ids.add(tid)
                eligible_track_ids.append(tid)
            if len(compact_tracks) < 25:
                compact_tracks.append({
                    "track_id": tid,
                    "track_name": item.get("track_name") or item.get("name") or "",
                    "artist_name": item.get("artist_name") or item.get("artist") or "",
                    "genre": item.get("genre") or item.get("raw_genre") or "",
                    "region": item.get("region") or "",
                    "energy": item.get("energy"),
                    "tempo_bpm": item.get("tempo_bpm"),
                })

        eligible_set = set(eligible_track_ids)
        req_sum = clean_payload["request_summary"]
        prof_sum = clean_payload["profile_summary"]

        def _fallback() -> PlaylistNarrativeResponse:
            mood = str(req_sum.get("mood") or "").strip()
            activity = str(req_sum.get("activity") or "").replace("_", " ").strip()
            progression = str(req_sum.get("energy_progression") or "").replace("_", " ").strip()
            genres = [str(g).strip() for g in (req_sum.get("genres") or []) if str(g).strip()]
            archetype = str(prof_sum.get("archetype") or "").strip()

            title_parts = [p.title() for p in (mood, genres[0] if genres else "", activity or "Session") if p]
            title = " ".join(title_parts[:3]) or "SonicDNA Curated Mix"

            track_genres = list(dict.fromkeys(str(t["genre"]).strip() for t in compact_tracks if t.get("genre")))[:3]
            sample_artists = list(dict.fromkeys(str(t["artist_name"]).strip() for t in compact_tracks if t.get("artist_name")))[:3]
            genre_phrase = ", ".join(track_genres or genres or ["curated independent tracks"])
            artist_phrase = ", ".join(sample_artists) if sample_artists else "independent catalog artists"
            prog_phrase = f" shaped as a {progression}" if progression and progression != "steady" else ""
            arch_phrase = f" for your {archetype} profile" if archetype else ""

            description = (
                f"A {len(compact_tracks)}-track {genre_phrase} selection{prog_phrase}{arch_phrase}."
            )
            curator_note = (
                f"Anchored by {artist_phrase}, sequenced strictly from verified catalog matches."
            )
            return PlaylistNarrativeResponse(
                title=title[:80],
                description=description,
                curator_note=curator_note,
                grounded_track_ids=eligible_track_ids[:8],
            )

        def _post_validate(resp: PlaylistNarrativeResponse) -> PlaylistNarrativeResponse:
            assert_no_spotify_data(resp)
            for txt in (resp.title, resp.description, resp.curator_note):
                if _URL_OR_FABRICATED_TRACK_RE.search(txt or ""):
                    raise ValueError("URL rejected in playlist metadata")
            if not resp.title.strip() or not resp.description.strip():
                raise ValueError("Empty title or description in playlist metadata")
            # Strip any track IDs not present in the supplied eligible catalog tracks
            filtered_ids: List[str] = []
            seen_out: set[str] = set()
            for raw_id in resp.grounded_track_ids:
                tid = str(raw_id).strip()
                if tid in eligible_set and tid not in seen_out:
                    seen_out.add(tid)
                    filtered_ids.append(tid)
            resp.grounded_track_ids = filtered_ids
            return resp

        prompt = (
            "Generate a cohesive playlist title, concise description, and brief curator note summarizing ONLY "
            "the supplied eligible catalog tracks. Only cite track_id values present in eligible_track_ids.\n"
            f"Eligible Track IDs: {json.dumps(eligible_track_ids)}\n"
            f"Tracks Metadata: {json.dumps(compact_tracks)}\n"
            f"Request Summary: {json.dumps(req_sum)}\n"
            f"Profile Summary: {json.dumps(prof_sum)}"
        )
        return self._execute_structured(
            task="generate_playlist_metadata",
            payload={
                "tracks_meta": compact_tracks,
                "request_summary": req_sum,
                "profile_summary": prof_sum,
            },
            prompt=prompt,
            schema=PlaylistNarrativeResponse,
            fallback_fn=_fallback,
            system_instruction="Summarize only the supplied catalog tracks; never invent track IDs or external tracks.",
            temperature=0.35,
            post_validate=_post_validate,
        )

    def explain_nl_recommendations(
        self,
        user_query: str,
        intent: Dict[str, Any],
        selected_tracks: List[Dict[str, Any]],
    ) -> DiscoveryNarrativeResponse:
        """
        M10 Capability 3: Produce a concise grounded explanation of how the
        selected catalog tracks fit the natural-language query and parsed intent.
        """
        assert_no_spotify_data({
            "user_query": user_query,
            "intent": intent or {},
            "selected_tracks": selected_tracks or [],
        })
        sanitized_query, _ = _sanitize_nl_query(user_query)
        clean_payload = sanitize_ai_payload({
            "sanitized_query": sanitized_query,
            "intent": intent or {},
            "selected_tracks": selected_tracks or [],
        })

        clean_intent = clean_payload["intent"]
        compact_tracks: List[Dict[str, Any]] = []
        for t in clean_payload["selected_tracks"][:10]:
            if not isinstance(t, dict):
                continue
            compact_tracks.append({
                "track_id": str(t.get("track_id") or t.get("id") or "").strip(),
                "track_name": str(t.get("track_name") or t.get("name") or "").strip(),
                "artist_name": str(t.get("artist_name") or t.get("artist") or "").strip(),
                "genre": str(t.get("genre") or t.get("raw_genre") or "").strip(),
                "region": str(t.get("region") or "").strip(),
            })

        mode = str(clean_intent.get("discovery_mode") or "mood_discovery").strip() or "mood_discovery"
        region = str(clean_intent.get("region") or "global").strip() or "global"

        def _fallback() -> DiscoveryNarrativeResponse:
            highlights = [
                f"'{t['track_name']}' by {t['artist_name']}"
                for t in compact_tracks[:3]
                if t.get("track_name") and t.get("artist_name")
            ]
            tracks_clause = ", ".join(highlights) if highlights else f"{len(compact_tracks)} catalog tracks"
            mood = clean_intent.get("mood")
            activity = str(clean_intent.get("activity") or "").replace("_", " ").strip()
            prog = str(clean_intent.get("energy_progression") or "").replace("_", " ").strip()
            focus_bits = [bit for bit in (mood, activity, prog if prog != "steady" else "") if bit]
            focus_str = ", ".join(focus_bits) if focus_bits else sanitized_query
            return DiscoveryNarrativeResponse(
                narrative=(
                    f"Selected {len(compact_tracks)} verified catalog tracks — including {tracks_clause} — "
                    f"to match your request for {focus_str}."
                ),
                mode=mode,
                region=region,
                exploration_theme=f"{mode.replace('_', ' ').title()} — {focus_str[:60]}",
            )

        def _post_validate(resp: DiscoveryNarrativeResponse) -> DiscoveryNarrativeResponse:
            assert_no_spotify_data(resp)
            if _URL_OR_FABRICATED_TRACK_RE.search(resp.narrative or ""):
                raise ValueError("URL rejected in NL recommendation narrative")
            if not resp.narrative.strip():
                raise ValueError("Empty narrative in NL recommendation explanation")
            if not resp.mode.strip():
                resp.mode = mode
            if not resp.region.strip():
                resp.region = region
            return resp

        prompt = (
            "Write a concise, grounded 2-sentence summary explaining how ONLY the supplied selected_tracks "
            "fit the listener's natural-language request and intent. Do not invent unavailable tracks.\n"
            f"Sanitized Request: {sanitized_query}\n"
            f"Parsed Intent: {json.dumps(clean_intent)}\n"
            f"Selected Tracks: {json.dumps(compact_tracks)}"
        )
        return self._execute_structured(
            task="explain_nl_recommendations",
            payload={
                "sanitized_query": sanitized_query,
                "intent": clean_intent,
                "selected_tracks": compact_tracks,
            },
            prompt=prompt,
            schema=DiscoveryNarrativeResponse,
            fallback_fn=_fallback,
            system_instruction="Explain why the supplied catalog tracks match the listener request without inventing new tracks.",
            temperature=0.35,
            post_validate=_post_validate,
        )
