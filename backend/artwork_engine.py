"""
artwork_engine.py — Real Album Artwork Resolution, Validation & Caching (M11.9).

Enforces strict security and provenance invariants for track artwork:
- Only trusted HTTPS hosts (exact or explicit wildcard subdomain) and safe local
  relative asset prefixes (`/real-audio/`, `/static/`) are accepted.
- Rejects `javascript:`, `data:`, `file:`, plain `http://`, embedded credentials,
  private/loopback/reserved IP addresses, path traversal, and untrusted hosts.
- Derives YouTube thumbnails ONLY from strictly validated 11-character video IDs
  (`^[A-Za-z0-9_-]{11}$`).
- Never fabricates random album covers or borrows another artist's artwork.
- Uses a thread-safe bounded TTL in-memory cache (`ArtworkCache`) keyed by
  canonical track identity (`yt:<video_id>` or `meta:<artist>::<title>::<album>`).
"""

from __future__ import annotations

import ipaddress
import re
import threading
import time
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import urlsplit

ALLOWED_ARTWORK_HOSTS: frozenset[str] = frozenset({
    "i.ytimg.com",
    "img.youtube.com",
    "i9.ytimg.com",
    "lh3.googleusercontent.com",
    "yt3.ggpht.com",
    "usercontent.jamendo.com",
    "storage.jamendo.com",
    "imgjam.com",
    "archive.org",
    "*.archive.org",
    "is1-ssl.mzstatic.com",
    "coverartarchive.org",
    "*.coverartarchive.org",
})

_EXACT_ALLOWED_HOSTS: frozenset[str] = frozenset(
    host.lower() for host in ALLOWED_ARTWORK_HOSTS if not host.startswith("*.")
)
_WILDCARD_ALLOWED_SUFFIXES: Tuple[str, ...] = tuple(
    host[1:].lower() for host in ALLOWED_ARTWORK_HOSTS if host.startswith("*.")
)

ALLOWED_LOCAL_ARTWORK_PREFIXES: Tuple[str, ...] = (
    "/real-audio/",
    "/static/",
)

YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_WHITESPACE_RE = re.compile(r"\s+")
_VALID_YOUTUBE_THUMBNAIL_VARIANTS: frozenset[str] = frozenset({
    "hqdefault",
    "mqdefault",
    "sddefault",
    "default",
    "maxresdefault",
})

_ARTWORK_URL_FIELDS: Tuple[str, ...] = (
    "artwork_url",
    "thumbnail_url",
    "cover_url",
)

ARTWORK_PROVENANCE_FIELDS: Tuple[str, ...] = (
    "artwork_url",
    "artwork_source",
    "artwork_verified",
    "artwork_fallback_used",
    "artwork_aspect_ratio",
)


def is_valid_youtube_video_id(video_id: Any) -> bool:
    """Strictly validate a YouTube video ID (`^[A-Za-z0-9_-]{11}$`)."""
    if not isinstance(video_id, str):
        return False
    if any(ch in video_id for ch in ("\r", "\n", "\x00", "/", "\\")):
        return False
    cleaned = video_id.strip()
    return bool(YOUTUBE_VIDEO_ID_RE.fullmatch(cleaned))


def _normalize_token(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return _WHITESPACE_RE.sub(" ", value.strip().lower())


def _is_ip_literal(hostname: str) -> bool:
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def _is_trusted_host(hostname: str) -> bool:
    host = hostname.lower().rstrip(".")
    if not host or host == "localhost" or host.endswith(".localhost"):
        return False
    if _is_ip_literal(host):
        return False
    if host in _EXACT_ALLOWED_HOSTS:
        return True
    for suffix in _WILDCARD_ALLOWED_SUFFIXES:
        # Require a non-empty subdomain label before the leading dot.
        if host.endswith(suffix) and len(host) > len(suffix):
            return True
    return False


def _validate_local_asset_path(url: str) -> Optional[str]:
    if not url.startswith(ALLOWED_LOCAL_ARTWORK_PREFIXES):
        return None
    if url.startswith("//"):
        return None
    if "\\" in url:
        return None
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc:
        return None
    path = parsed.path or ""
    if not path.startswith(ALLOWED_LOCAL_ARTWORK_PREFIXES):
        return None
    segments = path.split("/")
    if any(seg == ".." for seg in segments):
        return None
    return url


def validate_artwork_url(url: Any) -> Optional[str]:
    """
    Validate an artwork URL against trusted HTTPS hosts or safe local asset paths.

    Returns the trimmed URL string if valid, otherwise ``None``.
    """
    if not isinstance(url, str):
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    # Reject control characters, whitespace inside URLs, or backslashes.
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in cleaned):
        return None

    if cleaned.startswith("/"):
        return _validate_local_asset_path(cleaned)

    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return None

    scheme = (parsed.scheme or "").lower()
    if scheme != "https":
        return None

    netloc = parsed.netloc or ""
    if not netloc or "@" in netloc or parsed.username is not None or parsed.password is not None:
        return None

    try:
        port = parsed.port
    except ValueError:
        return None
    if port is not None and port != 443:
        return None

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not _is_trusted_host(hostname):
        return None

    return cleaned


