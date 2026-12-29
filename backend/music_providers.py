"""
music_providers.py — Capability-Separated Music Provider Registry & Adaptive Router (M11.2 / M11.3).

Provides a unified, strictly capability-separated abstraction over:
- `LocalCatalogProvider`: Verified local/direct licensed audio (`real_catalog.load_real_catalog`)
- `YTMusicDiscoveryProvider`: Unofficial YouTube Music discovery via `ytmusicapi` (no direct audio)
- `YouTubeEmbedPlaybackAdapter`: Official YouTube oEmbed + `youtube-nocookie.com` iframe embed
- `JamendoProvider`: Official Jamendo v3 API (enabled strictly when `JAMENDO_CLIENT_ID` is set)
- `ProviderRegistry`: Cross-provider search, capability matrix, and deduplication
- `AdaptiveQueryRouter`: Intent-aware parallel query routing, circuit breaker, TTL cache, and version-aware deduplication
"""

from __future__ import annotations

import logging
import math
import os
import re
import threading
import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

import httpx

from real_catalog import load_real_catalog

try:
    import language_intelligence as _lang_intel
except ImportError:
    _lang_intel = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

VALID_AVAILABILITY_STATES = frozenset({
    "verified_playable",
    "embedded_playback_candidate",
    "discovery_only",
})

VALID_PLAYBACK_MODES = frozenset({
    "direct_audio",
    "youtube_embed",
    "external_handoff",
})

VALID_VOCAL_STATUSES = frozenset({
    "vocal",
    "instrumental",
    "minimal_vocal",
    "mixed",
    "unknown",
})

VALID_RECORDING_VERSIONS = frozenset({
    "original",
    "remaster",
    "remix",
    "live",
    "acoustic",
    "instrumental",
    "cover",
})

VALID_QUERY_INTENTS = frozenset({
    "mainstream_artist",
    "independent",
    "instrumental",
    "regional_indian",
    "exact_track",
    "similar_track",
    "mood",
    "general",
})

VALID_SONG_CATEGORIES = frozenset({
    "mainstream_vocal_song",
    "popular_vocal_song",
    "classic_vocal_song",
    "independent_vocal_song",
    "instrumental_song",
    "instrumental_beat",
    "karaoke",
    "backing_track",
    "cover",
    "remix",
    "live_performance",
    "unknown",
})

VALID_POPULARITY_TIERS = frozenset({
    "currently_trending",
    "recently_popular",
    "established_popular",
    "classic",
    "standard",
})

VALID_DISCOVERY_BUCKETS = frozenset({
    "standard",
    "latest_release",
    "hidden_gem",
    "trending",
    "classic",
    "core_match",
})

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,32}$")
YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
PRIMARY_DISCOVERY_PROVIDER = "ytmusic_discovery"
_WHITESPACE_RE = re.compile(r"\s+")


def is_valid_youtube_video_id(video_id: Any) -> bool:
    """Strictly validate a real YouTube video ID (`^[A-Za-z0-9_-]{11}$`)."""
    text = str(video_id or "").strip()
    return bool(YOUTUBE_VIDEO_ID_RE.match(text))


_LANG_ALIAS_MAP: Dict[str, str] = {
    "tamil": "Tamil",
    "kollywood": "Tamil",
    "ta": "Tamil",
    "tam": "Tamil",
    "hindi": "Hindi",
    "bollywood": "Hindi",
    "hi": "Hindi",
    "hin": "Hindi",
    "malayalam": "Malayalam",
    "mollywood": "Malayalam",
    "ml": "Malayalam",
    "mal": "Malayalam",
    "telugu": "Telugu",
    "tollywood": "Telugu",
    "te": "Telugu",
    "tel": "Telugu",
    "kannada": "Kannada",
    "sandalwood": "Kannada",
    "kn": "Kannada",
    "kan": "Kannada",
    "bengali": "Bengali",
    "bangla": "Bengali",
    "bn": "Bengali",
    "punjabi": "Punjabi",
    "pa": "Punjabi",
    "marathi": "Marathi",
    "mr": "Marathi",
    "gujarati": "Gujarati",
    "gu": "Gujarati",
    "urdu": "Urdu",
    "ur": "Urdu",
    "arabic": "Arabic",
    "ar": "Arabic",
    "english": "English",
    "en": "English",
    "spanish": "Spanish",
    "es": "Spanish",
    "french": "French",
    "fr": "French",
    "portuguese": "Portuguese",
    "pt": "Portuguese",
    "japanese": "Japanese",
    "ja": "Japanese",
    "korean": "Korean",
    "ko": "Korean",
    "german": "German",
    "de": "German",
    "italian": "Italian",
    "it": "Italian",
    "instrumental": "Instrumental",
}

_UNICODE_SCRIPT_LANGS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"[\u0B80-\u0BFF]"), "Tamil"),
    (re.compile(r"[\u0D00-\u0D7F]"), "Malayalam"),
    (re.compile(r"[\u0C00-\u0C7F]"), "Telugu"),
    (re.compile(r"[\u0C80-\u0CFF]"), "Kannada"),
    (re.compile(r"[\u0980-\u09FF]"), "Bengali"),
    (re.compile(r"[\u0A00-\u0A7F]"), "Punjabi"),
    (re.compile(r"[\u0900-\u097F]"), "Hindi"),
    (re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]"), "Arabic"),
    (re.compile(r"[\u3040-\u30FF]"), "Japanese"),
    (re.compile(r"[\uAC00-\uD7AF]"), "Korean"),
)

_EXPLICIT_LANG_TOKEN_RE: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:tamil|kollywood)\b", re.IGNORECASE), "Tamil"),
    (re.compile(r"\b(?:malayalam|mollywood)\b", re.IGNORECASE), "Malayalam"),
    (re.compile(r"\b(?:telugu|tollywood)\b", re.IGNORECASE), "Telugu"),
    (re.compile(r"\b(?:kannada|sandalwood)\b", re.IGNORECASE), "Kannada"),
    (re.compile(r"\b(?:hindi|bollywood)\b", re.IGNORECASE), "Hindi"),
    (re.compile(r"\b(?:bengali|bangla)\b", re.IGNORECASE), "Bengali"),
    (re.compile(r"\bpunjabi\b", re.IGNORECASE), "Punjabi"),
    (re.compile(r"\bmarathi\b", re.IGNORECASE), "Marathi"),
    (re.compile(r"\barabic\b", re.IGNORECASE), "Arabic"),
    (re.compile(r"\bspanish\b", re.IGNORECASE), "Spanish"),
    (re.compile(r"\bjapanese\b", re.IGNORECASE), "Japanese"),
    (re.compile(r"\bkorean\b", re.IGNORECASE), "Korean"),
    (re.compile(r"\bfrench\b", re.IGNORECASE), "French"),
)

_LANG_COMPAT_GROUPS: Dict[str, frozenset[str]] = {
    "Tamil": frozenset({"Tamil"}),
    "Hindi": frozenset({"Hindi"}),
    "Malayalam": frozenset({"Malayalam"}),
    "Telugu": frozenset({"Telugu"}),
    "Kannada": frozenset({"Kannada"}),
    "Bengali": frozenset({"Bengali"}),
    "Punjabi": frozenset({"Punjabi"}),
    "Arabic": frozenset({"Arabic"}),
}


def normalize_language_label(value: Optional[str]) -> Optional[str]:
    """Normalize language names, regional film industry aliases, or ISO codes."""
    raw = str(value or "").strip().lower()
    if not raw or raw in {"unknown", "unspecified", "none", "null", "any", "all"}:
        return None
    if raw in _LANG_ALIAS_MAP:
        return _LANG_ALIAS_MAP[raw]
    for alias, canonical in _LANG_ALIAS_MAP.items():
        if len(alias) >= 4 and re.search(rf"\b{re.escape(alias)}\b", raw):
            return canonical
    return raw.title()


