"""
playback_service.py — Provider-Independent Audio Playback Resolution Service (M9).

Resolves catalog tracks and assessment clips into deterministic `PlaybackResolution`
objects across 6 explicit availability states:
  1. `verified_playable`
  2. `verified_preview_only`
  3. `metadata_only`
  4. `temporarily_unavailable`
  5. `rights_unverified`
  6. `quarantined`

Security & Integrity Controls:
- Strict path traversal prevention: rejects `..` segments, null bytes, and any
  path escaping canonicalized mount bases or explicit `allowed_roots`.
- Strict URL scheme allowlist: rejects `javascript:`, `data:`, `file:`, `ftp:`, etc.
  regardless of `verify_disk_assets`.
- SSRF prevention on HTTP/HTTPS URLs: blocks `localhost`, `.local`, `.internal`,
  loopback, RFC1918 private, link-local (`169.254.0.0/16`), multicast, reserved,
  and unspecified IP literals and DNS-resolved addresses.
- Comprehensive Spotify exclusion across all URL, ID, provenance, and license fields.
- Normalized license gate & fail-closed allowlist (`CC0-1.0`, `PDM-1.0`, `CC-BY-3.0`,
  `CC-BY-4.0`, `JAMENDO-COMMERCIAL`); unrecognized states and unallowlisted licenses
  fail closed to `rights_unverified` / `quarantined`.
- Rejects legacy silent placeholder MP3s (`cd0f7e9949f84e1f`), repeated silent MPEG
  dummy frames, empty files, and zero-amplitude WAVs (including 24-bit PCM).
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import math
import re
import socket
import threading
import time
import unicodedata
import wave
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import parse_qs, quote_plus, unquote, urlsplit

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"

LEGACY_SILENT_MP3_PREFIX = "cd0f7e9949f84e1f"

AVAILABILITY_STATES: Tuple[str, ...] = (
    "verified_playable",
    "verified_preview_only",
    "metadata_only",
    "temporarily_unavailable",
    "rights_unverified",
    "quarantined",
)

PLAYABLE_STATES: frozenset[str] = frozenset({
    "verified_playable",
    "verified_preview_only",
})

# M11.9 canonical playability statuses for playback reliability & recovery.
PLAYABILITY_STATUSES: Tuple[str, ...] = (
    "playable",
    "metadata_only",
    "unavailable",
    "embedding_restricted",
    "region_restricted",
    "verification_pending",
    "provider_error",
)

# Strict 11-character YouTube video ID pattern.
YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

ALLOWED_PLAYABLE_LICENSES: frozenset[str] = frozenset({
    "CC0-1.0",
    "PDM-1.0",
    "CC-BY-3.0",
    "CC-BY-4.0",
    "JAMENDO-COMMERCIAL",
})

SPOTIFY_URL_HOSTS: Tuple[str, ...] = (
    "spotify.com",
    "scdn.co",
)

SPOTIFY_RECORD_FIELDS: Tuple[str, ...] = (
    "url",
    "playback_url",
    "local_audio_url",
    "audio_url",
    "preview_url",
    "source_url",
    "download_url",
    "source_audio_url",
    "spotify_uri",
    "spotify_id",
    "spotify_url",
    "source_id",
    "provenance",
    "license_id",
    "license",
    "usage_rights",
)

BLOCKED_LICENSE_REGEXES: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("non_commercial_nc", re.compile(r"(?:^|[^a-z0-9])nc(?:$|[^a-z0-9])")),
    ("no_derivatives_nd", re.compile(r"(?:^|[^a-z0-9])nd(?:$|[^a-z0-9])")),
    ("noncommercial", re.compile(r"non\s*-?\s*commercial")),
    ("noderivatives", re.compile(r"no\s*-?\s*derivatives?")),
    ("all_rights_reserved", re.compile(r"all\s+rights\s+reserved")),
    ("proprietary_copyright", re.compile(r"(?:^|[^a-z0-9])(?:copyright|proprietary)(?:$|[^a-z0-9])")),
    ("sampling_plus", re.compile(r"sampling")),
    ("spotify", re.compile(r"spotify")),
)

BLOCKED_LOCAL_HOSTNAMES: frozenset[str] = frozenset({
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata",
    "metadata.google.internal",
})

MIME_BY_EXT: Dict[str, str] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
}

YOUTUBE_EMBED_HOSTS: frozenset[str] = frozenset({
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
    "youtube.com",
    "www.youtube.com",
})

_YOUTUBE_EMBED_ID_RE = re.compile(r"^/embed/([A-Za-z0-9_-]{6,32})(?:[/?#].*)?$")


@dataclass(frozen=True)
class PlaybackResolution:
    track_id: str
    availability_state: str
    playable: bool
    playback_url: Optional[str]
    is_preview: bool
    duration_sec: Optional[float]
    license_id: Optional[str]
    attribution: Optional[str]
    source_id: Optional[str]
    mime_type: Optional[str]
    error_reason: Optional[str] = None
    playback_mode: Optional[str] = None
    embed_url: Optional[str] = None
    external_url: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _infer_mime_type(url_or_path: Optional[str]) -> Optional[str]:
    if not url_or_path:
        return None
    clean = url_or_path.split("?", 1)[0].split("#", 1)[0].lower()
    for ext, mime in MIME_BY_EXT.items():
        if clean.endswith(ext):
            return mime
    return "application/octet-stream"


def _canonicalize_allowed_license(raw_license: Optional[str], raw_license_url: Optional[str] = None) -> Optional[str]:
    """
    Map verified license identifiers/URLs to canonical allowlisted IDs.
    Returns None if not explicitly in the allowed set.
    """
    candidates = [s for s in (raw_license, raw_license_url) if s and str(s).strip()]
    for cand in candidates:
        s = str(cand).strip()
        upper = s.upper()
        if upper in ALLOWED_PLAYABLE_LICENSES:
            return upper
        low = s.lower()
        norm = re.sub(r"[^a-z0-9]+", " ", low).strip()
        if norm in {"cc0", "cc0 1 0", "cc0 1", "creative commons zero", "publicdomain zero 1 0"} or "creativecommons.org/publicdomain/zero/1.0" in low:
            return "CC0-1.0"
        if norm in {"pdm 1 0", "public domain mark 1 0", "public domain mark"} or "creativecommons.org/publicdomain/mark/1.0" in low:
            return "PDM-1.0"
        if norm in {"cc by 3 0", "cc by 3", "by 3 0"} or "creativecommons.org/licenses/by/3.0" in low:
            return "CC-BY-3.0"
        if norm in {"cc by 4 0", "cc by 4", "by 4 0"} or "creativecommons.org/licenses/by/4.0" in low:
            return "CC-BY-4.0"
        if norm in {"jamendo commercial", "jamendo licensing"}:
            return "JAMENDO-COMMERCIAL"
    return None


def _detect_blocked_license(raw_strings: Iterable[Optional[str]]) -> Optional[str]:
    for raw in raw_strings:
        if not raw:
            continue
        low = str(raw).strip().lower()
        for label, pattern in BLOCKED_LICENSE_REGEXES:
            if pattern.search(low):
                return f"blocked_license:{label}"
    return None


def _detect_spotify_contamination(record: Dict[str, Any]) -> Optional[str]:
    for key in ("spotify_uri", "spotify_id", "spotify_url"):
        val = record.get(key)
        if val is not None and str(val).strip():
            return f"prohibited_spotify_field:{key}"

    for key in SPOTIFY_RECORD_FIELDS:
        val = record.get(key)
        if not val:
            continue
        s = str(val).strip().lower()
        if s.startswith("spotify:") or "spotify" in s:
            return f"prohibited_spotify_reference:{key}"
        parsed = urlsplit(s)
        host = (parsed.hostname or "").lower()
        if any(host == dom or host.endswith("." + dom) for dom in SPOTIFY_URL_HOSTS):
            return f"prohibited_spotify_host:{host}"
        if "scdn.co" in s:
            return f"prohibited_spotify_cdn:{key}"
    return None


def _is_non_public_ip(ip_obj: ipaddress._BaseAddress) -> bool:
    return bool(
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _validate_public_http_url(url: str) -> Optional[str]:
    """
    Validate an http/https URL against SSRF targets.
    Returns an error reason string if unsafe, or None if valid & public.
    """
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        return f"unsafe_url_scheme:{scheme}"

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return "ssrf_missing_hostname"
    if host in BLOCKED_LOCAL_HOSTNAMES or host.endswith((".local", ".internal", ".localhost", ".localdomain")):
        return f"ssrf_blocked_internal_host:{host}"

    try:
        ip_obj = ipaddress.ip_address(host)
        if _is_non_public_ip(ip_obj):
            return f"ssrf_blocked_ip:{ip_obj}"
        return None
    except ValueError:
        pass

    if "." not in host:
        return f"ssrf_blocked_single_label_host:{host}"

    # DNS resolution check (blocks domains resolving to loopback/private/link-local IPs)
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            addr_str = info[4][0].split("%", 1)[0]
            try:
                resolved_ip = ipaddress.ip_address(addr_str)
                if _is_non_public_ip(resolved_ip):
                    return f"ssrf_blocked_resolved_ip:{resolved_ip}"
            except ValueError:
                continue
    except socket.gaierror:
        # Offline environments cannot resolve public domains like archive.org;
        # literal private IPs and internal hostnames are already blocked above.
        pass

    return None


def _is_valid_youtube_embed_url(url: Optional[str]) -> bool:
    """Return True iff `url` is a public HTTPS/HTTP YouTube embed URL."""
    if not url or not str(url).strip():
        return False
    raw = str(url).strip()
    if _validate_public_http_url(raw) is not None:
        return False
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if host not in YOUTUBE_EMBED_HOSTS:
        return False
    return bool(_YOUTUBE_EMBED_ID_RE.match(parsed.path or ""))


def _sanitize_public_external_url(url: Optional[str]) -> Optional[str]:
    """Return `url` if it passes SSRF and public HTTP/HTTPS validation, else None."""
    if not url or not str(url).strip():
        return None
    raw = str(url).strip()
    if _validate_public_http_url(raw) is not None:
        return None
    return raw


def _has_traversal_segments(raw_path: str) -> bool:
    if "\x00" in raw_path:
        return True
    decoded_once = unquote(raw_path)
    decoded_twice = unquote(decoded_once)
    for candidate in (raw_path, decoded_once, decoded_twice):
        normalized = candidate.replace("\\", "/")
        parts = [seg for seg in normalized.split("/") if seg]
        if ".." in parts:
            return True
    return False


def _is_silent_or_placeholder_file(path: Path) -> Tuple[bool, Optional[str]]:
    """
    Detect empty files, legacy silent placeholder MP3s (`cd0f7e9949f84e1f`),
    repeated MPEG dummy frames, or zero-amplitude WAV waveforms (including 24-bit PCM).
    """
    if not path.exists() or not path.is_file():
        return True, "audio_file_missing"

    raw = path.read_bytes()
    if len(raw) == 0:
        return True, "empty_audio_file"

    sha_prefix = hashlib.sha256(raw).hexdigest()[:16]
    if sha_prefix == LEGACY_SILENT_MP3_PREFIX:
        return True, f"legacy_silent_placeholder_rejected:{LEGACY_SILENT_MP3_PREFIX}"

    ext = path.suffix.lower()
    if ext == ".wav":
        try:
            with wave.open(str(path), "rb") as wf:
                frames = wf.readframes(wf.getnframes())
                sw = wf.getsampwidth()
                if sw == 2:
                    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
                elif sw == 3:
                    raw_u8 = np.frombuffer(frames, dtype=np.uint8).reshape(-1, 3)
                    padded = np.empty((raw_u8.shape[0], 4), dtype=np.uint8)
                    padded[:, 1:] = raw_u8
                    padded[:, 0] = 0
                    samples = (padded.view("<i4").ravel() >> 8).astype(np.float64) / 8388608.0
                elif sw == 4:
                    samples = np.frombuffer(frames, dtype=np.int32).astype(np.float64) / 2147483648.0
                elif sw == 1:
                    samples = (np.frombuffer(frames, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
                else:
                    return True, f"unsupported_wav_sample_width:{sw}"

                if samples.size == 0:
                    return True, "wav_zero_frames"
                rms = float(np.sqrt(np.mean(samples ** 2)))
                rms_dbfs = 20.0 * math.log10(rms) if rms > 1e-12 else -120.0
                if rms_dbfs < -55.0:
                    return True, f"silent_wav_rejected:rms_dbfs={rms_dbfs:.2f}"
                return False, None
        except Exception as exc:
            return True, f"wav_decode_error:{exc}"

    zero_frac = raw.count(0) / len(raw)
    dummy_sync = raw.count(b"\xff\xfb\x90\x00")
    if (ext == ".mp3" and zero_frac > 0.95 and dummy_sync > 0) or zero_frac > 0.98:
        return True, "silent_mpeg_placeholder_rejected"

    return False, None


class PlaybackService:
    """
    Provider-independent playback resolution and health state manager.
    """

    def __init__(
        self,
        *,
        data_dir: Optional[Path] = None,
        catalog_records: Optional[Iterable[Dict[str, Any]]] = None,
        verify_disk_assets: bool = True,
        allowed_roots: Optional[Sequence[Path]] = None,
    ) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else DATA_DIR
        self.verify_disk_assets = verify_disk_assets
        self._playback_lock = threading.RLock()
        self._records_by_id: Dict[str, Dict[str, Any]] = {}
        self._error_registry: Dict[str, Dict[str, str]] = {}
        self._user_error_registry: Dict[Tuple[str, str], str] = {}

        self._mount_map: Dict[str, Path] = {
            "/real-audio/": (self.data_dir / "real_catalog_previews").resolve(),
            "/real-assessment-audio/": (self.data_dir / "real_assessment_audio").resolve(),
            "/assessment-audio/": (self.data_dir / "assessment_audio").resolve(),
            "/audio/": (self.data_dir / "clips").resolve(),
        }
        default_roots = list(self._mount_map.values())
        self._allowed_roots: Tuple[Path, ...] = tuple(
            Path(r).resolve() for r in (allowed_roots if allowed_roots is not None else default_roots)
        )

        if catalog_records is not None:
            self.register_records(catalog_records)

    def load_catalog_file(self, path: Path) -> int:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            items = payload.get("tracks") or payload.get("clips") or []
        else:
            items = []
        self.register_records(items)
        return len(items)

    def register_records(self, records: Iterable[Dict[str, Any]]) -> None:
        with self._playback_lock:
            for rec in records:
                tid = str(rec.get("track_id") or rec.get("asset_id") or "").strip()
                if tid:
                    self._records_by_id[tid] = dict(rec)

    def has_record(self, track_id: str) -> bool:
        tid = str(track_id or "").strip()
        with self._playback_lock:
            return bool(tid and tid in self._records_by_id)

    def get_record(self, track_id: str) -> Optional[Dict[str, Any]]:
        tid = str(track_id or "").strip()
        with self._playback_lock:
            rec = self._records_by_id.get(tid)
            return dict(rec) if rec is not None else None

    def report_playback_error(
        self,
        track_id: str,
        reason: str = "playback_stream_error",
        user_id: Optional[str] = None,
    ) -> PlaybackResolution:
        """
        Record a runtime playback / expired-URL error so subsequent resolutions
        cleanly return `temporarily_unavailable` instead of falling back to fake audio.
        When `user_id` is supplied, isolate the transient error to `(user_id, track_id)`
        so one listener cannot poison the global catalog for other listeners.
        """
        with self._playback_lock:
            tid = str(track_id).strip()
            clean_reason = str(reason or "playback_stream_error").strip()
            uid = str(user_id).strip() if user_id is not None else ""
            if uid:
                self._user_error_registry[(uid, tid)] = clean_reason
            else:
                self._error_registry[tid] = {
                    "reason": clean_reason,
                    "reported_at_utc": datetime.now(timezone.utc).isoformat(),
                }
            rec = dict(self._records_by_id.get(tid, {"track_id": tid}))
            return self.resolve_track(rec, user_id=uid or None)

    def recover_track(
        self,
        track_id: str,
        *,
        new_playback_url: Optional[str] = None,
        new_availability_state: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> PlaybackResolution:
        """
        Clear a transient playback error (per-user when `user_id` is provided, or
        globally when `user_id` is None). Validates `new_availability_state` and
        `new_playback_url` before mutating any catalog state.
        """
        with self._playback_lock:
            tid = str(track_id).strip()
            uid = str(user_id).strip() if user_id is not None else ""

            if new_availability_state is not None:
                clean_state = str(new_availability_state).strip()
                if clean_state not in AVAILABILITY_STATES:
                    raise ValueError(f"Unrecognized availability state: {new_availability_state}")
            else:
                clean_state = None

            if new_playback_url is not None:
                clean_url = str(new_playback_url).strip()
                if not clean_url:
                    raise ValueError("new_playback_url cannot be empty.")
                spotify_err = _detect_spotify_contamination({"playback_url": clean_url})
                if spotify_err:
                    raise ValueError(f"Rejected unsafe recovery playback URL: {spotify_err}")
                url_kind, _, url_err = self._validate_candidate_url(clean_url)
                if url_kind == "invalid" or url_err is not None:
                    raise ValueError(f"Rejected unsafe recovery playback URL: {url_err or 'invalid_playback_url'}")
            else:
                clean_url = None

            if uid:
                self._user_error_registry.pop((uid, tid), None)
                rec = dict(self._records_by_id.get(tid, {"track_id": tid}))
                return self.resolve_track(rec, user_id=uid)

            self._error_registry.pop(tid, None)
            if clean_url is not None or clean_state is not None:
                stale_user_keys = [k for k in self._user_error_registry if k[1] == tid]
                for k in stale_user_keys:
                    self._user_error_registry.pop(k, None)
            rec = dict(self._records_by_id.get(tid, {"track_id": tid}))
            if clean_url is not None:
                rec["playback_url"] = clean_url
            if clean_state is not None:
                rec["availability_state"] = clean_state
            if tid in self._records_by_id:
                self._records_by_id[tid] = rec
            return self.resolve_track(rec)

    def _resolve_local_file(self, url_or_path: str) -> Tuple[Optional[Path], Optional[str]]:
        """
        Strictly resolve a mounted local audio URL or allowed file path.
        Returns `(resolved_path, error_reason)`. Never returns paths outside
        canonicalized mount bases or `self._allowed_roots`.
        """
        if _has_traversal_segments(url_or_path):
            return None, "path_traversal_rejected"

        for prefix, base_resolved in self._mount_map.items():
            if url_or_path.startswith(prefix):
                rel = unquote(url_or_path[len(prefix) :]).lstrip("/\\")
                if not rel or _has_traversal_segments(rel):
                    return None, "path_traversal_rejected"
                target = (base_resolved / rel).resolve()
                if not target.is_relative_to(base_resolved):
                    return None, "path_traversal_outside_mount"
                return target, None

        # Non-mount local path: only allow if strictly inside explicit self._allowed_roots
        parsed = urlsplit(url_or_path)
        if parsed.scheme and len(parsed.scheme) > 1:
            # Handled as URL elsewhere; never treat scheme URLs as local files
            return None, f"unsafe_url_scheme:{parsed.scheme.lower()}"

        raw_candidate = Path(unquote(url_or_path))
        if raw_candidate.is_absolute():
            resolved = raw_candidate.resolve()
            if any(resolved.is_relative_to(root) for root in self._allowed_roots):
                return resolved, None
            return None, "path_outside_allowed_roots"

        # Relative path fallback: resolve ONLY inside self.data_dir / allowed_roots
        for root in self._allowed_roots:
            resolved = (root / raw_candidate).resolve()
            if resolved.is_relative_to(root) and resolved.exists():
                return resolved, None
        data_resolved = self.data_dir.resolve()
        rel_in_data = (data_resolved / raw_candidate).resolve()
        if rel_in_data.is_relative_to(data_resolved) and any(
            rel_in_data.is_relative_to(root) for root in self._allowed_roots
        ):
            return rel_in_data, None
        return None, "path_outside_allowed_roots"

    def _validate_candidate_url(self, candidate_url: str) -> Tuple[str, Optional[Path], Optional[str]]:
        """
        Validate a candidate playback URL or local mount path BEFORE any disk check.
        Returns `(kind, local_path_or_none, error_reason_or_none)` where `kind` is
        `"local"`, `"remote"`, or `"invalid"`.
        """
        if any(candidate_url.startswith(prefix) for prefix in self._mount_map):
            local_path, err = self._resolve_local_file(candidate_url)
            if err:
                return "invalid", None, err
            return "local", local_path, None

        parsed = urlsplit(candidate_url)
        scheme = parsed.scheme.lower()

        # Windows drive letters like C:\... have len(scheme) == 1
        if scheme and len(scheme) > 1:
            if scheme in {"http", "https"}:
                ssrf_err = _validate_public_http_url(candidate_url)
                if ssrf_err:
                    return "invalid", None, ssrf_err
                return "remote", None, None
            return "invalid", None, f"unsafe_url_scheme:{scheme}"

        local_path, err = self._resolve_local_file(candidate_url)
        if err:
            return "invalid", None, err
        return "local", local_path, None

    def _extract_license_info(self, rec: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        license_id = rec.get("license_id") or rec.get("license") or rec.get("usage_rights")
        attribution = rec.get("attribution")
        source_id = rec.get("source_id") or rec.get("provenance")
        return (
            str(license_id).strip() if license_id else None,
            str(attribution).strip() if attribution else None,
            str(source_id).strip() if source_id else None,
        )

    def resolve_by_id(self, track_id: str, user_id: Optional[str] = None) -> PlaybackResolution:
        with self._playback_lock:
            tid = str(track_id).strip()
            if tid not in self._records_by_id:
                return PlaybackResolution(
                    track_id=tid,
                    availability_state="temporarily_unavailable",
                    playable=False,
                    playback_url=None,
                    is_preview=False,
                    duration_sec=None,
                    license_id=None,
                    attribution=None,
                    source_id=None,
                    mime_type=None,
                    error_reason="track_not_found",
                )
            return self.resolve_track(dict(self._records_by_id[tid]), user_id=user_id)

    def resolve_track(self, record: Dict[str, Any], user_id: Optional[str] = None) -> PlaybackResolution:
        tid = str(record.get("track_id") or record.get("asset_id") or "").strip()
        uid = str(user_id).strip() if user_id is not None else ""
        license_id, attribution, source_id = self._extract_license_info(record)
        duration_raw = record.get("duration_sec")
        duration_sec = float(duration_raw) if isinstance(duration_raw, (int, float)) else None

        candidate_url_raw = (
            record.get("playback_url")
            or record.get("local_audio_url")
            or record.get("audio_url")
            or record.get("preview_url")
            or record.get("url")
            or record.get("source_audio_url")
            or ""
        )
        candidate_url = str(candidate_url_raw).strip() or None

        # 1. Runtime error registry (per-user first, then global expired URL / stream failure)
        with self._playback_lock:
            user_err = self._user_error_registry.get((uid, tid)) if (tid and uid) else None
            global_err_entry = self._error_registry.get(tid) if tid else None

        if user_err is not None:
            return PlaybackResolution(
                track_id=tid,
                availability_state="temporarily_unavailable",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=user_err,
            )

        if global_err_entry is not None:
            err = global_err_entry["reason"]
            return PlaybackResolution(
                track_id=tid,
                availability_state="temporarily_unavailable",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=err,
            )

        # 2. Comprehensive Spotify & blocked-license check -> quarantined
        spotify_err = _detect_spotify_contamination(record)
        blocked_lic_err = _detect_blocked_license(
            [license_id, record.get("license_url"), record.get("usage_rights"), record.get("license")]
        )
        declared_state = str(record.get("availability_state") or record.get("availability") or "").strip()

        if spotify_err or blocked_lic_err or declared_state == "quarantined" or bool(record.get("quarantined")):
            return PlaybackResolution(
                track_id=tid,
                availability_state="quarantined",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=spotify_err or blocked_lic_err or str(record.get("error_reason") or "quarantined_record"),
            )

        # 3. Fail closed on unrecognized declared availability state
        declared_playback_mode = str(record.get("playback_mode") or "").strip().lower()
        raw_embed_url = str(record.get("embed_url") or "").strip() or None
        raw_external_url = str(record.get("external_url") or record.get("source_url") or "").strip() or None
        valid_embed_url = raw_embed_url if _is_valid_youtube_embed_url(raw_embed_url) else None
        safe_external_url = _sanitize_public_external_url(raw_external_url)

        is_external_discovery_state = declared_state in {"discovery_only", "external_handoff"}
        if declared_state and declared_state not in AVAILABILITY_STATES and not is_external_discovery_state:
            return PlaybackResolution(
                track_id=tid,
                availability_state="quarantined",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=f"unrecognized_availability_state:{declared_state}",
            )

        # 4. Explicit temporarily_unavailable
        if declared_state == "temporarily_unavailable":
            return PlaybackResolution(
                track_id=tid,
                availability_state="temporarily_unavailable",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=record.get("error_reason") or "source_temporarily_unavailable",
            )

        # 4b. YouTube embed discovery tracks (never masquerade as direct .mp3/.wav audio_url)
        if (declared_playback_mode == "youtube_embed" or valid_embed_url is not None) and declared_state != "rights_unverified":
            if valid_embed_url is None:
                return PlaybackResolution(
                    track_id=tid,
                    availability_state="metadata_only",
                    playable=False,
                    playback_url=None,
                    is_preview=False,
                    duration_sec=duration_sec,
                    license_id=license_id,
                    attribution=attribution,
                    source_id=source_id,
                    mime_type=None,
                    error_reason="invalid_youtube_embed_url",
                    playback_mode="external_handoff" if safe_external_url else None,
                    embed_url=None,
                    external_url=safe_external_url,
                )
            embed_state = declared_state if declared_state in PLAYABLE_STATES else "verified_playable"
            return PlaybackResolution(
                track_id=tid,
                availability_state=embed_state,
                playable=True,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=None,
                playback_mode="youtube_embed",
                embed_url=valid_embed_url,
                external_url=safe_external_url,
            )

        # 4c. Discovery-only / external_handoff tracks without embed
        if is_external_discovery_state or declared_playback_mode == "external_handoff":
            return PlaybackResolution(
                track_id=tid,
                availability_state="metadata_only",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=record.get("error_reason") or "discovery_only_external_handoff",
                playback_mode="external_handoff",
                embed_url=None,
                external_url=safe_external_url,
            )

        # 4d. Explicit metadata_only
        if declared_state == "metadata_only":
            return PlaybackResolution(
                track_id=tid,
                availability_state="metadata_only",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=record.get("error_reason") or "metadata_only_no_audio_rights",
                playback_mode="external_handoff" if safe_external_url else None,
                embed_url=None,
                external_url=safe_external_url,
            )

        # 5. Rights unverified / fail-closed license allowlist gate
        canonical_license = _canonicalize_allowed_license(license_id, record.get("license_url"))
        if declared_state == "rights_unverified" or canonical_license is None:
            return PlaybackResolution(
                track_id=tid,
                availability_state="rights_unverified",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=license_id,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=str(record.get("error_reason") or "unverified_or_non_allowlisted_license"),
            )

        # 6. No audio URL -> metadata_only
        if not candidate_url:
            return PlaybackResolution(
                track_id=tid,
                availability_state="metadata_only",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=canonical_license,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason="no_playable_audio_url",
            )

        # 7. Validate URL scheme, SSRF, and path traversal BEFORE any disk verification
        url_kind, local_path, url_err = self._validate_candidate_url(candidate_url)
        if url_kind == "invalid" or url_err is not None:
            return PlaybackResolution(
                track_id=tid,
                availability_state="quarantined",
                playable=False,
                playback_url=None,
                is_preview=False,
                duration_sec=duration_sec,
                license_id=canonical_license,
                attribution=attribution,
                source_id=source_id,
                mime_type=None,
                error_reason=url_err or "invalid_playback_url",
            )

        # 8. Verify local disk asset (rejects missing files and silent dummy MP3s!)
        if url_kind == "local" and local_path is not None and self.verify_disk_assets:
            if not local_path.exists():
                return PlaybackResolution(
                    track_id=tid,
                    availability_state="temporarily_unavailable",
                    playable=False,
                    playback_url=None,
                    is_preview=False,
                    duration_sec=duration_sec,
                    license_id=canonical_license,
                    attribution=attribution,
                    source_id=source_id,
                    mime_type=None,
                    error_reason=f"audio_file_missing:{local_path.name}",
                )
            is_bad, bad_reason = _is_silent_or_placeholder_file(local_path)
            if is_bad:
                return PlaybackResolution(
                    track_id=tid,
                    availability_state="metadata_only",
                    playable=False,
                    playback_url=None,
                    is_preview=False,
                    duration_sec=duration_sec,
                    license_id=canonical_license,
                    attribution=attribution,
                    source_id=source_id,
                    mime_type=None,
                    error_reason=bad_reason,
                )

        # 9. Valid playable or preview-only stream
        final_state = (
            declared_state
            if declared_state in PLAYABLE_STATES
            else ("verified_preview_only" if bool(record.get("is_preview")) else "verified_playable")
        )
        is_preview = True if final_state == "verified_preview_only" else bool(record.get("is_preview", False))

        return PlaybackResolution(
            track_id=tid,
            availability_state=final_state,
            playable=True,
            playback_url=candidate_url,
            is_preview=is_preview,
            duration_sec=duration_sec,
            license_id=canonical_license,
            attribution=attribution,
            source_id=source_id,
            mime_type=record.get("mime_type") or _infer_mime_type(candidate_url),
            error_reason=None,
            playback_mode="direct_audio",
            embed_url=None,
            external_url=safe_external_url,
        )

    def resolve_playback(
        self,
        track_id: Optional[str] = None,
        track: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
    ) -> PlaybackResolution:
        """Convenience wrapper resolving either an inline `track` dict or catalog `track_id`."""
        if track is not None:
            rec = dict(track)
            tid = str(track_id or "").strip()
            if tid and not rec.get("track_id") and not rec.get("asset_id"):
                rec["track_id"] = tid
            return self.resolve_track(rec, user_id=user_id)
        return self.resolve_by_id(str(track_id or "").strip(), user_id=user_id)


_VERSION_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("live", re.compile(r"(?:\b|\(|\[)(?:live|concert|session|unplugged|at\s+[a-z0-9\s]+festival)(?:\b|\)|\])", re.I)),
    ("remix", re.compile(r"(?:\b|\(|\[)(?:remix|rework|vip\s*mix|club\s*mix|dub\s*mix|edit\s+mix)(?:\b|\)|\])", re.I)),
    ("acoustic", re.compile(r"(?:\b|\(|\[)(?:acoustic|stripped)(?:\b|\)|\])", re.I)),
    ("cover", re.compile(r"(?:\b|\(|\[)(?:cover|tribute\s+to)(?:\b|\)|\])", re.I)),
    ("instrumental", re.compile(r"(?:\b|\(|\[)(?:instrumental|karaoke|backing\s+track)(?:\b|\)|\])", re.I)),
    ("radio_edit", re.compile(r"(?:\b|\(|\[)(?:radio\s+edit|clean\s+edit)(?:\b|\)|\])", re.I)),
)


def _detect_recording_version(record: Dict[str, Any]) -> str:
    """
    Detect normalized recording version (`original`, `live`, `acoustic`, `remix`,
    `cover`, `instrumental`, `radio_edit`). Uses `music_providers.detect_recording_version`
    when available, with deterministic local fallback.
    """
    explicit = str(record.get("recording_version") or record.get("version") or "").strip().lower()
    if explicit:
        return explicit

    title = str(record.get("track_name") or record.get("title") or record.get("name") or "")
    subtitle = str(record.get("subtitle") or record.get("version_tag") or "")
    album = record.get("album")
    tags = record.get("tags")

    try:
        import music_providers  # local optional import

        detector = getattr(music_providers, "detect_recording_version", None)
        if callable(detector):
            detected = detector(f"{title} {subtitle}".strip(), album=album, tags=tags)
            if isinstance(detected, str) and detected.strip():
                return detected.strip().lower()
    except Exception:
        pass

    blob = f"{title} {subtitle}".strip()
    for label, pattern in _VERSION_PATTERNS:
        if pattern.search(blob):
            return label
    return "original"


def _pin_youtube_nocookie_embed_url(url: Optional[str]) -> Optional[str]:
    """
    Validate and domain-pin a YouTube embed URL strictly to
    `https://www.youtube-nocookie.com/embed/{videoId}`.
    """
    if not url or not str(url).strip():
        return None
    raw = str(url).strip()
    if not _is_valid_youtube_embed_url(raw):
        return None
    parsed = urlsplit(raw)
    match = _YOUTUBE_EMBED_ID_RE.match(parsed.path or "")
    if not match:
        return None
    video_id = match.group(1)
    return f"https://www.youtube-nocookie.com/embed/{video_id}"


def _verify_youtube_embed_reachable(embed_url: str, timeout_sec: float = 2.0) -> bool:
    """Best-effort embed reachability check when `verify_embed=True`."""
    import urllib.error
    import urllib.request

    parsed = urlsplit(embed_url)
    match = _YOUTUBE_EMBED_ID_RE.match(parsed.path or "")
    if not match:
        return False
    video_id = match.group(1)
    oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
    req = urllib.request.Request(oembed_url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            return 200 <= int(getattr(resp, "status", 200)) < 400
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError):
        return False


def _is_music_youtube_link(url: Optional[str]) -> bool:
    if not url:
        return False
    parsed = urlsplit(str(url).strip())
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    return host in {"music.youtube.com", "www.music.youtube.com"}


def select_playback_route(
    track: Dict[str, Any],
    *,
    verify_embed: bool = False,
) -> Dict[str, Any]:
    """
    Select deterministic playback route for a track following M11.3 priority:
      1) matched `local_catalog` recording -> `local_audio`
      2) `jamendo` direct CC audio URL -> `jamendo_stream`
      3) `youtube_embed` (`youtube-nocookie.com/embed/{videoId}` domain-pinned) -> `youtube_embed`
      4) discovery-only `music.youtube.com` link -> `external_handoff`
      5) otherwise -> `unavailable`

    Never silently replaces a song with a different recording version (`live` vs `original`, etc.).
    """
    record = dict(track or {})
    tid = str(record.get("track_id") or record.get("id") or record.get("asset_id") or "unknown").strip()
    source_id = str(record.get("source_id") or record.get("provider_id") or record.get("provider") or "").strip() or None
    provider_id = str(record.get("provider_id") or record.get("provider") or source_id or "").strip().lower()
    license_id = str(record.get("license_id") or record.get("license") or "").strip() or None
    detected_version = _detect_recording_version(record)

    # 0. Spotify / blocked license / quarantined fail-closed guard
    spotify_err = _detect_spotify_contamination(record)
    blocked_lic_err = _detect_blocked_license(
        [license_id, record.get("license_url"), record.get("usage_rights"), record.get("license")]
    )
    declared_state = str(record.get("availability_state") or record.get("availability") or "").strip().lower()
    if spotify_err or blocked_lic_err or declared_state == "quarantined" or bool(record.get("quarantined")):
        return {
            "track_id": tid,
            "route": "unavailable",
            "playable": False,
            "playback_mode": None,
            "availability_state": "quarantined",
            "playback_url": None,
            "embed_url": None,
            "external_url": None,
            "recording_version": detected_version,
            "source_id": source_id,
            "license_id": license_id,
            "error_reason": spotify_err or blocked_lic_err or "quarantined_record",
        }

    # 0b. Recording version integrity guard (never silently swap live/remix/cover/acoustic for original)
    requested_version = str(
        record.get("requested_version") or record.get("expected_version") or record.get("target_version") or ""
    ).strip().lower()
    if requested_version and requested_version != detected_version:
        return {
            "track_id": tid,
            "route": "unavailable",
            "playable": False,
            "playback_mode": None,
            "availability_state": "metadata_only",
            "playback_url": None,
            "embed_url": None,
            "external_url": None,
            "recording_version": detected_version,
            "source_id": source_id,
            "license_id": license_id,
            "error_reason": f"recording_version_mismatch:expected={requested_version},actual={detected_version}",
        }

    if declared_state in {"rights_unverified", "temporarily_unavailable"}:
        return {
            "track_id": tid,
            "route": "unavailable",
            "playable": False,
            "playback_mode": None,
            "availability_state": declared_state,
            "playback_url": None,
            "embed_url": None,
            "external_url": None,
            "recording_version": detected_version,
            "source_id": source_id,
            "license_id": license_id,
            "error_reason": str(record.get("error_reason") or declared_state),
        }

    raw_external = str(record.get("external_url") or record.get("source_url") or "").strip() or None
    safe_external = _sanitize_public_external_url(raw_external)

    # 1) Matched local_catalog recording -> local_audio
    local_candidate = (
        record.get("local_audio_url")
        or record.get("playback_url")
        or record.get("audio_url")
        or record.get("url")
    )
    is_local_source = (
        provider_id == "local_catalog"
        or str(record.get("source") or "").strip().lower() == "local_catalog"
        or str(record.get("asset_class") or "").strip().lower() == "verified_real_recording"
        or (local_candidate and str(local_candidate).strip().startswith(("/real-audio/", "/audio/", "audio/")))
    )
    if is_local_source and local_candidate:
        cand_str = str(local_candidate).strip()
        canonical_lic = _canonicalize_allowed_license(license_id, record.get("license_url"))
        svc = PlaybackService(verify_disk_assets=False)
        kind, _, url_err = svc._validate_candidate_url(cand_str)
        if kind != "invalid" and url_err is None and (canonical_lic is not None or kind == "local"):
            return {
                "track_id": tid,
                "route": "local_audio",
                "playable": True,
                "playback_mode": "direct_audio",
                "availability_state": declared_state if declared_state in PLAYABLE_STATES else "verified_playable",
                "playback_url": cand_str,
                "embed_url": None,
                "external_url": safe_external,
                "recording_version": detected_version,
                "source_id": source_id or "local_catalog",
                "license_id": canonical_lic or license_id,
                "error_reason": None,
            }

    # 2) Jamendo direct CC audio URL -> jamendo_stream
    jamendo_candidate = record.get("audio_url") or record.get("playback_url") or record.get("stream_url") or record.get("url")
    is_jamendo = (
        provider_id == "jamendo"
        or "jamendo" in str(record.get("provenance") or "").lower()
        or "jamendo" in str(source_id or "").lower()
    )
    if is_jamendo and jamendo_candidate:
        cand_str = str(jamendo_candidate).strip()
        canonical_lic = _canonicalize_allowed_license(license_id, record.get("license_url"))
        if canonical_lic is not None and _validate_public_http_url(cand_str) is None:
            return {
                "track_id": tid,
                "route": "jamendo_stream",
                "playable": True,
                "playback_mode": "direct_audio",
                "availability_state": declared_state if declared_state in PLAYABLE_STATES else "verified_playable",
                "playback_url": cand_str,
                "embed_url": None,
                "external_url": safe_external,
                "recording_version": detected_version,
                "source_id": source_id or "jamendo",
                "license_id": canonical_lic,
                "error_reason": None,
            }

    # 3) YouTube embed (domain-pinned to youtube-nocookie.com/embed/{videoId}) -> youtube_embed
    raw_embed = str(record.get("embed_url") or "").strip() or None
    pinned_embed = _pin_youtube_nocookie_embed_url(raw_embed)
    if pinned_embed is not None:
        embed_ok = True
        if verify_embed:
            if record.get("embed_verified") is False:
                embed_ok = False
            elif record.get("embed_verified") is True:
                embed_ok = True
            else:
                embed_ok = _verify_youtube_embed_reachable(pinned_embed)
        if embed_ok:
            return {
                "track_id": tid,
                "route": "youtube_embed",
                "playable": True,
                "playback_mode": "youtube_embed",
                "availability_state": declared_state if declared_state in PLAYABLE_STATES else "verified_playable",
                "playback_url": None,
                "embed_url": pinned_embed,
                "external_url": safe_external,
                "recording_version": detected_version,
                "source_id": source_id or "youtube_embed",
                "license_id": license_id,
                "error_reason": None,
            }

    # 4) Discovery-only music.youtube.com link -> external_handoff
    if safe_external and (_is_music_youtube_link(safe_external) or str(record.get("playback_mode") or "").strip().lower() == "external_handoff"):
        return {
            "track_id": tid,
            "route": "external_handoff",
            "playable": False,
            "playback_mode": "external_handoff",
            "availability_state": "metadata_only",
            "playback_url": None,
            "embed_url": None,
            "external_url": safe_external,
            "recording_version": detected_version,
            "source_id": source_id,
            "license_id": license_id,
            "error_reason": "discovery_only_external_handoff",
        }

    # 5) Otherwise -> unavailable
    return {
        "track_id": tid,
        "route": "unavailable",
        "playable": False,
        "playback_mode": None,
        "availability_state": "metadata_only" if declared_state == "metadata_only" else "unavailable",
        "playback_url": None,
        "embed_url": None,
        "external_url": safe_external,
        "recording_version": detected_version,
        "source_id": source_id,
        "license_id": license_id,
        "error_reason": "no_eligible_playback_route",
    }


# ---------------------------------------------------------------------------
# M11.9: Playback Failure Classification, Identity Verification & Safe Recovery
# ---------------------------------------------------------------------------

_YOUTUBE_ERROR_CODE_MAP: Dict[int, Tuple[str, str]] = {
    2: ("unavailable", "invalid_video_id"),
    5: ("provider_error", "html5_player_error"),
    100: ("unavailable", "video_not_found_or_private"),
    101: ("embedding_restricted", "embedding_disabled_by_owner"),
    150: ("embedding_restricted", "embedding_disabled_by_owner"),
}

_REGION_ERROR_MARKERS: Tuple[str, ...] = (
    "region_restricted",
    "region",
    "geo_blocked",
    "geo-block",
    "geoblock",
    "geo block",
    "geo restricted",
    "geo-restricted",
    "country",
    "territory",
    "blocked in your",
    "not available in your",
)

_PROVIDER_TIMEOUT_MARKERS: Tuple[str, ...] = (
    "timeout",
    "timed out",
    "time out",
)

_PROVIDER_NETWORK_MARKERS: Tuple[str, ...] = (
    "network",
    "connection",
    "connect error",
    "dns",
    "offline",
    "rate limit",
    "too many requests",
    "service unavailable",
    "bad gateway",
    "gateway timeout",
    "html5",
    "provider_error",
    "502",
    "503",
    "504",
)

_EMBED_ERROR_MARKERS: Tuple[str, ...] = (
    "embedding_restricted",
    "embedding_disabled",
    "embed disabled",
    "embedding disabled",
    "playback on other websites",
    "not allowed to be embedded",
)

_UNAVAILABLE_ERROR_MARKERS: Tuple[str, ...] = (
    "video_not_found",
    "not found",
    "private",
    "deleted",
    "removed",
    "invalid_video_id",
    "unavailable",
)

_IDENTITY_STOPWORDS: frozenset[str] = frozenset({
    "the",
    "a",
    "an",
    "and",
    "of",
    "to",
    "in",
    "for",
    "on",
    "with",
    "feat",
    "ft",
    "featuring",
    "x",
    "vs",
    "by",
    "official",
    "video",
    "audio",
    "music",
    "lyric",
    "lyrics",
    "hd",
    "hq",
    "4k",
    "topic",
    "vevo",
    "version",
    "edit",
    "remaster",
    "remastered",
    "deluxe",
    "explicit",
    "clean",
    "single",
    "album",
    "radio",
})

_IDENTITY_DISQUALIFYING_PHRASES: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("karaoke", re.compile(r"\bkaraoke\b", re.I)),
    ("cover", re.compile(r"\bcover(?:ed)?\b", re.I)),
    ("reaction", re.compile(r"\breact(?:ion|s|ing)?\b", re.I)),
    ("type_beat", re.compile(r"\btype\s*beat\b", re.I)),
    ("parody", re.compile(r"\bparody\b", re.I)),
    ("tribute", re.compile(r"\btribute\b", re.I)),
    ("nightcore", re.compile(r"\bnightcore\b", re.I)),
    ("backing_track", re.compile(r"\bbacking\s+track\b", re.I)),
    ("tutorial", re.compile(r"\btutorial\b", re.I)),
)

_EDITION_NOISE_RE = re.compile(
    r"[\(\[]\s*(?:official(?:\s+(?:music|lyric|audio))?\s*(?:video|audio)?|"
    r"lyric(?:s)?\s*(?:video)?|"
    r"remaster(?:ed)?(?:\s+\d{4})?|"
    r"\d{4}\s+remaster(?:ed)?|"
    r"hd|hq|4k|explicit|clean|single\s+version|album\s+version|"
    r"(?:feat|ft|featuring)\.?\s+[^\]\)]+|"
    r"audio|visualizer)\s*[\)\]]",
    re.I,
)

_RECOVERABLE_STATUSES: frozenset[str] = frozenset({
    "embedding_restricted",
    "unavailable",
    "region_restricted",
    "provider_error",
})

MAX_RECOVERY_ATTEMPTS = 3


def is_valid_youtube_video_id(video_id: Any) -> bool:
    """Return True iff `video_id` is a strict 11-character YouTube video ID."""
    if not isinstance(video_id, str):
        return False
    return bool(YOUTUBE_VIDEO_ID_RE.match(video_id.strip()))


def _extract_youtube_video_id(value: Optional[str]) -> Optional[str]:
    """
    Extract and strictly validate an 11-character YouTube video ID from a raw ID,
    `/embed/{id}`, `watch?v={id}`, or `youtu.be/{id}` URL.
    """
    if not value or not isinstance(value, str):
        return None
    raw = value.strip()
    if is_valid_youtube_video_id(raw):
        return raw
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return None
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    path = parsed.path or ""
    if host in {"youtu.be", "www.youtu.be"}:
        candidate = path.strip("/").split("/", 1)[0]
        return candidate if is_valid_youtube_video_id(candidate) else None
    if host in {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "www.music.youtube.com",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    }:
        if path.startswith("/embed/"):
            candidate = path[len("/embed/") :].split("/", 1)[0]
            return candidate if is_valid_youtube_video_id(candidate) else None
        qs = parse_qs(parsed.query)
        v_list = qs.get("v")
        if v_list and is_valid_youtube_video_id(v_list[0]):
            return v_list[0].strip()
    return None


def classify_youtube_error(error_code: Any) -> Tuple[str, str]:
    """
    Map YouTube IFrame Player API error codes and descriptive failure strings
    to canonical `(playability_status, failure_reason)` tuples.

    Playability statuses are always members of `PLAYABILITY_STATUSES`:
      - `2` -> `("unavailable", "invalid_video_id")`
      - `5` -> `("provider_error", "html5_player_error")`
      - `100` -> `("unavailable", "video_not_found_or_private")`
      - `101`, `150` -> `("embedding_restricted", "embedding_disabled_by_owner")`
      - region / geo-block strings -> `("region_restricted", "region_restricted")`
      - timeout / network strings -> `("provider_error", ...)`
    """
    if isinstance(error_code, int) and not isinstance(error_code, bool):
        mapped = _YOUTUBE_ERROR_CODE_MAP.get(error_code)
        if mapped is not None:
            return mapped
        return ("provider_error", f"youtube_error_{error_code}")

    raw = str(error_code or "").strip()
    if not raw:
        return ("provider_error", "unknown_playback_error")

    if raw.isdigit():
        numeric_code = int(raw)
        mapped = _YOUTUBE_ERROR_CODE_MAP.get(numeric_code)
        if mapped is not None:
            return mapped
        return ("provider_error", f"youtube_error_{numeric_code}")

    low = raw.lower()
    if any(marker in low for marker in _REGION_ERROR_MARKERS):
        return ("region_restricted", "region_restricted")
    if any(marker in low for marker in _EMBED_ERROR_MARKERS):
        return ("embedding_restricted", "embedding_disabled_by_owner")
    if any(marker in low for marker in _PROVIDER_TIMEOUT_MARKERS):
        return ("provider_error", "provider_timeout")
    if any(marker in low for marker in _PROVIDER_NETWORK_MARKERS):
        return ("provider_error", "network_or_provider_error")
    if any(marker in low for marker in _UNAVAILABLE_ERROR_MARKERS):
        if "invalid" in low:
            return ("unavailable", "invalid_video_id")
        return ("unavailable", "video_not_found_or_private")

    return ("provider_error", "unknown_playback_error")


def _normalize_identity_text(text: str) -> str:
    """Fold accents/case, strip punctuation, and collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    ascii_folded = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", ascii_folded.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_core_tokens(text: str, *, strip_edition_noise: bool = False) -> List[str]:
    raw = str(text or "")
    if strip_edition_noise:
        raw = _EDITION_NOISE_RE.sub(" ", raw)
        # Also remove trailing remaster/feat phrases outside parens
        raw = re.sub(r"\s+-\s+(?:\d{4}\s+)?remaster(?:ed)?(?:\s+\d{4})?\b.*$", "", raw, flags=re.I)
        raw = re.sub(r"\s+(?:feat|ft|featuring)\.?\s+.*$", "", raw, flags=re.I)
    norm = _normalize_identity_text(raw)
    if not norm:
        return []
    tokens = [tok for tok in norm.split(" ") if tok and tok not in _IDENTITY_STOPWORDS]
    if not tokens:
        # Preserve original words if title consists solely of stopwords (e.g., "The One")
        tokens = [tok for tok in norm.split(" ") if tok]
    # Drop pure 4-digit year tokens added by remaster tags (e.g. "2011") unless title is purely numeric
    non_year = [tok for tok in tokens if not re.match(r"^(?:19|20)\d{2}$", tok)]
    return non_year if non_year else tokens