def is_valid_artwork_url(url: Any) -> bool:
    """Return True if ``url`` passes strict artwork URL and host validation."""
    return validate_artwork_url(url) is not None


def build_youtube_thumbnail_url(video_id: Any, variant: str = "hqdefault") -> Optional[str]:
    """Build a canonical HTTPS YouTube thumbnail URL for a strict 11-char video ID."""
    if not is_valid_youtube_video_id(video_id):
        return None
    if variant not in _VALID_YOUTUBE_THUMBNAIL_VARIANTS:
        return None
    clean_id = video_id.strip()
    return f"https://i.ytimg.com/vi/{clean_id}/{variant}.jpg"


def _classify_artwork_source(url: str) -> str:
    if url.startswith(ALLOWED_LOCAL_ARTWORK_PREFIXES):
        return "local_asset"
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    if host in {"i.ytimg.com", "img.youtube.com", "i9.ytimg.com"}:
        return "youtube_thumbnail"
    if host in {"lh3.googleusercontent.com", "yt3.ggpht.com"}:
        return "ytmusic_thumbnail"
    if host in {"usercontent.jamendo.com", "storage.jamendo.com", "imgjam.com"}:
        return "jamendo_cover"
    if host == "is1-ssl.mzstatic.com":
        return "apple_artwork"
    if host == "coverartarchive.org" or host.endswith(".coverartarchive.org"):
        return "coverartarchive"
    if host == "archive.org" or host.endswith(".archive.org"):
        return "archive_org"
    return "provider_artwork"


def _extract_from_thumbnails_field(thumbnails: Any) -> Optional[str]:
    """Pick the highest-resolution valid URL from a provider ``thumbnails`` field."""
    if isinstance(thumbnails, str):
        return validate_artwork_url(thumbnails)
    if isinstance(thumbnails, Mapping):
        return validate_artwork_url(thumbnails.get("url"))
    if not isinstance(thumbnails, Sequence):
        return None

    best_url: Optional[str] = None
    best_score: Tuple[int, int] = (-1, -1)
    for item in thumbnails:
        if isinstance(item, str):
            candidate = validate_artwork_url(item)
            score = (0, 0)
        elif isinstance(item, Mapping):
            candidate = validate_artwork_url(item.get("url"))
            width = item.get("width")
            height = item.get("height")
            w = int(width) if isinstance(width, (int, float)) and width > 0 else 0
            h = int(height) if isinstance(height, (int, float)) and height > 0 else 0
            # Prefer larger area; break ties in favor of closer-to-square aspect ratio.
            square_bonus = 1 if (w > 0 and h > 0 and w == h) else 0
            score = (w * h, square_bonus)
        else:
            continue
        if candidate is not None and score >= best_score:
            best_url = candidate
            best_score = score
    return best_url


def _extract_provider_artwork_url(track: Mapping[str, Any]) -> Optional[str]:
    for field_name in _ARTWORK_URL_FIELDS:
        validated = validate_artwork_url(track.get(field_name))
        if validated is not None:
            return validated
    return _extract_from_thumbnails_field(track.get("thumbnails"))


def _extract_valid_youtube_video_id(track: Mapping[str, Any]) -> Optional[str]:
    for key in ("video_id", "youtube_video_id"):
        raw = track.get(key)
        if is_valid_youtube_video_id(raw):
            return raw.strip()
    return None


def _neutral_fallback() -> Dict[str, Any]:
    return {
        "artwork_url": None,
        "artwork_source": "none",
        "artwork_verified": False,
        "artwork_fallback_used": True,
        "artwork_aspect_ratio": "1:1",
    }


def _verified_result(url: str, source: str) -> Dict[str, Any]:
    return {
        "artwork_url": url,
        "artwork_source": source,
        "artwork_verified": True,
        "artwork_fallback_used": False,
        "artwork_aspect_ratio": "1:1",
    }


def canonical_track_cache_key(track: Mapping[str, Any]) -> Optional[str]:
    """
    Derive a canonical cache key for a track.

    Prefers a validated 11-char YouTube video ID (`yt:<video_id>`), otherwise falls
    back to normalized `meta:<artist>::<title>::<album>`. Returns ``None`` if the
    track has no identifying metadata.
    """
    vid = _extract_valid_youtube_video_id(track)
    if vid is not None:
        return f"yt:{vid}"

    artist = _normalize_token(track.get("artist"))
    title = _normalize_token(track.get("title"))
    album = _normalize_token(track.get("album"))
    if not artist and not title:
        return None
    return f"meta:{artist}::{title}::{album}"


