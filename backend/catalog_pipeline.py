"""
catalog_pipeline.py — Pluggable Catalog Ingestion, Licensing Gate & Provenance Pipeline (M8 + M9).

Provides:
- `CatalogSourceAdapter` (ABC)
- `JsonCatalogAdapter` (local JSON file or in-memory list)
- `MusicBrainzCC0ContractAdapter` (strictly CC0 core metadata contract; ZERO scraping,
  ZERO network calls)
- `InternetArchiveCatalogAdapter` (official `archive.org/advancedsearch.php` &
  `/metadata/{identifier}` API with strict CC0 / Public Domain Mark 1.0 / CC BY 3.0 /
  CC BY 4.0 filtering, cover-song exclusion, retry/backoff on 429/5xx)
- `JamendoCatalogAdapter` (official `api.jamendo.com/v3.0/tracks/` reading
  `JAMENDO_CLIENT_ID`, pagination, Error Code 6/11 rate-limit backoff, strict
  license gate noting Jamendo free tier = NC unless explicit commercial override)
- `MusicBrainzEnrichmentAdapter` (official `musicbrainz.org/ws/2/recording` with
  mandatory `User-Agent`, `<= 1.0 req/sec` throttle `min_interval_sec=1.1`, strictly
  CC0 `metadata_only` enrichment — NEVER elevates metadata to playable audio)
- `FreeMusicArchiveStatusAdapter` (documents legacy FMA API deprecation & mixed
  CC-NC/ND terms; returns `[]` with `deprecated_api_unavailable` unless a pre-vetted
  local export path with explicit CC0/CC-BY verification is provided)
- `CatalogIngestionPipeline` with sequential stages, 6 M9 availability states,
  cross-provider deduplication (`track_id`, normalized `(artist, title)`, `mbid`,
  `isrc`) preserving `secondary_sources` provenance, per-adapter failure isolation,
  and incremental sync checkpoints (`last_synced_at`, content hash).
"""

from __future__ import annotations

import copy
import hashlib
import ipaddress
import json
import math
import os
import re
import socket
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import quote, unquote, urljoin, urlsplit

import httpx

from audit_catalog_truth import CLIPS_DIR, inspect_audio_asset
from independent_catalog import CANONICAL_DIMENSIONS

PIPELINE_VERSION = "2.0.0"

AVAILABILITY_STATES: Tuple[str, ...] = (
    "verified_playable",
    "verified_preview_only",
    "metadata_only",
    "temporarily_unavailable",
    "rights_unverified",
    "quarantined",
)

PLAYABLE_AVAILABILITY_STATES: Tuple[str, ...] = (
    "verified_playable",
    "verified_preview_only",
)

REQUIRED_INGEST_FIELDS: Tuple[str, ...] = (
    "track_id",
    "artist_name",
    "track_name",
    "region",
    "genre",
    "language",
)

BLOCKED_LICENSE_SUBSTRINGS: Tuple[str, ...] = (
    "-nc",
    "-nd",
    "by-nc",
    "by-nd",
    "cc by nc",
    "cc by nd",
    "noncommercial",
    "non-commercial",
    "non commercial",
    "noderivatives",
    "no-derivatives",
    "no derivatives",
    "spotify",
)

UNVERIFIED_LICENSE_TOKENS: Tuple[str, ...] = (
    "unverified",
    "rights_unverified",
    "rights unverified",
    "unknown",
    "all rights reserved",
    "all-rights-reserved",
    "proprietary",
    "copyrighted",
    "pending",
    "tbd",
)

_SECRET_QUERY_RE = re.compile(
    r"(?i)\b(client_id|client_secret|api_key|apikey|access_token|refresh_token|token|secret|password|auth|key)=([^&\s'\"\)]+)"
)
_NC_WORD_RE = re.compile(r"\bnc\b", re.IGNORECASE)
_ND_WORD_RE = re.compile(r"\bnd\b", re.IGNORECASE)

BACKEND_DIR = Path(__file__).resolve().parent
ALLOWED_LOCAL_AUDIO_ROOTS: Tuple[Path, ...] = (
    CLIPS_DIR,
    BACKEND_DIR / "data" / "assessment_audio",
    BACKEND_DIR / "data" / "real_assessment_audio",
    BACKEND_DIR / "data" / "real_catalog_previews",
)

BLOCKED_PROVENANCE_SUBSTRINGS: Tuple[str, ...] = (
    "spotify",
)

COVER_DETECTION_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bcover\s+(?:of|version|song)\b", re.IGNORECASE),
    re.compile(r"[\(\[]\s*cover\s*[\)\]]", re.IGNORECASE),
    re.compile(r"\btribute\s+to\b", re.IGNORECASE),
    re.compile(r"\bkaraoke\b", re.IGNORECASE),
    re.compile(r"\bbacking\s+track\b", re.IGNORECASE),
    re.compile(r"\bin\s+the\s+style\s+of\b", re.IGNORECASE),
)

AUDIO_FORMAT_PRIORITY: Tuple[str, ...] = (
    ".mp3",
    ".ogg",
    ".oga",
    ".m4a",
    ".opus",
    ".flac",
    ".wav",
    ".aac",
)

NON_AUDIO_SUFFIXES: Tuple[str, ...] = (
    ".xml",
    ".sqlite",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".torrent",
    ".txt",
    ".pdf",
    ".m3u",
    ".afpk",
    ".json",
    ".md5",
    ".sha1",
)

MUSICBRAINZ_CC0_ALLOWED_CORE_FIELDS: Set[str] = {
    "mbid",
    "recording_id",
    "isrc",
    "title",
    "artist_credit",
    "artist_name",
    "release_title",
    "album",
    "length_ms",
    "duration_sec",
    "region",
    "genre",
    "subgenre",
    "language",
    "mood_tags",
    "tempo_bpm",
    "popularity",
    "novelty_score",
    "preview_url",
    "license",
    "usage_rights",
    "dimensions",
    "source_url",
}


def _clamp01(value: float) -> float:
    return round(max(0.0, min(1.0, float(value))), 3)


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip().lower())