def verify_track_video_identity(
    expected_title: Optional[str],
    expected_artist: Optional[str],
    candidate_title: Optional[str],
    candidate_artist: Optional[str] = None,
) -> bool:
    """
    Verify that a candidate YouTube/provider video matches the expected song title
    and artist using normalized token matching.

    Rejects mismatched songs, mismatched artists, and derivative uploads
    (karaoke, cover, reaction, type beat, parody, tribute, nightcore, backing track,
    tutorial) unless explicitly present in the expected title/artist.
    """
    exp_title_raw = str(expected_title or "").strip()
    cand_title_raw = str(candidate_title or "").strip()
    exp_artist_raw = str(expected_artist or "").strip()
    cand_artist_raw = str(candidate_artist or "").strip()

    if not exp_title_raw or not cand_title_raw:
        return False

    expected_blob = f"{exp_title_raw} {exp_artist_raw}"
    candidate_blob = f"{cand_title_raw} {cand_artist_raw}"

    # 1. Reject disqualifying derivative uploads unless expected
    for _, pattern in _IDENTITY_DISQUALIFYING_PHRASES:
        if pattern.search(candidate_blob) and not pattern.search(expected_blob):
            return False

    # 2. Title token comparison (ignoring harmless remaster/official/feat noise)
    exp_title_tokens = set(_extract_core_tokens(exp_title_raw, strip_edition_noise=True))
    cand_title_tokens = set(_extract_core_tokens(cand_title_raw, strip_edition_noise=True))
    if not exp_title_tokens or not cand_title_tokens:
        return False

    overlap = exp_title_tokens & cand_title_tokens
    exp_coverage = len(overlap) / len(exp_title_tokens)
    cand_coverage = len(overlap) / len(cand_title_tokens)

    if len(exp_title_tokens) <= 2:
        if exp_coverage < 1.0:
            return False
    else:
        if exp_coverage < 0.75:
            return False

    # Reject titles dominated by extra unrelated song words (allowing "Artist - Title" format)
    if cand_coverage < 0.50:
        exp_artist_norm = _normalize_identity_text(exp_artist_raw)
        cand_title_sans_artist = cand_title_raw
        if exp_artist_norm:
            cand_artist_tokens = set(_extract_core_tokens(exp_artist_raw))
            cand_title_remaining = cand_title_tokens - cand_artist_tokens
            if cand_title_remaining:
                adjusted_coverage = len(exp_title_tokens & cand_title_remaining) / len(cand_title_remaining)
                if adjusted_coverage < 0.50:
                    return False
            else:
                return False
        else:
            return False
        del cand_title_sans_artist

    # 3. Artist token comparison when expected artist is provided
    if exp_artist_raw:
        exp_artist_tokens = set(_extract_core_tokens(exp_artist_raw))
        cand_artist_tokens = set(_extract_core_tokens(cand_artist_raw))
        cand_title_norm = _normalize_identity_text(cand_title_raw)
        exp_artist_norm = _normalize_identity_text(exp_artist_raw)

        if exp_artist_tokens:
            artist_overlap = exp_artist_tokens & cand_artist_tokens
            if not artist_overlap:
                # Allow YouTube titles formatted as "Artist - Title" when channel name differs
                if not (exp_artist_norm and exp_artist_norm in cand_title_norm):
                    return False

    return True