class ArtworkCache:
    """Thread-safe bounded LRU + TTL in-memory cache for resolved artwork metadata."""

    def __init__(
        self,
        max_size: int = 2048,
        ttl_seconds: float = 3600.0,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if max_size < 1:
            raise ValueError("max_size must be >= 1")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be > 0")
        self._max_size = int(max_size)
        self._ttl_seconds = float(ttl_seconds)
        self._clock: Callable[[], float] = clock if clock is not None else time.monotonic
        self._lock = threading.RLock()
        self._entries: OrderedDict[str, Tuple[float, Dict[str, Any]]] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        if not key:
            return None
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return None
            expires_at, value = entry
            if self._clock() >= expires_at:
                self._entries.pop(key, None)
                self._misses += 1
                return None
            self._entries.move_to_end(key)
            self._hits += 1
            return dict(value)

    def set(self, key: str, value: Mapping[str, Any]) -> None:
        if not key:
            return
        with self._lock:
            expires_at = self._clock() + self._ttl_seconds
            self._entries[key] = (expires_at, dict(value))
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_size:
                self._entries.popitem(last=False)
                self._evictions += 1

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._hits = 0
            self._misses = 0
            self._evictions = 0

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {
                "size": len(self._entries),
                "max_size": self._max_size,
                "hits": self._hits,
                "misses": self._misses,
                "evictions": self._evictions,
            }


_DEFAULT_ARTWORK_CACHE = ArtworkCache()


def get_default_artwork_cache() -> ArtworkCache:
    """Return the process-wide bounded TTL artwork cache."""
    return _DEFAULT_ARTWORK_CACHE


def resolve_track_artwork(
    track: Mapping[str, Any],
    *,
    cache: Optional[ArtworkCache] = None,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """
    Resolve verified artwork metadata for a single track.

    Priority order:
      1. Verified existing provider artwork URL (`artwork_url`, `thumbnail_url`,
         `cover_url`, `thumbnails`).
      2. Verified YouTube thumbnail URL derived from a strict 11-char `video_id`
         or `youtube_video_id`.
      3. Neutral fallback (`artwork_url=None`, `artwork_source="none"`,
         `artwork_verified=False`, `artwork_fallback_used=True`).
    """
    active_cache = cache if cache is not None else (_DEFAULT_ARTWORK_CACHE if use_cache else None)
    cache_key = canonical_track_cache_key(track) if active_cache is not None else None

    if active_cache is not None and cache_key is not None:
        cached = active_cache.get(cache_key)
        if cached is not None:
            return cached

    provider_url = _extract_provider_artwork_url(track)
    if provider_url is not None:
        result = _verified_result(provider_url, _classify_artwork_source(provider_url))
    else:
        vid = _extract_valid_youtube_video_id(track)
        yt_url = build_youtube_thumbnail_url(vid) if vid is not None else None
        if yt_url is not None:
            result = _verified_result(yt_url, "youtube_thumbnail")
        else:
            result = _neutral_fallback()

    if active_cache is not None and cache_key is not None:
        active_cache.set(cache_key, result)

    return result


def merge_track_artwork(
    primary: Mapping[str, Any],
    secondary: Mapping[str, Any],
    *,
    cache: Optional[ArtworkCache] = None,
    use_cache: bool = False,
) -> Dict[str, Any]:
    """
    Merge artwork metadata from ``secondary`` into a copy of ``primary`` without
    ever overwriting verified artwork with ``None`` or an unverified fallback.
    """
    primary_art = resolve_track_artwork(primary, cache=cache, use_cache=use_cache)
    secondary_art = resolve_track_artwork(secondary, cache=cache, use_cache=use_cache)

    chosen = primary_art if primary_art["artwork_verified"] else (
        secondary_art if secondary_art["artwork_verified"] else primary_art
    )

    merged = dict(primary)
    merged.update(chosen)
    return merged


def enrich_tracks_artwork(
    tracks: Sequence[Mapping[str, Any]],
    *,
    cache: Optional[ArtworkCache] = None,
    use_cache: bool = True,
    deduplicate: bool = False,
) -> List[Dict[str, Any]]:
    """
    Enrich a sequence of track dicts with verified artwork provenance fields.

    When ``deduplicate=True``, tracks sharing the same canonical track identity
    are merged via ``merge_track_artwork`` so verified artwork is preserved.
    """
    if not deduplicate:
        enriched: List[Dict[str, Any]] = []
        for track in tracks:
            item = dict(track)
            item.update(resolve_track_artwork(track, cache=cache, use_cache=use_cache))
            enriched.append(item)
        return enriched

    ordered: List[Dict[str, Any]] = []
    index_by_key: Dict[str, int] = {}
    for track in tracks:
        key = canonical_track_cache_key(track)
        if key is not None and key in index_by_key:
            idx = index_by_key[key]
            ordered[idx] = merge_track_artwork(
                ordered[idx], track, cache=None, use_cache=False
            )
            continue
        item = dict(track)
        item.update(resolve_track_artwork(track, cache=cache, use_cache=use_cache))
        if key is not None:
            index_by_key[key] = len(ordered)
        ordered.append(item)
    return ordered