def _slugify(value: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug[:max_len] or "item"


def _parse_duration_sec(raw_length: Any) -> Optional[float]:
    if raw_length is None or raw_length == "":
        return None
    if isinstance(raw_length, (int, float)) and not isinstance(raw_length, bool):
        val = float(raw_length)
        return round(val, 2) if math.isfinite(val) and val > 0 else None
    text = str(raw_length).strip()
    if not text:
        return None
    if ":" in text:
        parts = text.split(":")
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        if len(nums) == 2:
            total = nums[0] * 60.0 + nums[1]
        elif len(nums) == 3:
            total = nums[0] * 3600.0 + nums[1] * 60.0 + nums[2]
        else:
            return None
        return round(total, 2) if total > 0 else None
    try:
        val = float(text)
    except ValueError:
        return None
    return round(val, 2) if math.isfinite(val) and val > 0 else None


def sanitize_url_secrets(text: str, extra_secrets: Sequence[str] = ()) -> str:
    """Redact sensitive query parameters (client_id, api_key, token, etc.) and explicit secrets."""
    out = _SECRET_QUERY_RE.sub(r"\1=[REDACTED]", str(text))
    for secret in extra_secrets:
        s = str(secret or "").strip()
        if s:
            out = out.replace(s, "[REDACTED]")
    return out


def _is_disallowed_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    return bool(
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    )


def validate_remote_url(
    url: str,
    *,
    resolve_dns: bool = True,
    dns_resolver: Optional[Callable[[str], Sequence[str]]] = None,
) -> Tuple[bool, str]:
    """
    Validate a remote HTTP/HTTPS URL against SSRF targets.

    Blocks non-HTTP(S) schemes, localhost/internal domains, loopback, RFC1918
    private networks, link-local / cloud metadata (169.254.0.0/16, fe80::/10),
    multicast, reserved, and unspecified IPs.
    """
    raw = str(url or "").strip()
    if not raw:
        return False, "empty_url"
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return False, "malformed_url"

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        return False, f"disallowed_scheme:{scheme or 'none'}"

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return False, "missing_hostname"

    if host in {"localhost", "localhost.localdomain", "metadata.google.internal"} or host.endswith(
        (".localhost", ".local", ".internal")
    ):
        return False, f"blocked_internal_host:{host}"

    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if _is_disallowed_ip(ip_obj):
            return False, f"blocked_ip:{ip_obj}"
        return True, "ok"

    if resolve_dns:
        try:
            if dns_resolver is not None:
                resolved_ips = list(dns_resolver(host))
            else:
                infos = socket.getaddrinfo(host, parsed.port or (443 if scheme == "https" else 80), type=socket.SOCK_STREAM)
                resolved_ips = [info[4][0] for info in infos if info and info[4]]
        except OSError as exc:
            return False, f"dns_resolution_failed:{type(exc).__name__}"

        if not resolved_ips:
            return False, "dns_no_records"
        for ip_str in resolved_ips:
            try:
                resolved_ip = ipaddress.ip_address(ip_str.split("%", 1)[0])
            except ValueError:
                return False, f"invalid_resolved_ip:{ip_str}"
            if _is_disallowed_ip(resolved_ip):
                return False, f"blocked_resolved_ip:{resolved_ip}"

    return True, "ok"


def detect_blocked_license_tokens(text: str) -> List[str]:
    """Detect -NC/-ND/Spotify/non-commercial/no-derivatives tokens across hyphenated or spaced forms."""
    raw_lower = str(text or "").lower()
    norm = re.sub(r"[-_/.,:;()+]+", " ", raw_lower)
    norm = re.sub(r"\s+", " ", norm).strip()
    hits: List[str] = []

    for tok in BLOCKED_LICENSE_SUBSTRINGS:
        if tok in raw_lower or tok in norm:
            hits.append(tok)

    if _NC_WORD_RE.search(norm) and "-nc" not in hits and "cc by nc" not in hits:
        hits.append("nc")
    if _ND_WORD_RE.search(norm) and "-nd" not in hits and "cc by nd" not in hits:
        hits.append("nd")
    return list(dict.fromkeys(hits))


def detect_unverified_license_tokens(text: str) -> List[str]:
    raw_lower = str(text or "").lower()
    norm = re.sub(r"[-_/.,:;()+]+", " ", raw_lower)
    norm = re.sub(r"\s+", " ", norm).strip()
    hits: List[str] = []
    for tok in UNVERIFIED_LICENSE_TOKENS:
        if tok in raw_lower or tok in norm:
            hits.append(tok)
    return list(dict.fromkeys(hits))


def normalize_license_id(raw_license: str, raw_url: str = "") -> Optional[str]:
    """
    Normalize a permissive license string or URL into a canonical SonicDNA license ID.

    Only returns a verified permissive commercial-safe ID for:
    - CC0 / CC0-1.0
    - Public Domain Mark 1.0 (PDM-1.0)
    - CC BY 2.0 / 2.5 / 3.0 / 4.0 (and CC BY-SA 3.0 / 4.0) without NC/ND
    - Explicit SonicDNA Original / Jamendo Commercial Override

    Returns None if missing, blocked (-NC/-ND/Spotify), or unverified.
    """
    combined = f"{raw_license} {raw_url}".strip().lower()
    if not combined:
        return None
    if detect_blocked_license_tokens(combined):
        return None
    if detect_unverified_license_tokens(combined):
        return None

    norm = re.sub(r"[-_/.,:;()+]+", " ", combined)
    norm = re.sub(r"\s+", " ", norm).strip()

    if "publicdomain/zero" in combined or "cc0" in norm:
        return "CC0-1.0"
    if "publicdomain/mark" in combined or "public domain mark" in norm or "pdm 1 0" in norm or "pdm 1.0" in combined:
        return "PDM-1.0"
    if "public domain" in norm or "publicdomain" in norm:
        return "PDM-1.0"
    if "licenses/by-sa/4.0" in combined or "cc by sa 4 0" in norm:
        return "CC-BY-SA-4.0"
    if "licenses/by-sa/3.0" in combined or "cc by sa 3 0" in norm:
        return "CC-BY-SA-3.0"
    if "licenses/by/4.0" in combined or "cc by 4 0" in norm:
        return "CC-BY-4.0"
    if "licenses/by/3.0" in combined or "cc by 3 0" in norm:
        return "CC-BY-3.0"
    if "licenses/by/2.5" in combined or "cc by 2 5" in norm:
        return "CC-BY-2.5"
    if "licenses/by/2.0" in combined or "cc by 2 0" in norm:
        return "CC-BY-2.0"
    if "cc by" in norm:
        return "CC-BY"
    if "sonicdna original" in norm:
        return "CC0-1.0"
    if "jamendo commercial" in norm:
        return "JAMENDO-COMMERCIAL"
    return None


def is_cover_song_metadata(*fields: Any) -> bool:
    """Return True if metadata fields clearly indicate a cover song, karaoke, or tribute."""
    for field_val in fields:
        if field_val is None:
            continue
        if isinstance(field_val, (list, tuple)):
            text = " ".join(str(x) for x in field_val)
        else:
            text = str(field_val)
        if not text.strip():
            continue
        for pat in COVER_DETECTION_PATTERNS:
            if pat.search(text):
                return True
    return False


def derive_16d_dimensions_from_metadata(
    *,
    genre: str = "",
    tags: Sequence[str] = (),
    tempo_bpm: Optional[float] = None,
    duration_sec: Optional[float] = None,
    language: str = "Unknown",
    region: str = "global_english",
    description: str = "",
) -> Dict[str, float]:
    """
    Deterministically derive a bounded [0.0, 1.0] 16-dimension profile from track metadata.

    Marked separately (`dimensions_source='metadata_heuristic_v1'`) so downstream audits
    never confuse metadata heuristics with audio DSP feature extraction.
    """
    blob = " ".join([genre, *tags, description]).lower()
    is_electronic = any(k in blob for k in ("electronic", "synth", "techno", "house", "edm", "ambient", "drone", "idm"))
    is_acoustic = any(k in blob for k in ("acoustic", "folk", "classical", "piano", "guitar", "jazz", "blues", "strings", "chamber"))
    is_instrumental = (
        language.lower() == "instrumental"
        or any(k in blob for k in ("instrumental", "solo", "orchestral", "ambient", "drone", "soundtrack"))
    )
    is_high_energy = any(k in blob for k in ("rock", "metal", "punk", "techno", "edm", "dance", "upbeat", "funk", "energetic"))
    is_calm = any(k in blob for k in ("calm", "ambient", "sleep", "meditative", "drone", "lullaby", "soft", "chill"))
    is_dark = any(k in blob for k in ("dark", "melanchol", "sad", "minor", "doom", "noir"))
    is_bright = any(k in blob for k in ("happy", "bright", "euphoric", "joy", "upbeat", "funk", "sunny"))
    is_complex = any(k in blob for k in ("jazz", "prog", "experimental", "avant", "polyrhythm", "classical", "baroque", "fusion"))

    bpm = float(tempo_bpm) if tempo_bpm and tempo_bpm > 0 else (124.0 if is_high_energy else (78.0 if is_calm else 104.0))
    tempo_pref = _clamp01((bpm - 60.0) / 115.0)
    ave = 0.82 if (is_electronic and not is_acoustic) else (0.18 if (is_acoustic and not is_electronic) else 0.45)
    energy = 0.78 if is_high_energy else (0.28 if is_calm else 0.52)
    valence = 0.74 if is_bright else (0.30 if is_dark else 0.52)
    vocal_vi = 0.12 if is_instrumental else 0.68
    rhythmic = 0.74 if (is_complex or is_high_energy) else (0.28 if is_calm else 0.48)
    melodic = 0.75 if is_complex else (0.35 if is_calm else 0.54)
    density = 0.72 if is_high_energy else (0.30 if is_calm else 0.50)
    atmo = 0.78 if (is_calm or "reverb" in blob or "ambient" in blob) else 0.42
    novelty = 0.76 if ("experimental" in blob or "avant" in blob or "noise" in blob) else 0.48
    cultural = 0.45 if region == "global_english" else 0.74
    lang_pref = 0.25 if is_instrumental else (0.40 if language.lower() == "english" else 0.82)
    lyrical = _clamp01(vocal_vi * 0.85 + (0.05 if not is_instrumental else -0.10))
    instrumentation = _clamp01(0.45 * melodic + 0.35 * density + 0.20 * (1.0 - ave * 0.25))
    timbre = _clamp01(0.55 * ave + 0.25 * energy + 0.20 * (1.0 - atmo))
    familiarity = _clamp01(1.0 - novelty * 0.65)
    if duration_sec and duration_sec > 420:
        atmo = _clamp01(atmo + 0.10)

    return {
        "energy": _clamp01(energy),
        "emotional_valence": _clamp01(valence),
        "acoustic_vs_electronic": _clamp01(ave),
        "vocal_vs_instrumental": _clamp01(vocal_vi),
        "rhythmic_complexity": _clamp01(rhythmic),
        "melodic_complexity": _clamp01(melodic),
        "instrumentation": instrumentation,
        "timbre": timbre,
        "production_density": _clamp01(density),
        "tempo_preference": tempo_pref,
        "lyrical_importance": lyrical,
        "familiarity_preference": familiarity,
        "cultural_openness": _clamp01(cultural),
        "language_preference": _clamp01(lang_pref),
        "novelty_tolerance": _clamp01(novelty),
        "atmospheric_preference": _clamp01(atmo),
    }


def _infer_language_and_region(raw_lang: Any, tags: Sequence[str] = (), country: Any = None) -> Tuple[str, str]:
    lang_str = str(raw_lang or "").strip()
    tag_blob = " ".join(tags).lower()
    if not lang_str:
        if "instrumental" in tag_blob or "ambient" in tag_blob:
            lang_str = "Instrumental"
        else:
            lang_str = "English"
    elif lang_str.lower() in {"eng", "en", "en-us", "en-gb"}:
        lang_str = "English"
    elif lang_str.lower() in {"jpn", "ja"}:
        lang_str = "Japanese"
    elif lang_str.lower() in {"kor", "ko"}:
        lang_str = "Korean"
    elif lang_str.lower() in {"spa", "es"}:
        lang_str = "Spanish"
    elif lang_str.lower() in {"fra", "fre", "fr"}:
        lang_str = "French"
    elif lang_str.lower() in {"por", "pt"}:
        lang_str = "Portuguese"
    elif lang_str.lower() in {"zxx", "none", "no linguistic content"}:
        lang_str = "Instrumental"

    c_str = str(country or "").strip().upper()
    region_map = {
        "JP": "japan",
        "KR": "korea",
        "FR": "france",
        "BR": "brazil",
        "GB": "uk",
        "UK": "uk",
        "SE": "nordic",
        "NO": "nordic",
        "DK": "nordic",
        "FI": "nordic",
        "IS": "nordic",
        "IN": "south_asia",
        "NG": "west_africa",
        "GH": "west_africa",
        "MX": "latin_america",
        "AR": "latin_america",
        "CO": "latin_america",
        "ES": "latin_america",
    }
    region = region_map.get(c_str, "global_english")
    if region == "global_english":
        if "jazz" in tag_blob or "blues" in tag_blob:
            region = "classic_jazz_blues"
        elif "techno" in tag_blob or "electronic" in tag_blob or "idm" in tag_blob:
            region = "electronic_underground"
    return lang_str, region


def _http_request_with_retries(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    max_retries: int = 3,
    backoff_base_sec: float = 0.5,
    max_redirects: int = 3,
    sleep_fn: Callable[[float], None] = time.sleep,
    secret_values: Sequence[str] = (),
) -> httpx.Response:
    last_exc: Optional[Exception] = None
    current_url = url
    current_params = params

    for attempt in range(max_retries + 1):
        ok_url, url_reason = validate_remote_url(current_url, resolve_dns=False)
        if not ok_url:
            raise ValueError(f"Blocked unsafe URL ({url_reason}): {sanitize_url_secrets(current_url, secret_values)}")

        try:
            resp = client.request(method, current_url, params=current_params, headers=headers)
            for _ in range(max_redirects):
                if resp.status_code not in {301, 302, 303, 307, 308}:
                    break
                location = resp.headers.get("Location")
                if not location:
                    break
                next_url = urljoin(current_url, location)
                ok_redir, redir_reason = validate_remote_url(next_url, resolve_dns=False)
                if not ok_redir:
                    raise ValueError(f"Blocked unsafe redirect ({redir_reason}): {sanitize_url_secrets(next_url, secret_values)}")
                current_url = next_url
                current_params = None
                resp = client.request(method, current_url, headers=headers)
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt >= max_retries:
                raise RuntimeError(sanitize_url_secrets(f"{type(exc).__name__}: {exc}", secret_values)) from None
            sleep_fn(backoff_base_sec * (2 ** attempt))
            continue

        if resp.status_code == 429 or 500 <= resp.status_code < 600:
            if attempt >= max_retries:
                try:
                    resp.raise_for_status()
                except httpx.HTTPError as exc:
                    raise RuntimeError(sanitize_url_secrets(f"{type(exc).__name__}: {exc}", secret_values)) from None
            retry_after = resp.headers.get("Retry-After")
            delay = backoff_base_sec * (2 ** attempt)
            if retry_after:
                try:
                    delay = max(delay, min(float(retry_after), 10.0))
                except ValueError:
                    pass
            sleep_fn(delay)
            continue

        try:
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(sanitize_url_secrets(f"{type(exc).__name__}: {exc}", secret_values)) from None
        return resp
    assert last_exc is not None
    raise RuntimeError(sanitize_url_secrets(f"{type(last_exc).__name__}: {last_exc}", secret_values))


@dataclass
class QuarantinedRecord:
    stage: str
    reasons: List[str]
    track_id: Optional[str]
    source_name: str
    record: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "reasons": list(self.reasons),
            "track_id": self.track_id,
            "source_name": self.source_name,
            "record": self.record,
        }


