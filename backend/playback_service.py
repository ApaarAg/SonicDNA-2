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

Enforces:
- Strict rejection of legacy silent placeholder MP3s (`cd0f7e9949f84e1f` hash,
  zero-amplitude waveforms, repeated silent MPEG frames, empty files).
- Strict license & provenance gating (`-NC`, `-ND`, missing rights, Spotify URLs).
- Explicit `report_playback_error(track_id, reason)` & expired-URL recovery so broken
  streams transition cleanly to `temporarily_unavailable` instead of silent fake fallback.
"""

from __future__ import annotations

import hashlib
import json
import math
import wave
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import unquote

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

BLOCKED_LICENSE_TOKENS: Tuple[str, ...] = (
    "-nc",
    "-nd",
    "by-nc",
    "by-nd",
    "noncommercial",
    "noderivatives",
    "spotify",
)

BLOCKED_URL_TOKENS: Tuple[str, ...] = (
    "spotify:",
    "open.spotify.com",
    "p.scdn.co",
    "api.spotify.com",
)

MIME_BY_EXT: Dict[str, str] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
}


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


def _is_silent_or_placeholder_file(path: Path) -> Tuple[bool, Optional[str]]:
    """
    Detect empty files, legacy silent placeholder MP3s (`cd0f7e9949f84e1f`),
    repeated MPEG dummy frames, or zero-amplitude WAV waveforms.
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
                elif sw == 4:
                    samples = np.frombuffer(frames, dtype=np.int32).astype(np.float64) / 2147483648.0
                else:
                    samples = (np.frombuffer(frames, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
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
    ) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else DATA_DIR
        self.verify_disk_assets = verify_disk_assets
        self._records_by_id: Dict[str, Dict[str, Any]] = {}
        self._error_registry: Dict[str, Dict[str, str]] = {}

        self._mount_map: Dict[str, Path] = {
            "/real-audio/": self.data_dir / "real_catalog_previews",
            "/real-assessment-audio/": self.data_dir / "real_assessment_audio",
            "/assessment-audio/": self.data_dir / "assessment_audio",
            "/audio/": self.data_dir / "clips",
        }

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
        for rec in records:
            tid = str(rec.get("track_id") or rec.get("asset_id") or "").strip()
            if tid:
                self._records_by_id[tid] = dict(rec)

    def report_playback_error(self, track_id: str, reason: str = "playback_stream_error") -> PlaybackResolution:
        """
        Record a runtime playback / expired-URL error so subsequent resolutions
        cleanly return `temporarily_unavailable` instead of falling back to fake audio.
        """
        tid = str(track_id).strip()
        clean_reason = str(reason or "playback_stream_error").strip()
        self._error_registry[tid] = {
            "reason": clean_reason,
            "reported_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        rec = self._records_by_id.get(tid, {"track_id": tid})
        return self.resolve_track(rec)

    def recover_track(
        self,
        track_id: str,
        *,
        new_playback_url: Optional[str] = None,
        new_availability_state: Optional[str] = None,
    ) -> PlaybackResolution:
        """Clear a transient playback error (e.g. after refreshing an expired URL)."""
        tid = str(track_id).strip()
        self._error_registry.pop(tid, None)
        rec = dict(self._records_by_id.get(tid, {"track_id": tid}))
        if new_playback_url is not None:
            rec["playback_url"] = new_playback_url
        if new_availability_state is not None:
            rec["availability_state"] = new_availability_state
        if tid in self._records_by_id:
            self._records_by_id[tid] = rec
        return self.resolve_track(rec)

    def _resolve_local_file(self, url_or_path: str) -> Optional[Path]:
        for prefix, base_dir in self._mount_map.items():
            if url_or_path.startswith(prefix):
                rel = unquote(url_or_path[len(prefix) :]).lstrip("/\\")
                return base_dir / rel
        if url_or_path.startswith(("http://", "https://", "spotify:")):
            return None
        candidate = Path(url_or_path)
        if candidate.is_absolute():
            return candidate
        rel_candidate = self.data_dir / url_or_path.lstrip("/\\")
        if rel_candidate.exists():
            return rel_candidate
        backend_candidate = BACKEND_DIR / url_or_path.lstrip("/\\")
        if backend_candidate.exists():
            return backend_candidate
        return candidate

    def _extract_license_info(self, rec: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        license_id = rec.get("license_id") or rec.get("license") or rec.get("usage_rights")
        attribution = rec.get("attribution")
        source_id = rec.get("source_id") or rec.get("provenance")
        return (
            str(license_id).strip() if license_id else None,
            str(attribution).strip() if attribution else None,
            str(source_id).strip() if source_id else None,
        )

    def _has_blocked_license_or_source(
        self,
        rec: Dict[str, Any],
        license_id: Optional[str],
        source_id: Optional[str],
        candidate_url: Optional[str],
    ) -> Optional[str]:
        lic_low = (license_id or "").lower()
        src_low = (source_id or "").lower()
        url_low = (candidate_url or "").lower()
        lic_url_low = str(rec.get("license_url") or "").lower()

        for tok in BLOCKED_LICENSE_TOKENS:
            if tok in lic_low or tok in lic_url_low:
                return f"blocked_license:{tok}"
        if "spotify" in src_low:
            return "blocked_source:spotify"
        for tok in BLOCKED_URL_TOKENS:
            if tok in url_low:
                return f"blocked_url:{tok}"
        return None

    def resolve_by_id(self, track_id: str) -> PlaybackResolution:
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
        return self.resolve_track(self._records_by_id[tid])

    def resolve_track(self, record: Dict[str, Any]) -> PlaybackResolution:
        tid = str(record.get("track_id") or record.get("asset_id") or "").strip()
        license_id, attribution, source_id = self._extract_license_info(record)
        duration_raw = record.get("duration_sec")
        duration_sec = float(duration_raw) if isinstance(duration_raw, (int, float)) else None

        candidate_url_raw = (
            record.get("playback_url")
            or record.get("local_audio_url")
            or record.get("audio_url")
            or record.get("preview_url")
            or record.get("source_audio_url")
            or ""
        )
        candidate_url = str(candidate_url_raw).strip() or None

        # 1. Runtime error registry (expired URL / stream failure)
        if tid and tid in self._error_registry:
            err = self._error_registry[tid]["reason"]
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

        # 2. License / prohibited-source gate -> quarantined
        blocked_reason = self._has_blocked_license_or_source(record, license_id, source_id, candidate_url)
        declared_state = str(record.get("availability_state") or record.get("availability") or "").strip()
        if blocked_reason or declared_state == "quarantined" or bool(record.get("quarantined")):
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
                error_reason=blocked_reason or str(record.get("error_reason") or "quarantined_record"),
            )

        # 3. Rights unverified gate
        if declared_state == "rights_unverified" or (candidate_url and not license_id):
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
                error_reason=str(record.get("error_reason") or "missing_or_unverified_license"),
            )

        # 4. Explicit metadata_only or temporarily_unavailable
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
            )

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

        # 5. No audio URL -> metadata_only
        if not candidate_url:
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
                error_reason="no_playable_audio_url",
            )

        # 6. Verify local disk asset (rejects missing files and silent dummy MP3s!)
        local_path = self._resolve_local_file(candidate_url)
        if local_path is not None and self.verify_disk_assets:
            if not local_path.exists():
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
                    license_id=license_id,
                    attribution=attribution,
                    source_id=source_id,
                    mime_type=None,
                    error_reason=bad_reason,
                )

        # 7. Valid playable or preview-only stream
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
            license_id=license_id,
            attribution=attribution,
            source_id=source_id,
            mime_type=record.get("mime_type") or _infer_mime_type(candidate_url),
            error_reason=None,
        )