def detect_track_language(
    title: str,
    artist: str = "",
    album: str = "",
    explicit_language: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Detect track language metadata using `language_intelligence` if available,
    otherwise falling back to inline Unicode script and explicit-token detection.
    """
    if _lang_intel is not None:
        classify_fn = getattr(_lang_intel, "classify_track_language", None)
        if callable(classify_fn):
            try:
                res = classify_fn(
                    {
                        "title": title,
                        "artist": artist,
                        "album": album,
                        "language": explicit_language,
                    }
                )
                if isinstance(res, dict) and res.get("language"):
                    out = dict(res)
                    norm_lbl = normalize_language_label(out.get("language"))
                    if norm_lbl:
                        out["language"] = norm_lbl
                    if out.get("source") == "script":
                        out["source"] = "unicode_script"
                    return out
            except Exception:
                pass

    text = " ".join(p for p in (str(title or ""), str(artist or ""), str(album or "")) if p)
    for pattern, lang_name in _UNICODE_SCRIPT_LANGS:
        if pattern.search(text):
            return {"language": lang_name, "confidence": 0.95, "source": "unicode_script"}

    for pattern, lang_name in _EXPLICIT_LANG_TOKEN_RE:
        if pattern.search(text):
            return {"language": lang_name, "confidence": 0.78, "source": "metadata_keyword"}

    norm_explicit = normalize_language_label(explicit_language)
    if norm_explicit:
        return {"language": norm_explicit, "confidence": 0.70, "source": "explicit_metadata"}

    return {"language": "unknown", "confidence": 0.0, "source": "none"}


def is_language_mismatch(
    requested_language: Optional[str],
    detected_language: Optional[str] = None,
    *,
    title: str = "",
    artist: str = "",
    album: str = "",
    allow_multilingual: bool = False,
) -> bool:
    """
    Return True when a track clearly conflicts with `requested_language`
    (e.g., Arabic track returned for a Tamil query) and `allow_multilingual=False`.
    """
    if allow_multilingual:
        return False
    req_norm = normalize_language_label(requested_language)
    if not req_norm or req_norm == "Instrumental":
        return False

    if _lang_intel is not None:
        match_fn = getattr(_lang_intel, "matches_language_constraint", None)
        if callable(match_fn):
            try:
                track_dict = {
                    "title": title,
                    "artist": artist,
                    "album": album,
                    "language": detected_language,
                }
                allowed, _mult, reason = match_fn(
                    track_dict,
                    req_norm,
                    allow_multilingual=allow_multilingual,
                    allow_instrumental=True,
                )
                # Unknown/ambiguous tracks with no contradictory signals are NOT dropped here
                # (strict callers like nl_discovery filter unknown/unspecified separately).
                if reason.startswith("ambiguous_or_unknown"):
                    return False
                return not bool(allowed)
            except Exception:
                pass

    det_info = detect_track_language(title, artist=artist, album=album, explicit_language=detected_language)
    det_norm = normalize_language_label(det_info.get("language"))
    det_conf = float(det_info.get("confidence") or 0.0)

    if not det_norm or det_norm == "Instrumental" or det_conf < 0.65:
        return False

    return det_norm.lower() != req_norm.lower()


def enrich_track_language(
    track: "ProviderTrack",
    *,
    requested_language: Optional[str] = None,
) -> "ProviderTrack":
    """
    Enrich a `ProviderTrack`'s `language` field from script/keyword signals
    without overwriting strong explicit metadata with `unknown`.
    """
    det = detect_track_language(
        track.track_name,
        artist=track.artist_name,
        album=track.album,
        explicit_language=track.language,
    )
    if det.get("contradictory_signals") and str(track.language or "").strip().lower() in {"en", "english"}:
        script_det = detect_track_language(
            track.track_name,
            artist=track.artist_name,
            album=track.album,
            explicit_language=None,
        )
        if script_det.get("source") == "unicode_script":
            det = script_det
    det_lang = str(det.get("language") or "unknown")
    det_src = str(det.get("source") or "none")
    if det_src in {"unicode_script", "metadata_keyword"}:
        track.language = det_lang
    elif track.language in {"", "unknown", "unspecified"} and det_lang != "unknown":
        track.language = det_lang
    _ = requested_language
    return track


def build_language_aware_query(query: str, language: Optional[str] = None) -> str:
    """
    Build a clean language-aware query without duplicating an already-present
    language token or regional industry alias.
    """
    clean_q = _WHITESPACE_RE.sub(" ", str(query or "").strip())
    norm_lang = normalize_language_label(language)
    if not clean_q:
        return f"{norm_lang} songs" if norm_lang and norm_lang != "Instrumental" else ""
    if not norm_lang or norm_lang in {"English", "Instrumental"}:
        return clean_q

    q_low = clean_q.lower()
    if norm_lang.lower() in q_low:
        return clean_q

    alias_present = any(
        canon == norm_lang and len(alias) >= 4 and re.search(rf"\b{re.escape(alias)}\b", q_low)
        for alias, canon in _LANG_ALIAS_MAP.items()
    )
    if alias_present:
        return clean_q
    return f"{norm_lang} {clean_q}"


def score_track_relevance(
    track: "ProviderTrack",
    query: str,
    *,
    language: Optional[str] = None,
    allow_multilingual: bool = False,
) -> float:
    """
    Compute a deterministic relevance score for ranking search candidates.
    Rewards query token overlap, exact/primary language match, YouTube Music
    discovery primacy, and real-song categories; penalizes language mismatches
    and karaoke/backing/beat noise.
    """
    q_tokens = set(_normalize_text(query).split())
    title_norm = _normalize_text(track.track_name)
    artist_norm = _normalize_text(track.artist_name)
    album_norm = _normalize_text(track.album)
    haystack = f"{title_norm} {artist_norm} {album_norm}".strip()

    score = 0.0
    if q_tokens:
        overlap = sum(1 for tok in q_tokens if tok in haystack)
        score += 0.45 * (overlap / len(q_tokens))
        title_overlap = sum(1 for tok in q_tokens if tok in title_norm)
        artist_overlap = sum(1 for tok in q_tokens if tok in artist_norm)
        score += 0.18 * (title_overlap / len(q_tokens))
        score += 0.12 * (artist_overlap / len(q_tokens))

    norm_req = normalize_language_label(language)
    if norm_req and norm_req != "Instrumental":
        det_info = detect_track_language(
            track.track_name,
            artist=track.artist_name,
            album=track.album,
            explicit_language=track.language,
        )
        det_norm = normalize_language_label(det_info.get("language"))
        if det_norm == norm_req:
            score += 0.25 if det_info.get("source") in {"unicode_script", "metadata_keyword"} else 0.15
        elif is_language_mismatch(
            norm_req,
            track.language,
            title=track.track_name,
            artist=track.artist_name,
            album=track.album,
            allow_multilingual=allow_multilingual,
        ):
            score -= 0.75

    if track.provider_id == PRIMARY_DISCOVERY_PROVIDER:
        score += 0.06
    elif track.provider_id == "youtube_data_v3":
        score += 0.03

    if track.song_category in {
        "mainstream_vocal_song",
        "popular_vocal_song",
        "classic_vocal_song",
        "independent_vocal_song",
        "instrumental_song",
    }:
        score += 0.08
    elif track.song_category in {"karaoke", "backing_track", "instrumental_beat"}:
        score -= 0.35

    return round(score, 4)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]")
_SECRET_KV_RE = re.compile(
    r"(?<![A-Za-z0-9_])((?:[A-Za-z0-9_]*_)?(?:key|client_id|token|secret|password|authorization))=([^&\s]+)",
    re.IGNORECASE,
)
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE)

_DEFAULT_TIMEOUT_SEC = 8.0
_DEFAULT_OEMBED_TTL_SEC = 3600.0
_YOUTUBE_OEMBED_ENDPOINT = "https://www.youtube.com/oembed"
_YOUTUBE_DATA_V3_SEARCH_ENDPOINT = "https://www.googleapis.com/youtube/v3/search"
_JAMENDO_TRACKS_ENDPOINT = "https://api.jamendo.com/v3.0/tracks/"

_NOISE_SUFFIX_RE = re.compile(
    r"\s*[\(\[]"
    r"(?:official\s*(?:music\s*)?(?:video|audio|lyric\s*video|visualizer)|"
    r"lyrics?|hd|4k|hq|full\s*audio|audio\s*only|video\s*clip|"
    r"feat\.?\s+[^\)\]]+|ft\.?\s+[^\)\]]+|featuring\s+[^\)\]]+)"
    r"[\)\]]",
    re.IGNORECASE,
)
_DASH_NOISE_RE = re.compile(
    r"\s*[-–—]\s*(?:official\s*(?:music\s*)?(?:video|audio)|lyric\s*video|lyrics?|visualizer)\s*$",
    re.IGNORECASE,
)
_VERSION_PAREN_RE = re.compile(
    r"\s*[\(\[]"
    r"(?:(?:\d{4}\s+)?remaster(?:ed)?(?:\s+\d{4})?|"
    r"live(?:\s+(?:at|from|in)\s+[^\)\]]+)?|unplugged|acoustic(?:\s+version)?|stripped|"
    r"[^\)\]]*\b(?:remix|rework|vip\s*mix|dub\s*mix|club\s*mix|extended\s*mix)\b[^\)\]]*|"
    r"instrumental(?:\s+version)?|karaoke|backing\s+track|"
    r"[^\)\]]*\bcover\b[^\)\]]*)"
    r"[\)\]]",
    re.IGNORECASE,
)
_VERSION_DASH_RE = re.compile(
    r"\s*[-–—]\s*(?:(?:\d{4}\s+)?remaster(?:ed)?(?:\s+\d{4})?|"
    r"live(?:\s+(?:at|from|in)\s+.*)?|acoustic(?:\s+version)?|"
    r".*\b(?:remix|rework)\b.*|instrumental(?:\s+version)?|cover)\s*$",
    re.IGNORECASE,
)


def _redact_error_text(value: Any, max_len: int = 200) -> str:
    """Redact potential secrets/tokens from error messages before storing."""
    text = str(value or "").strip()
    if not text:
        return ""
    text = _SECRET_KV_RE.sub(r"\1=[REDACTED]", text)
    text = _BEARER_RE.sub("Bearer [REDACTED]", text)
    if len(text) > max_len:
        text = text[: max_len - 3] + "..."
    return text


def _is_valid_http_url(url: Any) -> bool:
    """Return True if `url` is a well-formed http/https URL."""
    text = str(url or "").strip()
    if not text or any(ch.isspace() for ch in text):
        return False
    try:
        parsed = urlparse(text)
    except Exception:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def detect_recording_version(
    title: str,
    album: Optional[str] = None,
    tags: Optional[Sequence[str]] = None,
) -> str:
    """
    Detect the recording version of a track from title, album, and tags.

    Returns one of: `original`, `remaster`, `remix`, `live`, `acoustic`, `instrumental`, `cover`.
    """
    title_str = str(title or "").lower()
    album_str = str(album or "").lower()
    tags_str = " ".join(str(t or "").lower() for t in (tags or []))
    combined = f"{title_str} {album_str} {tags_str}".strip()

    if not combined:
        return "original"

    if re.search(r"\b(remix(?:ed|es)?|rework|vip\s+mix|dub\s+mix|club\s+mix|extended\s+mix)\b", combined):
        return "remix"
    if re.search(r"\b(live|live\s+at|live\s+from|live\s+in|in\s+concert)\b", title_str) or re.search(
        r"\b(live\s+album|live\s+at|live\s+from|live\s+in)\b", combined
    ):
        return "live"
    if re.search(r"\b(acoustic|unplugged|stripped)\b", combined):
        return "acoustic"
    if re.search(r"\b(instrumental|karaoke|backing\s+track|no\s+vocals)\b", combined):
        return "instrumental"
    if re.search(r"\b(cover|cover\s+version|tribute\s+to)\b", title_str) or re.search(
        r"\bcover\s+version\b", combined
    ):
        return "cover"
    if re.search(r"\b(remaster(?:ed)?|anniversary\s+edition)\b", combined):
        return "remaster"
    return "original"


def normalize_recording_identity(
    artist: str,
    title: str,
    version: Optional[str] = None,
    duration_sec: Optional[float] = None,
) -> Tuple[str, str, str]:
    """
    Normalize `(artist, title, version)` into a canonical cross-provider identity key.

    Strips video/audio noise suffixes (e.g. `(Official Video)`) so identical recordings
    deduplicate across Jamendo, YouTube, and Local, while preserving distinct recording
    versions (`live` vs `original` vs `remix` vs `acoustic`) so they are NEVER merged.
    """
    raw_title = str(title or "").strip()
    resolved_version = (
        str(version).strip().lower()
        if version and str(version).strip().lower() in VALID_RECORDING_VERSIONS
        else detect_recording_version(raw_title)
    )

    cleaned_title = _NOISE_SUFFIX_RE.sub("", raw_title)
    cleaned_title = _DASH_NOISE_RE.sub("", cleaned_title)
    cleaned_title = _VERSION_PAREN_RE.sub("", cleaned_title)
    cleaned_title = _VERSION_DASH_RE.sub("", cleaned_title)

    # Also strip trailing `feat. ...` outside parentheses
    cleaned_title = re.sub(r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$", "", cleaned_title, flags=re.IGNORECASE)
    norm_title = _normalize_text(cleaned_title) or _normalize_text(raw_title)

    raw_artist = str(artist or "").strip()
    cleaned_artist = re.sub(r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$", "", raw_artist, flags=re.IGNORECASE)
    norm_artist = _normalize_text(cleaned_artist) or _normalize_text(raw_artist)

    _ = duration_sec  # Checked via duration compatibility helper during deduplication
    return (norm_artist, norm_title, resolved_version)


def _durations_compatible(d1: Optional[float], d2: Optional[float], tolerance_sec: float = 30.0) -> bool:
    """Return True if durations are missing or within `tolerance_sec` of each other."""
    if d1 is None or d2 is None:
        return True
    return abs(float(d1) - float(d2)) <= tolerance_sec


def classify_vocal_status(
    title: str = "",
    *,
    artist: str = "",
    album: str = "",
    tags: Optional[Sequence[str]] = None,
    genre: str = "",
    vocal_tag: Optional[str] = None,
    lyrics: Optional[str] = None,
    speechiness: Optional[float] = None,
    instrumentalness: Optional[float] = None,
    explicit_status: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Classify track vocal status into 5 classes:
    `vocal`, `instrumental`, `minimal_vocal`, `mixed`, or `unknown`.

    Never defaults `unknown` to `instrumental`. Returns:
    `{"vocal_status": str, "vocal_confidence": float, "evidence": list[str]}`.
    """
    evidence: List[str] = []
    scores: Dict[str, float] = {
        "vocal": 0.0,
        "instrumental": 0.0,
        "minimal_vocal": 0.0,
        "mixed": 0.0,
    }

    for source_name, raw_val in (("explicit_status", explicit_status), ("vocal_tag", vocal_tag)):
        val = str(raw_val or "").strip().lower()
        if val in {"vocal", "instrumental", "minimal_vocal", "mixed"}:
            scores[val] += 0.85
            evidence.append(f"{source_name}:{val}")

    tag_text = " ".join(str(t or "").strip().lower() for t in (tags or []) if t)
    text_blob = " ".join(
        p for p in (str(title or "").lower(), str(album or "").lower(), str(genre or "").lower(), tag_text) if p
    )

    if re.search(
        r"\b(instrumental|karaoke|backing\s+track|no\s+vocals|piano\s+solo|guitar\s+solo|solo\s+piano|orchestral|symphony|sonata|concerto|nocturne|type\s+beat)\b",
        text_blob,
    ):
        scores["instrumental"] += 0.75
        evidence.append("text_cue:instrumental")

    if re.search(
        r"\b(minimal\s+vocal|minimal_vocal|vocal\s+chops?|vocal\s+sample|wordless|humming|chant|mantra|spoken\s+intro|ad-?lib)\b",
        text_blob,
    ):
        scores["minimal_vocal"] += 0.75
        evidence.append("text_cue:minimal_vocal")

    if re.search(
        r"\b(mixed|vocal\s*\+\s*instrumental|partly\s+instrumental|half\s+instrumental)\b",
        text_blob,
    ):
        scores["mixed"] += 0.75
        evidence.append("text_cue:mixed")

    if re.search(
        r"\b(vocals?|a\s*cappella|acapella|lyrics?|singing|singer|choral|choir|rap|spoken\s+word|duet|feat\.?|ft\.?|featuring)\b",
        text_blob,
    ):
        scores["vocal"] += 0.65
        evidence.append("text_cue:vocal")

    lyrics_clean = str(lyrics or "").strip()
    if lyrics_clean:
        if re.fullmatch(r"\[?\s*instrumental\s*\]?", lyrics_clean, flags=re.IGNORECASE):
            scores["instrumental"] += 0.85
            evidence.append("lyrics:instrumental_marker")
        elif len(lyrics_clean.split()) >= 3:
            scores["vocal"] += 0.80
            evidence.append("lyrics:present")

    if instrumentalness is not None:
        inst_val = float(instrumentalness)
        if inst_val >= 0.75:
            scores["instrumental"] += 0.70
            evidence.append(f"instrumentalness:{inst_val:.2f}")
        elif inst_val >= 0.45:
            scores["minimal_vocal"] += 0.45
            scores["mixed"] += 0.40
            evidence.append(f"instrumentalness_mid:{inst_val:.2f}")
        elif inst_val <= 0.20:
            scores["vocal"] += 0.45
            evidence.append(f"instrumentalness_low:{inst_val:.2f}")

    if speechiness is not None:
        sp_val = float(speechiness)
        if sp_val >= 0.33:
            scores["vocal"] += 0.65
            evidence.append(f"speechiness:{sp_val:.2f}")
        elif sp_val >= 0.12:
            scores["minimal_vocal"] += 0.35
            evidence.append(f"speechiness_mid:{sp_val:.2f}")

    # Mixed detection if both strong vocal and strong instrumental signals coexist
    if scores["vocal"] >= 0.60 and scores["instrumental"] >= 0.60 and scores["mixed"] < 0.75:
        scores["mixed"] = max(scores["mixed"], 0.72)
        evidence.append("conflict:vocal_and_instrumental")

    best_class = max(scores, key=lambda k: scores[k])
    best_score = scores[best_class]

    if best_score <= 0.0 or not evidence:
        return {
            "vocal_status": "unknown",
            "vocal_confidence": 0.0,
            "evidence": [],
        }

    confidence = round(min(1.0, best_score), 3)
    return {
        "vocal_status": best_class,
        "vocal_confidence": confidence,
        "evidence": evidence,
    }


_KARAOKE_RE = re.compile(r"\b(karaoke|sing[\s-]?along|made\s+famous\s+by)\b", re.IGNORECASE)
_BACKING_TRACK_RE = re.compile(
    r"\b(backing\s+track|play[\s-]?along|minus\s+one|drumless|"
    r"(?:guitar|piano|bass|vocal)\s+backing|without\s+(?:guitar|drums|vocals|bass))\b",
    re.IGNORECASE,
)
_BEAT_RE = re.compile(
    r"\b(type\s+beat|free\s+beat|trap\s+beat|drill\s+beat|boom\s+bap\s+beat|"
    r"hip\s*hop\s+beat|rap\s+beat|beat\s+tape|freestyle\s+beat|"
    r"loop\s+pack|sample\s+pack|drum\s+loop|melody\s+loop)\b",
    re.IGNORECASE,
)
_LOOP_CUE_RE = re.compile(r"[\(\[]\s*loop\s*[\)\]]|\b\d{2,3}\s*bpm\b.*\bloop\b|\bloop\b.*\bprod\.?\s+by\b", re.IGNORECASE)
_INSTRUMENTAL_GENRE_RE = re.compile(
    r"\b(classical|jazz|ambient|orchestral|symphony|sonata|concerto|nocturne|"
    r"etude|prelude|string\s+quartet|piano\s+solo|guitar\s+solo|solo\s+piano|"
    r"post-?rock|chamber\s+music|instrumental\s+(?:composition|piece|version|track))\b",
    re.IGNORECASE,
)
_REMIX_RE = re.compile(
    r"\b(remix(?:ed|es)?|rework|vip\s+mix|dub\s+mix|club\s+mix|extended\s+mix|bootleg|mashup)\b",
    re.IGNORECASE,
)
_COVER_RE = re.compile(
    r"\b(cover|cover\s+version|tribute\s+to|acoustic\s+cover|piano\s+cover|guitar\s+cover)\b",
    re.IGNORECASE,
)
_LIVE_RE = re.compile(
    r"\b(live|live\s+at|live\s+from|live\s+in|in\s+concert|unplugged|mtv\s+unplugged|tiny\s+desk)\b",
    re.IGNORECASE,
)
_INDIE_CUE_RE = re.compile(
    r"\b(indie|independent|creative\s+commons|cc-by|underground|unsigned|diy)\b",
    re.IGNORECASE,
)


def classify_song_category(
    title: str = "",
    *,
    artist: str = "",
    album: str = "",
    tags: Optional[Sequence[str]] = None,
    genre: str = "",
    vocal_status: Optional[str] = None,
    recording_version: Optional[str] = None,
    release_year: Optional[int] = None,
    chart_position: Optional[int] = None,
    popularity_score: Optional[float] = None,
    popularity_tier: Optional[str] = None,
    provider_id: Optional[str] = None,
    is_independent: Optional[bool] = None,
    lyrics: Optional[str] = None,
    is_catalog_song: bool = False,
) -> Dict[str, Any]:
    """
    Classify a track into one of 12 real-song / derivative categories (`VALID_SONG_CATEGORIES`).

    Distinguishes genuine `instrumental_song` (classical/jazz/ambient compositions) from
    generic `instrumental_beat`, `backing_track`, and `karaoke`. Never assumes a track is
    instrumental merely because lyrics are absent, and never assumes vocal merely because an
    artist's name appears in the title.
    """
    evidence: List[str] = []
    title_str = str(title or "").strip()
    album_str = str(album or "").strip()
    genre_str = str(genre or "").strip()
    tag_text = " ".join(str(t or "").strip() for t in (tags or []) if t)
    # Intentionally exclude `artist` from vocal-cue inference so an artist name never implies vocal.
    meta_blob = " ".join(p for p in (title_str, album_str, genre_str, tag_text) if p)
    version = str(recording_version or "").strip().lower()
    v_status = str(vocal_status or "").strip().lower()
    p_tier = str(popularity_tier or "").strip().lower()
    pid = str(provider_id or "").strip().lower()

    if _KARAOKE_RE.search(meta_blob):
        evidence.append("cue:karaoke")
        return {"song_category": "karaoke", "category_confidence": 0.95, "category_evidence": evidence}

    if _BACKING_TRACK_RE.search(meta_blob):
        evidence.append("cue:backing_track")
        return {"song_category": "backing_track", "category_confidence": 0.93, "category_evidence": evidence}

    if _BEAT_RE.search(meta_blob) or _LOOP_CUE_RE.search(meta_blob):
        evidence.append("cue:instrumental_beat")
        return {"song_category": "instrumental_beat", "category_confidence": 0.92, "category_evidence": evidence}

    if version == "remix" or _REMIX_RE.search(meta_blob):
        evidence.append("version:remix" if version == "remix" else "cue:remix")
        return {"song_category": "remix", "category_confidence": 0.9, "category_evidence": evidence}

    if version == "cover" or _COVER_RE.search(title_str) or _COVER_RE.search(tag_text):
        evidence.append("version:cover" if version == "cover" else "cue:cover")
        return {"song_category": "cover", "category_confidence": 0.88, "category_evidence": evidence}

    if version == "live" or _LIVE_RE.search(title_str) or _LIVE_RE.search(album_str):
        evidence.append("version:live" if version == "live" else "cue:live_performance")
        return {"song_category": "live_performance", "category_confidence": 0.88, "category_evidence": evidence}

    # Genuine instrumental song (never inferred solely from absent lyrics)
    has_instrumental_genre = bool(_INSTRUMENTAL_GENRE_RE.search(meta_blob))
    if v_status == "instrumental" or version == "instrumental" or has_instrumental_genre:
        if v_status == "instrumental":
            evidence.append("vocal_status:instrumental")
        if version == "instrumental":
            evidence.append("version:instrumental")
        if has_instrumental_genre:
            evidence.append("cue:instrumental_composition")
        conf = 0.9 if (v_status == "instrumental" or has_instrumental_genre) else 0.78
        return {"song_category": "instrumental_song", "category_confidence": conf, "category_evidence": evidence}

    # Check explicit/inferred vocal or verified catalog-song signals
    # (never infer vocal from artist name or title-only artist without catalog song+album metadata)
    lyrics_clean = str(lyrics or "").strip()
    has_lyrics_text = bool(lyrics_clean and len(lyrics_clean.split()) >= 3)
    has_vocal_signal = v_status in {"vocal", "minimal_vocal", "mixed"} or has_lyrics_text
    artist_val = str(artist or "").strip()
    has_catalog_song_signal = bool(
        is_catalog_song
        and artist_val
        and artist_val.lower() != "unknown artist"
        and (album_str or chart_position is not None or p_tier in {"currently_trending", "recently_popular", "established_popular", "classic"})
    )

    if not has_vocal_signal and not has_catalog_song_signal:
        return {"song_category": "unknown", "category_confidence": 0.0, "category_evidence": []}

    if v_status in {"vocal", "minimal_vocal", "mixed"}:
        evidence.append(f"vocal_status:{v_status}")
    if has_lyrics_text:
        evidence.append("lyrics:present")
    if has_catalog_song_signal:
        evidence.append("catalog_song:artist_and_album_or_chart")

    is_classic = p_tier == "classic" or (
        release_year is not None and release_year <= 2000 and p_tier != "currently_trending"
    )
    if is_classic:
        evidence.append("tier:classic" if p_tier == "classic" else f"release_year:{release_year}")
        return {"song_category": "classic_vocal_song", "category_confidence": 0.86, "category_evidence": evidence}

    is_mainstream = (
        p_tier == "currently_trending"
        or (chart_position is not None and chart_position <= 40)
        or (popularity_score is not None and popularity_score >= 0.75)
    )
    if is_mainstream:
        if p_tier == "currently_trending":
            evidence.append("tier:currently_trending")
        if chart_position is not None and chart_position <= 40:
            evidence.append(f"chart_position:{chart_position}")
        if popularity_score is not None and popularity_score >= 0.75:
            evidence.append(f"popularity_score:{popularity_score:.2f}")
        return {"song_category": "mainstream_vocal_song", "category_confidence": 0.88, "category_evidence": evidence}

    is_popular = (
        p_tier in {"recently_popular", "established_popular"}
        or (chart_position is not None and chart_position <= 200)
        or (popularity_score is not None and popularity_score >= 0.45)
    )
    if is_popular:
        if p_tier in {"recently_popular", "established_popular"}:
            evidence.append(f"tier:{p_tier}")
        if chart_position is not None and chart_position <= 200:
            evidence.append(f"chart_position:{chart_position}")
        if popularity_score is not None and popularity_score >= 0.45:
            evidence.append(f"popularity_score:{popularity_score:.2f}")
        return {"song_category": "popular_vocal_song", "category_confidence": 0.82, "category_evidence": evidence}

    indie_signal = (
        bool(is_independent)
        or pid in {"jamendo", "local_catalog"}
        or bool(_INDIE_CUE_RE.search(meta_blob))
    )
    if indie_signal:
        if is_independent:
            evidence.append("flag:independent")
        if pid in {"jamendo", "local_catalog"}:
            evidence.append(f"provider:{pid}")
        if _INDIE_CUE_RE.search(meta_blob):
            evidence.append("cue:independent")
        return {"song_category": "independent_vocal_song", "category_confidence": 0.8, "category_evidence": evidence}

    evidence.append("default_vocal_tier")
    return {"song_category": "popular_vocal_song", "category_confidence": 0.6, "category_evidence": evidence}


def _normalize_text(value: Any) -> str:
    """Normalize artist/track text for cross-provider deduplication."""
    cleaned = _NON_ALNUM_RE.sub(" ", str(value or "").strip().lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def _parse_duration_sec(value: Any) -> Optional[float]:
    """Parse numeric seconds or 'MM:SS' / 'HH:MM:SS' duration strings."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        return val if (math.isfinite(val) and val >= 0) else None
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        return float(text)
    parts = text.split(":")
    if all(p.isdigit() for p in parts) and 2 <= len(parts) <= 3:
        total = 0
        for part in parts:
            total = total * 60 + int(part)
        return float(total)
    return None


def _extract_artwork_url(item: Dict[str, Any]) -> Optional[str]:
    """Extract the highest-resolution thumbnail URL from ytmusicapi item dicts."""
    thumbs = item.get("thumbnails") or item.get("thumbnail")
    if isinstance(thumbs, list) and thumbs:
        best = thumbs[-1]
        if isinstance(best, dict):
            url = str(best.get("url") or "").strip()
            if _is_valid_http_url(url):
                return url
    url = str(item.get("artwork_url") or item.get("image") or "").strip()
    return url if _is_valid_http_url(url) else None


def _extract_artists_str(item: Dict[str, Any]) -> str:
    """Extract comma-joined artist names from ytmusicapi item dicts."""
    artists = item.get("artists")
    if isinstance(artists, list):
        names = [str(a.get("name") or "").strip() for a in artists if isinstance(a, dict)]
        names = [n for n in names if n]
        if names:
            return ", ".join(names)
    artist = str(item.get("artist") or item.get("artist_name") or "").strip()
    return artist or "Unknown Artist"


def _extract_album_str(item: Dict[str, Any]) -> str:
    """Extract album name from ytmusicapi or generic item dicts."""
    album = item.get("album")
    if isinstance(album, dict):
        return str(album.get("name") or "").strip()
    return str(album or "").strip()


@dataclass(frozen=True)
class ProviderCapabilities:
    """Explicit capability and policy declaration for a music provider."""

    provider_id: str
    display_name: str
    is_official_api: bool
    configured: bool
    search: bool
    artist_metadata: bool
    album_metadata: bool
    track_metadata: bool
    playback_reference: bool
    embedded_playback: bool
    direct_playback: bool
    playlist_support: bool
    auth_required: bool
    license_notes: str
    restrictions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize capabilities to a plain JSON-safe dictionary."""
        return asdict(self)


@dataclass
class ProviderTrack:
    """Canonical normalized track representation across all music providers."""

    provider_id: str
    external_id: str
    track_name: str
    artist_name: str
    album: str = ""
    duration_sec: Optional[float] = None
    artwork_url: Optional[str] = None
    vocal_status: str = "unknown"
    language: str = "unknown"
    availability_state: str = "discovery_only"
    playback_mode: str = "external_handoff"
    embed_url: Optional[str] = None
    external_url: Optional[str] = None
    direct_audio_url: Optional[str] = None
    license_notes: Optional[str] = None
    vocal_confidence: float = 0.0
    recording_version: str = "original"
    song_category: str = "unknown"
    category_confidence: float = 0.0
    release_year: Optional[int] = None
    chart_position: Optional[int] = None
    popularity_score: Optional[float] = None
    popularity_tier: str = "standard"
    discovery_bucket: str = "standard"
    personalization_reasons: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.availability_state not in VALID_AVAILABILITY_STATES:
            raise ValueError(f"Invalid availability_state: {self.availability_state}")
        if self.playback_mode not in VALID_PLAYBACK_MODES:
            raise ValueError(f"Invalid playback_mode: {self.playback_mode}")
        if self.vocal_status not in VALID_VOCAL_STATUSES:
            self.vocal_status = "unknown"
        if self.recording_version not in VALID_RECORDING_VERSIONS:
            self.recording_version = "original"
        if self.song_category not in VALID_SONG_CATEGORIES:
            self.song_category = "unknown"
        if self.popularity_tier not in VALID_POPULARITY_TIERS:
            self.popularity_tier = "standard"
        if self.discovery_bucket not in VALID_DISCOVERY_BUCKETS:
            self.discovery_bucket = "standard"
        if not isinstance(self.personalization_reasons, list):
            self.personalization_reasons = list(self.personalization_reasons or [])
        self.vocal_confidence = max(0.0, min(1.0, float(self.vocal_confidence or 0.0)))
        self.category_confidence = max(0.0, min(1.0, float(self.category_confidence or 0.0)))
        if self.provider_id in {"ytmusic_discovery", "youtube_data_v3"}:
            self.direct_audio_url = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize normalized track to a plain JSON-safe dictionary."""
        return asdict(self)


class BaseMusicProvider(ABC):
    """Abstract base class for capability-separated music providers."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        """Return the provider's static/configured capability matrix."""

    def search(self, query: str, limit: int = 10, **kwargs: Any) -> List[ProviderTrack]:
        """Search tracks if supported by this provider."""
        return []


class YouTubeEmbedPlaybackAdapter(BaseMusicProvider):
    """
    Official YouTube oEmbed + `youtube-nocookie.com` iframe playback adapter.

    Verifies embeddability via YouTube's official oEmbed endpoint when `verify_embed=True`
    using a thread-safe TTL cache. Non-200 responses downgrade cleanly to `discovery_only`
    and `external_handoff`.
    """

    def __init__(
        self,
        *,
        cache_ttl_sec: float = _DEFAULT_OEMBED_TTL_SEC,
        timeout_sec: float = _DEFAULT_TIMEOUT_SEC,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._cache_ttl_sec = max(0.0, float(cache_ttl_sec))
        self._timeout_sec = float(timeout_sec)
        self._http_client = http_client
        self._lock = threading.RLock()
        self._oembed_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id="youtube_embed",
            display_name="YouTube Official Embed",
            is_official_api=True,
            configured=True,
            search=False,
            artist_metadata=False,
            album_metadata=False,
            track_metadata=True,
            playback_reference=True,
            embedded_playback=True,
            direct_playback=False,
            playlist_support=False,
            auth_required=False,
            license_notes="Official YouTube oEmbed and privacy-enhanced youtube-nocookie.com iframe.",
            restrictions=[
                "no_direct_audio_stream",
                "embed_subject_to_uploader_and_region_policy",
            ],
        )

    def clear_cache(self) -> None:
        """Clear cached YouTube oEmbed verification results."""
        with self._lock:
            self._oembed_cache.clear()

    @staticmethod
    def build_watch_url(video_id: str) -> str:
        """Return canonical YouTube watch URL for external handoff."""
        return f"https://www.youtube.com/watch?v={video_id}"

    @staticmethod
    def build_embed_url(video_id: str) -> str:
        """Return privacy-enhanced YouTube iframe embed URL."""
        return f"https://www.youtube-nocookie.com/embed/{video_id}"

    def check_oembed(self, video_id: str) -> Dict[str, Any]:
        """
        Check official YouTube oEmbed endpoint for `video_id` with TTL caching.

        Returns `{"embeddable": bool, "status_code": Optional[int], "oembed": Optional[dict]}`.
        """
        vid = str(video_id or "").strip()
        if not _VIDEO_ID_RE.match(vid):
            return {"embeddable": False, "status_code": None, "oembed": None}

        now = time.monotonic()
        with self._lock:
            cached = self._oembed_cache.get(vid)
            if cached is not None:
                expires_at, payload = cached
                if now < expires_at:
                    return dict(payload)
                self._oembed_cache.pop(vid, None)

        watch_url = self.build_watch_url(vid)
        result: Dict[str, Any] = {"embeddable": False, "status_code": None, "oembed": None}
        try:
            if self._http_client is not None:
                resp = self._http_client.get(
                    _YOUTUBE_OEMBED_ENDPOINT,
                    params={"url": watch_url, "format": "json"},
                    timeout=self._timeout_sec,
                )
            else:
                with httpx.Client(timeout=self._timeout_sec) as client:
                    resp = client.get(
                        _YOUTUBE_OEMBED_ENDPOINT,
                        params={"url": watch_url, "format": "json"},
                    )
            result["status_code"] = resp.status_code
            if resp.status_code == 200:
                result["embeddable"] = True
                try:
                    parsed_oembed = resp.json()
                    result["oembed"] = parsed_oembed if isinstance(parsed_oembed, dict) else None
                except Exception:
                    result["oembed"] = None
        except Exception as exc:
            logger.debug("YouTube oEmbed check failed for %s: %s", vid, _redact_error_text(exc))

        if self._cache_ttl_sec > 0:
            with self._lock:
                self._oembed_cache[vid] = (now + self._cache_ttl_sec, dict(result))
        return result

    def resolve_playback(
        self,
        video_id: str,
        *,
        verify_embed: bool = False,
        strict_video_id: bool = False,
    ) -> Dict[str, Any]:
        """
        Resolve playback mode, availability state, and embed/external URLs for a YouTube videoId.
        When `strict_video_id=True`, strictly enforces `^[A-Za-z0-9_-]{11}$`.
        """
        vid = str(video_id or "").strip()
        is_valid = is_valid_youtube_video_id(vid) if strict_video_id else bool(_VIDEO_ID_RE.match(vid))
        if not is_valid:
            return {
                "availability_state": "discovery_only",
                "playback_mode": "external_handoff",
                "embed_url": None,
                "external_url": None,
            }

        external_url = self.build_watch_url(vid)
        if not verify_embed:
            return {
                "availability_state": "embedded_playback_candidate",
                "playback_mode": "youtube_embed",
                "embed_url": self.build_embed_url(vid),
                "external_url": external_url,
            }

        check = self.check_oembed(vid)
        if check.get("embeddable"):
            return {
                "availability_state": "embedded_playback_candidate",
                "playback_mode": "youtube_embed",
                "embed_url": self.build_embed_url(vid),
                "external_url": external_url,
            }

        return {
            "availability_state": "discovery_only",
            "playback_mode": "external_handoff",
            "embed_url": None,
            "external_url": external_url,
        }


def _parse_release_year(value: Any) -> Optional[int]:
    """Extract a 4-digit release year from an int, date string, or ISO timestamp."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if 1900 <= value <= 2100 else None
    text = str(value).strip()
    match = re.match(r"^(19\d{2}|20\d{2}|2100)", text)
    if match:
        return int(match.group(1))
    return None


def _parse_iso_datetime(value: Any) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp string into a UTC-aware datetime if valid."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


class YouTubeDataV3Provider(BaseMusicProvider):
    """
    Official YouTube Data API v3 search provider (`provider_id="youtube_data_v3"`).

    Completely separate from `YTMusicDiscoveryProvider` (`ytmusicapi`).
    Reads `YOUTUBE_API_KEY` or `YOUTUBE_DATA_API_KEY` from environment variables.
    Queries `https://www.googleapis.com/youtube/v3/search` with `videoCategoryId="10"`.
    Never confuses lifetime `viewCount` with current trending momentum.
    """

    _VALID_ORDERS = frozenset({"relevance", "viewCount", "date"})

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        timeout_sec: float = _DEFAULT_TIMEOUT_SEC,
        http_client: Optional[httpx.Client] = None,
        embed_adapter: Optional[YouTubeEmbedPlaybackAdapter] = None,
        default_region: str = "IN",
    ) -> None:
        env_key = (
            os.getenv("YOUTUBE_API_KEY", "").strip()
            or os.getenv("YOUTUBE_DATA_API_KEY", "").strip()
        )
        self._api_key = (api_key if api_key is not None else env_key).strip()
        self._timeout_sec = float(timeout_sec)
        self._http_client = http_client
        self._embed_adapter = embed_adapter or YouTubeEmbedPlaybackAdapter()
        self._default_region = str(default_region or "IN").strip().upper() or "IN"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id="youtube_data_v3",
            display_name="YouTube Data API v3",
            is_official_api=True,
            configured=bool(self._api_key),
            search=True,
            artist_metadata=False,
            album_metadata=False,
            track_metadata=True,
            playback_reference=True,
            embedded_playback=False,
            direct_playback=False,
            playlist_support=False,
            auth_required=True,
            license_notes="Official YouTube Data API v3 (music videoCategoryId=10); playback delegated to YouTube Embed.",
            restrictions=[
                "requires_youtube_api_key",
                "no_direct_audio_stream",
                "viewcount_is_lifetime_not_current_trending",
            ],
        )

    @staticmethod
    def _infer_popularity_tier(
        *,
        order: str,
        published_at: Optional[datetime],
        release_year: Optional[int],
    ) -> Tuple[str, Optional[float]]:
        """
        Tag popularity tier transparently without confusing lifetime `viewCount`
        with current trending momentum.
        """
        now = datetime.now(timezone.utc)
        age_days: Optional[float] = None
        if published_at is not None:
            age_days = max(0.0, (now - published_at).total_seconds() / 86400.0)

        if release_year is not None and release_year <= 2000:
            return ("classic", 0.65 if order == "viewCount" else 0.45)

        if order == "viewCount":
            # Lifetime viewCount is established popularity (or recently popular if < 90d), never currently_trending.
            if age_days is not None and age_days <= 90.0:
                return ("recently_popular", 0.7)
            return ("established_popular", 0.65)

        if order == "date":
            if age_days is not None and age_days <= 90.0:
                return ("recently_popular", 0.6)
            return ("standard", 0.35)

        return ("standard", None)

    def _normalize_v3_item(
        self,
        item: Dict[str, Any],
        *,
        order: str,
        verify_embed: bool = False,
        strict_video_id: bool = False,
    ) -> Optional[ProviderTrack]:
        id_block = item.get("id")
        if isinstance(id_block, dict):
            video_id = str(id_block.get("videoId") or "").strip()
        else:
            video_id = str(id_block or "").strip()

        snippet = item.get("snippet") if isinstance(item.get("snippet"), dict) else {}
        title = str(snippet.get("title") or "").strip()
        valid_id = is_valid_youtube_video_id(video_id) if strict_video_id else bool(_VIDEO_ID_RE.match(video_id))
        if not valid_id or not title:
            return None

        artist_name = str(snippet.get("channelTitle") or "Unknown Artist").strip() or "Unknown Artist"
        published_raw = snippet.get("publishedAt")
        published_dt = _parse_iso_datetime(published_raw)
        release_year = _parse_release_year(published_raw)
        popularity_tier, popularity_score = self._infer_popularity_tier(
            order=order,
            published_at=published_dt,
            release_year=release_year,
        )

        thumbs = snippet.get("thumbnails") if isinstance(snippet.get("thumbnails"), dict) else {}
        artwork_url: Optional[str] = None
        for key in ("high", "medium", "default"):
            t = thumbs.get(key)
            if isinstance(t, dict):
                candidate = str(t.get("url") or "").strip()
                if _is_valid_http_url(candidate):
                    artwork_url = candidate
                    break

        playback = self._embed_adapter.resolve_playback(video_id, verify_embed=verify_embed)
        vocal_info = classify_vocal_status(title, artist=artist_name)
        version = detect_recording_version(title)
        cat_info = classify_song_category(
            title,
            artist=artist_name,
            vocal_status=vocal_info["vocal_status"],
            recording_version=version,
            release_year=release_year,
            popularity_score=popularity_score,
            popularity_tier=popularity_tier,
            provider_id="youtube_data_v3",
        )

        return enrich_track_language(ProviderTrack(
            provider_id="youtube_data_v3",
            external_id=video_id,
            track_name=title,
            artist_name=artist_name,
            album="",
            duration_sec=None,
            artwork_url=artwork_url,
            vocal_status=vocal_info["vocal_status"],
            vocal_confidence=vocal_info["vocal_confidence"],
            recording_version=version,
            song_category=cat_info["song_category"],
            category_confidence=cat_info["category_confidence"],
            release_year=release_year,
            popularity_score=popularity_score,
            popularity_tier=popularity_tier,
            language="unknown",
            availability_state=playback["availability_state"],
            playback_mode=playback["playback_mode"],
            embed_url=playback["embed_url"],
            external_url=playback["external_url"],
            direct_audio_url=None,
            license_notes="YouTube Data API v3 metadata; subject to YouTube Terms of Service.",
        ))

    def search(
        self,
        query: str,
        limit: int = 10,
        *,
        order: str = "relevance",
        published_after: Optional[str] = None,
        region_code: Optional[str] = None,
        video_embeddable: str = "true",
        verify_embed: bool = False,
        language: Optional[str] = None,
        strict_video_id: bool = False,
        **kwargs: Any,
    ) -> List[ProviderTrack]:
        """Search YouTube Data API v3 music videos (`videoCategoryId=10`)."""
        try:
            safe_limit = int(limit)
        except (TypeError, ValueError):
            return []
        if not self._api_key or safe_limit <= 0:
            return []

        q = build_language_aware_query(query, language=language) if language else str(query or "").strip()
        safe_order = str(order or "relevance").strip()
        if safe_order not in self._VALID_ORDERS:
            safe_order = "relevance"

        if not q and safe_order == "relevance":
            return []

        params: Dict[str, Any] = {
            "key": self._api_key,
            "part": "snippet",
            "type": "video",
            "videoCategoryId": "10",
            "maxResults": min(max(1, safe_limit), 50),
            "order": safe_order,
            "videoEmbeddable": str(video_embeddable or "true"),
        }
        if q:
            params["q"] = q
        resolved_region = str(region_code or self._default_region or "").strip().upper()
        if resolved_region:
            params["regionCode"] = resolved_region
        if published_after:
            params["publishedAfter"] = str(published_after).strip()

        try:
            if self._http_client is not None:
                resp = self._http_client.get(
                    _YOUTUBE_DATA_V3_SEARCH_ENDPOINT,
                    params=params,
                    timeout=self._timeout_sec,
                )
            else:
                with httpx.Client(timeout=self._timeout_sec) as client:
                    resp = client.get(_YOUTUBE_DATA_V3_SEARCH_ENDPOINT, params=params)
            if resp.status_code != 200:
                logger.warning(
                    "YouTube Data v3 search returned status %s for query %r.",
                    resp.status_code,
                    q,
                )
                return []
            payload = resp.json()
        except Exception as exc:
            logger.warning("YouTube Data v3 search failed for %r: %s", q, _redact_error_text(exc))
            return []

        if not isinstance(payload, dict):
            return []
        raw_items = payload.get("items")
        if not isinstance(raw_items, list):
            return []

        results: List[ProviderTrack] = []
        for item in raw_items:
            if isinstance(item, dict):
                track = self._normalize_v3_item(
                    item,
                    order=safe_order,
                    verify_embed=verify_embed,
                    strict_video_id=strict_video_id,
                )
                if track is not None:
                    results.append(track)
            if len(results) >= safe_limit:
                break
        return results

    def search_latest_by_artist(
        self,
        artist: str,
        *,
        days_back: int = 180,
        limit: int = 5,
        region_code: str = "IN",
        verify_embed: bool = False,
    ) -> List[ProviderTrack]:
        """
        Search latest music releases by an artist using YouTube Data API v3 (`order="date"`).

        Metadata/search only (`direct_playback=False`); never logs or exposes `YOUTUBE_API_KEY`.
        """
        clean_artist = str(artist or "").strip()
        if not self._api_key or not clean_artist or limit <= 0:
            return []

        safe_days = max(1, int(days_back))
        cutoff = datetime.now(timezone.utc) - timedelta(days=safe_days)
        published_after = cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")

        tracks = self.search(
            clean_artist,
            limit=limit,
            order="date",
            published_after=published_after,
            region_code=region_code,
            video_embeddable="true",
            verify_embed=verify_embed,
        )
        for track in tracks:
            track.discovery_bucket = "latest_release"
            if not track.personalization_reasons:
                track.personalization_reasons = [f"Recent release by {clean_artist}"]
        return tracks


class LocalCatalogProvider(BaseMusicProvider):
    """Wraps `real_catalog.load_real_catalog` for verified direct-playable audio."""

    def __init__(self, catalog_path: Optional[Path | str] = None) -> None:
        self._catalog_path = catalog_path

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id="local_catalog",
            display_name="SonicDNA Verified Local Catalog",
            is_official_api=True,
            configured=True,
            search=True,
            artist_metadata=True,
            album_metadata=True,
            track_metadata=True,
            playback_reference=True,
            embedded_playback=False,
            direct_playback=True,
            playlist_support=False,
            auth_required=False,
            license_notes="Pre-verified CC-BY / CC0 / Public Domain local and streaming catalog.",
            restrictions=[],
        )

    def _to_provider_track(self, rec: Dict[str, Any]) -> ProviderTrack:
        direct_url = (
            str(rec.get("local_audio_url") or "").strip()
            or str(rec.get("playback_url") or "").strip()
            or str(rec.get("source_audio_url") or "").strip()
            or None
        )
        raw_state = str(rec.get("availability_state") or "").strip()
        if raw_state == "verified_playable" and direct_url:
            availability_state = "verified_playable"
            playback_mode = "direct_audio"
        else:
            availability_state = "discovery_only"
            playback_mode = "external_handoff"

        track_name = str(rec.get("track_name") or "Unknown Track")
        artist_name = str(rec.get("artist_name") or "Unknown Artist")
        album_name = str(rec.get("album") or "")
        tags = list(rec.get("mood_tags") or [])
        vocal_info = classify_vocal_status(
            track_name,
            artist=artist_name,
            album=album_name,
            tags=tags,
            genre=str(rec.get("genre") or ""),
            explicit_status=rec.get("vocal_status"),
        )
        version = detect_recording_version(track_name, album=album_name, tags=tags)
        release_year = _parse_release_year(rec.get("release_year") or rec.get("year"))
        cat_info = classify_song_category(
            track_name,
            artist=artist_name,
            album=album_name,
            tags=tags,
            genre=str(rec.get("genre") or ""),
            vocal_status=vocal_info["vocal_status"],
            recording_version=version,
            release_year=release_year,
            provider_id="local_catalog",
            is_independent=True,
        )

        return ProviderTrack(
            provider_id="local_catalog",
            external_id=str(rec.get("track_id") or ""),
            track_name=track_name,
            artist_name=artist_name,
            album=album_name,
            duration_sec=_parse_duration_sec(rec.get("duration_sec")),
            artwork_url=None,
            vocal_status=vocal_info["vocal_status"],
            vocal_confidence=vocal_info["vocal_confidence"],
            recording_version=version,
            song_category=cat_info["song_category"],
            category_confidence=cat_info["category_confidence"],
            release_year=release_year,
            language=str(rec.get("language") or "unknown"),
            availability_state=availability_state,
            playback_mode=playback_mode,
            embed_url=None,
            external_url=str(rec.get("source_url") or "").strip() or None,
            direct_audio_url=direct_url,
            license_notes=str(rec.get("license_id") or rec.get("license") or "").strip() or None,
        )

    def search(self, query: str, limit: int = 10, **kwargs: Any) -> List[ProviderTrack]:
        """Search verified local catalog tracks by title, artist, album, genre, or mood."""
        tokens = _normalize_text(query).split()
        if not tokens or limit <= 0:
            return []

        loaded = load_real_catalog(self._catalog_path)
        tracks = loaded.get("tracks") or []
        scored: List[Tuple[int, ProviderTrack]] = []

        for rec in tracks:
            haystack_parts = [
                rec.get("track_name"),
                rec.get("artist_name"),
                rec.get("album"),
                rec.get("genre"),
                rec.get("subgenre"),
                rec.get("language"),
                " ".join(rec.get("mood_tags") or []),
            ]
            haystack = _normalize_text(" ".join(str(p or "") for p in haystack_parts))
            if not haystack:
                continue
            matches = sum(1 for tok in tokens if tok in haystack)
            if matches == len(tokens):
                title_norm = _normalize_text(rec.get("track_name"))
                artist_norm = _normalize_text(rec.get("artist_name"))
                bonus = sum(1 for tok in tokens if tok in title_norm or tok in artist_norm)
                scored.append((matches + bonus, self._to_provider_track(rec)))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [track for _, track in scored[:limit]]


class YTMusicDiscoveryProvider(BaseMusicProvider):
    """
    Unofficial YouTube Music discovery adapter wrapping `ytmusicapi.YTMusic`.

    Strictly discovery-only: `direct_playback=False`, `embedded_playback=False`,
    and `direct_audio_url=None`. Delegates playback resolution to `YouTubeEmbedPlaybackAdapter`.
    """

    def __init__(
        self,
        *,
        client: Optional[Any] = None,
        embed_adapter: Optional[YouTubeEmbedPlaybackAdapter] = None,
        language: str = "en",
        location: str = "",
    ) -> None:
        self._client = client
        self._embed_adapter = embed_adapter or YouTubeEmbedPlaybackAdapter()
        self._language = language
        self._location = location
        self._client_lock = threading.Lock()

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id="ytmusic_discovery",
            display_name="YouTube Music Discovery",
            is_official_api=False,
            configured=True,
            search=True,
            artist_metadata=True,
            album_metadata=True,
            track_metadata=True,
            playback_reference=True,
            embedded_playback=False,
            direct_playback=False,
            playlist_support=True,
            auth_required=False,
            license_notes="Unofficial YouTube Music metadata discovery; playback delegated to YouTube Embed.",
            restrictions=[
                "unofficial_discovery_only",
                "no_direct_audio_stream",
                "no_cookie_or_stream_extraction",
            ],
        )

    def _get_client(self) -> Any:
        with self._client_lock:
            if self._client is None:
                from ytmusicapi import YTMusic

                kwargs: Dict[str, Any] = {"language": self._language}
                if self._location:
                    kwargs["location"] = self._location
                self._client = YTMusic(**kwargs)
            return self._client

    def _normalize_yt_track(
        self,
        item: Dict[str, Any],
        *,
        verify_embed: bool = False,
        chart_position: Optional[int] = None,
        popularity_score: Optional[float] = None,
        popularity_tier: str = "standard",
        strict_video_id: bool = False,
    ) -> Optional[ProviderTrack]:
        video_id = str(item.get("videoId") or "").strip()
        title = str(item.get("title") or "").strip()
        valid_id = is_valid_youtube_video_id(video_id) if strict_video_id else bool(_VIDEO_ID_RE.match(video_id))
        if not valid_id or not title:
            return None

        playback = self._embed_adapter.resolve_playback(
            video_id,
            verify_embed=verify_embed,
            strict_video_id=strict_video_id,
        )
        duration = _parse_duration_sec(
            item.get("duration_seconds") or item.get("duration") or item.get("length")
        )
        artist_name = _extract_artists_str(item)
        album_name = _extract_album_str(item)
        release_year = _parse_release_year(item.get("year") or item.get("release_year"))
        resolved_tier = (
            "classic"
            if (release_year is not None and release_year <= 2000 and popularity_tier != "currently_trending")
            else popularity_tier
        )
        vocal_info = classify_vocal_status(
            title,
            artist=artist_name,
            album=album_name,
        )
        version = detect_recording_version(title, album=album_name)
        result_type = str(item.get("resultType") or "").strip().lower()
        is_catalog_song = (result_type == "song") or bool(
            artist_name and artist_name != "Unknown Artist" and (album_name or chart_position is not None)
        )
        cat_info = classify_song_category(
            title,
            artist=artist_name,
            album=album_name,
            vocal_status=vocal_info["vocal_status"],
            recording_version=version,
            release_year=release_year,
            chart_position=chart_position,
            popularity_score=popularity_score,
            popularity_tier=resolved_tier,
            provider_id="ytmusic_discovery",
            is_catalog_song=is_catalog_song,
        )
        return enrich_track_language(ProviderTrack(
            provider_id="ytmusic_discovery",
            external_id=video_id,
            track_name=title,
            artist_name=artist_name,
            album=album_name,
            duration_sec=duration,
            artwork_url=_extract_artwork_url(item),
            vocal_status=vocal_info["vocal_status"],
            vocal_confidence=vocal_info["vocal_confidence"],
            recording_version=version,
            song_category=cat_info["song_category"],
            category_confidence=cat_info["category_confidence"],
            release_year=release_year,
            chart_position=chart_position,
            popularity_score=popularity_score,
            popularity_tier=resolved_tier,
            # Never stamp YTMusic's UI locale (self._language, e.g. "en") as the track's song language
            language=str(item.get("language") or "unknown"),
            availability_state=playback["availability_state"],
            playback_mode=playback["playback_mode"],
            embed_url=playback["embed_url"],
            external_url=playback["external_url"],
            direct_audio_url=None,
            license_notes="YouTube Music discovery metadata; subject to YouTube Terms of Service.",
        ))

    def search(
        self,
        query: str,
        limit: int = 10,
        filter: str = "songs",
        *,
        verify_embed: bool = False,
        language: Optional[str] = None,
        strict_video_id: bool = False,
    ) -> List[ProviderTrack]:
        """Search YouTube Music discovery catalog without extracting audio streams."""
        q = build_language_aware_query(query, language=language) if language else str(query or "").strip()
        try:
            safe_limit = int(limit)
        except (TypeError, ValueError):
            return []
        if not q or safe_limit <= 0:
            return []
        try:
            raw = self._get_client().search(q, filter=filter, limit=safe_limit)
        except Exception as exc:
            logger.warning("YTMusic search failed for %r: %s", q, _redact_error_text(exc))
            return []

        if not isinstance(raw, (list, tuple)):
            return []

        results: List[ProviderTrack] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            track = self._normalize_yt_track(
                item,
                verify_embed=verify_embed,
                strict_video_id=strict_video_id,
            )
            if track is not None:
                results.append(track)
            if len(results) >= safe_limit:
                break
        return results

    def get_artist(self, browse_id: str) -> Optional[Dict[str, Any]]:
        """Fetch artist metadata by YouTube Music channel/browse ID."""
        bid = str(browse_id or "").strip()
        if not bid:
            return None
        try:
            data = self._get_client().get_artist(bid)
            return data if isinstance(data, dict) else None
        except Exception as exc:
            logger.warning("YTMusic get_artist failed for %r: %s", bid, _redact_error_text(exc))
            return None

    def get_similar_tracks(
        self,
        video_id: str,
        limit: int = 10,
        *,
        verify_embed: bool = False,
    ) -> List[ProviderTrack]:
        """Fetch related/radio tracks via `get_watch_playlist`."""
        vid = str(video_id or "").strip()
        try:
            safe_limit = int(limit)
        except (TypeError, ValueError):
            return []
        if not vid or safe_limit <= 0:
            return []
        try:
            data = self._get_client().get_watch_playlist(videoId=vid, limit=safe_limit + 1)
        except Exception as exc:
            logger.warning("YTMusic get_similar_tracks failed for %r: %s", vid, _redact_error_text(exc))
            return []

        raw_tracks = data.get("tracks") if isinstance(data, dict) else None
        if not isinstance(raw_tracks, (list, tuple)):
            return []
        results: List[ProviderTrack] = []
        for item in raw_tracks:
            if not isinstance(item, dict):
                continue
            if str(item.get("videoId") or "").strip() == vid:
                continue
            track = self._normalize_yt_track(item, verify_embed=verify_embed)
            if track is not None:
                results.append(track)
            if len(results) >= safe_limit:
                break
        return results

    def get_charts(self, country: str = "ZZ", *, verify_embed: bool = False) -> Dict[str, Any]:
        """Fetch regional YouTube Music charts with normalized track items where available."""
        region = str(country or "ZZ").strip().upper() or "ZZ"
        try:
            raw = self._get_client().get_charts(country=region)
        except Exception as exc:
            logger.warning("YTMusic get_charts failed for %r: %s", region, _redact_error_text(exc))
            return {"country": region, "tracks": [], "artists": [], "raw_sections": {}}

        if not isinstance(raw, dict):
            return {"country": region, "tracks": [], "artists": [], "raw_sections": {}}

        normalized_tracks: List[Dict[str, Any]] = []
        for section_key in ("songs", "videos", "trending"):
            section = raw.get(section_key)
            raw_items = section.get("items") if isinstance(section, dict) else None
            items = raw_items if isinstance(raw_items, list) else []
            total_items = len(items) if items else 20
            for idx, item in enumerate(items, start=1):
                if isinstance(item, dict):
                    raw_rank = item.get("rank")
                    pos = int(raw_rank) if isinstance(raw_rank, int) and not isinstance(raw_rank, bool) and raw_rank > 0 else idx
                    pop_score = round(max(0.1, 1.0 - (pos - 1) / max(total_items, 20)), 4)
                    tier = "currently_trending" if section_key in {"songs", "trending"} else "recently_popular"
                    track = self._normalize_yt_track(
                        item,
                        verify_embed=verify_embed,
                        chart_position=pos,
                        popularity_score=pop_score,
                        popularity_tier=tier,
                    )
                    if track is not None:
                        normalized_tracks.append(track.to_dict())

        artists_section = raw.get("artists")
        raw_artists = artists_section.get("items", []) if isinstance(artists_section, dict) else []
        artists = raw_artists if isinstance(raw_artists, list) else []
        return {
            "country": region,
            "tracks": normalized_tracks,
            "artists": artists,
            "countries": raw.get("countries"),
        }

    def get_mood_categories(self) -> Dict[str, Any]:
        """Fetch YouTube Music mood and genre categories."""
        try:
            data = self._get_client().get_mood_categories()
            return data if isinstance(data, dict) else {}
        except Exception as exc:
            logger.warning("YTMusic get_mood_categories failed: %s", _redact_error_text(exc))
            return {}


class JamendoProvider(BaseMusicProvider):
    """
    Official Jamendo v3 API provider.

    Enabled strictly when `JAMENDO_CLIENT_ID` is configured. Declares Creative Commons
    and non-commercial (`-NC` / `-ND`) restrictions cleanly.
    """

    def __init__(
        self,
        *,
        client_id: Optional[str] = None,
        timeout_sec: float = _DEFAULT_TIMEOUT_SEC,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        env_id = os.getenv("JAMENDO_CLIENT_ID", "").strip()
        self._client_id = (client_id if client_id is not None else env_id).strip()
        self._timeout_sec = float(timeout_sec)
        self._http_client = http_client

    @property
    def capabilities(self) -> ProviderCapabilities:
        configured = bool(self._client_id)
        return ProviderCapabilities(
            provider_id="jamendo",
            display_name="Jamendo Music",
            is_official_api=True,
            configured=configured,
            search=True,
            artist_metadata=True,
            album_metadata=True,
            track_metadata=True,
            playback_reference=True,
            embedded_playback=False,
            direct_playback=True,
            playlist_support=False,
            auth_required=True,
            license_notes="Creative Commons licensed tracks; many tracks carry CC-BY-NC / CC-BY-ND restrictions.",
            restrictions=[
                "requires_jamendo_client_id",
                "cc_non_commercial_restrictions_apply_per_track",
            ],
        )

    @staticmethod
    def _is_commercial_safe_license(license_url: str) -> bool:
        lower = license_url.lower()
        return "-nc" not in lower and "-nd" not in lower

    def _normalize_jamendo_track(self, item: Dict[str, Any]) -> Optional[ProviderTrack]:
        track_id = str(item.get("id") or "").strip()
        track_name = str(item.get("name") or "").strip()
        if not track_id or not track_name:
            return None

        raw_audio = str(item.get("audio") or "").strip()
        raw_download = str(item.get("audiodownload") or "").strip()
        download_allowed = item.get("audiodownload_allowed")
        audio_url: Optional[str] = None
        if _is_valid_http_url(raw_audio):
            audio_url = raw_audio
        elif _is_valid_http_url(raw_download) and (download_allowed is None or bool(download_allowed)):
            audio_url = raw_download

        license_url = str(item.get("license_ccurl") or "").strip()
        raw_share = str(item.get("shareurl") or "").strip()
        share_url = raw_share if _is_valid_http_url(raw_share) else None

        if audio_url and (not license_url or self._is_commercial_safe_license(license_url)):
            availability_state = "verified_playable"
            playback_mode = "direct_audio"
        elif audio_url:
            # Non-commercial or no-derivatives CC track: keep discoverable, flag restriction
            availability_state = "discovery_only"
            playback_mode = "external_handoff"
            audio_url = None
        else:
            availability_state = "discovery_only"
            playback_mode = "external_handoff"

        musicinfo = item.get("musicinfo") if isinstance(item.get("musicinfo"), dict) else {}
        vocal_inst = str(musicinfo.get("vocalinstrumental") or "").strip().lower()
        tags_dict = musicinfo.get("tags") if isinstance(musicinfo.get("tags"), dict) else {}
        raw_tags: List[str] = []
        for tag_key in ("genres", "instruments", "vartags"):
            vals = tags_dict.get(tag_key)
            if isinstance(vals, list):
                raw_tags.extend(str(v) for v in vals if v)

        artist_name = str(item.get("artist_name") or "Unknown Artist").strip()
        album_name = str(item.get("album_name") or "").strip()
        vocal_info = classify_vocal_status(
            track_name,
            artist=artist_name,
            album=album_name,
            tags=raw_tags,
            vocal_tag=vocal_inst,
        )
        version = detect_recording_version(track_name, album=album_name, tags=raw_tags)
        lang = str(musicinfo.get("lang") or "").strip() or "unknown"
        release_year = _parse_release_year(item.get("releasedate"))
        cat_info = classify_song_category(
            track_name,
            artist=artist_name,
            album=album_name,
            tags=raw_tags,
            vocal_status=vocal_info["vocal_status"],
            recording_version=version,
            release_year=release_year,
            provider_id="jamendo",
            is_independent=True,
        )

        raw_art = str(item.get("album_image") or item.get("image") or "").strip()
        artwork_url = raw_art if _is_valid_http_url(raw_art) else None

        return ProviderTrack(
            provider_id="jamendo",
            external_id=track_id,
            track_name=track_name,
            artist_name=artist_name,
            album=album_name,
            duration_sec=_parse_duration_sec(item.get("duration")),
            artwork_url=artwork_url,
            vocal_status=vocal_info["vocal_status"],
            vocal_confidence=vocal_info["vocal_confidence"],
            recording_version=version,
            song_category=cat_info["song_category"],
            category_confidence=cat_info["category_confidence"],
            release_year=release_year,
            language=lang,
            availability_state=availability_state,
            playback_mode=playback_mode,
            embed_url=None,
            external_url=share_url,
            direct_audio_url=audio_url,
            license_notes=license_url or "Jamendo Creative Commons",
        )

    def search(
        self,
        query: str,
        limit: int = 10,
        offset: int = 0,
        **kwargs: Any,
    ) -> List[ProviderTrack]:
        """Search Jamendo v3 tracks API when `JAMENDO_CLIENT_ID` is configured."""
        if not self._client_id:
            return []
        q = str(query or "").strip()
        try:
            safe_limit = int(limit)
            safe_offset = max(0, int(offset))
        except (TypeError, ValueError):
            return []
        if not q or safe_limit <= 0:
            return []

        params = {
            "client_id": self._client_id,
            "format": "json",
            "limit": min(safe_limit, 50),
            "offset": safe_offset,
            "search": q,
            "include": "musicinfo",
        }
        try:
            if self._http_client is not None:
                resp = self._http_client.get(_JAMENDO_TRACKS_ENDPOINT, params=params, timeout=self._timeout_sec)
            else:
                with httpx.Client(timeout=self._timeout_sec) as client:
                    resp = client.get(_JAMENDO_TRACKS_ENDPOINT, params=params)
            if resp.status_code == 429:
                logger.warning("Jamendo API rate limited (429) for query %r; skipping retry loop.", q)
                return []
            if resp.status_code != 200:
                logger.debug("Jamendo API returned status %s for query %r.", resp.status_code, q)
                return []
            payload = resp.json()
        except Exception as exc:
            logger.warning("Jamendo search failed for %r: %s", q, _redact_error_text(exc))
            return []

        if not isinstance(payload, dict):
            return []
        raw_results = payload.get("results")
        if not isinstance(raw_results, list):
            return []

        results: List[ProviderTrack] = []
        for item in raw_results:
            if isinstance(item, dict):
                track = self._normalize_jamendo_track(item)
                if track is not None:
                    results.append(track)
        return results[:safe_limit]


class ProviderRegistry:
    """Central registry for capability discovery, multi-provider search, and deduplication."""

    def __init__(self, providers: Optional[Sequence[BaseMusicProvider]] = None) -> None:
        self._providers: Dict[str, BaseMusicProvider] = {}
        if providers is not None:
            for provider in providers:
                self.register(provider)

    def register(self, provider: BaseMusicProvider) -> None:
        """Register or replace a provider by its `provider_id`."""
        self._providers[provider.capabilities.provider_id] = provider

    def get_provider(self, provider_id: str) -> Optional[BaseMusicProvider]:
        """Return a registered provider by ID, or None if not registered."""
        return self._providers.get(provider_id)

    def list_capabilities(self) -> List[ProviderCapabilities]:
        """Return capability declarations for all registered providers."""
        return [provider.capabilities for provider in self._providers.values()]

    @staticmethod
    def _track_priority(track: ProviderTrack) -> Tuple[int, int]:
        """Rank tracks so local direct audio always beats external discovery duplicates."""
        provider_rank = {
            "local_catalog": 3,
            "jamendo": 2,
            "ytmusic_discovery": 1,
            "youtube_data_v3": 1,
        }.get(track.provider_id, 0)
        availability_rank = {
            "verified_playable": 3,
            "embedded_playback_candidate": 2,
            "discovery_only": 1,
        }.get(track.availability_state, 0)
        return (provider_rank, availability_rank)

    def search_all(
        self,
        query: str,
        *,
        provider_ids: Optional[Sequence[str]] = None,
        limit: int = 12,
        verify_embed: bool = False,
    ) -> List[ProviderTrack]:
        """
        Search across selected (or all configured searchable) providers and deduplicate
        by normalized `(artist_name, track_name)` and `video_id`.
        """
        if limit <= 0 or not str(query or "").strip():
            return []

        target_ids = list(provider_ids) if provider_ids is not None else list(self._providers.keys())
        candidates: List[ProviderTrack] = []
        for pid in target_ids:
            provider = self._providers.get(pid)
            if provider is None:
                continue
            caps = provider.capabilities
            if not caps.configured or not caps.search:
                continue
            kwargs: Dict[str, Any] = {}
            if pid == "ytmusic_discovery":
                kwargs["verify_embed"] = verify_embed
            candidates.extend(provider.search(query, limit=limit, **kwargs))

        # Sort highest-priority tracks first so deduplication preserves local direct audio
        candidates.sort(key=self._track_priority, reverse=True)

        deduped = self._deduplicate_tracks(candidates)
        return deduped[:limit]

    @staticmethod
    def _deduplicate_tracks(candidates: Sequence[ProviderTrack]) -> List[ProviderTrack]:
        """Version-aware cross-provider deduplication preserving distinct versions."""
        deduped: List[ProviderTrack] = []
        seen_identities: Dict[Tuple[str, str, str], List[Optional[float]]] = {}
        seen_video_ids: set[str] = set()

        for track in candidates:
            identity = normalize_recording_identity(
                track.artist_name,
                track.track_name,
                version=track.recording_version,
                duration_sec=track.duration_sec,
            )
            vid = (
                track.external_id.strip()
                if track.provider_id in {"ytmusic_discovery", "youtube_data_v3"}
                else ""
            )

            if vid and vid in seen_video_ids:
                continue

            if identity[0] or identity[1]:
                existing_durations = seen_identities.get(identity)
                if existing_durations is not None and any(
                    _durations_compatible(track.duration_sec, d) for d in existing_durations
                ):
                    continue
                seen_identities.setdefault(identity, []).append(track.duration_sec)

            if vid:
                seen_video_ids.add(vid)
            deduped.append(track)

        return deduped


@dataclass
class _ProviderHealthRecord:
    success_count: int = 0
    failure_count: int = 0
    consecutive_failures: int = 0
    circuit_state: str = "closed"
    last_error: Optional[str] = None
    avg_latency_ms: float = 0.0
    last_checked_at: Optional[float] = None
    opened_at: Optional[float] = None
    _samples: int = 0


class ProviderHealthTracker:
    """
    Thread-safe per-provider health tracker and circuit breaker.

    States: `closed` (normal), `open` (cooldown skip), `half_open` (single probe allowed).
    """

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        recovery_timeout_sec: float = 30.0,
    ) -> None:
        self._failure_threshold = max(1, int(failure_threshold))
        self._recovery_timeout_sec = max(0.0, float(recovery_timeout_sec))
        self._lock = threading.RLock()
        self._records: Dict[str, _ProviderHealthRecord] = {}

    def _get_or_create(self, provider_id: str) -> _ProviderHealthRecord:
        rec = self._records.get(provider_id)
        if rec is None:
            rec = _ProviderHealthRecord()
            self._records[provider_id] = rec
        return rec

    def allow_request(self, provider_id: str) -> bool:
        """Return True if requests to `provider_id` are allowed under the circuit breaker."""
        with self._lock:
            rec = self._get_or_create(provider_id)
            if rec.circuit_state == "closed":
                return True
            if rec.circuit_state == "open":
                if rec.opened_at is not None and (time.monotonic() - rec.opened_at) >= self._recovery_timeout_sec:
                    rec.circuit_state = "half_open"
                    return True
                return False
            return True

    def record_success(self, provider_id: str, latency_ms: float = 0.0) -> None:
        """Record a successful provider call and close any open/half-open circuit."""
        with self._lock:
            rec = self._get_or_create(provider_id)
            rec.success_count += 1
            rec.consecutive_failures = 0
            rec.circuit_state = "closed"
            rec.opened_at = None
            rec.last_checked_at = time.time()
            lat = max(0.0, float(latency_ms))
            rec._samples += 1
            rec.avg_latency_ms = round(
                rec.avg_latency_ms + (lat - rec.avg_latency_ms) / rec._samples, 2
            )

    def record_failure(
        self,
        provider_id: str,
        error: Any = None,
        latency_ms: float = 0.0,
    ) -> None:
        """Record a failed provider call, redact error text, and open circuit on threshold."""
        with self._lock:
            rec = self._get_or_create(provider_id)
            rec.failure_count += 1
            rec.consecutive_failures += 1
            rec.last_error = _redact_error_text(error) or "provider_error"
            rec.last_checked_at = time.time()
            if latency_ms > 0:
                lat = float(latency_ms)
                rec._samples += 1
                rec.avg_latency_ms = round(
                    rec.avg_latency_ms + (lat - rec.avg_latency_ms) / rec._samples, 2
                )
            if rec.circuit_state == "half_open" or rec.consecutive_failures >= self._failure_threshold:
                rec.circuit_state = "open"
                rec.opened_at = time.monotonic()

    def reset(self, provider_id: Optional[str] = None) -> None:
        """Reset health state for one or all providers."""
        with self._lock:
            if provider_id is None:
                self._records.clear()
            else:
                self._records.pop(provider_id, None)

    def health_snapshot(self) -> Dict[str, Dict[str, Any]]:
        """Return a JSON-safe snapshot of all tracked provider health metrics."""
        with self._lock:
            snapshot: Dict[str, Dict[str, Any]] = {}
            for pid, rec in self._records.items():
                # Check if open circuit has naturally elapsed to half_open for display accuracy
                state = rec.circuit_state
                if (
                    state == "open"
                    and rec.opened_at is not None
                    and (time.monotonic() - rec.opened_at) >= self._recovery_timeout_sec
                ):
                    state = "half_open"
                snapshot[pid] = {
                    "success_count": rec.success_count,
                    "failure_count": rec.failure_count,
                    "consecutive_failures": rec.consecutive_failures,
                    "circuit_state": state,
                    "last_error": rec.last_error,
                    "avg_latency_ms": rec.avg_latency_ms,
                    "last_checked_at": rec.last_checked_at,
                }
            return snapshot


class AdaptiveQueryRouter:
    """
    Intent-aware parallel query router over `ProviderRegistry`.

    Features:
    - 8-class query intent classification (`classify_query_intent`)
    - Bounded query expansion (`expand_query`)
    - Parallel `ThreadPoolExecutor` dispatch with per-provider timeout isolation
    - Circuit-breaker skipping via `ProviderHealthTracker`
    - Bounded TTL cache for public catalog queries only (never per-user data)
    - Bounded retry on transient errors
    - Version-aware cross-provider deduplication
    """

    _REGIONAL_INDIAN_TERMS = (
        "hindi", "bollywood", "punjabi", "tamil", "telugu", "malayalam",
        "kannada", "marathi", "bengali", "gujarati", "bhojpuri", "carnatic",
        "hindustani", "sufi", "qawwali", "ghazal", "bhangra", "desi",
        "indian", "arijit", "rahman", "shreya", "diljit", "ap dhillon",
        "prateek kuhad",
    )
    _INDEPENDENT_TERMS = (
        "indie", "independent", "creative commons", "cc-by", "jamendo",
        "unsigned", "underground", "royalty free", "open license",
    )
    _INSTRUMENTAL_TERMS = (
        "instrumental", "no vocals", "without vocals", "karaoke",
        "backing track", "study beats", "piano solo", "guitar solo",
        "lofi beats", "orchestral", "soundtrack", "type beat",
    )
    _MOOD_TERMS = (
        "chill", "relax", "relaxing", "sad", "happy", "energetic",
        "workout", "focus", "sleep", "meditation", "party", "romantic",
        "melancholy", "upbeat", "calm", "dreamy", "study", "late night",
    )
    _MAINSTREAM_TERMS = (
        "taylor swift", "drake", "the weeknd", "weeknd", "billie eilish",
        "ariana grande", "ed sheeran", "coldplay", "beyonce", "eminem",
        "kendrick lamar", "dua lipa", "bruno mars", "bad bunny", "bts",
        "blackpink", "radiohead", "daft punk", "queen", "beatles",
        "nirvana", "pink floyd", "top hits", "billboard",
    )

    def __init__(
        self,
        registry: Optional[ProviderRegistry] = None,
        health_tracker: Optional[ProviderHealthTracker] = None,
        *,
        cache_ttl_sec: float = 120.0,
        max_cache_size: int = 128,
        max_transient_retries: int = 1,
    ) -> None:
        self.registry = registry or get_default_registry()
        self.health_tracker = health_tracker or ProviderHealthTracker()
        self._cache_ttl_sec = max(0.0, float(cache_ttl_sec))
        self._max_cache_size = max(1, int(max_cache_size))
        self._max_transient_retries = max(0, min(2, int(max_transient_retries)))
        self._cache_lock = threading.RLock()
        self._cache: OrderedDict[Tuple[Any, ...], Tuple[float, List[ProviderTrack]]] = OrderedDict()

    def clear_cache(self) -> None:
        """Clear the public query TTL cache."""
        with self._cache_lock:
            self._cache.clear()

    def classify_query_intent(self, query: str) -> str:
        """
        Classify a search query into one of 8 intents:
        `mainstream_artist`, `independent`, `instrumental`, `regional_indian`,
        `exact_track`, `similar_track`, `mood`, `general`.
        """
        q = str(query or "").strip().lower()
        if not q:
            return "general"

        if re.search(r"\b(similar\s+to|songs\s+like|tracks\s+like|sounds\s+like|vibe\s+of|radio\s+for|related\s+to)\b", q):
            return "similar_track"
        if (q.startswith('"') and q.endswith('"')) or " by " in q or " - " in q:
            return "exact_track"
        if any(term in q for term in self._INSTRUMENTAL_TERMS):
            return "instrumental"
        if any(term in q for term in self._REGIONAL_INDIAN_TERMS):
            return "regional_indian"
        if any(term in q for term in self._INDEPENDENT_TERMS):
            return "independent"
        if any(term in q for term in self._MAINSTREAM_TERMS):
            return "mainstream_artist"
        if any(re.search(rf"\b{re.escape(term)}\b", q) for term in self._MOOD_TERMS):
            return "mood"
        return "general"

    def expand_query(
        self,
        query: str,
        intent: str,
        *,
        language: Optional[str] = None,
    ) -> List[str]:
        """Return a bounded list of expanded query strings (max 3) for the given intent."""
        q = _WHITESPACE_RE.sub(" ", str(query or "").strip())
        if not q:
            return []

        if language:
            q = build_language_aware_query(q, language=language)

        expanded: List[str] = [q]
        q_lower = q.lower()

        if intent == "similar_track":
            stripped = re.sub(
                r"^(?:similar\s+to|songs\s+like|tracks\s+like|sounds\s+like|vibe\s+of|radio\s+for|related\s+to)\s+",
                "",
                q,
                flags=re.IGNORECASE,
            ).strip()
            if stripped and stripped.lower() != q_lower:
                expanded = [stripped, q]
        elif intent == "regional_indian":
            if "bollywood" in q_lower and "hindi" not in q_lower:
                expanded.append(q_lower.replace("bollywood", "hindi").strip())
            elif "hindi" in q_lower and "bollywood" not in q_lower:
                expanded.append(f"{q} bollywood")
            elif "kollywood" in q_lower and "tamil" not in q_lower:
                expanded.append(q_lower.replace("kollywood", "tamil").strip())
            elif "tamil" in q_lower and "kollywood" not in q_lower:
                expanded.append(f"{q} tamil indie")
            elif "mollywood" in q_lower and "malayalam" not in q_lower:
                expanded.append(q_lower.replace("mollywood", "malayalam").strip())
            elif "tollywood" in q_lower and "telugu" not in q_lower:
                expanded.append(q_lower.replace("tollywood", "telugu").strip())
            elif "sandalwood" in q_lower and "kannada" not in q_lower:
                expanded.append(q_lower.replace("sandalwood", "kannada").strip())
            else:
                expanded.append(f"{q} indie")
        elif intent == "mood":
            if "instrumental" not in q_lower and "acoustic" not in q_lower:
                expanded.append(f"{q} instrumental")
                expanded.append(f"{q} acoustic")
        elif intent == "instrumental":
            if "instrumental" not in q_lower:
                expanded.append(f"{q} instrumental")
            else:
                expanded.append(f"{q} acoustic")

        # Deduplicate preserving order and bound to 3
        seen: set[str] = set()
        result: List[str] = []
        for item in expanded:
            norm = item.lower()
            if norm not in seen:
                seen.add(norm)
                result.append(item)
            if len(result) >= 3:
                break
        return result

    def _select_providers(self, intent: str) -> List[str]:
        """
        Select ordered provider IDs with YouTube Music (`ytmusic_discovery`)
        as the clear primary discovery source, followed by explicitly configured
        secondary/fallback providers (`youtube_data_v3`, `local_catalog`, `jamendo`).
        """
        if intent in {"independent", "instrumental", "mood"}:
            preferred = [PRIMARY_DISCOVERY_PROVIDER, "jamendo", "local_catalog", "youtube_data_v3"]
        else:
            preferred = [PRIMARY_DISCOVERY_PROVIDER, "youtube_data_v3", "local_catalog", "jamendo"]

        selected: List[str] = []
        for pid in preferred:
            provider = self.registry.get_provider(pid)
            if provider is None:
                continue
            caps = provider.capabilities
            if caps.configured and caps.search:
                selected.append(pid)
        return selected

    @staticmethod
    def _is_transient_error(exc: Exception) -> bool:
        return isinstance(exc, (httpx.TimeoutException, httpx.ConnectError, TimeoutError, ConnectionError, OSError))

    def _query_single_provider(
        self,
        pid: str,
        queries: Sequence[str],
        *,
        fetch_limit: int,
        offset: int,
        verify_embed: bool,
        language: Optional[str] = None,
        strict_video_id: bool = False,
    ) -> List[ProviderTrack]:
        provider = self.registry.get_provider(pid)
        if provider is None:
            return []

        primary_q = queries[0]
        attempts = 1 + self._max_transient_retries
        last_exc: Optional[Exception] = None
        start = time.monotonic()

        for attempt in range(attempts):
            try:
                kwargs: Dict[str, Any] = {}
                if pid == "ytmusic_discovery":
                    kwargs["verify_embed"] = verify_embed
                    if language:
                        kwargs["language"] = language
                    if strict_video_id:
                        kwargs["strict_video_id"] = True
                elif pid == "youtube_data_v3":
                    if language:
                        kwargs["language"] = language
                    if strict_video_id:
                        kwargs["strict_video_id"] = True
                elif pid == "jamendo":
                    kwargs["offset"] = offset
                tracks = provider.search(primary_q, limit=fetch_limit, **kwargs)
                if not tracks and len(queries) > 1 and pid in {"local_catalog", "jamendo"}:
                    tracks = provider.search(queries[1], limit=fetch_limit, **kwargs)
                latency_ms = (time.monotonic() - start) * 1000.0
                self.health_tracker.record_success(pid, latency_ms=latency_ms)
                return list(tracks) if tracks else []
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < attempts and self._is_transient_error(exc):
                    time.sleep(0.02)
                    continue
                break

        latency_ms = (time.monotonic() - start) * 1000.0
        self.health_tracker.record_failure(pid, error=last_exc, latency_ms=latency_ms)
        return []

    def search(
        self,
        query: str,
        *,
        limit: int = 12,
        offset: int = 0,
        vocal_filter: Optional[str] = None,
        version_filter: Optional[str] = None,
        language: Optional[str] = None,
        allow_multilingual: bool = False,
        strict_video_id: bool = False,
        verify_embed: bool = False,
        timeout_sec: float = 6.0,
    ) -> List[ProviderTrack]:
        """
        Route a public catalog search across selected providers in parallel,
        with YouTube Music (`ytmusic_discovery`) as the primary discovery source.

        Enforces per-provider timeout isolation, circuit-breaker skipping, bounded
        public TTL caching, language-aware filtering, relevance scoring, and
        version-aware cross-provider deduplication.
        """
        q = _WHITESPACE_RE.sub(" ", str(query or "").strip())
        if not q or limit <= 0:
            return []

        safe_offset = max(0, int(offset))
        safe_limit = max(1, int(limit))
        norm_lang = normalize_language_label(language)
        intent = self.classify_query_intent(f"{norm_lang} {q}" if norm_lang else q)
        vocal_key = str(vocal_filter).strip().lower() if vocal_filter else None
        version_key = str(version_filter).strip().lower() if version_filter else None

        cache_key = (
            q.lower(),
            intent,
            safe_limit,
            safe_offset,
            vocal_key,
            version_key,
            (norm_lang or "").lower(),
            bool(allow_multilingual),
            bool(strict_video_id),
            bool(verify_embed),
        )
        if self._cache_ttl_sec > 0:
            now = time.monotonic()
            with self._cache_lock:
                cached = self._cache.get(cache_key)
                if cached is not None:
                    expires_at, cached_tracks = cached
                    if now < expires_at:
                        self._cache.move_to_end(cache_key)
                        return list(cached_tracks)
                    self._cache.pop(cache_key, None)

        queries = self.expand_query(q, intent, language=norm_lang)
        selected_pids = self._select_providers(intent)
        allowed_pids = [pid for pid in selected_pids if self.health_tracker.allow_request(pid)]

        if not allowed_pids:
            return []

        fetch_limit = min(50, safe_limit + safe_offset)
        candidates: List[ProviderTrack] = []
        deadline = time.monotonic() + max(0.1, float(timeout_sec))

        executor = ThreadPoolExecutor(max_workers=len(allowed_pids))
        try:
            future_to_pid = {
                executor.submit(
                    self._query_single_provider,
                    pid,
                    queries,
                    fetch_limit=fetch_limit,
                    offset=safe_offset,
                    verify_embed=verify_embed,
                    language=norm_lang,
                    strict_video_id=strict_video_id,
                ): pid
                for pid in allowed_pids
            }
            pending = set(future_to_pid.keys())
            while pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    for fut in pending:
                        pid = future_to_pid[fut]
                        fut.cancel()
                        self.health_tracker.record_failure(pid, error="provider_timeout", latency_ms=timeout_sec * 1000.0)
                    break
                try:
                    for fut in as_completed(list(pending), timeout=remaining):
                        pending.discard(fut)
                        pid = future_to_pid[fut]
                        try:
                            candidates.extend(fut.result(timeout=0))
                        except Exception as exc:
                            self.health_tracker.record_failure(pid, error=exc)
                except FuturesTimeoutError:
                    for fut in list(pending):
                        pid = future_to_pid[fut]
                        fut.cancel()
                        self.health_tracker.record_failure(pid, error="provider_timeout", latency_ms=timeout_sec * 1000.0)
                    pending.clear()
                    break
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        candidates = [enrich_track_language(t, requested_language=norm_lang) for t in candidates]

        if strict_video_id:
            candidates = [
                t for t in candidates
                if t.provider_id not in {"ytmusic_discovery", "youtube_data_v3"}
                or is_valid_youtube_video_id(t.external_id)
            ]

        if norm_lang and not allow_multilingual and norm_lang != "Instrumental":
            candidates = [
                t for t in candidates
                if not is_language_mismatch(
                    norm_lang,
                    t.language,
                    title=t.track_name,
                    artist=t.artist_name,
                    album=t.album,
                    allow_multilingual=False,
                )
            ]

        if vocal_key:
            candidates = [t for t in candidates if t.vocal_status == vocal_key]
        if version_key:
            candidates = [t for t in candidates if t.recording_version == version_key]

        candidates.sort(key=ProviderRegistry._track_priority, reverse=True)
        deduped = ProviderRegistry._deduplicate_tracks(candidates)
        deduped.sort(
            key=lambda t: (
                score_track_relevance(t, q, language=norm_lang, allow_multilingual=allow_multilingual),
                ProviderRegistry._track_priority(t),
            ),
            reverse=True,
        )
        page = deduped[safe_offset : safe_offset + safe_limit]

        if self._cache_ttl_sec > 0:
            now = time.monotonic()
            with self._cache_lock:
                self._cache[cache_key] = (now + self._cache_ttl_sec, list(page))
                self._cache.move_to_end(cache_key)
                while len(self._cache) > self._max_cache_size:
                    self._cache.popitem(last=False)

        return page


_DEFAULT_REGISTRY_LOCK = threading.Lock()
_DEFAULT_REGISTRY: Optional[ProviderRegistry] = None
_DEFAULT_ROUTER_LOCK = threading.Lock()
_DEFAULT_ROUTER: Optional[AdaptiveQueryRouter] = None


def get_default_registry() -> ProviderRegistry:
    """Return the process-wide singleton `ProviderRegistry`."""
    global _DEFAULT_REGISTRY
    with _DEFAULT_REGISTRY_LOCK:
        if _DEFAULT_REGISTRY is None:
            embed_adapter = YouTubeEmbedPlaybackAdapter()
            _DEFAULT_REGISTRY = ProviderRegistry([
                LocalCatalogProvider(),
                YTMusicDiscoveryProvider(embed_adapter=embed_adapter),
                YouTubeDataV3Provider(embed_adapter=embed_adapter),
                embed_adapter,
                JamendoProvider(),
            ])
        return _DEFAULT_REGISTRY


def get_default_router() -> AdaptiveQueryRouter:
    """Return the process-wide singleton `AdaptiveQueryRouter`."""
    global _DEFAULT_ROUTER
    with _DEFAULT_ROUTER_LOCK:
        if _DEFAULT_ROUTER is None:
            _DEFAULT_ROUTER = AdaptiveQueryRouter(registry=get_default_registry())
        return _DEFAULT_ROUTER


def _compute_trending_score(track_dict: Dict[str, Any]) -> float:
    """
    Compute a transparent `trending_score` in [0.0, 1.0] without fabricating
    historical momentum. Uses observed chart rank, popularity tier, and real-song signal.
    """
    tier = str(track_dict.get("popularity_tier") or "standard")
    chart_pos = track_dict.get("chart_position")
    pop_score = track_dict.get("popularity_score")
    pop_val = float(pop_score) if pop_score is not None else 0.4

    chart_component = 0.0
    if isinstance(chart_pos, int) and chart_pos > 0:
        chart_component = max(0.0, 1.0 - (chart_pos - 1) / 50.0)

    if tier == "currently_trending":
        base = 0.55 + 0.45 * (chart_component if chart_pos else pop_val)
    elif tier == "recently_popular":
        base = 0.45 + 0.25 * pop_val
    elif tier == "established_popular":
        base = 0.35 + 0.25 * pop_val
    elif tier == "classic":
        base = 0.25 + 0.20 * pop_val
    else:
        base = 0.20 + 0.20 * pop_val

    category = str(track_dict.get("song_category") or "unknown")
    if category in {
        "mainstream_vocal_song",
        "popular_vocal_song",
        "classic_vocal_song",
        "independent_vocal_song",
        "instrumental_song",
    }:
        base += 0.05
    elif category in {"karaoke", "backing_track", "instrumental_beat"}:
        base -= 0.25

    return round(max(0.0, min(1.0, base)), 4)


def get_trending_tracks(
    region: str = "IN",
    limit: int = 20,
    router: Optional[AdaptiveQueryRouter] = None,
) -> Dict[str, Any]:
    """
    Fetch regional trending and popular tracks without fabricating historical momentum.

    Uses `YTMusicDiscoveryProvider.get_charts(country=region)` (default `"IN"`) plus
    optional `YouTubeDataV3Provider` recent/popular signals when configured, and
    separates `currently_trending`, `recently_popular`, `established_popular`, and `classic`.
    """
    active_router = router or get_default_router()
    registry = active_router.registry
    safe_region = str(region or "IN").strip().upper() or "IN"
    safe_limit = max(1, int(limit))

    raw_items: List[Dict[str, Any]] = []
    sources_used: List[str] = []

    ytmusic = registry.get_provider("ytmusic_discovery")
    if isinstance(ytmusic, YTMusicDiscoveryProvider):
        try:
            charts = ytmusic.get_charts(country=safe_region)
            chart_tracks = charts.get("tracks") or []
            if chart_tracks:
                sources_used.append("ytmusic_discovery")
                raw_items.extend(chart_tracks)
        except Exception as exc:
            logger.warning("get_trending_tracks ytmusic_discovery failed for %r: %s", safe_region, exc)

    yt_v3 = registry.get_provider("youtube_data_v3")
    if isinstance(yt_v3, YouTubeDataV3Provider) and yt_v3.capabilities.configured:
        v3_added = False
        for order_mode in ("date", "viewCount"):
            try:
                v3_tracks = yt_v3.search(
                    "music",
                    limit=min(safe_limit, 15),
                    order=order_mode,
                    region_code=safe_region,
                )
                for t in v3_tracks:
                    raw_items.append(t.to_dict())
                    v3_added = True
            except Exception as exc:
                logger.warning("get_trending_tracks youtube_data_v3 (%s) failed: %s", order_mode, exc)
        if v3_added:
            sources_used.append("youtube_data_v3")

    # Graceful fallback to local catalog if external trending sources returned nothing
    if not raw_items:
        local_provider = registry.get_provider("local_catalog")
        if local_provider is not None:
            try:
                for t in local_provider.search("a", limit=safe_limit):
                    d = t.to_dict()
                    d["popularity_tier"] = "standard"
                    raw_items.append(d)
                if raw_items:
                    sources_used.append("local_catalog")
            except Exception as exc:
                logger.warning("get_trending_tracks local_catalog fallback failed: %s", exc)

    # Compute transparent trending_score and deduplicate preserving highest-ranked entry
    scored: List[Dict[str, Any]] = []
    for item in raw_items:
        entry = dict(item)
        entry["trending_score"] = _compute_trending_score(entry)
        scored.append(entry)

    scored.sort(key=lambda d: float(d.get("trending_score") or 0.0), reverse=True)

    deduped: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_identities: set[Tuple[str, str, str]] = set()
    for entry in scored:
        ext_id = str(entry.get("external_id") or "").strip()
        if ext_id and ext_id in seen_ids:
            continue
        ident = normalize_recording_identity(
            str(entry.get("artist_name") or ""),
            str(entry.get("track_name") or ""),
            version=entry.get("recording_version"),
        )
        if (ident[0] or ident[1]) and ident in seen_identities:
            continue
        if ext_id:
            seen_ids.add(ext_id)
        if ident[0] or ident[1]:
            seen_identities.add(ident)
        deduped.append(entry)

    limited = deduped[:safe_limit]
    buckets: Dict[str, List[Dict[str, Any]]] = {
        "currently_trending": [],
        "recently_popular": [],
        "established_popular": [],
        "classic": [],
    }
    for entry in limited:
        tier = str(entry.get("popularity_tier") or "standard")
        if tier in buckets:
            buckets[tier].append(entry)

    return {
        "region": safe_region,
        "tracks": limited,
        "buckets": buckets,
        "sources": sources_used,
        "total": len(limited),
    }


_EXCLUDED_DISCOVERY_CATEGORIES = frozenset({
    "instrumental_beat",
    "karaoke",
    "backing_track",
})


def _is_excluded_discovery_track(track_dict: Dict[str, Any]) -> bool:
    """Return True if track is a beat, karaoke, or backing track unsuitable for song discovery."""
    cat = str(track_dict.get("song_category") or "unknown")
    ver = str(track_dict.get("recording_version") or "original")
    return cat in _EXCLUDED_DISCOVERY_CATEGORIES or ver == "karaoke"


def _dedupe_track_dicts(items: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicate serialized `ProviderTrack` dicts by external_id and recording identity."""
    deduped: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_identities: set[Tuple[str, str, str]] = set()
    for entry in items:
        ext_id = str(entry.get("external_id") or "").strip()
        if ext_id and ext_id in seen_ids:
            continue
        ident = normalize_recording_identity(
            str(entry.get("artist_name") or ""),
            str(entry.get("track_name") or ""),
            version=entry.get("recording_version"),
        )
        if (ident[0] or ident[1]) and ident in seen_identities:
            continue
        if ext_id:
            seen_ids.add(ext_id)
        if ident[0] or ident[1]:
            seen_identities.add(ident)
        deduped.append(entry)
    return deduped


def get_latest_tracks_by_artists(
    artists: Sequence[str],
    *,
    region: str = "IN",
    days_back: int = 180,
    limit: int = 12,
    router: Optional[AdaptiveQueryRouter] = None,
) -> Dict[str, Any]:
    """
    Fetch latest releases for compatible/favorite artists.

    Uses `YouTubeDataV3Provider.search_latest_by_artist` when configured and
    supplements/falls back cleanly to `YTMusicDiscoveryProvider` song search so
    latest releases of famous/compatible artists always work even when
    `YOUTUBE_API_KEY` is absent locally. Excludes beats/karaoke/backing tracks
    and tags all returned items with `discovery_bucket="latest_release"`.
    """
    active_router = router or get_default_router()
    registry = active_router.registry
    safe_region = str(region or "IN").strip().upper() or "IN"
    safe_limit = max(1, int(limit))

    clean_artists: List[str] = []
    seen_artists: set[str] = set()
    for raw_artist in artists:
        name = str(raw_artist or "").strip()
        if name and name.lower() not in seen_artists:
            seen_artists.add(name.lower())
            clean_artists.append(name)

    if not clean_artists:
        return {
            "region": safe_region,
            "artists": [],
            "tracks": [],
            "sources": [],
            "total": 0,
        }

    per_artist_limit = max(2, min(6, safe_limit))
    raw_items: List[Dict[str, Any]] = []
    sources_used: List[str] = []

    yt_v3 = registry.get_provider("youtube_data_v3")
    if (
        isinstance(yt_v3, YouTubeDataV3Provider)
        and yt_v3.capabilities.configured
        and active_router.health_tracker.allow_request("youtube_data_v3")
    ):
        v3_added = False
        for artist in clean_artists:
            try:
                v3_tracks = yt_v3.search_latest_by_artist(
                    artist,
                    days_back=days_back,
                    limit=per_artist_limit,
                    region_code=safe_region,
                )
                if not v3_tracks and not active_router.health_tracker.allow_request("youtube_data_v3"):
                    break
                for t in v3_tracks:
                    d = t.to_dict()
                    if _is_excluded_discovery_track(d):
                        continue
                    d["discovery_bucket"] = "latest_release"
                    if not d.get("personalization_reasons"):
                        d["personalization_reasons"] = [f"Recent release by {artist}"]
                    raw_items.append(d)
                    v3_added = True
            except Exception as exc:
                active_router.health_tracker.record_failure("youtube_data_v3", str(exc))
                logger.warning(
                    "get_latest_tracks_by_artists youtube_data_v3 failed for %r: %s",
                    artist,
                    _redact_error_text(exc),
                )
                break
        if v3_added:
            sources_used.append("youtube_data_v3")

    ytmusic = registry.get_provider("ytmusic_discovery")
    if isinstance(ytmusic, YTMusicDiscoveryProvider):
        ytm_added = False
        for artist in clean_artists:
            try:
                ytm_tracks = ytmusic.search(f"{artist} new song", limit=per_artist_limit, filter="songs")
                if not ytm_tracks:
                    ytm_tracks = ytmusic.search(artist, limit=per_artist_limit, filter="songs")
                for t in ytm_tracks:
                    d = t.to_dict()
                    if _is_excluded_discovery_track(d):
                        continue
                    d["discovery_bucket"] = "latest_release"
                    if not d.get("personalization_reasons"):
                        d["personalization_reasons"] = [f"Recent release by {artist}"]
                    raw_items.append(d)
                    ytm_added = True
            except Exception as exc:
                logger.warning(
                    "get_latest_tracks_by_artists ytmusic_discovery failed for %r: %s",
                    artist,
                    _redact_error_text(exc),
                )
        if ytm_added:
            sources_used.append("ytmusic_discovery")

    deduped = _dedupe_track_dicts(raw_items)
    deduped.sort(
        key=lambda d: (
            1 if d.get("provider_id") == "youtube_data_v3" else 0,
            int(d.get("release_year") or 0),
            float(d.get("popularity_score") or 0.0),
        ),
        reverse=True,
    )
    limited = deduped[:safe_limit]

    return {
        "region": safe_region,
        "artists": clean_artists,
        "tracks": limited,
        "sources": sources_used,
        "total": len(limited),
    }


def discover_hidden_gems_candidates(
    query_or_tags: str = "",
    *,
    region: str = "IN",
    limit: int = 12,
    router: Optional[AdaptiveQueryRouter] = None,
    genres: Optional[Sequence[str]] = None,
    language: Optional[str] = None,
    profile_dims: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Discover non-chart indie/regional/lesser-known vocal tracks ("hidden gems").

    Combines candidates from `ytmusic_discovery`, `jamendo`, and vocal
    `local_catalog` tracks, excludes chart hits and beats/karaoke/backing tracks,
    and tags all returned items with `discovery_bucket="hidden_gem"`.
    """
    active_router = router or get_default_router()
    registry = active_router.registry
    safe_region = str(region or "IN").strip().upper() or "IN"
    safe_limit = max(1, int(limit))
    q_bits = [str(query_or_tags or "").strip()]
    if genres:
        q_bits.extend(str(g).strip() for g in genres if str(g).strip())
    if language:
        q_bits.append(str(language).strip())
    clean_query = " ".join(b for b in q_bits if b).strip() or "indie acoustic vocal"

    per_source_limit = max(4, min(10, safe_limit))
    per_source_items: List[List[Dict[str, Any]]] = []
    sources_used: List[str] = []

    def _accept_gem(d: Dict[str, Any], *, require_explicit_vocal: bool = False) -> bool:
        if _is_excluded_discovery_track(d):
            return False
        if d.get("chart_position") is not None or d.get("popularity_tier") == "currently_trending":
            return False
        vocal_status = str(d.get("vocal_status") or "unknown")
        if vocal_status == "instrumental":
            return False
        if str(d.get("song_category") or "") == "instrumental_song":
            return False
        if require_explicit_vocal and vocal_status not in {"vocal", "mixed", "minimal_vocal"}:
            return False
        return True

    ytmusic = registry.get_provider("ytmusic_discovery")
    if isinstance(ytmusic, YTMusicDiscoveryProvider):
        ytm_query = clean_query if "indie" in clean_query.lower() else f"{clean_query} indie"
        ytm_list: List[Dict[str, Any]] = []
        try:
            for t in ytmusic.search(ytm_query, limit=per_source_limit, filter="songs"):
                d = t.to_dict()
                if not _accept_gem(d):
                    continue
                d["discovery_bucket"] = "hidden_gem"
                if not d.get("personalization_reasons"):
                    d["personalization_reasons"] = ["Non-chart indie / lesser-known vocal discovery"]
                ytm_list.append(d)
        except Exception as exc:
            logger.warning("discover_hidden_gems_candidates ytmusic_discovery failed: %s", _redact_error_text(exc))
        if ytm_list:
            sources_used.append("ytmusic_discovery")
            per_source_items.append(ytm_list)

    jamendo = registry.get_provider("jamendo")
    if isinstance(jamendo, JamendoProvider) and jamendo.capabilities.configured:
        jam_list: List[Dict[str, Any]] = []
        try:
            for t in jamendo.search(clean_query, limit=per_source_limit):
                d = t.to_dict()
                if not _accept_gem(d):
                    continue
                d["discovery_bucket"] = "hidden_gem"
                if not d.get("personalization_reasons"):
                    d["personalization_reasons"] = ["Independent Jamendo vocal discovery"]
                jam_list.append(d)
        except Exception as exc:
            logger.warning("discover_hidden_gems_candidates jamendo failed: %s", _redact_error_text(exc))
        if jam_list:
            sources_used.append("jamendo")
            per_source_items.append(jam_list)

    local_provider = registry.get_provider("local_catalog")
    if local_provider is not None:
        local_list: List[Dict[str, Any]] = []
        try:
            for t in local_provider.search(clean_query, limit=per_source_limit):
                d = t.to_dict()
                if not _accept_gem(d, require_explicit_vocal=True):
                    continue
                d["discovery_bucket"] = "hidden_gem"
                if not d.get("personalization_reasons"):
                    d["personalization_reasons"] = ["Verified independent vocal catalog gem"]
                local_list.append(d)
        except Exception as exc:
            logger.warning("discover_hidden_gems_candidates local_catalog failed: %s", _redact_error_text(exc))
        if local_list:
            sources_used.append("local_catalog")
            per_source_items.append(local_list)

    # Round-robin interleave across sources for balanced indie/regional/vocal coverage
    interleaved: List[Dict[str, Any]] = []
    max_len = max((len(lst) for lst in per_source_items), default=0)
    for idx in range(max_len):
        for lst in per_source_items:
            if idx < len(lst):
                interleaved.append(lst[idx])

    deduped = _dedupe_track_dicts(interleaved)[:safe_limit]

    return {
        "query": clean_query,
        "region": safe_region,
        "tracks": deduped,
        "sources": sources_used,
        "total": len(deduped),
    }


def build_multi_facet_search_queries(
    query: str = "",
    *,
    facets: Optional[Dict[str, Any]] = None,
    mood: Optional[str] = None,
    situation: Optional[str] = None,
    instruments: Sequence[str] = (),
    language: Optional[str] = None,
    era: Optional[str] = None,
    seed_artists: Sequence[str] = (),
    tempo_preference: Optional[str] = None,
    energy_preference: Optional[str] = None,
    vocal_preference: Optional[str] = None,
    max_queries: int = 4,
) -> List[str]:
    """
    Deterministically build a bounded, deduplicated list of provider search
    queries from multi-facet natural-language constraints (mood, situation,
    instruments, language, era, seed_artists, tempo/energy, vocal preference).
    """
    f_map = dict(facets or {})
    eff_mood = str(mood or f_map.get("mood") or "").strip()
    eff_situation = str(situation or f_map.get("situation") or "").replace("_", " ").strip()
    eff_instruments = [
        str(i).strip() for i in (instruments or f_map.get("instruments") or ()) if str(i).strip()
    ]
    eff_language = str(language or f_map.get("language") or "").strip()
    eff_era = str(era or f_map.get("era") or "").strip()
    eff_artists = [
        str(a).strip() for a in (seed_artists or f_map.get("seed_artists") or ()) if str(a).strip()
    ]
    eff_tempo = str(tempo_preference or f_map.get("tempo_preference") or "").strip()
    eff_energy = str(energy_preference or f_map.get("energy_preference") or "").strip()
    eff_vocal = str(vocal_preference or f_map.get("vocal_preference") or "").strip().lower()

    cap = max(1, min(8, int(max_queries or 4)))
    candidates: List[str] = []

    def _join(parts: Sequence[str]) -> str:
        return _WHITESPACE_RE.sub(" ", " ".join(p for p in parts if p)).strip()

    vocal_suffix = "instrumental" if eff_vocal == "instrumental" else "songs"

    # 1. Core multi-facet query (language + era + mood + instruments + vocal_suffix)
    core_parts = [
        eff_mood,
        eff_era,
        eff_language if eff_language.lower() != "instrumental" else "",
        eff_instruments[0] if eff_instruments else "",
        vocal_suffix,
    ]
    core_q = _join(core_parts)
    if core_q and core_q.lower() != vocal_suffix:
        candidates.append(core_q)

    # 2. Seed-artist anchored query
    if eff_artists:
        art_q = _join([
            eff_artists[0],
            eff_mood,
            eff_language if eff_language.lower() != "instrumental" else "",
            eff_instruments[0] if eff_instruments else "",
            vocal_suffix,
        ])
        if art_q:
            candidates.append(art_q)

    # 3. Situation / tempo / instruments query
    if eff_situation or len(eff_instruments) > 1 or eff_tempo or eff_energy:
        tempo_word = f"{eff_tempo} tempo" if eff_tempo in {"slow", "fast"} else ""
        energy_word = "chill" if eff_energy == "low" else ("energetic" if eff_energy == "high" else "")
        sit_q = _join([
            eff_language if eff_language.lower() != "instrumental" else "",
            " ".join(eff_instruments[:2]),
            eff_situation,
            tempo_word or energy_word,
            vocal_suffix,
        ])
        if sit_q and sit_q.lower() != vocal_suffix:
            candidates.append(sit_q)

    # 4. Raw/sanitized query fallback
    clean_raw = _WHITESPACE_RE.sub(" ", str(query or "").strip())
    if clean_raw:
        candidates.append(clean_raw)

    deduped: List[str] = []
    seen: set[str] = set()
    for q in candidates:
        norm = q.lower()
        if norm and norm not in seen:
            seen.add(norm)
            deduped.append(q)
        if len(deduped) >= cap:
            break
    return deduped