@dataclass
class PipelineResult:
    pipeline_version: str
    catalog_version: str
    source_name: str
    ingested_at_utc: str
    accepted_records: List[Dict[str, Any]] = field(default_factory=list)
    quarantined_records: List[QuarantinedRecord] = field(default_factory=list)
    stage_counts: Dict[str, int] = field(default_factory=dict)
    source_statuses: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    availability_counts: Dict[str, int] = field(default_factory=dict)
    incremental_stats: Dict[str, int] = field(default_factory=dict)
    checkpoint: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pipeline_version": self.pipeline_version,
            "catalog_version": self.catalog_version,
            "source_name": self.source_name,
            "ingested_at_utc": self.ingested_at_utc,
            "accepted_count": len(self.accepted_records),
            "quarantined_count": len(self.quarantined_records),
            "stage_counts": dict(self.stage_counts),
            "availability_counts": dict(self.availability_counts),
            "source_statuses": copy.deepcopy(self.source_statuses),
            "incremental_stats": dict(self.incremental_stats),
            "checkpoint": copy.deepcopy(self.checkpoint),
            "accepted_records": self.accepted_records,
            "quarantined_records": [q.to_dict() for q in self.quarantined_records],
        }


# Preserve M8/M9 contract alias so both PipelineResult and PipelineReport resolve cleanly.
PipelineReport = PipelineResult


class CatalogSourceAdapter(ABC):
    """Abstract adapter interface for pluggable catalog sources."""

    source_name: str = "base_adapter"
    adapter_version: str = "1.0.0"

    def __init__(self) -> None:
        self.last_status: Dict[str, Any] = {"status": "initialized", "source_id": self.source_name}

    @abstractmethod
    def fetch_records(self) -> List[Dict[str, Any]]:
        """Return raw catalog records from this source."""


