"""
music_providers.py — Capability-Separated Music Provider Registry (M11.2).

Provides a unified, strictly capability-separated abstraction over:
- `LocalCatalogProvider`: Verified local/direct licensed audio (`real_catalog.load_real_catalog`)
- `YTMusicDiscoveryProvider`: Unofficial YouTube Music discovery via `ytmusicapi` (no direct audio)
- `YouTubeEmbedPlaybackAdapter`: Official YouTube oEmbed + `youtube-nocookie.com` iframe embed
- `JamendoProvider`: Official Jamendo v3 API (enabled strictly when `JAMENDO_CLIENT_ID` is set)
- `ProviderRegistry`: Cross-provider search, capability matrix, and deduplication
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx

from real_catalog import load_real_catalog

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

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,32}$")
_WHITESPACE_RE = re.compile(r"\s+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]")

_DEFAULT_TIMEOUT_SEC = 8.0
_DEFAULT_OEMBED_TTL_SEC = 3600.0
_YOUTUBE_OEMBED_ENDPOINT = "https://www.youtube.com/oembed"
_JAMENDO_TRACKS_ENDPOINT = "https://api.jamendo.com/v3.0/tracks/"


def _normalize_text(value: Any) -> str:
    """Normalize artist/track text for cross-provider deduplication."""
    cleaned = _NON_ALNUM_RE.sub(" ", str(value or "").strip().lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def _parse_duration_sec(value: Any) -> Optional[float]:
    """Parse numeric seconds or 'MM:SS' / 'HH:MM:SS' duration strings."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        return val if val >= 0 else None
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
            if url.startswith(("http://", "https://")):
                return url
    url = str(item.get("artwork_url") or item.get("image") or "").strip()
    return url if url.startswith(("http://", "https://")) else None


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

    def __post_init__(self) -> None:
        if self.availability_state not in VALID_AVAILABILITY_STATES:
            raise ValueError(f"Invalid availability_state: {self.availability_state}")
        if self.playback_mode not in VALID_PLAYBACK_MODES:
            raise ValueError(f"Invalid playback_mode: {self.playback_mode}")
        if self.provider_id == "ytmusic_discovery":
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
                    result["oembed"] = resp.json()
                except Exception:
                    result["oembed"] = None
        except Exception as exc:
            logger.debug("YouTube oEmbed check failed for %s: %s", vid, exc)

        if self._cache_ttl_sec > 0:
            with self._lock:
                self._oembed_cache[vid] = (now + self._cache_ttl_sec, dict(result))
        return result

    def resolve_playback(self, video_id: str, *, verify_embed: bool = False) -> Dict[str, Any]:
        """
        Resolve playback mode, availability state, and embed/external URLs for a YouTube videoId.
        """
        vid = str(video_id or "").strip()
        if not _VIDEO_ID_RE.match(vid):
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

        return ProviderTrack(
            provider_id="local_catalog",
            external_id=str(rec.get("track_id") or ""),
            track_name=str(rec.get("track_name") or "Unknown Track"),
            artist_name=str(rec.get("artist_name") or "Unknown Artist"),
            album=str(rec.get("album") or ""),
            duration_sec=_parse_duration_sec(rec.get("duration_sec")),
            artwork_url=None,
            vocal_status=str(rec.get("vocal_status") or "unknown"),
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
    ) -> Optional[ProviderTrack]:
        video_id = str(item.get("videoId") or "").strip()
        title = str(item.get("title") or "").strip()
        if not video_id or not title:
            return None

        playback = self._embed_adapter.resolve_playback(video_id, verify_embed=verify_embed)
        duration = _parse_duration_sec(
            item.get("duration_seconds") or item.get("duration") or item.get("length")
        )
        return ProviderTrack(
            provider_id="ytmusic_discovery",
            external_id=video_id,
            track_name=title,
            artist_name=_extract_artists_str(item),
            album=_extract_album_str(item),
            duration_sec=duration,
            artwork_url=_extract_artwork_url(item),
            vocal_status="unknown",
            language=self._language or "unknown",
            availability_state=playback["availability_state"],
            playback_mode=playback["playback_mode"],
            embed_url=playback["embed_url"],
            external_url=playback["external_url"],
            direct_audio_url=None,
            license_notes="YouTube Music discovery metadata; subject to YouTube Terms of Service.",
        )

    def search(
        self,
        query: str,
        limit: int = 10,
        filter: str = "songs",
        *,
        verify_embed: bool = False,
    ) -> List[ProviderTrack]:
        """Search YouTube Music discovery catalog without extracting audio streams."""
        q = str(query or "").strip()
        if not q or limit <= 0:
            return []
        try:
            raw = self._get_client().search(q, filter=filter, limit=limit)
        except Exception as exc:
            logger.warning("YTMusic search failed for %r: %s", q, exc)
            return []

        results: List[ProviderTrack] = []
        for item in raw or []:
            if not isinstance(item, dict):
                continue
            track = self._normalize_yt_track(item, verify_embed=verify_embed)
            if track is not None:
                results.append(track)
            if len(results) >= limit:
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
            logger.warning("YTMusic get_artist failed for %r: %s", bid, exc)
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
        if not vid or limit <= 0:
            return []
        try:
            data = self._get_client().get_watch_playlist(videoId=vid, limit=limit + 1)
        except Exception as exc:
            logger.warning("YTMusic get_similar_tracks failed for %r: %s", vid, exc)
            return []

        raw_tracks = data.get("tracks") if isinstance(data, dict) else None
        results: List[ProviderTrack] = []
        for item in raw_tracks or []:
            if not isinstance(item, dict):
                continue
            if str(item.get("videoId") or "").strip() == vid:
                continue
            track = self._normalize_yt_track(item, verify_embed=verify_embed)
            if track is not None:
                results.append(track)
            if len(results) >= limit:
                break
        return results

    def get_charts(self, country: str = "ZZ", *, verify_embed: bool = False) -> Dict[str, Any]:
        """Fetch regional YouTube Music charts with normalized track items where available."""
        region = str(country or "ZZ").strip().upper() or "ZZ"
        try:
            raw = self._get_client().get_charts(country=region)
        except Exception as exc:
            logger.warning("YTMusic get_charts failed for %r: %s", region, exc)
            return {"country": region, "tracks": [], "artists": [], "raw_sections": {}}

        if not isinstance(raw, dict):
            return {"country": region, "tracks": [], "artists": [], "raw_sections": {}}

        normalized_tracks: List[Dict[str, Any]] = []
        for section_key in ("songs", "videos", "trending"):
            section = raw.get(section_key)
            items = section.get("items") if isinstance(section, dict) else None
            for item in items or []:
                if isinstance(item, dict):
                    track = self._normalize_yt_track(item, verify_embed=verify_embed)
                    if track is not None:
                        normalized_tracks.append(track.to_dict())

        artists_section = raw.get("artists")
        artists = artists_section.get("items", []) if isinstance(artists_section, dict) else []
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
            logger.warning("YTMusic get_mood_categories failed: %s", exc)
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

        audio_url = str(item.get("audio") or "").strip() or None
        license_url = str(item.get("license_ccurl") or "").strip()
        share_url = str(item.get("shareurl") or "").strip() or None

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
        vocal_status = vocal_inst if vocal_inst in {"vocal", "instrumental"} else "unknown"
        lang = str(musicinfo.get("lang") or "").strip() or "unknown"

        return ProviderTrack(
            provider_id="jamendo",
            external_id=track_id,
            track_name=track_name,
            artist_name=str(item.get("artist_name") or "Unknown Artist").strip(),
            album=str(item.get("album_name") or "").strip(),
            duration_sec=_parse_duration_sec(item.get("duration")),
            artwork_url=str(item.get("album_image") or item.get("image") or "").strip() or None,
            vocal_status=vocal_status,
            language=lang,
            availability_state=availability_state,
            playback_mode=playback_mode,
            embed_url=None,
            external_url=share_url,
            direct_audio_url=audio_url,
            license_notes=license_url or "Jamendo Creative Commons",
        )

    def search(self, query: str, limit: int = 10, **kwargs: Any) -> List[ProviderTrack]:
        """Search Jamendo v3 tracks API when `JAMENDO_CLIENT_ID` is configured."""
        if not self._client_id:
            return []
        q = str(query or "").strip()
        if not q or limit <= 0:
            return []

        params = {
            "client_id": self._client_id,
            "format": "json",
            "limit": min(int(limit), 50),
            "search": q,
            "include": "musicinfo",
        }
        try:
            if self._http_client is not None:
                resp = self._http_client.get(_JAMENDO_TRACKS_ENDPOINT, params=params, timeout=self._timeout_sec)
            else:
                with httpx.Client(timeout=self._timeout_sec) as client:
                    resp = client.get(_JAMENDO_TRACKS_ENDPOINT, params=params)
            if resp.status_code != 200:
                return []
            payload = resp.json()
        except Exception as exc:
            logger.warning("Jamendo search failed for %r: %s", q, exc)
            return []

        results: List[ProviderTrack] = []
        for item in payload.get("results") or []:
            if isinstance(item, dict):
                track = self._normalize_jamendo_track(item)
                if track is not None:
                    results.append(track)
        return results[:limit]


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

        deduped: List[ProviderTrack] = []
        seen_artist_title: set[Tuple[str, str]] = set()
        seen_video_ids: set[str] = set()

        for track in candidates:
            at_key = (_normalize_text(track.artist_name), _normalize_text(track.track_name))
            vid = track.external_id.strip() if track.provider_id == "ytmusic_discovery" else ""

            if at_key != ("", "") and at_key in seen_artist_title:
                continue
            if vid and vid in seen_video_ids:
                continue

            if at_key != ("", ""):
                seen_artist_title.add(at_key)
            if vid:
                seen_video_ids.add(vid)
            deduped.append(track)
            if len(deduped) >= limit:
                break

        return deduped


_DEFAULT_REGISTRY_LOCK = threading.Lock()
_DEFAULT_REGISTRY: Optional[ProviderRegistry] = None


def get_default_registry() -> ProviderRegistry:
    """Return the process-wide singleton `ProviderRegistry`."""
    global _DEFAULT_REGISTRY
    with _DEFAULT_REGISTRY_LOCK:
        if _DEFAULT_REGISTRY is None:
            embed_adapter = YouTubeEmbedPlaybackAdapter()
            _DEFAULT_REGISTRY = ProviderRegistry([
                LocalCatalogProvider(),
                YTMusicDiscoveryProvider(embed_adapter=embed_adapter),
                embed_adapter,
                JamendoProvider(),
            ])
        return _DEFAULT_REGISTRY