def _extract_candidate_fields(item: Any) -> Dict[str, Any]:
    """Normalize a `ProviderTrack` or dict candidate into a plain field dictionary."""
    if isinstance(item, dict):
        data = item
    elif hasattr(item, "to_dict") and callable(item.to_dict):
        data = item.to_dict()
    else:
        data = {
            "provider_id": getattr(item, "provider_id", None),
            "external_id": getattr(item, "external_id", None),
            "video_id": getattr(item, "video_id", None),
            "track_name": getattr(item, "track_name", None) or getattr(item, "title", None),
            "artist_name": getattr(item, "artist_name", None) or getattr(item, "artist", None),
            "embed_url": getattr(item, "embed_url", None),
            "external_url": getattr(item, "external_url", None),
            "playback_mode": getattr(item, "playback_mode", None),
            "artwork_url": getattr(item, "artwork_url", None),
            "duration_sec": getattr(item, "duration_sec", None),
        }

    raw_vid = (
        data.get("video_id")
        or _extract_youtube_video_id(data.get("external_id"))
        or _extract_youtube_video_id(data.get("embed_url"))
        or _extract_youtube_video_id(data.get("external_url"))
        or _extract_youtube_video_id(data.get("source_url"))
    )
    video_id = str(raw_vid).strip() if raw_vid and is_valid_youtube_video_id(str(raw_vid).strip()) else None
    title = str(data.get("track_name") or data.get("title") or data.get("name") or "").strip()
    artist = str(data.get("artist_name") or data.get("artist") or "").strip()
    provider_id = str(data.get("provider_id") or data.get("provider") or "ytmusic_discovery").strip()

    return {
        "video_id": video_id,
        "track_name": title,
        "artist_name": artist,
        "provider_id": provider_id,
        "external_url": _sanitize_public_external_url(data.get("external_url") or data.get("source_url")),
        "artwork_url": data.get("artwork_url"),
        "duration_sec": data.get("duration_sec"),
    }