class JsonCatalogAdapter(CatalogSourceAdapter):
    """Loads catalog records from a local JSON file or in-memory record list."""

    adapter_version = "1.0.0"

    def __init__(
        self,
        *,
        records: Optional[Sequence[Dict[str, Any]]] = None,
        json_path: Optional[Path] = None,
        source_name: str = "json_catalog_adapter",
    ) -> None:
        super().__init__()
        if records is None and json_path is None:
            raise ValueError("Provide either `records` or `json_path`.")
        self._records = [copy.deepcopy(r) for r in records] if records is not None else None
        self._json_path = Path(json_path) if json_path is not None else None
        self.source_name = source_name
        self.last_status = {"status": "ready", "source_id": source_name}

    def fetch_records(self) -> List[Dict[str, Any]]:
        if self._records is not None:
            out = [copy.deepcopy(r) for r in self._records]
            self.last_status = {"status": "ok", "source_id": self.source_name, "fetched_count": len(out)}
            return out
        assert self._json_path is not None
        payload = json.loads(self._json_path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            out = payload
        elif isinstance(payload, dict) and isinstance(payload.get("tracks"), list):
            out = payload["tracks"]
        else:
            raise ValueError(f"Unsupported JSON catalog format in {self._json_path}")
        self.last_status = {"status": "ok", "source_id": self.source_name, "fetched_count": len(out)}
        return out


class MusicBrainzCC0ContractAdapter(CatalogSourceAdapter):
    """
    Contract-only adapter for MusicBrainz Core Data dumps licensed under CC0-1.0.

    STRICT POLICY:
    - Zero web scraping, zero automated HTTP requests.
    - Accepts only pre-obtained core metadata dictionaries conforming to CC0-1.0.
    - Strips non-contract fields and normalizes recording metadata into SonicDNA schema.
    """

    source_name = "musicbrainz_cc0_core"
    adapter_version = "1.0.0"
    scraping_enabled = False
    network_access_allowed = False

    def __init__(
        self,
        core_records: Sequence[Dict[str, Any]],
        *,
        dump_version: str = "cc0-core-contract-v1",
    ) -> None:
        super().__init__()
        self._core_records = [copy.deepcopy(r) for r in core_records]
        self.dump_version = dump_version
        self.last_status = {"status": "ready", "source_id": self.source_name}

    def fetch_records(self) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        for raw in self._core_records:
            filtered = {k: v for k, v in raw.items() if k in MUSICBRAINZ_CC0_ALLOWED_CORE_FIELDS}
            rec_id = filtered.get("recording_id") or filtered.get("mbid")
            duration_sec = filtered.get("duration_sec")
            if duration_sec is None and filtered.get("length_ms") is not None:
                duration_sec = round(float(filtered["length_ms"]) / 1000.0, 2)

            license_val = filtered.get("license") or filtered.get("usage_rights") or ""
            artist_name = filtered.get("artist_name") or filtered.get("artist_credit") or ""
            track_name = filtered.get("title") or ""
            normalized.append({
                "track_id": f"mb_{rec_id}" if rec_id else "",
                "mbid": filtered.get("mbid") or (str(rec_id) if rec_id else ""),
                "isrc": filtered.get("isrc") or "",
                "artist_name": artist_name,
                "track_name": track_name,
                "album": filtered.get("album") or filtered.get("release_title") or "Unknown Release",
                "region": filtered.get("region") or "",
                "genre": filtered.get("genre") or "",
                "subgenre": filtered.get("subgenre") or filtered.get("genre") or "",
                "language": filtered.get("language") or "",
                "mood_tags": filtered.get("mood_tags") or [],
                "duration_sec": duration_sec,
                "tempo_bpm": filtered.get("tempo_bpm"),
                "popularity": filtered.get("popularity"),
                "novelty_score": filtered.get("novelty_score"),
                "preview_url": filtered.get("preview_url") or "",
                "source_id": self.source_name,
                "source_url": filtered.get("source_url") or (f"https://musicbrainz.org/recording/{rec_id}" if rec_id else ""),
                "provenance": f"{self.source_name}:{self.dump_version}",
                "usage_rights": license_val,
                "license": license_val,
                "license_id": normalize_license_id(str(license_val)) or "",
                "attribution": f"{artist_name} - {track_name} ({license_val}, MusicBrainz CC0)".strip(),
                "dimensions": filtered.get("dimensions"),
            })
        self.last_status = {"status": "ok", "source_id": self.source_name, "fetched_count": len(normalized)}
        return normalized


class InternetArchiveCatalogAdapter(CatalogSourceAdapter):
    """
    Official Internet Archive API adapter (`/advancedsearch.php` + `/metadata/{id}`).

    Enforces strict CC0 / Public Domain Mark 1.0 / CC BY 3.0 / CC BY 4.0 license
    filtering, rejects `-NC`/`-ND`/`spotify` and detectable cover songs, and extracts
    real downloadable audio file URLs (`https://archive.org/download/{id}/{file}`).
    """

    source_name = "internet_archive"
    adapter_version = "1.0.0"
    SEARCH_URL = "https://archive.org/advancedsearch.php"
    METADATA_URL_TEMPLATE = "https://archive.org/metadata/{identifier}"
    DOWNLOAD_URL_TEMPLATE = "https://archive.org/download/{identifier}/{filename}"
    DEFAULT_QUERY = (
        "mediatype:audio AND (subject:music OR collection:netlabels OR collection:audio_music) "
        "AND -subject:podcast AND ("
        'licenseurl:"http://creativecommons.org/publicdomain/zero/1.0/" OR '
        'licenseurl:"https://creativecommons.org/publicdomain/zero/1.0/" OR '
        'licenseurl:"http://creativecommons.org/publicdomain/mark/1.0/" OR '
        'licenseurl:"https://creativecommons.org/publicdomain/mark/1.0/" OR '
        'licenseurl:"http://creativecommons.org/licenses/by/4.0/" OR '
        'licenseurl:"https://creativecommons.org/licenses/by/4.0/" OR '
        'licenseurl:"http://creativecommons.org/licenses/by/3.0/" OR '
        'licenseurl:"https://creativecommons.org/licenses/by/3.0/"'
        ")"
    )

    def __init__(
        self,
        *,
        queries: Optional[Sequence[str]] = None,
        query: Optional[str] = None,
        identifiers: Optional[Sequence[str]] = None,
        limit: int = 20,
        max_pages_per_query: int = 10,
        rows_per_page: Optional[int] = None,
        timeout_sec: float = 15.0,
        max_retries: int = 3,
        backoff_base_sec: float = 0.5,
        user_agent: str = "SonicDNA-CatalogIngest/2.0 (legal-open-audio-client)",
        http_client: Optional[httpx.Client] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__()
        if queries is not None:
            self.queries = [q for q in queries if q and q.strip()]
        elif query is not None:
            self.queries = [query]
        elif identifiers is not None:
            self.queries = []
        else:
            self.queries = [self.DEFAULT_QUERY]
        self.identifiers = [str(i).strip() for i in (identifiers or []) if str(i).strip()]
        self.limit = max(1, int(limit))
        self.max_pages_per_query = max(1, int(max_pages_per_query))
        self.rows_per_page = (
            max(1, min(100, int(rows_per_page)))
            if rows_per_page is not None
            else None
        )
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries
        self.backoff_base_sec = backoff_base_sec
        self.user_agent = user_agent
        self._http_client = http_client
        self._sleep_fn = sleep_fn
        self.last_status = {"status": "ready", "source_id": self.source_name}

    def _select_audio_files(self, files: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Group audio files by stem and pick the best non-empty playable derivative per stem."""
        by_stem: Dict[str, Tuple[int, Dict[str, Any], str]] = {}
        for fobj in files:
            if not isinstance(fobj, dict):
                continue
            name = str(fobj.get("name") or "").strip()
            if not name:
                continue
            lower_name = name.lower()
            if lower_name.endswith(NON_AUDIO_SUFFIXES):
                continue
            ext = Path(lower_name).suffix
            if ext not in AUDIO_FORMAT_PRIORITY:
                continue
            try:
                size_bytes = int(fobj.get("size") or 0)
            except (TypeError, ValueError):
                size_bytes = 0
            if size_bytes <= 0:
                continue
            stem = str(Path(lower_name).with_suffix(""))
            prio = AUDIO_FORMAT_PRIORITY.index(ext)
            if stem not in by_stem or prio < by_stem[stem][0]:
                by_stem[stem] = (prio, fobj, ext.lstrip("."))
        return [{"file": v[1], "format": v[2], "stem": k} for k, v in by_stem.items()]

    def _fetch_item_records(
        self,
        client: httpx.Client,
        identifier: str,
        doc: Dict[str, Any],
        seen_identifiers: Set[str],
        skipped_counts: Dict[str, int],
        remaining_limit: int,
    ) -> List[Dict[str, Any]]:
        """Fetch and normalize all compliant audio tracks for a single Internet Archive identifier."""
        if not identifier or identifier in seen_identifiers or remaining_limit <= 0:
            return []
        seen_identifiers.add(identifier)

        try:
            meta_resp = _http_request_with_retries(
                client,
                "GET",
                self.METADATA_URL_TEMPLATE.format(identifier=quote(identifier, safe="")),
                headers={"User-Agent": self.user_agent},
                max_retries=self.max_retries,
                backoff_base_sec=self.backoff_base_sec,
                sleep_fn=self._sleep_fn,
            )
            meta_payload = meta_resp.json()
        except Exception:
            skipped_counts["metadata_fetch_error"] += 1
            return []

        meta = meta_payload.get("metadata") or {}
        files = meta_payload.get("files") or []

        raw_license = meta.get("license") or doc.get("license") or ""
        if isinstance(raw_license, list):
            raw_license = raw_license[0] if raw_license else ""
        raw_license_url = meta.get("licenseurl") or doc.get("licenseurl") or ""
        if isinstance(raw_license_url, list):
            raw_license_url = raw_license_url[0] if raw_license_url else ""

        license_id = normalize_license_id(str(raw_license), str(raw_license_url))
        if license_id not in {"CC0-1.0", "PDM-1.0", "CC-BY-3.0", "CC-BY-4.0"}:
            skipped_counts["bad_or_unverified_license"] += 1
            return []

        item_title = meta.get("title") or doc.get("title") or identifier
        if isinstance(item_title, list):
            item_title = item_title[0] if item_title else identifier
        item_creator = meta.get("creator") or doc.get("creator") or "Internet Archive Contributor"
        if isinstance(item_creator, list):
            item_creator = ", ".join(str(x) for x in item_creator if x)
        item_desc = meta.get("description") or doc.get("description") or ""
        if isinstance(item_desc, list):
            item_desc = " ".join(str(x) for x in item_desc)
        raw_subject = meta.get("subject") or doc.get("subject") or []
        if isinstance(raw_subject, str):
            tags = [s.strip() for s in re.split(r"[;,]", raw_subject) if s.strip()]
        elif isinstance(raw_subject, list):
            tags = [str(s).strip() for s in raw_subject if str(s).strip()]
        else:
            tags = []

        if is_cover_song_metadata(item_title, item_desc, tags, item_creator):
            skipped_counts["cover_song_filtered"] += 1
            return []

        selected_files = self._select_audio_files(files)
        if not selected_files:
            skipped_counts["no_playable_audio_files"] += 1
            return []

        raw_lang = meta.get("language") or doc.get("language") or ""
        if isinstance(raw_lang, list):
            raw_lang = raw_lang[0] if raw_lang else ""
        language, region = _infer_language_and_region(raw_lang, tags)
        genre = tags[0].lower() if tags else "eclectic"

        item_records: List[Dict[str, Any]] = []
        for entry in selected_files:
            if len(item_records) >= remaining_limit:
                break
            fobj = entry["file"]
            filename = str(fobj["name"])
            file_title = str(fobj.get("title") or "").strip() or (
                str(item_title) if len(selected_files) == 1 else Path(filename).stem.replace("_", " ")
            )
            if is_cover_song_metadata(file_title):
                skipped_counts["cover_song_filtered"] += 1
                continue

            artist_name = str(fobj.get("creator") or item_creator).strip() or "Unknown Artist"
            duration_sec = _parse_duration_sec(fobj.get("length"))
            size_bytes = int(fobj.get("size") or 0)
            encoded_file = quote(filename.lstrip("/"), safe="/")
            audio_url = self.DOWNLOAD_URL_TEMPLATE.format(
                identifier=quote(identifier, safe=""),
                filename=encoded_file,
            )
            stem_slug = _slugify(entry["stem"])
            track_id = (
                f"ia_{_slugify(identifier, 40)}"
                if len(selected_files) == 1
                else f"ia_{_slugify(identifier, 32)}_{stem_slug}"
            )
            canonical_license_url = str(raw_license_url or "").strip() or {
                "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
                "PDM-1.0": "https://creativecommons.org/publicdomain/mark/1.0/",
                "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
                "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
            }[license_id]

            attribution = f"{artist_name} - {file_title} ({license_id}, Internet Archive: {identifier})"
            dims = derive_16d_dimensions_from_metadata(
                genre=genre,
                tags=tags,
                duration_sec=duration_sec,
                language=language,
                region=region,
                description=str(item_desc),
            )

            item_records.append({
                "track_id": track_id,
                "source_id": self.source_name,
                "source_record_id": identifier,
                "source_url": f"https://archive.org/details/{quote(identifier, safe='')}",
                "artist_name": artist_name,
                "track_name": file_title,
                "album": str(item_title),
                "region": region,
                "genre": genre,
                "subgenre": " · ".join(tags[:2]).lower() if tags else genre,
                "language": language,
                "mood_tags": tags[:5],
                "duration_sec": duration_sec,
                "audio_format": entry["format"],
                "file_size_bytes": size_bytes,
                "audio_url": audio_url,
                "preview_url": audio_url,
                "source_audio_url": audio_url,
                "audio_verified": True,
                "availability_state": "verified_playable",
                "is_preview_only": False,
                "license": license_id,
                "license_id": license_id,
                "license_url": canonical_license_url,
                "usage_rights": license_id,
                "attribution": attribution,
                "provenance": f"{self.source_name}:{identifier}",
                "dimensions": dims,
                "dimensions_source": "metadata_heuristic_v1",
            })
        return item_records

    def fetch_records(self) -> List[Dict[str, Any]]:
        owns_client = self._http_client is None
        client = self._http_client or httpx.Client(
            timeout=self.timeout_sec,
            headers={"User-Agent": self.user_agent},
            follow_redirects=False,
        )
        records: List[Dict[str, Any]] = []
        skipped_counts: Dict[str, int] = {
            "bad_or_unverified_license": 0,
            "cover_song_filtered": 0,
            "no_playable_audio_files": 0,
            "metadata_fetch_error": 0,
        }
        seen_identifiers: Set[str] = set()
        rows = (
            self.rows_per_page
            if self.rows_per_page is not None
            else min(max(self.limit * 2, 10), 100)
        )

        try:
            for identifier in self.identifiers:
                if len(records) >= self.limit:
                    break
                records.extend(
                    self._fetch_item_records(
                        client,
                        identifier,
                        {},
                        seen_identifiers,
                        skipped_counts,
                        self.limit - len(records),
                    )
                )

            for q in self.queries:
                if len(records) >= self.limit:
                    break
                for page in range(1, self.max_pages_per_query + 1):
                    if len(records) >= self.limit:
                        break
                    params = {
                        "q": q,
                        "fl[]": ["identifier", "title", "creator", "licenseurl", "subject", "description", "language", "date"],
                        "rows": rows,
                        "page": page,
                        "output": "json",
                    }
                    search_resp = _http_request_with_retries(
                        client,
                        "GET",
                        self.SEARCH_URL,
                        params=params,
                        headers={"User-Agent": self.user_agent},
                        max_retries=self.max_retries,
                        backoff_base_sec=self.backoff_base_sec,
                        sleep_fn=self._sleep_fn,
                    )
                    resp_body = search_resp.json().get("response", {})
                    docs = resp_body.get("docs", [])
                    num_found = resp_body.get("numFound")
                    if not docs:
                        break

                    for doc in docs:
                        if len(records) >= self.limit:
                            break
                        identifier = str(doc.get("identifier") or "").strip()
                        records.extend(
                            self._fetch_item_records(
                                client,
                                identifier,
                                doc,
                                seen_identifiers,
                                skipped_counts,
                                self.limit - len(records),
                            )
                        )

                    if len(docs) < rows:
                        break
                    if num_found is not None and page * rows >= int(num_found):
                        break

            self.last_status = {
                "status": "ok",
                "source_id": self.source_name,
                "fetched_count": len(records),
                "skipped": skipped_counts,
            }
            return records
        finally:
            if owns_client:
                client.close()


class JamendoCatalogAdapter(CatalogSourceAdapter):
    """
    Official Jamendo API v3.0 tracks adapter (`https://api.jamendo.com/v3.0/tracks/`).

    LEGAL / LICENSING NOTE:
    Jamendo's free/standard Creative Commons catalog primarily uses CC-BY-NC / CC-BY-ND
    terms (NonCommercial on the free tier). This adapter strictly rejects `-nc` and `-nd`
    tracks unless `allow_commercial_override=True` is explicitly configured for a licensed
    Jamendo commercial partnership. If `JAMENDO_CLIENT_ID` is unset, returns `[]` cleanly
    with `status='credentials_unconfigured'` and NEVER fabricates tracks.
    """

    source_name = "jamendo"
    adapter_version = "1.0.0"
    TRACKS_URL = "https://api.jamendo.com/v3.0/tracks/"

    def __init__(
        self,
        *,
        client_id: Optional[str] = None,
        limit: int = 20,
        page_size: int = 20,
        tags: Optional[str] = None,
        allow_commercial_override: bool = False,
        timeout_sec: float = 15.0,
        max_retries: int = 3,
        backoff_base_sec: float = 0.5,
        http_client: Optional[httpx.Client] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__()
        env_cid = os.environ.get("JAMENDO_CLIENT_ID", "").strip()
        self.client_id = client_id.strip() if client_id is not None else env_cid
        self.limit = max(1, int(limit))
        self.page_size = max(1, min(200, int(page_size)))
        self.tags = tags
        self.allow_commercial_override = bool(allow_commercial_override)
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries
        self.backoff_base_sec = backoff_base_sec
        self._http_client = http_client
        self._sleep_fn = sleep_fn
        self.last_status = {
            "status": "ready" if self.client_id else "credentials_unconfigured",
            "source_id": self.source_name,
        }

    def fetch_records(self) -> List[Dict[str, Any]]:
        if not self.client_id:
            self.last_status = {
                "status": "credentials_unconfigured",
                "source_id": self.source_name,
                "message": "JAMENDO_CLIENT_ID is unset; Jamendo ingestion skipped without fabricating tracks.",
                "free_tier_note": "Jamendo free tier tracks are predominantly CC-NC/ND.",
            }
            return []

        owns_client = self._http_client is None
        client = self._http_client or httpx.Client(timeout=self.timeout_sec, follow_redirects=False)
        records: List[Dict[str, Any]] = []
        skipped_counts = {"license_rejected": 0, "no_audio_url": 0, "unsafe_audio_url": 0}
        offset = 0

        try:
            while len(records) < self.limit:
                batch_limit = min(self.page_size, self.limit - len(records))
                params: Dict[str, Any] = {
                    "client_id": self.client_id,
                    "format": "json",
                    "limit": batch_limit,
                    "offset": offset,
                    "include": "musicinfo+licenses",
                    "audioformat": "mp32",
                }
                if self.tags:
                    params["tags"] = self.tags

                payload: Optional[Dict[str, Any]] = None
                for attempt in range(self.max_retries + 1):
                    resp = _http_request_with_retries(
                        client,
                        "GET",
                        self.TRACKS_URL,
                        params=params,
                        max_retries=self.max_retries,
                        backoff_base_sec=self.backoff_base_sec,
                        sleep_fn=self._sleep_fn,
                        secret_values=(self.client_id,),
                    )
                    payload = resp.json()
                    headers_meta = payload.get("headers") or {}
                    api_code = int(headers_meta.get("code") or 0)
                    if api_code in {6, 11}:
                        if attempt >= self.max_retries:
                            self.last_status = {
                                "status": "rate_limited",
                                "source_id": self.source_name,
                                "api_error_code": api_code,
                                "api_error_message": sanitize_url_secrets(
                                    str(headers_meta.get("error_message", "")),
                                    (self.client_id,),
                                ),
                                "fetched_count": len(records),
                            }
                            return records
                        self._sleep_fn(self.backoff_base_sec * (2 ** attempt))
                        continue
                    if api_code != 0:
                        raise RuntimeError(
                            sanitize_url_secrets(
                                f"Jamendo API error code {api_code}: {headers_meta.get('error_message', 'unknown')}",
                                (self.client_id,),
                            )
                        )
                    break

                results = (payload or {}).get("results") or []
                if not results:
                    break

                for item in results:
                    if len(records) >= self.limit:
                        break
                    tid = str(item.get("id") or "").strip()
                    lic_url = str(item.get("license_ccurl") or "").strip()
                    download_allowed = bool(item.get("audiodownload_allowed", False))
                    has_nc_or_nd = bool(detect_blocked_license_tokens(lic_url))

                    license_id = normalize_license_id("", lic_url)
                    original_license_url: Optional[str] = None
                    if self.allow_commercial_override:
                        # Commercial override allows Jamendo-licensed commercial usage even if free-tier CC-BY-NC.
                        if not lic_url and not download_allowed:
                            skipped_counts["license_rejected"] += 1
                            continue
                        effective_license = "JAMENDO-COMMERCIAL"
                        license_label = "JAMENDO-COMMERCIAL"
                        if has_nc_or_nd or license_id is None:
                            original_license_url = lic_url
                            effective_license_url = "https://licensing.jamendo.com"
                        else:
                            effective_license = license_id
                            license_label = license_id
                            effective_license_url = lic_url
                    else:
                        if has_nc_or_nd or license_id is None or not download_allowed:
                            skipped_counts["license_rejected"] += 1
                            continue
                        effective_license = license_id
                        license_label = license_id
                        effective_license_url = lic_url

                    audiodownload_url = str(item.get("audiodownload") or "").strip()
                    stream_url = str(item.get("audio") or "").strip()
                    audio_url = audiodownload_url if (download_allowed and audiodownload_url) else stream_url
                    if not audio_url:
                        skipped_counts["no_audio_url"] += 1
                        continue
                    ok_audio_url, _ = validate_remote_url(audio_url, resolve_dns=False)
                    if not ok_audio_url:
                        skipped_counts["unsafe_audio_url"] += 1
                        continue

                    is_preview_only = not (download_allowed and bool(audiodownload_url))
                    artist_name = str(item.get("artist_name") or "Jamendo Artist").strip()
                    track_name = str(item.get("name") or f"Track {tid}").strip()
                    musicinfo = item.get("musicinfo") or {}
                    tags_obj = musicinfo.get("tags") or {}
                    genres = [str(g) for g in (tags_obj.get("genres") or []) if g]
                    vartags = [str(t) for t in (tags_obj.get("vartags") or []) if t]
                    instruments = [str(i) for i in (tags_obj.get("instruments") or []) if i]
                    all_tags = genres + vartags + instruments
                    vocal_instr = str(musicinfo.get("vocalinstrumental") or "").lower()
                    lang_raw = "Instrumental" if vocal_instr == "instrumental" else str(musicinfo.get("lang") or "")
                    language, region = _infer_language_and_region(lang_raw, all_tags)
                    genre = genres[0].lower() if genres else "indie"
                    duration_sec = _parse_duration_sec(item.get("duration"))
                    attribution = f"{artist_name} - {track_name} ({license_label}, Jamendo: {tid})"

                    dims = derive_16d_dimensions_from_metadata(
                        genre=genre,
                        tags=all_tags,
                        duration_sec=duration_sec,
                        language=language,
                        region=region,
                    )

                    records.append({
                        "track_id": f"jamendo_{tid}",
                        "source_id": self.source_name,
                        "source_record_id": tid,
                        "source_url": str(item.get("shareurl") or f"https://www.jamendo.com/track/{tid}"),
                        "artist_name": artist_name,
                        "track_name": track_name,
                        "album": str(item.get("album_name") or "Jamendo Release"),
                        "region": region,
                        "genre": genre,
                        "subgenre": " · ".join(all_tags[:2]).lower() if all_tags else genre,
                        "language": language,
                        "mood_tags": vartags[:5] or genres[:3],
                        "duration_sec": duration_sec,
                        "audio_format": "mp3",
                        "audio_url": audio_url,
                        "preview_url": audio_url,
                        "audio_verified": True,
                        "is_preview_only": is_preview_only,
                        "availability_state": "verified_preview_only" if is_preview_only else "verified_playable",
                        "license": license_label,
                        "license_id": effective_license,
                        "license_url": effective_license_url,
                        **({"original_license_url": original_license_url} if original_license_url else {}),
                        "usage_rights": license_label,
                        "commercial_override": self.allow_commercial_override,
                        "attribution": attribution,
                        "provenance": f"{self.source_name}:{tid}",
                        "dimensions": dims,
                        "dimensions_source": "metadata_heuristic_v1",
                    })

                offset += len(results)
                if len(results) < batch_limit:
                    break

            self.last_status = {
                "status": "ok",
                "source_id": self.source_name,
                "fetched_count": len(records),
                "skipped": skipped_counts,
                "commercial_override": self.allow_commercial_override,
            }
            return records
        finally:
            if owns_client:
                client.close()


class MusicBrainzEnrichmentAdapter(CatalogSourceAdapter):
    """
    Official MusicBrainz Web Service v2 recording adapter (`https://musicbrainz.org/ws/2/recording`).

    POLICY:
    - Mandatory descriptive `User-Agent` header.
    - Strict `<= 1.0 req/sec` throttle (`min_interval_sec=1.1` by default, enforced >= 1.0s).
    - Strictly CC0 metadata enrichment only (`availability_state='metadata_only'`);
      NEVER elevates metadata to playable audio.
    """

    source_name = "musicbrainz_enrichment"
    adapter_version = "1.0.0"
    RECORDING_SEARCH_URL = "https://musicbrainz.org/ws/2/recording"
    CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"

    def __init__(
        self,
        *,
        query: str = "tag:ambient OR tag:electronic",
        limit: int = 20,
        user_agent: str = "SonicDNA-CatalogIngest/2.0 (https://sonicdna.local; catalog-team@sonicdna.local)",
        min_interval_sec: float = 1.1,
        timeout_sec: float = 15.0,
        max_retries: int = 3,
        http_client: Optional[httpx.Client] = None,
        clock_fn: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__()
        if not user_agent or not user_agent.strip():
            raise ValueError("MusicBrainzEnrichmentAdapter requires a non-empty User-Agent.")
        if float(min_interval_sec) < 1.0:
            raise ValueError("MusicBrainz rate limit policy requires min_interval_sec >= 1.0.")
        self.query = query
        self.limit = max(1, int(limit))
        self.user_agent = user_agent.strip()
        self.min_interval_sec = float(min_interval_sec)
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries
        self._http_client = http_client
        self._clock_fn = clock_fn
        self._sleep_fn = sleep_fn
        self._last_request_ts: Optional[float] = None
        self.last_status = {"status": "ready", "source_id": self.source_name}

    def _throttle(self) -> None:
        now = self._clock_fn()
        if self._last_request_ts is not None:
            elapsed = now - self._last_request_ts
            remaining = self.min_interval_sec - elapsed
            if remaining > 0:
                self._sleep_fn(remaining)
        self._last_request_ts = self._clock_fn()

    def fetch_records(self) -> List[Dict[str, Any]]:
        owns_client = self._http_client is None
        client = self._http_client or httpx.Client(
            timeout=self.timeout_sec,
            headers={"User-Agent": self.user_agent, "Accept": "application/json"},
            follow_redirects=False,
        )
        records: List[Dict[str, Any]] = []
        offset = 0

        try:
            while len(records) < self.limit:
                page_limit = min(100, self.limit - len(records))
                self._throttle()
                resp = _http_request_with_retries(
                    client,
                    "GET",
                    self.RECORDING_SEARCH_URL,
                    params={"query": self.query, "fmt": "json", "limit": page_limit, "offset": offset},
                    headers={"User-Agent": self.user_agent, "Accept": "application/json"},
                    max_retries=self.max_retries,
                    backoff_base_sec=self.min_interval_sec,
                    sleep_fn=self._sleep_fn,
                )
                payload = resp.json()
                recordings = payload.get("recordings") or []
                if not recordings:
                    break

                for rec in recordings:
                    if len(records) >= self.limit:
                        break
                    mbid = str(rec.get("id") or "").strip()
                    title = str(rec.get("title") or "").strip()
                    if not mbid or not title:
                        continue

                    artist_credits = rec.get("artist-credit") or []
                    artist_parts = []
                    for ac in artist_credits:
                        if isinstance(ac, dict):
                            name = ac.get("name") or (ac.get("artist") or {}).get("name") or ""
                            if name:
                                artist_parts.append(str(name) + str(ac.get("joinphrase") or ""))
                    artist_name = "".join(artist_parts).strip() or "Unknown Artist"

                    releases = rec.get("releases") or []
                    album = "Unknown Release"
                    country = None
                    if releases and isinstance(releases[0], dict):
                        album = str(releases[0].get("title") or album)
                        country = releases[0].get("country")

                    isrcs = rec.get("isrcs") or []
                    isrc = str(isrcs[0]).strip().upper() if isrcs else ""
                    length_ms = rec.get("length")
                    duration_sec = round(float(length_ms) / 1000.0, 2) if length_ms else None
                    raw_tags = [str(t.get("name")) for t in (rec.get("tags") or []) if isinstance(t, dict) and t.get("name")]
                    language, region = _infer_language_and_region("", raw_tags, country)
                    genre = raw_tags[0].lower() if raw_tags else "eclectic"

                    dims = derive_16d_dimensions_from_metadata(
                        genre=genre,
                        tags=raw_tags,
                        duration_sec=duration_sec,
                        language=language,
                        region=region,
                    )

                    records.append({
                        "track_id": f"mb_{mbid}",
                        "mbid": mbid,
                        "isrc": isrc,
                        "source_id": self.source_name,
                        "source_record_id": mbid,
                        "source_url": f"https://musicbrainz.org/recording/{mbid}",
                        "artist_name": artist_name,
                        "track_name": title,
                        "album": album,
                        "region": region,
                        "genre": genre,
                        "subgenre": " · ".join(raw_tags[:2]).lower() if raw_tags else genre,
                        "language": language,
                        "mood_tags": raw_tags[:5],
                        "duration_sec": duration_sec,
                        "audio_url": "",
                        "preview_url": "",
                        "audio_verified": False,
                        "playable_real_audio": False,
                        "availability_state": "metadata_only",
                        "license": "CC0-1.0",
                        "license_id": "CC0-1.0",
                        "license_url": self.CC0_URL,
                        "usage_rights": "CC0-1.0",
                        "attribution": f"{artist_name} - {title} (CC0-1.0, MusicBrainz: {mbid})",
                        "provenance": f"{self.source_name}:{mbid}",
                        "dimensions": dims,
                        "dimensions_source": "metadata_heuristic_v1",
                    })

                offset += len(recordings)
                if len(recordings) < page_limit:
                    break

            self.last_status = {
                "status": "ok",
                "source_id": self.source_name,
                "fetched_count": len(records),
                "min_interval_sec": self.min_interval_sec,
            }
            return records
        finally:
            if owns_client:
                client.close()


class FreeMusicArchiveStatusAdapter(CatalogSourceAdapter):
    """
    Honest status adapter for Free Music Archive (FMA).

    Legacy `freemusicarchive.org/api` endpoints are deprecated/unavailable and the
    archive contains mixed per-track CC-BY-NC / CC-BY-ND terms. By default this
    adapter makes zero network calls, returns `[]`, and reports
    `status='deprecated_api_unavailable'`. Only a pre-vetted local export JSON with
    explicit CC0/CC-BY verification is accepted when `vetted_export_path` is passed.
    """

    source_name = "fma"
    adapter_version = "1.0.0"

    def __init__(self, *, vetted_export_path: Optional[Path] = None) -> None:
        super().__init__()
        self.vetted_export_path = Path(vetted_export_path) if vetted_export_path is not None else None
        self.last_status = {
            "status": "ready" if self.vetted_export_path else "deprecated_api_unavailable",
            "source_id": self.source_name,
        }

    def fetch_records(self) -> List[Dict[str, Any]]:
        if self.vetted_export_path is None:
            self.last_status = {
                "status": "deprecated_api_unavailable",
                "source_id": self.source_name,
                "reason": (
                    "Legacy Free Music Archive API is deprecated and mixes per-track "
                    "CC-BY-NC / CC-BY-ND licenses; pass a pre-vetted local export path "
                    "with explicit CC0/CC-BY verification to ingest FMA records."
                ),
            }
            return []

        payload = json.loads(self.vetted_export_path.read_text(encoding="utf-8"))
        rows = payload["tracks"] if isinstance(payload, dict) and isinstance(payload.get("tracks"), list) else payload
        if not isinstance(rows, list):
            raise ValueError(f"Unsupported FMA vetted export format in {self.vetted_export_path}")
        out: List[Dict[str, Any]] = []
        for row in rows:
            rec = copy.deepcopy(row)
            rec.setdefault("source_id", "fma_vetted_export")
            rec.setdefault("provenance", f"fma_vetted_export:{self.vetted_export_path.name}")
            out.append(rec)
        self.last_status = {
            "status": "ok",
            "source_id": self.source_name,
            "fetched_count": len(out),
            "vetted_export_path": str(self.vetted_export_path),
        }
        return out


def default_remote_audio_verifier(
    url: str,
    timeout_sec: float = 10.0,
    *,
    max_redirects: int = 3,
    http_client: Optional[httpx.Client] = None,
    dns_resolver: Optional[Callable[[str], Sequence[str]]] = None,
) -> Dict[str, Any]:
    """
    Verify a remote audio URL via HTTP HEAD (falling back to Range GET bytes=0-1023).

    Enforces SSRF validation (HTTP/HTTPS only, blocks loopback/private/link-local/
    metadata IPs via DNS resolution) and manual redirect following (max 3 hops,
    re-validating every Location target).
    """
    current_url = str(url or "").strip()
    ok_init, init_reason = validate_remote_url(
        current_url, resolve_dns=True, dns_resolver=dns_resolver
    )
    if not ok_init:
        return {
            "reachable": False,
            "status_code": None,
            "content_type": "",
            "content_length": None,
            "reason": f"ssrf_blocked:{init_reason}",
        }

    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=timeout_sec, follow_redirects=False)
    try:
        resp: Optional[httpx.Response] = None
        for hop in range(max_redirects + 1):
            resp = client.head(current_url)
            if resp.status_code in {405, 501}:
                resp = client.get(current_url, headers={"Range": "bytes=0-1023"})
            if resp.status_code in {301, 302, 303, 307, 308}:
                if hop >= max_redirects:
                    return {
                        "reachable": False,
                        "status_code": resp.status_code,
                        "content_type": "",
                        "content_length": None,
                        "reason": "too_many_redirects",
                    }
                location = resp.headers.get("Location")
                if not location:
                    return {
                        "reachable": False,
                        "status_code": resp.status_code,
                        "content_type": "",
                        "content_length": None,
                        "reason": "redirect_missing_location",
                    }
                next_url = urljoin(current_url, location)
                ok_redir, redir_reason = validate_remote_url(
                    next_url, resolve_dns=True, dns_resolver=dns_resolver
                )
                if not ok_redir:
                    return {
                        "reachable": False,
                        "status_code": resp.status_code,
                        "content_type": "",
                        "content_length": None,
                        "reason": f"ssrf_blocked_redirect:{redir_reason}",
                    }
                current_url = next_url
                continue
            break

        assert resp is not None
        ok_status = resp.status_code in {200, 206}
        ctype = str(resp.headers.get("Content-Type") or "").lower()
        clen_raw = resp.headers.get("Content-Length")
        try:
            clen = int(clen_raw) if clen_raw is not None else None
        except ValueError:
            clen = None
        non_empty = clen is None or clen > 0
        is_audio_or_bin = (
            not ctype
            or "audio/" in ctype
            or "application/octet-stream" in ctype
            or "application/ogg" in ctype
            or "video/ogg" in ctype
        )
        reachable = bool(ok_status and non_empty and is_audio_or_bin)
        reason = "ok" if reachable else f"http_{resp.status_code}_ctype_{ctype or 'none'}"
        return {
            "reachable": reachable,
            "status_code": resp.status_code,
            "content_type": ctype,
            "content_length": clen,
            "reason": reason,
        }
    except Exception as exc:
        return {
            "reachable": False,
            "status_code": None,
            "content_type": "",
            "content_length": None,
            "reason": sanitize_url_secrets(f"network_error:{type(exc).__name__}:{exc}"),
        }
    finally:
        if owns_client:
            client.close()


class CatalogIngestionPipeline:
    """Deterministic multi-stage catalog ingestion pipeline with quarantine and provenance."""

    def __init__(
        self,
        *,
        catalog_version: str = "2.1.0",
        clips_dir: Optional[Path] = None,
        require_real_audio: bool = False,
        verify_remote_audio: bool = False,
        remote_audio_verifier: Optional[Callable[[str], Dict[str, Any]]] = None,
    ) -> None:
        self.catalog_version = catalog_version
        self.clips_dir = Path(clips_dir) if clips_dir is not None else CLIPS_DIR
        self.require_real_audio = require_real_audio
        self.verify_remote_audio = verify_remote_audio
        self.remote_audio_verifier = remote_audio_verifier or default_remote_audio_verifier

    def _quarantine(
        self,
        result: PipelineResult,
        *,
        stage: str,
        reasons: List[str],
        record: Dict[str, Any],
        source_name: str,
    ) -> None:
        tid = record.get("track_id")
        if stage == "license_gate" and any(
            r == "missing_license" or r.startswith("unverified_license")
            for r in reasons
        ):
            record["availability_state"] = "rights_unverified"
        else:
            record["availability_state"] = "quarantined"
        record["playable_real_audio"] = False
        record["audio_verified"] = False

        result.quarantined_records.append(
            QuarantinedRecord(
                stage=stage,
                reasons=reasons,
                track_id=str(tid) if tid is not None else None,
                source_name=source_name,
                record=copy.deepcopy(record),
            )
        )
        key = f"quarantined_{stage}"
        result.stage_counts[key] = result.stage_counts.get(key, 0) + 1

    def _allowed_local_roots(self) -> Tuple[Path, ...]:
        roots = [self.clips_dir.resolve(), *(p.resolve() for p in ALLOWED_LOCAL_AUDIO_ROOTS)]
        return tuple(dict.fromkeys(roots))

    def _resolve_audio_path_checked(self, preview_url: str) -> Tuple[Optional[Path], Optional[str]]:
        if not preview_url or not isinstance(preview_url, str):
            return None, None
        raw = preview_url.strip()
        if not raw:
            return None, None
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw):
            return None, None

        if raw.startswith("/audio/"):
            rel_raw = unquote(raw[len("/audio/"):]).lstrip("/\\")
            if ".." in re.split(r"[/\\]+", rel_raw):
                return None, "path_traversal_rejected"
            resolved = (self.clips_dir / rel_raw).resolve()
            if not resolved.is_relative_to(self.clips_dir.resolve()):
                return None, "path_outside_allowed_roots"
            return resolved, None

        mount_dirs = (
            ("/real-audio/", BACKEND_DIR / "data" / "real_catalog_previews"),
            ("/real-assessment-audio/", BACKEND_DIR / "data" / "real_assessment_audio"),
            ("/assessment-audio/", BACKEND_DIR / "data" / "assessment_audio"),
        )
        for prefix, mount_root in mount_dirs:
            if raw.startswith(prefix):
                rel_raw = unquote(raw[len(prefix):]).lstrip("/\\")
                if ".." in re.split(r"[/\\]+", rel_raw):
                    return None, "path_traversal_rejected"
                mount_resolved = mount_root.resolve()
                resolved = (mount_resolved / rel_raw).resolve()
                if not resolved.is_relative_to(mount_resolved):
                    return None, "path_outside_allowed_roots"
                return resolved, None

        unquoted = unquote(raw)
        if ".." in re.split(r"[/\\]+", unquoted):
            return None, "path_traversal_rejected"

        candidate = Path(unquoted)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        elif unquoted.lstrip("/\\").startswith("data/") or unquoted.lstrip("/\\").startswith("data\\"):
            resolved = (BACKEND_DIR / unquoted.lstrip("/\\")).resolve()
        else:
            resolved = (self.clips_dir / candidate).resolve()
        if not any(resolved.is_relative_to(root) for root in self._allowed_local_roots()):
            return None, "path_outside_allowed_roots"
        return resolved, None

    def _resolve_audio_path(self, preview_url: str) -> Optional[Path]:
        path, err = self._resolve_audio_path_checked(preview_url)
        return None if err else path

    def _stage_provenance(
        self,
        record: Dict[str, Any],
        adapter: CatalogSourceAdapter,
        ingested_at: str,
    ) -> Dict[str, Any]:
        tagged = copy.deepcopy(record)
        existing_prov = str(tagged.get("provenance") or "").strip()
        tagged["provenance"] = existing_prov or f"{adapter.source_name}:{adapter.adapter_version}"
        tagged["provenance_source"] = adapter.source_name
        tagged["source_id"] = str(tagged.get("source_id") or adapter.source_name).strip()
        tagged["provenance_adapter_version"] = adapter.adapter_version
        tagged["ingested_at_utc"] = ingested_at
        tagged.setdefault("secondary_sources", [])
        return tagged

    def _stage_license_gate(self, record: Dict[str, Any]) -> List[str]:
        issues: List[str] = []
        license_val = str(record.get("license") or "").strip()
        usage_rights_val = str(record.get("usage_rights") or "").strip()
        license_url_val = str(record.get("license_url") or "").strip()
        license_id_val = str(record.get("license_id") or "").strip()
        license_raw = license_val or usage_rights_val or license_id_val

        prov_raw = str(record.get("provenance") or "").strip()
        preview_raw = str(record.get("preview_url") or "").strip()
        audio_raw = str(record.get("audio_url") or "").strip()

        if not license_raw:
            issues.append("missing_license")
        else:
            combined_license_text = " ".join(
                p for p in (license_val, usage_rights_val, license_url_val, license_id_val) if p
            )
            for tok in detect_blocked_license_tokens(combined_license_text):
                issues.append(f"blocked_license_token:{tok}")
            for tok in detect_unverified_license_tokens(combined_license_text):
                issues.append(f"unverified_license:{tok}")
            if not issues:
                norm_id = normalize_license_id(license_raw, license_url_val)
                if norm_id is not None:
                    record["license_id"] = norm_id
                else:
                    record["license_id"] = license_id_val

        prov_lower = prov_raw.lower()
        for tok in BLOCKED_PROVENANCE_SUBSTRINGS:
            if tok in prov_lower:
                issues.append(f"blocked_provenance_token:{tok}")

        for url_val in (preview_raw, audio_raw):
            u_low = url_val.lower()
            if "spotify" in u_low or "scdn.co" in u_low:
                issues.append("blocked_spotify_audio_url")
                break

        for key in ("spotify_uri", "spotify_id", "spotify_url"):
            if record.get(key):
                issues.append(f"blocked_field:{key}")

        return issues

    def _stage_schema_validate(self, record: Dict[str, Any]) -> List[str]:
        issues: List[str] = []
        for field_name in REQUIRED_INGEST_FIELDS:
            val = record.get(field_name)
            if val is None or (isinstance(val, str) and not val.strip()):
                issues.append(f"missing_required_field:{field_name}")

        dims = record.get("dimensions")
        if not isinstance(dims, dict):
            issues.append("missing_or_invalid_dimensions_dict")
            return issues

        for dim in CANONICAL_DIMENSIONS:
            if dim not in dims:
                issues.append(f"missing_dimension:{dim}")
                continue
            val = dims[dim]
            if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
                issues.append(f"non_finite_dimension:{dim}")
            elif val < 0.0 or val > 1.0:
                issues.append(f"dimension_out_of_bounds:{dim}={val}")

        return issues

    def _stage_audio_verify(self, record: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        declared_state = str(record.get("availability_state") or "").strip()
        audio_url = str(record.get("audio_url") or record.get("preview_url") or "").strip()
        preview_url = str(record.get("preview_url") or audio_url).strip()
        license_id = normalize_license_id(
            str(record.get("license") or record.get("usage_rights") or ""),
            str(record.get("license_url") or ""),
        )

        # Metadata-only records (e.g., MusicBrainz) NEVER elevate to playable audio.
        if declared_state == "metadata_only" or record.get("source_id") in {"musicbrainz_enrichment", "musicbrainz_cc0_core"}:
            record["availability_state"] = "metadata_only"
            record["audio_verified"] = False
            record["playable_real_audio"] = False
            record["audio_truth_classification"] = "illustrative_metadata_only"
            record["audio_verification_reason"] = "metadata_only_source"
            return record, (["metadata_only_no_audio"] if self.require_real_audio else [])

        # Explicit zero-byte or negative file size is never verified playable
        raw_fsize = record.get("file_size_bytes")
        if raw_fsize is not None:
            try:
                valid_fsize = int(raw_fsize) > 0
            except (TypeError, ValueError):
                valid_fsize = False
        else:
            valid_fsize = True

        if not valid_fsize:
            record["availability_state"] = "quarantined"
            record["audio_verified"] = False
            record["playable_real_audio"] = False
            record["audio_truth_classification"] = "silent_or_invalid_placeholder"
            record["audio_verification_reason"] = "zero_byte_audio_file"
            return record, ["zero_byte_audio_file"]

        # Any URI with a scheme (http://, https://, file://, ftp://, etc.)
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", audio_url):
            ok_remote, remote_reason = validate_remote_url(audio_url, resolve_dns=False)
            if not ok_remote:
                record["availability_state"] = "quarantined"
                record["audio_verified"] = False
                record["playable_real_audio"] = False
                record["audio_truth_classification"] = "ssrf_or_unsafe_url_rejected"
                record["audio_verification_reason"] = f"unsafe_audio_url:{remote_reason}"
                return record, [f"unsafe_audio_url:{remote_reason}"]

            is_preview_only = bool(record.get("is_preview_only", False)) or declared_state == "verified_preview_only"
            if license_id is None:
                record["availability_state"] = "rights_unverified"
                record["audio_verified"] = False
                record["playable_real_audio"] = False
                record["audio_truth_classification"] = "rights_unverified"
                record["audio_verification_reason"] = "license_not_verified_for_playback"
                return record, (["rights_unverified"] if self.require_real_audio else [])

            if declared_state == "temporarily_unavailable":
                record["availability_state"] = "temporarily_unavailable"
                record["audio_verified"] = False
                record["playable_real_audio"] = False
                record["audio_truth_classification"] = "temporarily_unavailable"
                record["audio_verification_reason"] = "marked_temporarily_unavailable"
                return record, (["temporarily_unavailable"] if self.require_real_audio else [])

            if self.verify_remote_audio:
                probe = self.remote_audio_verifier(audio_url)
                if probe.get("reachable"):
                    state = "verified_preview_only" if is_preview_only else "verified_playable"
                    record["availability_state"] = state
                    record["audio_verified"] = True
                    record["playable_real_audio"] = True
                    record["audio_truth_classification"] = "verified_playable_recording"
                    record["audio_verification_reason"] = probe.get("reason", "http_verified")
                    return record, []
                record["availability_state"] = "temporarily_unavailable"
                record["audio_verified"] = False
                record["playable_real_audio"] = False
                record["audio_truth_classification"] = "temporarily_unavailable"
                record["audio_verification_reason"] = str(probe.get("reason") or "remote_probe_failed")
                return record, ([f"temporarily_unavailable:{record['audio_verification_reason']}"] if self.require_real_audio else [])

            # Official adapter metadata already verified file size > 0 and permissive license
            if bool(record.get("audio_verified")) and valid_fsize:
                state = "verified_preview_only" if is_preview_only else "verified_playable"
                record["availability_state"] = state
                record["playable_real_audio"] = True
                record["audio_truth_classification"] = "verified_playable_recording"
                record["audio_verification_reason"] = "provider_metadata_verified"
                return record, []

            record["availability_state"] = "temporarily_unavailable"
            record["audio_verified"] = False
            record["playable_real_audio"] = False
            record["audio_truth_classification"] = "unverified_remote_audio"
            record["audio_verification_reason"] = "remote_audio_not_probed"
            return record, (["remote_audio_not_verified"] if self.require_real_audio else [])

        # Local asset handling with path traversal confinement
        audio_path, path_err = self._resolve_audio_path_checked(preview_url)
        if path_err is not None:
            record["audio_verified"] = False
            record["playable_real_audio"] = False
            record["availability_state"] = "quarantined"
            record["audio_truth_classification"] = "path_traversal_rejected"
            record["audio_verification_reason"] = path_err
            return record, [path_err]
        if audio_path is None:
            record["audio_verified"] = False
            record["playable_real_audio"] = False
            record["availability_state"] = "metadata_only"
            record["audio_truth_classification"] = "illustrative_metadata_only"
            record["audio_verification_reason"] = "no_local_preview_url"
            return record, (["missing_audio_asset"] if self.require_real_audio else [])

        info = inspect_audio_asset(audio_path)
        is_playable = bool(info["exists"] and not info["is_silent_placeholder"])
        record["audio_verified"] = is_playable
        record["playable_real_audio"] = is_playable
        record["audio_sha256_prefix"] = info["sha256_prefix"]
        record["audio_truth_classification"] = (
            "verified_playable_recording" if is_playable else "illustrative_curated_metadata"
        )
        record["audio_verification_reason"] = info["silence_reason"]
        if is_playable:
            if license_id is None:
                record["availability_state"] = "rights_unverified"
                record["playable_real_audio"] = False
                record["audio_verified"] = False
                return record, (["rights_unverified"] if self.require_real_audio else [])
            record["availability_state"] = (
                "verified_preview_only"
                if (bool(record.get("is_preview_only", False)) or declared_state == "verified_preview_only")
                else "verified_playable"
            )
        else:
            record["availability_state"] = "quarantined" if info["is_silent_placeholder"] else "temporarily_unavailable"

        if not is_playable and self.require_real_audio:
            return record, [f"unplayable_audio:{info['silence_reason']}"]
        return record, []

    def _stage_version_and_hash(self, record: Dict[str, Any]) -> Dict[str, Any]:
        record["catalog_version"] = self.catalog_version
        record["pipeline_version"] = PIPELINE_VERSION
        if not record.get("attribution"):
            lic_label = record.get("license_id") or record.get("license") or record.get("usage_rights") or "CC"
            record["attribution"] = f"{record.get('artist_name')} - {record.get('track_name')} ({lic_label})"
        canonical_payload = json.dumps(
            {
                "track_id": record.get("track_id"),
                "artist_name": record.get("artist_name"),
                "track_name": record.get("track_name"),
                "region": record.get("region"),
                "genre": record.get("genre"),
                "language": record.get("language"),
                "dimensions": record.get("dimensions"),
                "usage_rights": record.get("usage_rights") or record.get("license"),
                "provenance": record.get("provenance"),
                "availability_state": record.get("availability_state"),
                "audio_url": record.get("audio_url") or record.get("preview_url"),
            },
            sort_keys=True,
        )
        record["record_hash"] = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()[:16]
        return record

    def _match_duplicate(
        self,
        rec: Dict[str, Any],
        *,
        by_track_id: Dict[str, Dict[str, Any]],
        by_artist_title: Dict[Tuple[str, str], Dict[str, Any]],
        by_mbid: Dict[str, Dict[str, Any]],
        by_isrc: Dict[str, Dict[str, Any]],
    ) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        tid = str(rec["track_id"]).strip()
        at_key = (_normalize_text(rec["artist_name"]), _normalize_text(rec["track_name"]))
        mbid = str(rec.get("mbid") or "").strip().lower()
        isrc = str(rec.get("isrc") or "").strip().upper()

        reasons: List[str] = []
        canonical: Optional[Dict[str, Any]] = None

        if tid in by_track_id:
            reasons.append(f"duplicate_track_id:{tid}")
            canonical = canonical or by_track_id[tid]
        if at_key in by_artist_title:
            reasons.append(f"duplicate_artist_title:{at_key[0]}::{at_key[1]}")
            canonical = canonical or by_artist_title[at_key]
        if mbid and mbid in by_mbid:
            reasons.append(f"duplicate_mbid:{mbid}")
            canonical = canonical or by_mbid[mbid]
        if isrc and isrc in by_isrc:
            reasons.append(f"duplicate_isrc:{isrc}")
            canonical = canonical or by_isrc[isrc]

        return canonical, reasons

    def _attach_secondary_provenance(
        self,
        canonical: Dict[str, Any],
        duplicate_rec: Dict[str, Any],
        matched_by: List[str],
        *,
        promote_playable: bool = False,
    ) -> None:
        sec_entry = {
            "source_id": duplicate_rec.get("source_id") or duplicate_rec.get("provenance_source"),
            "track_id": duplicate_rec.get("track_id"),
            "source_url": duplicate_rec.get("source_url") or "",
            "mbid": duplicate_rec.get("mbid") or "",
            "isrc": duplicate_rec.get("isrc") or "",
            "license_id": duplicate_rec.get("license_id") or duplicate_rec.get("license") or "",
            "availability_state": duplicate_rec.get("availability_state"),
            "matched_by": list(matched_by),
        }

        if promote_playable and canonical.get("availability_state") == "metadata_only" and duplicate_rec.get("availability_state") in PLAYABLE_AVAILABILITY_STATES:
            # Demote metadata-only record to secondary_sources and promote verified playable fields
            prev_primary = {
                "source_id": canonical.get("source_id"),
                "track_id": canonical.get("track_id"),
                "source_url": canonical.get("source_url") or "",
                "mbid": canonical.get("mbid") or "",
                "isrc": canonical.get("isrc") or "",
                "license_id": canonical.get("license_id") or canonical.get("license") or "",
                "availability_state": canonical.get("availability_state"),
                "matched_by": ["promoted_from_metadata_only"],
            }
            for key in (
                "source_id",
                "source_url",
                "audio_url",
                "preview_url",
                "audio_format",
                "file_size_bytes",
                "audio_verified",
                "playable_real_audio",
                "availability_state",
                "is_preview_only",
                "license",
                "license_id",
                "license_url",
                "usage_rights",
                "attribution",
                "provenance",
                "audio_truth_classification",
                "audio_verification_reason",
            ):
                if key in duplicate_rec:
                    canonical[key] = copy.deepcopy(duplicate_rec[key])
            canonical.setdefault("secondary_sources", []).append(prev_primary)
        else:
            canonical.setdefault("secondary_sources", []).append(sec_entry)

        # Backfill enrichment identifiers without clobbering existing primary values
        for enrich_key in ("mbid", "isrc", "source_url"):
            if not canonical.get(enrich_key) and duplicate_rec.get(enrich_key):
                canonical[enrich_key] = duplicate_rec[enrich_key]

    def _process_records_from_adapter(
        self,
        adapter: CatalogSourceAdapter,
        raw_records: List[Dict[str, Any]],
        result: PipelineResult,
        ingested_at: str,
        *,
        by_track_id: Dict[str, Dict[str, Any]],
        by_artist_title: Dict[Tuple[str, str], Dict[str, Any]],
        by_mbid: Dict[str, Dict[str, Any]],
        by_isrc: Dict[str, Dict[str, Any]],
        allow_playable_promotion: bool,
    ) -> None:
        for raw in raw_records:
            rec = self._stage_provenance(raw, adapter, ingested_at)

            lic_issues = self._stage_license_gate(rec)
            if lic_issues:
                self._quarantine(
                    result,
                    stage="license_gate",
                    reasons=lic_issues,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue

            schema_issues = self._stage_schema_validate(rec)
            if schema_issues:
                self._quarantine(
                    result,
                    stage="schema_validator",
                    reasons=schema_issues,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue

            canonical, dup_reasons = self._match_duplicate(
                rec,
                by_track_id=by_track_id,
                by_artist_title=by_artist_title,
                by_mbid=by_mbid,
                by_isrc=by_isrc,
            )
            if dup_reasons and canonical is not None:
                # Verify audio before considering promotion across providers
                rec_checked, _ = self._stage_audio_verify(copy.deepcopy(rec))
                self._attach_secondary_provenance(
                    canonical,
                    rec_checked,
                    dup_reasons,
                    promote_playable=allow_playable_promotion,
                )
                self._stage_version_and_hash(canonical)
                self._quarantine(
                    result,
                    stage="duplicate_resolver",
                    reasons=dup_reasons,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue

            rec, audio_issues = self._stage_audio_verify(rec)
            if audio_issues:
                self._quarantine(
                    result,
                    stage="audio_verifier",
                    reasons=audio_issues,
                    record=rec,
                    source_name=adapter.source_name,
                )
                continue

            rec = self._stage_version_and_hash(rec)
            result.accepted_records.append(rec)

            tid = str(rec["track_id"]).strip()
            at_key = (_normalize_text(rec["artist_name"]), _normalize_text(rec["track_name"]))
            mbid = str(rec.get("mbid") or "").strip().lower()
            isrc = str(rec.get("isrc") or "").strip().upper()
            by_track_id[tid] = rec
            by_artist_title[at_key] = rec
            if mbid:
                by_mbid[mbid] = rec
            if isrc:
                by_isrc[isrc] = rec

    def _finalize_counts(self, result: PipelineResult) -> None:
        result.stage_counts["accepted"] = len(result.accepted_records)
        result.stage_counts["quarantined_total"] = len(result.quarantined_records)
        avail = {state: 0 for state in AVAILABILITY_STATES}
        for rec in result.accepted_records:
            st = str(rec.get("availability_state") or "metadata_only")
            avail[st] = avail.get(st, 0) + 1
        result.availability_counts = avail

    def run(self, adapter: CatalogSourceAdapter) -> PipelineResult:
        ingested_at = datetime.now(timezone.utc).isoformat()
        raw_records = adapter.fetch_records()
        result = PipelineResult(
            pipeline_version=PIPELINE_VERSION,
            catalog_version=self.catalog_version,
            source_name=adapter.source_name,
            ingested_at_utc=ingested_at,
            stage_counts={"fetched": len(raw_records)},
        )
        result.source_statuses[adapter.source_name] = copy.deepcopy(
            getattr(adapter, "last_status", {"status": "ok", "fetched_count": len(raw_records)})
        )

        by_track_id: Dict[str, Dict[str, Any]] = {}
        by_artist_title: Dict[Tuple[str, str], Dict[str, Any]] = {}
        by_mbid: Dict[str, Dict[str, Any]] = {}
        by_isrc: Dict[str, Dict[str, Any]] = {}

        self._process_records_from_adapter(
            adapter,
            raw_records,
            result,
            ingested_at,
            by_track_id=by_track_id,
            by_artist_title=by_artist_title,
            by_mbid=by_mbid,
            by_isrc=by_isrc,
            allow_playable_promotion=False,
        )
        self._finalize_counts(result)
        return result

    def run_sources(
        self,
        adapters: Sequence[CatalogSourceAdapter],
        *,
        checkpoint_path: Optional[Path] = None,
        incremental: bool = False,
        dry_run: bool = False,
    ) -> PipelineResult:
        """
        Ingest from multiple adapters with failure isolation, cross-provider
        deduplication, `secondary_sources` provenance preservation, and incremental
        sync checkpointing (`last_synced_at` + content hash).
        """
        ingested_at = datetime.now(timezone.utc).isoformat()
        source_label = ",".join(a.source_name for a in adapters) or "multi_source"
        result = PipelineResult(
            pipeline_version=PIPELINE_VERSION,
            catalog_version=self.catalog_version,
            source_name=source_label,
            ingested_at_utc=ingested_at,
            stage_counts={"fetched": 0},
        )

        prev_checkpoint: Dict[str, Any] = {}
        if checkpoint_path is not None and Path(checkpoint_path).exists():
            try:
                prev_checkpoint = json.loads(Path(checkpoint_path).read_text(encoding="utf-8"))
            except Exception:
                prev_checkpoint = {}

        by_track_id: Dict[str, Dict[str, Any]] = {}
        by_artist_title: Dict[Tuple[str, str], Dict[str, Any]] = {}
        by_mbid: Dict[str, Dict[str, Any]] = {}
        by_isrc: Dict[str, Dict[str, Any]] = {}

        for adapter in adapters:
            try:
                raw_records = adapter.fetch_records()
                status_info = copy.deepcopy(
                    getattr(adapter, "last_status", {"status": "ok", "source_id": adapter.source_name})
                )
                status_info.setdefault("fetched_count", len(raw_records))
                result.source_statuses[adapter.source_name] = status_info
                result.stage_counts["fetched"] += len(raw_records)

                self._process_records_from_adapter(
                    adapter,
                    raw_records,
                    result,
                    ingested_at,
                    by_track_id=by_track_id,
                    by_artist_title=by_artist_title,
                    by_mbid=by_mbid,
                    by_isrc=by_isrc,
                    allow_playable_promotion=True,
                )
            except Exception as exc:
                adapter_secret = getattr(adapter, "client_id", None)
                extra = (str(adapter_secret),) if adapter_secret else ()
                result.source_statuses[adapter.source_name] = {
                    "status": "failed",
                    "source_id": adapter.source_name,
                    "error": sanitize_url_secrets(f"{type(exc).__name__}: {exc}", extra),
                    "fetched_count": 0,
                }
                result.stage_counts["adapter_failures"] = result.stage_counts.get("adapter_failures", 0) + 1

        self._finalize_counts(result)

        prev_hashes: Dict[str, str] = dict(prev_checkpoint.get("seen_hashes") or {})
        new_hashes: Dict[str, str] = {}
        inc_new = 0
        inc_updated = 0
        inc_unchanged = 0
        for rec in result.accepted_records:
            tid = str(rec["track_id"])
            rhash = str(rec["record_hash"])
            new_hashes[tid] = rhash
            if tid not in prev_hashes:
                rec["sync_status"] = "new"
                inc_new += 1
            elif prev_hashes[tid] != rhash:
                rec["sync_status"] = "updated"
                inc_updated += 1
            else:
                rec["sync_status"] = "unchanged"
                inc_unchanged += 1
            rec["last_synced_at"] = ingested_at

        result.incremental_stats = {
            "incremental_enabled": bool(incremental),
            "new": inc_new,
            "updated": inc_updated,
            "unchanged": inc_unchanged,
        }

        catalog_hash = hashlib.sha256(
            "|".join(f"{k}:{v}" for k, v in sorted(new_hashes.items())).encode("utf-8")
        ).hexdigest()[:16]
        checkpoint_payload = {
            "pipeline_version": PIPELINE_VERSION,
            "catalog_version": self.catalog_version,
            "last_synced_at": ingested_at,
            "catalog_hash": catalog_hash,
            "accepted_count": len(result.accepted_records),
            "seen_hashes": new_hashes,
            "source_statuses": copy.deepcopy(result.source_statuses),
        }
        result.checkpoint = checkpoint_payload

        if checkpoint_path is not None and not dry_run:
            cpath = Path(checkpoint_path)
            cpath.parent.mkdir(parents=True, exist_ok=True)
            cpath.write_text(json.dumps(checkpoint_payload, indent=2), encoding="utf-8")

        return result