def _call_router_search(router: Any, query: str, limit: int = 10) -> List[Any]:
    """Invoke router.search with `strict_video_id=True`, falling back for simpler test doubles."""
    try:
        res = router.search(query, limit=limit, strict_video_id=True)
    except TypeError:
        res = router.search(query, limit=limit)
    if res is None:
        return []
    return list(res)


def recover_playback_track(
    track: Dict[str, Any],
    *,
    error_code: Any = None,
    failure_reason: Optional[str] = None,
    failed_video_ids: Optional[Iterable[str]] = None,
    router: Any = None,
    max_attempts: int = 2,
    backoff_base_sec: float = 0.0,
) -> Dict[str, Any]:
    """
    Attempt bounded, identity-verified recovery for a track whose playback failed.

    Returns:
      {
        "recovered": bool,
        "playability_status": str (member of PLAYABILITY_STATUSES),
        "failure_reason": str,
        "candidate": Optional[Dict[str, Any]],
        "attempts": int,
        "fallback_external_url": Optional[str],
      }

    Guarantees:
      - `max_attempts` is strictly clamped to `[1, 3]`.
      - Excludes all known failed video IDs (from both `failed_video_ids` and `track`).
      - Never replaces a track with a different song or derivative upload
        (`verify_track_video_identity` must pass).
      - Never fabricates video IDs or extracts/downloads YouTube audio.
    """
    record = dict(track or {})
    if error_code is not None:
        classified_status, classified_reason = classify_youtube_error(error_code)
    elif failure_reason:
        classified_status, classified_reason = classify_youtube_error(failure_reason)
    else:
        classified_status, classified_reason = ("unavailable", "playback_failure")

    final_failure_reason = str(failure_reason or classified_reason).strip() or classified_reason

    expected_title = str(record.get("track_name") or record.get("title") or record.get("name") or "").strip()
    expected_artist = str(record.get("artist_name") or record.get("artist") or "").strip()

    # Build safe external fallback link for manual handoff.
    fallback_external_url = _sanitize_public_external_url(
        record.get("external_url") or record.get("source_url")
    )
    if not fallback_external_url and expected_title:
        search_terms = f"{expected_title} {expected_artist}".strip()
        fallback_external_url = f"https://music.youtube.com/search?q={quote_plus(search_terms)}"

    excluded_ids: set[str] = set()
    for fid in failed_video_ids or ():
        extracted = _extract_youtube_video_id(str(fid)) if fid is not None else None
        if extracted:
            excluded_ids.add(extracted)
    for field_name in ("video_id", "external_id", "embed_url", "external_url", "source_url"):
        val = record.get(field_name)
        extracted = _extract_youtube_video_id(str(val)) if val is not None else None
        if extracted:
            excluded_ids.add(extracted)

    if classified_status not in _RECOVERABLE_STATUSES or not expected_title:
        return {
            "recovered": False,
            "playability_status": "unavailable",
            "failure_reason": final_failure_reason,
            "candidate": None,
            "attempts": 0,
            "fallback_external_url": fallback_external_url,
        }

    bounded_attempts = max(1, min(int(max_attempts), MAX_RECOVERY_ATTEMPTS))

    active_router = router
    if active_router is None:
        try:
            import music_providers

            get_router = getattr(music_providers, "get_default_router", None)
            if callable(get_router):
                active_router = get_router()
        except Exception:
            active_router = None

    if active_router is None:
        return {
            "recovered": False,
            "playability_status": "unavailable",
            "failure_reason": final_failure_reason,
            "candidate": None,
            "attempts": 0,
            "fallback_external_url": fallback_external_url,
        }

    queries: List[str] = []
    primary_query = f"{expected_title} {expected_artist}".strip()
    if primary_query:
        queries.append(primary_query)
    if expected_title and expected_title != primary_query:
        queries.append(f"{expected_title} {expected_artist} official audio".strip())
        queries.append(expected_title)
    else:
        queries.append(f"{expected_title} official audio".strip())

    attempts_used = 0
    for attempt in range(1, bounded_attempts + 1):
        if attempt > 1 and backoff_base_sec > 0:
            delay = min(float(backoff_base_sec) * (2 ** (attempt - 2)), 2.0)
            time.sleep(delay)

        attempts_used = attempt
        query = queries[(attempt - 1) % len(queries)]

        try:
            candidates = _call_router_search(active_router, query, limit=10)
        except Exception:
            continue

        for raw_candidate in candidates:
            cand = _extract_candidate_fields(raw_candidate)
            vid = cand.get("video_id")
            if not vid or not is_valid_youtube_video_id(vid):
                continue
            if vid in excluded_ids:
                continue
            if not verify_track_video_identity(
                expected_title,
                expected_artist,
                cand.get("track_name"),
                cand.get("artist_name"),
            ):
                continue

            embed_url = f"https://www.youtube-nocookie.com/embed/{vid}"
            ext_url = cand.get("external_url") or f"https://music.youtube.com/watch?v={vid}"
            recovered_candidate = {
                "video_id": vid,
                "track_name": cand.get("track_name"),
                "artist_name": cand.get("artist_name"),
                "provider_id": cand.get("provider_id"),
                "playback_mode": "youtube_embed",
                "embed_url": embed_url,
                "external_url": ext_url,
                "artwork_url": cand.get("artwork_url"),
                "duration_sec": cand.get("duration_sec"),
                "playability_status": "playable",
                "identity_verified": True,
            }
            return {
                "recovered": True,
                "playability_status": "playable",
                "failure_reason": final_failure_reason,
                "candidate": recovered_candidate,
                "attempts": attempts_used,
                "fallback_external_url": fallback_external_url or ext_url,
            }

    return {
        "recovered": False,
        "playability_status": "unavailable",
        "failure_reason": final_failure_reason,
        "candidate": None,
        "attempts": attempts_used,
        "fallback_external_url": fallback_external_url,
    }
