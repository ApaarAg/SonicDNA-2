"""
expand_catalog_m10.py — M10 Reproducible Real Music Catalog Builder (>= 500 Playable IA Tracks).

Discovers, license-verifies, HTTP-Range-probes, DSP-samples (via miniaudio),
deduplicates, and persists verified CC0 / PDM-1.0 / CC-BY-3.0 / CC-BY-4.0
Internet Archive recordings into `backend/data/real_music_catalog_extended.json`
WITHOUT modifying `backend/data/real_music_catalog.json` (the 24 M9 local WAVs).

Usage:
    python expand_catalog_m10.py --target-extended 520 --workers 8
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import quote, urljoin

import httpx
import miniaudio
import numpy as np

from audio_feature_extractor import (
    NON_INFERABLE_FROM_AUDIO,
    extract_dsp_metrics,
    map_dsp_to_16d,
)
from catalog_pipeline import (
    CatalogIngestionPipeline,
    InternetArchiveCatalogAdapter,
    JsonCatalogAdapter,
    derive_16d_dimensions_from_metadata,
    detect_blocked_license_tokens,
    is_cover_song_metadata,
    normalize_license_id,
    validate_remote_url,
)
from independent_catalog import CANONICAL_DIMENSIONS
from real_catalog import (
    DEFAULT_EXTENDED_REAL_CATALOG_PATH,
    DEFAULT_REAL_CATALOG_PATH,
    _norm_dedupe_text,
    _track_source_audio_url,
    load_real_catalog,
    save_real_catalog,
    validate_real_catalog_record,
)

CATALOG_VERSION_M10 = "4.0.0-real-ia-extended"
RANGE_SAMPLE_BYTES = 393216  # 384 KiB initial Range probe for HTTP + miniaudio DSP
MIN_FILE_SIZE_BYTES = 10_001
ALLOWED_LICENSES = frozenset({"CC0-1.0", "PDM-1.0", "CC-BY-3.0", "CC-BY-4.0"})
ALLOWED_AUDIO_EXTS = (".mp3", ".ogg")
REGION_PROVENANCE = "not_specified_by_source"

# Curated verified open-license Internet Archive items (all checked for CC0/PDM/CC-BY 3.0/4.0)
CURATED_IA_COLLECTION_HINTS: Dict[str, Dict[str, Any]] = {
    "musopen-chopin": {
        "genre": "classical",
        "subgenre": "solo piano",
        "language": "Instrumental",
        "mood_tags": ["classical", "piano", "romantic", "focus"],
    },
    "CalmPills": {
        "genre": "ambient",
        "subgenre": "calm ambient",
        "language": "Instrumental",
        "mood_tags": ["ambient", "calm", "meditative", "focus"],
    },
    "Incompetech": {
        "genre": "electronic",
        "subgenre": "royalty-free instrumental",
        "language": "Instrumental",
        "mood_tags": ["cinematic", "instrumental", "eclectic"],
    },
    "bonus-beat-blast-2011": {
        "genre": "electronic",
        "subgenre": "beats & indie electronic",
        "language": "Instrumental",
        "mood_tags": ["electronic", "beats", "indie", "groovy"],
    },
    "NicolasFalcon-NicolasFalconaaahh011": {
        "genre": "indie",
        "subgenre": "indie folk vocal",
        "language": "English",
        "mood_tags": ["indie", "vocal", "acoustic"],
    },
    "Nye-JackrabbitEp": {
        "genre": "indie",
        "subgenre": "indie rock",
        "language": "English",
        "mood_tags": ["indie", "rock", "guitar"],
    },
    "llorar": {
        "genre": "latin",
        "subgenre": "indie acoustic",
        "language": "Spanish",
        "mood_tags": ["latin", "acoustic", "intimate"],
    },
    "senility": {
        "genre": "ambient",
        "subgenre": "piano ambient",
        "language": "Instrumental",
        "mood_tags": ["ambient", "calm", "piano"],
    },
    "SweetDream_690": {
        "genre": "ambient",
        "subgenre": "dreamy ambient",
        "language": "Instrumental",
        "mood_tags": ["ambient", "dreamy", "calm"],
    },
    "analogues-of-infinity": {
        "genre": "jazz",
        "subgenre": "experimental jazz guitar",
        "language": "Instrumental",
        "mood_tags": ["jazz", "guitar", "improvised"],
    },
    "tokyo-music-walker-moonbeams": {
        "genre": "lo-fi",
        "subgenre": "chillhop instrumental",
        "language": "Instrumental",
        "mood_tags": ["lo-fi", "chill", "study"],
    },
    "outro-lado-do-brasil": {
        "genre": "latin",
        "subgenre": "latin house",
        "language": "Instrumental",
        "mood_tags": ["latin", "house", "brazilian", "groovy"],
    },
    "vaibhav-archive-music-steven-mon": {
        "genre": "electronic",
        "subgenre": "creative commons electronic",
        "language": "Unspecified",
        "mood_tags": ["electronic", "indie", "creative-commons"],
    },
    "vaibhav-archive-music-y-e-t": {
        "genre": "electronic",
        "subgenre": "creative commons electronic",
        "language": "Unspecified",
        "mood_tags": ["electronic", "ambient", "creative-commons"],
    },
    "vaibhav-archive-music-sylvain-carton": {
        "genre": "jazz",
        "subgenre": "creative commons jazz",
        "language": "Unspecified",
        "mood_tags": ["jazz", "instrumental", "creative-commons"],
    },
    "matthew-c-wright-2002-home-for-a-week-with-gray-treefrog-sounds": {
        "genre": "folk",
        "subgenre": "instrumental guitar",
        "language": "Instrumental",
        "mood_tags": ["folk", "guitar", "acoustic"],
    },
    "matthew-c-wright-1998-cold-and-damp-with-gray-treefrog-sounds": {
        "genre": "folk",
        "subgenre": "instrumental guitar",
        "language": "Instrumental",
        "mood_tags": ["folk", "guitar", "acoustic"],
    },
    "badpanda006": {
        "genre": "electronic",
        "subgenre": "downtempo netlabel",
        "language": "Instrumental",
        "mood_tags": ["electronic", "downtempo", "netlabel"],
    },
    "Ananta_Live": {
        "genre": "ambient",
        "subgenre": "ambient soundscape",
        "language": "Instrumental",
        "mood_tags": ["ambient", "calm", "live"],
    },
    "AIOT_YesAnd": {
        "genre": "indie",
        "subgenre": "shoegaze electronic",
        "language": "Instrumental",
        "mood_tags": ["indie", "shoegaze", "ambient"],
    },
    "SRS10814": {
        "genre": "ambient",
        "subgenre": "ambient drone",
        "language": "Instrumental",
        "mood_tags": ["ambient", "electronic", "drone"],
    },
    "BeyondOut": {
        "genre": "electronic",
        "subgenre": "idm glitch",
        "language": "Instrumental",
        "mood_tags": ["electronic", "idm", "ambient"],
    },
}

_LICENSE_CLAUSE = (
    '('
    'licenseurl:"http://creativecommons.org/publicdomain/zero/1.0/" OR '
    'licenseurl:"https://creativecommons.org/publicdomain/zero/1.0/" OR '
    'licenseurl:"http://creativecommons.org/publicdomain/mark/1.0/" OR '
    'licenseurl:"https://creativecommons.org/publicdomain/mark/1.0/" OR '
    'licenseurl:"http://creativecommons.org/licenses/by/4.0/" OR '
    'licenseurl:"https://creativecommons.org/licenses/by/4.0/" OR '
    'licenseurl:"http://creativecommons.org/licenses/by/3.0/" OR '
    'licenseurl:"https://creativecommons.org/licenses/by/3.0/"'
    ') AND -licenseurl:*nc* AND -licenseurl:*nd*'
)

_EXCLUSION_CLAUSE = (
    "-subject:podcast -subject:audiobook -subject:bioacoustics -subject:sermon "
    "-subject:interview -subject:lecture -subject:speech -subject:\"field recording\" "
    "-subject:\"sound effects\" -subject:radio -subject:bird -subject:noise "
    "-subject:grind -subject:gore -subject:porn -subject:\"harsh noise\" -subject:rac"
)

SEARCH_QUERIES: Tuple[Tuple[str, str], ...] = (
    ("indie", f"mediatype:audio AND collection:netlabels AND (subject:rock OR subject:indie OR subject:folk OR subject:acoustic OR subject:pop) AND {_EXCLUSION_CLAUSE} AND {_LICENSE_CLAUSE}"),
    ("jazz", f"mediatype:audio AND collection:netlabels AND (subject:jazz OR subject:funk OR subject:world OR subject:latin OR subject:lofi OR subject:chill) AND {_EXCLUSION_CLAUSE} AND {_LICENSE_CLAUSE}"),
    ("ambient", f"mediatype:audio AND collection:netlabels AND (subject:ambient OR subject:classical OR subject:piano OR subject:downtempo) AND {_EXCLUSION_CLAUSE} AND {_LICENSE_CLAUSE}"),
    ("electronic", f"mediatype:audio AND collection:netlabels AND (subject:electronic OR subject:house OR subject:techno OR subject:synth OR subject:idm) AND {_EXCLUSION_CLAUSE} AND {_LICENSE_CLAUSE}"),
    ("folk", f"mediatype:audio AND subject:\"free music archive\" AND (subject:folk OR subject:jazz OR subject:classical OR subject:ambient OR subject:rock) AND {_EXCLUSION_CLAUSE} AND {_LICENSE_CLAUSE}"),
)

NON_MUSIC_RE = re.compile(
    r"\b(podcast|audiobook|bioacoustic|bird\s*call|ornithology|sermon|lecture|"
    r"interview|radio\s+show|episode\s+\d+|sound\s+effect|sfx|field\s+recording|"
    r"chapter\s+\d+|spoken\s+word|news\s+broadcast|ai\s+music|algorithmic\s+noise|"
    r"shitpost|fuckin|porn|gore|grindcore|harsh\s+noise|afrs-|tom\s+waits|vulfpeck|"
    r"velvet\s+negroni|raw-wav|bootleg)\b",
    re.IGNORECASE,
)

INSTRUMENTAL_TAG_RE = re.compile(
    r"\b(instrumental|solo\s+piano|piano|classical|ambient|orchestral|symphony|"
    r"sonata|nocturne|prelude|etude|mazurka|chiptune|beats|lo-fi|lofi)\b",
    re.IGNORECASE,
)

LANGUAGE_MAP: Dict[str, str] = {
    "eng": "English",
    "en": "English",
    "en-us": "English",
    "en-gb": "English",
    "english": "English",
    "spa": "Spanish",
    "es": "Spanish",
    "spanish": "Spanish",
    "fra": "French",
    "fre": "French",
    "fr": "French",
    "french": "French",
    "por": "Portuguese",
    "pt": "Portuguese",
    "portuguese": "Portuguese",
    "deu": "German",
    "ger": "German",
    "de": "German",
    "german": "German",
    "ita": "Italian",
    "it": "Italian",
    "italian": "Italian",
    "jpn": "Japanese",
    "ja": "Japanese",
    "japanese": "Japanese",
    "kor": "Korean",
    "ko": "Korean",
    "korean": "Korean",
    "zxx": "Instrumental",
    "none": "Instrumental",
    "no linguistic content": "Instrumental",
    "instrumental": "Instrumental",
}


def _infer_honest_language(
    raw_lang: Any,
    *,
    collection_id: str,
    title: str,
    tags: Sequence[str],
    description: str = "",
) -> str:
    hint = CURATED_IA_COLLECTION_HINTS.get(collection_id)
    if hint and hint.get("language"):
        return str(hint["language"])

    lang_val = str(raw_lang or "").strip()
    if lang_val:
        norm = LANGUAGE_MAP.get(lang_val.lower())
        if norm:
            return norm
        if len(lang_val) >= 3 and lang_val.isalpha():
            return lang_val.capitalize()

    blob = " ".join([title, *tags, description])
    if INSTRUMENTAL_TAG_RE.search(blob):
        return "Instrumental"
    return "Unspecified"


def _infer_clean_genre(
    *,
    collection_id: str,
    query_genre: Optional[str],
    tags: Sequence[str],
    title: str,
) -> str:
    hint = CURATED_IA_COLLECTION_HINTS.get(collection_id)
    if hint and hint.get("genre"):
        if collection_id == "Incompetech":
            blob = f"{title} {' '.join(tags)}".lower()
            if any(k in blob for k in ("jazz", "swing", "bossa")):
                return "jazz"
            if any(k in blob for k in ("rock", "metal", "punk")):
                return "rock"
            if any(k in blob for k in ("folk", "celtic", "acoustic", "country")):
                return "folk"
            if any(k in blob for k in ("8bit", "8-bit", "chiptune", "arcade")):
                return "chiptune"
            if any(k in blob for k in ("latin", "salsa", "samba", "tango")):
                return "latin"
            if any(k in blob for k in ("classical", "string", "orchestra", "baroque", "waltz")):
                return "classical"
            if any(k in blob for k in ("ambient", "calm", "meditat", "drone")):
                return "ambient"
        return str(hint["genre"])

    if query_genre:
        return query_genre
    known = (
        ("classical", ("classical", "piano", "baroque", "chamber", "symphony", "sonata")),
        ("jazz", ("jazz", "bebop", "swing", "blues", "funk")),
        ("ambient", ("ambient", "drone", "chillout", "meditation", "soundscape")),
        ("lo-fi", ("lofi", "lo-fi", "chillhop")),
        ("electronic", ("electronic", "synth", "techno", "house", "idm", "electro", "chiptune")),
        ("folk", ("folk", "acoustic", "bluegrass", "singer-songwriter", "celtic")),
        ("indie", ("indie", "alternative", "shoegaze", "dream pop")),
        ("rock", ("rock", "punk", "metal", "garage")),
        ("latin", ("latin", "bossa", "samba", "salsa", "tango")),
        ("world", ("world", "reggae", "afro", "cumbia", "flamenco")),
    )
    tag_blob = " ".join(tags).lower()
    for canonical, keywords in known:
        if any(k in tag_blob for k in keywords):
            return canonical
    return "eclectic"


def _make_extended_track_id(identifier: str, filename: str) -> str:
    digest = hashlib.sha1(f"{identifier}/{filename}".encode("utf-8")).hexdigest()[:10]
    ident_slug = re.sub(r"[^a-z0-9]+", "_", identifier.lower()).strip("_")[:24] or "ia"
    return f"ia_ext_{ident_slug}_{digest}"


def _parse_total_size_from_headers(headers: httpx.Headers, body_len: int) -> Optional[int]:
    cr = str(headers.get("Content-Range") or "").strip()
    if "/" in cr:
        total_part = cr.rsplit("/", 1)[-1].strip()
        if total_part.isdigit():
            return int(total_part)
    cl = str(headers.get("Content-Length") or "").strip()
    if cl.isdigit():
        val = int(cl)
        if val > body_len or not cr:
            return val
    return body_len if body_len > 0 else None


def probe_and_analyze_range_sample(
    url: str,
    *,
    client: Optional[httpx.Client] = None,
    timeout_sec: float = 20.0,
    max_redirects: int = 5,
    max_retries: int = 2,
) -> Dict[str, Any]:
    """
    Perform a live HTTP Range GET (`bytes=0-393215`) with SSRF validation on every hop,
    verify audio content-type & file_size_bytes > 10000, and decode via `miniaudio` to
    extract real DSP metrics + 16D dimensions (`feature_provenance='dsp_measured_range_sample'`).
    """
    ok_init, init_reason = validate_remote_url(url, resolve_dns=True)
    if not ok_init:
        return {"ok": False, "reason": f"ssrf_blocked:{init_reason}"}

    owns_client = client is None
    eff_client = client or httpx.Client(
        timeout=timeout_sec,
        follow_redirects=False,
        headers={"User-Agent": "SonicDNA-CatalogIngest/2.0 (M10-verification)"},
    )
    try:
        def _fetch_range(range_start: int, range_end: int) -> Optional[httpx.Response]:
            cur_url = url
            for attempt in range(max_retries + 1):
                cur_url = url
                try:
                    for hop in range(max_redirects + 1):
                        r = eff_client.get(
                            cur_url,
                            headers={"Range": f"bytes={range_start}-{range_end}"},
                        )
                        if r.status_code in {301, 302, 303, 307, 308}:
                            if hop >= max_redirects:
                                return None
                            loc = r.headers.get("Location")
                            if not loc:
                                return None
                            next_u = urljoin(cur_url, loc)
                            ok_redir, _ = validate_remote_url(next_u, resolve_dns=True)
                            if not ok_redir:
                                return None
                            cur_url = next_u
                            continue
                        break
                except httpx.HTTPError:
                    if attempt >= max_retries:
                        return None
                    time.sleep(0.35 * (2 ** attempt))
                    continue
                if r.status_code == 429 or 500 <= r.status_code < 600:
                    if attempt >= max_retries:
                        return r
                    time.sleep(0.45 * (2 ** attempt))
                    continue
                return r
            return None

        resp = _fetch_range(0, RANGE_SAMPLE_BYTES - 1)
        if resp is None:
            return {"ok": False, "reason": "network_or_redirect_error"}
        if resp.status_code not in {200, 206}:
            return {"ok": False, "reason": f"http_{resp.status_code}"}

        ctype = str(resp.headers.get("Content-Type") or "").lower()
        is_audio_ctype = (
            not ctype
            or "audio/" in ctype
            or "application/octet-stream" in ctype
            or "application/ogg" in ctype
            or "video/ogg" in ctype
        )
        if not is_audio_ctype:
            return {"ok": False, "reason": f"bad_content_type:{ctype}"}

        sample_bytes = resp.content[:RANGE_SAMPLE_BYTES]
        total_size = _parse_total_size_from_headers(resp.headers, len(sample_bytes))
        if total_size is None or total_size < MIN_FILE_SIZE_BYTES:
            return {"ok": False, "reason": f"file_too_small:{total_size}"}
        if len(sample_bytes) < 2048:
            return {"ok": False, "reason": "empty_sample_bytes"}

        verified_at = datetime.now(timezone.utc).isoformat()

        def _decode_bytes(buf: bytes) -> Optional[Dict[str, Any]]:
            dec = miniaudio.decode(
                buf,
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=1,
                sample_rate=22050,
            )
            arr = np.asarray(dec.samples, dtype=np.float64) / 32768.0
            if arr.size < 22050:
                return None
            return extract_dsp_metrics(arr, 22050, sha256=hashlib.sha256(buf).hexdigest())

        try:
            dsp = None
            used_bytes = sample_bytes
            id3_end = 0
            if len(sample_bytes) >= 10 and sample_bytes[:3] == b"ID3":
                id3_tag_size = (
                    ((sample_bytes[6] & 0x7F) << 21)
                    | ((sample_bytes[7] & 0x7F) << 14)
                    | ((sample_bytes[8] & 0x7F) << 7)
                    | (sample_bytes[9] & 0x7F)
                )
                id3_end = 10 + id3_tag_size

            try:
                dsp = _decode_bytes(sample_bytes)
            except Exception:
                dsp = None

            # If opening 384KB was mostly an embedded ID3v2 cover image, skip past ID3 tag
            if dsp is None and id3_end >= len(sample_bytes) - 8192 and id3_end + 8192 < total_size:
                r_skip = _fetch_range(id3_end, min(total_size - 1, id3_end + RANGE_SAMPLE_BYTES - 1))
                if r_skip is not None and r_skip.status_code in {200, 206} and len(r_skip.content) >= 2048:
                    used_bytes = r_skip.content[:RANGE_SAMPLE_BYTES]
                    dsp = _decode_bytes(used_bytes)

            # If opening sample is a long intro fade-in on a large file, verify mid-track body
            if dsp is not None and dsp.get("is_silent") and total_size > 2_000_000:
                mid_start = min(total_size - RANGE_SAMPLE_BYTES, max(id3_end, total_size // 4))
                r_mid = _fetch_range(mid_start, min(total_size - 1, mid_start + RANGE_SAMPLE_BYTES - 1))
                if r_mid is not None and r_mid.status_code in {200, 206} and len(r_mid.content) >= 2048:
                    mid_dsp = _decode_bytes(r_mid.content[:RANGE_SAMPLE_BYTES])
                    if mid_dsp is not None and not mid_dsp.get("is_silent"):
                        used_bytes = r_mid.content[:RANGE_SAMPLE_BYTES]
                        dsp = mid_dsp

            if dsp is None:
                raise ValueError("miniaudio_decode_returned_insufficient_frames")
            if dsp.get("is_silent"):
                return {"ok": False, "reason": "silent_audio_sample"}

            mapped = map_dsp_to_16d(dsp)
            return {
                "ok": True,
                "status_code": resp.status_code,
                "content_type": ctype,
                "total_size_bytes": total_size,
                "dsp_sample_bytes": len(used_bytes),
                "verified_at_utc": verified_at,
                "feature_provenance": "dsp_measured_range_sample",
                "dsp_metrics": dsp,
                "dimensions": mapped["dimensions"],
                "feature_confidence": mapped["feature_confidence"],
                "non_inferable_from_audio": mapped["non_inferable_from_audio"],
                "tempo_bpm": dsp["tempo_bpm"],
                "rms_dbfs": dsp["rms_dbfs"],
                "peak_dbfs": dsp["peak_dbfs"],
                "sample_rate": 22050,
                "channels": 1,
            }
        except Exception as decode_exc:
            return {
                "ok": True,
                "status_code": resp.status_code,
                "content_type": ctype,
                "total_size_bytes": total_size,
                "dsp_sample_bytes": len(sample_bytes),
                "verified_at_utc": verified_at,
                "feature_provenance": "metadata_heuristic_plus_duration_v1",
                "decode_fallback_reason": f"{type(decode_exc).__name__}:{decode_exc}",
            }
    finally:
        if owns_client:
            eff_client.close()


def collect_ia_candidates(
    *,
    target_candidates: int = 580,
    curated_identifiers: Sequence[str] = tuple(CURATED_IA_COLLECTION_HINTS.keys()),
    search_queries: Sequence[Tuple[str, str]] = SEARCH_QUERIES,
    max_per_curated_item: int = 120,
    max_per_search_item: int = 10,
    core_catalog_path: Optional[Path] = DEFAULT_REAL_CATALOG_PATH,
    http_client: Optional[httpx.Client] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Collect candidate Internet Archive audio tracks from curated collections and
    paginated `/advancedsearch.php` multi-genre queries, deduplicated against the
    core 24-track catalog and filtered strictly for CC0/PDM/CC-BY 3.0/4.0.
    """
    seen_ids: Set[str] = set()
    seen_artist_titles: Set[Tuple[str, str]] = set()
    seen_urls: Set[str] = set()

    if core_catalog_path is not None and Path(core_catalog_path).exists():
        core = load_real_catalog(catalog_path=core_catalog_path, include_invalid=False)
        for t in core.get("tracks") or []:
            tid = str(t.get("track_id") or "").strip()
            if tid:
                seen_ids.add(tid)
            seen_artist_titles.add(
                (_norm_dedupe_text(t.get("artist_name")), _norm_dedupe_text(t.get("track_name")))
            )
            src_u = _track_source_audio_url(t)
            if src_u:
                seen_urls.add(src_u)

    owns_client = http_client is None
    client = http_client or httpx.Client(
        timeout=20.0,
        follow_redirects=False,
        headers={"User-Agent": "SonicDNA-CatalogIngest/2.0 (M10-collector)"},
    )
    helper_adapter = InternetArchiveCatalogAdapter(http_client=client, limit=1000)

    candidates: List[Dict[str, Any]] = []
    seen_identifiers: Set[str] = set()
    stats: Dict[str, Any] = {
        "curated_items_scanned": 0,
        "search_items_scanned": 0,
        "skipped": Counter(),
        "by_collection": Counter(),
    }

    def _parse_metadata_payload(
        identifier: str,
        doc: Dict[str, Any],
        meta_payload: Dict[str, Any],
        *,
        max_from_item: int,
        query_genre: Optional[str] = None,
    ) -> int:
        if not identifier or identifier in seen_identifiers:
            return 0
        seen_identifiers.add(identifier)

        meta = meta_payload.get("metadata") or {}
        files = meta_payload.get("files") or []

        raw_license = meta.get("license") or doc.get("license") or ""
        if isinstance(raw_license, list):
            raw_license = raw_license[0] if raw_license else ""
        raw_license_url = meta.get("licenseurl") or doc.get("licenseurl") or ""
        if isinstance(raw_license_url, list):
            raw_license_url = raw_license_url[0] if raw_license_url else ""

        combined_lic = f"{raw_license} {raw_license_url}".strip()
        if detect_blocked_license_tokens(combined_lic):
            stats["skipped"]["blocked_license"] += 1
            return 0
        license_id = normalize_license_id(str(raw_license), str(raw_license_url))
        if license_id not in ALLOWED_LICENSES:
            stats["skipped"]["unverified_or_non_allowlisted_license"] += 1
            return 0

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

        meta_blob = f"{item_title} {item_creator} {item_desc} {' '.join(tags)}"
        if is_cover_song_metadata(item_title, item_desc, tags, item_creator):
            stats["skipped"]["cover_song_filtered"] += 1
            return 0
        if identifier not in CURATED_IA_COLLECTION_HINTS and NON_MUSIC_RE.search(meta_blob):
            stats["skipped"]["non_music_filtered"] += 1
            return 0

        selected_files = helper_adapter._select_audio_files(files)
        mp3_ogg_files = [
            f
            for f in selected_files
            if Path(str(f["file"].get("name") or "").lower()).suffix in ALLOWED_AUDIO_EXTS
            and int(f["file"].get("size") or 0) >= MIN_FILE_SIZE_BYTES
        ]
        if not mp3_ogg_files:
            stats["skipped"]["no_mp3_ogg_audio"] += 1
            return 0

        raw_lang = meta.get("language") or doc.get("language") or ""
        if isinstance(raw_lang, list):
            raw_lang = raw_lang[0] if raw_lang else ""
        language = _infer_honest_language(
            raw_lang,
            collection_id=identifier,
            title=str(item_title),
            tags=tags,
            description=str(item_desc),
        )
        genre = _infer_clean_genre(
            collection_id=identifier,
            query_genre=query_genre,
            tags=tags,
            title=str(item_title),
        )
        hint = CURATED_IA_COLLECTION_HINTS.get(identifier) or {}
        canonical_license_url = str(raw_license_url or "").strip() or {
            "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
            "PDM-1.0": "https://creativecommons.org/publicdomain/mark/1.0/",
            "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
            "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
        }[license_id]

        added_here = 0
        for entry in mp3_ogg_files:
            if added_here >= max_from_item or len(candidates) >= target_candidates:
                break
            fobj = entry["file"]
            filename = str(fobj["name"])
            file_title = str(fobj.get("title") or "").strip() or (
                str(item_title)
                if len(mp3_ogg_files) == 1
                else Path(filename).stem.replace("_", " ").strip()
            )
            if not file_title or is_cover_song_metadata(file_title):
                stats["skipped"]["cover_song_filtered"] += 1
                continue
            if identifier not in CURATED_IA_COLLECTION_HINTS and NON_MUSIC_RE.search(file_title):
                stats["skipped"]["non_music_filtered"] += 1
                continue

            artist_name = str(fobj.get("creator") or item_creator).strip() or "Internet Archive Contributor"
            size_bytes = int(fobj.get("size") or 0)
            dur_val = fobj.get("length")
            duration_sec: Optional[float] = None
            if dur_val is not None:
                try:
                    if ":" in str(dur_val):
                        parts = [float(p) for p in str(dur_val).split(":")]
                        if len(parts) == 2:
                            duration_sec = round(parts[0] * 60.0 + parts[1], 2)
                        elif len(parts) == 3:
                            duration_sec = round(parts[0] * 3600.0 + parts[1] * 60.0 + parts[2], 2)
                    else:
                        duration_sec = round(float(dur_val), 2)
                except ValueError:
                    duration_sec = None
            if duration_sec is not None and duration_sec < 12.0:
                stats["skipped"]["too_short"] += 1
                continue

            encoded_file = quote(filename.lstrip("/"), safe="/")
            audio_url = InternetArchiveCatalogAdapter.DOWNLOAD_URL_TEMPLATE.format(
                identifier=quote(identifier, safe=""),
                filename=encoded_file,
            )
            ok_u, _ = validate_remote_url(audio_url, resolve_dns=False)
            if not ok_u:
                stats["skipped"]["unsafe_url"] += 1
                continue

            track_id = _make_extended_track_id(identifier, filename)
            at_key = (_norm_dedupe_text(artist_name), _norm_dedupe_text(file_title))
            if track_id in seen_ids or at_key in seen_artist_titles or audio_url in seen_urls:
                stats["skipped"]["duplicate"] += 1
                continue

            seen_ids.add(track_id)
            seen_artist_titles.add(at_key)
            seen_urls.add(audio_url)

            clean_tags = [
                t.lower()
                for t in (hint.get("mood_tags") or tags[:5])
                if isinstance(t, str) and t.strip() and len(t.strip()) <= 32
            ][:5] or [genre]

            subgenre = str(hint.get("subgenre") or (clean_tags[0] if clean_tags else genre))
            attribution = f"{artist_name} - {file_title} ({license_id}, Internet Archive: {identifier})"
            candidates.append({
                "track_id": track_id,
                "catalog_version": CATALOG_VERSION_M10,
                "track_name": file_title,
                "artist_name": artist_name,
                "album": str(item_title),
                "genre": genre,
                "subgenre": subgenre,
                "region": "unspecified",
                "region_provenance": REGION_PROVENANCE,
                "language": language,
                "mood_tags": clean_tags,
                "duration_sec": duration_sec if duration_sec is not None else round(size_bytes / 16000.0, 2),
                "audio_format": entry["format"],
                "file_size_bytes": size_bytes,
                "playback_url": audio_url,
                "audio_url": audio_url,
                "preview_url": audio_url,
                "source_audio_url": audio_url,
                "source_url": f"https://archive.org/details/{quote(identifier, safe='')}",
                "source_id": "internet_archive",
                "source_record_id": identifier,
                "provenance": "internet_archive_verified_cc",
                "license_id": license_id,
                "license": license_id,
                "license_url": canonical_license_url,
                "usage_rights": license_id,
                "attribution": attribution,
                "availability_state": "verified_playable",
                "playable_real_audio": True,
                "audio_verified": True,
                "is_preview": False,
                "is_preview_only": False,
                "popularity": 50,
                "novelty_score": 0.55,
                "_tags_raw": tags[:8],
                "_desc_raw": str(item_desc)[:400],
            })
            added_here += 1
            stats["by_collection"][identifier] += 1
        return added_here

    def _ingest_identifier(
        identifier: str,
        doc: Dict[str, Any],
        *,
        max_from_item: int,
        query_genre: Optional[str] = None,
    ) -> int:
        if not identifier or identifier in seen_identifiers:
            return 0
        try:
            meta_resp = client.get(
                InternetArchiveCatalogAdapter.METADATA_URL_TEMPLATE.format(
                    identifier=quote(identifier, safe="")
                )
            )
            if meta_resp.status_code != 200:
                stats["skipped"][f"metadata_http_{meta_resp.status_code}"] += 1
                return 0
            meta_payload = meta_resp.json()
        except Exception:
            stats["skipped"]["metadata_fetch_error"] += 1
            return 0
        return _parse_metadata_payload(
            identifier,
            doc,
            meta_payload,
            max_from_item=max_from_item,
            query_genre=query_genre,
        )

    try:
        # Phase 1: Vetted curated Internet Archive collections
        for ident in curated_identifiers:
            if len(candidates) >= target_candidates:
                break
            stats["curated_items_scanned"] += 1
            _ingest_identifier(ident, {}, max_from_item=max_per_curated_item)
        print(
            f"[collect] curated_done candidates={len(candidates)}/{target_candidates}",
            file=sys.stderr,
            flush=True,
        )

        # Phase 2: Dynamic multi-genre /advancedsearch.php pagination with concurrent metadata fetch
        search_docs: List[Tuple[str, Dict[str, Any]]] = []
        for query_genre, q in search_queries:
            for page in range(1, 3):
                try:
                    sr = client.get(
                        InternetArchiveCatalogAdapter.SEARCH_URL,
                        params={
                            "q": q,
                            "fl[]": ["identifier", "title", "creator", "licenseurl", "subject", "description", "language"],
                            "rows": 40,
                            "page": page,
                            "output": "json",
                        },
                    )
                    if sr.status_code != 200:
                        break
                    docs = sr.json().get("response", {}).get("docs", [])
                except Exception:
                    break
                if not docs:
                    break
                for doc in docs:
                    ident = str(doc.get("identifier") or "").strip()
                    if ident and ident not in seen_identifiers:
                        search_docs.append((query_genre, doc))
                if len(docs) < 40:
                    break

        print(
            f"[collect] search_docs_found={len(search_docs)} (fetching metadata...)",
            file=sys.stderr,
            flush=True,
        )
        meta_lock = threading.Lock()
        thread_local = threading.local()

        def _get_meta_client() -> httpx.Client:
            if http_client is not None:
                return http_client
            if not hasattr(thread_local, "client"):
                thread_local.client = httpx.Client(
                    timeout=12.0,
                    follow_redirects=False,
                    headers={"User-Agent": "SonicDNA-CatalogIngest/2.0 (M10-collector)"},
                )
            return thread_local.client

        def _fetch_search_meta(item_pair: Tuple[str, Dict[str, Any]]) -> Optional[Tuple[str, Dict[str, Any], Dict[str, Any]]]:
            q_genre, doc = item_pair
            ident = str(doc.get("identifier") or "").strip()
            if not ident:
                return None
            c = _get_meta_client()
            try:
                resp = c.get(
                    InternetArchiveCatalogAdapter.METADATA_URL_TEMPLATE.format(
                        identifier=quote(ident, safe="")
                    )
                )
                if resp.status_code != 200:
                    return None
                return q_genre, doc, resp.json()
            except Exception:
                return None

        batch_size = 24
        for start in range(0, len(search_docs), batch_size):
            if len(candidates) >= target_candidates:
                break
            batch = search_docs[start : start + batch_size]
            with ThreadPoolExecutor(max_workers=8) as meta_pool:
                results = list(meta_pool.map(_fetch_search_meta, batch))
            for item_res in results:
                if len(candidates) >= target_candidates:
                    break
                if item_res is None:
                    stats["skipped"]["metadata_fetch_error"] += 1
                    continue
                q_genre, doc, meta_payload = item_res
                ident = str(doc.get("identifier") or "").strip()
                stats["search_items_scanned"] += 1
                with meta_lock:
                    _parse_metadata_payload(
                        ident,
                        doc,
                        meta_payload,
                        max_from_item=max_per_search_item,
                        query_genre=q_genre,
                    )
            print(
                f"[collect] batch={start + len(batch)}/{len(search_docs)} candidates={len(candidates)}/{target_candidates}",
                file=sys.stderr,
                flush=True,
            )
    finally:
        if owns_client:
            client.close()

    return candidates, {
        "curated_items_scanned": stats["curated_items_scanned"],
        "search_items_scanned": stats["search_items_scanned"],
        "candidates_collected": len(candidates),
        "skipped": dict(stats["skipped"]),
        "top_collections": dict(stats["by_collection"].most_common(20)),
    }


def build_extended_catalog(
    *,
    target_extended: int = 510,
    output_path: Path = DEFAULT_EXTENDED_REAL_CATALOG_PATH,
    core_catalog_path: Path = DEFAULT_REAL_CATALOG_PATH,
    workers: int = 8,
    probe_fn: Optional[Callable[[str], Dict[str, Any]]] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Collect, live-probe, DSP-analyze, pipeline-validate, and persist `>= target_extended`
    verified playable Internet Archive recordings to `real_music_catalog_extended.json`.
    """
    target_collect = max(target_extended + 80, int(target_extended * 1.18))
    candidates, collect_stats = collect_ia_candidates(
        target_candidates=target_collect,
        core_catalog_path=core_catalog_path,
    )

    eff_probe_fn = probe_fn
    verified_records: List[Dict[str, Any]] = []
    probe_failures: Counter[str] = Counter()
    provenance_counts: Counter[str] = Counter()
    probe_tls = threading.local()

    def _thread_probe(url: str) -> Dict[str, Any]:
        if eff_probe_fn is not None:
            return eff_probe_fn(url)
        if not hasattr(probe_tls, "client"):
            probe_tls.client = httpx.Client(
                timeout=14.0,
                follow_redirects=False,
                headers={"User-Agent": "SonicDNA-CatalogIngest/2.0 (M10-verification)"},
            )
        return probe_and_analyze_range_sample(url, client=probe_tls.client, max_retries=1)

    def _verify_one(cand: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        probe = _thread_probe(cand["source_audio_url"])
        if not probe.get("ok"):
            return None, str(probe.get("reason") or "probe_failed")

        rec = {k: v for k, v in cand.items() if not k.startswith("_")}
        rec["file_size_bytes"] = int(probe.get("total_size_bytes") or rec["file_size_bytes"])
        rec["verified_at_utc"] = str(probe.get("verified_at_utc") or datetime.now(timezone.utc).isoformat())
        rec["dsp_sample_bytes"] = int(probe.get("dsp_sample_bytes") or 0)
        rec["feature_provenance"] = str(probe.get("feature_provenance") or "metadata_heuristic_plus_duration_v1")

        if rec["feature_provenance"] == "dsp_measured_range_sample" and "dimensions" in probe:
            rec["dimensions"] = probe["dimensions"]
            rec["feature_confidence"] = probe["feature_confidence"]
            rec["non_inferable_from_audio"] = probe["non_inferable_from_audio"]
            rec["dsp_metrics"] = probe["dsp_metrics"]
            rec["tempo_bpm"] = probe["tempo_bpm"]
            rec["rms_dbfs"] = probe["rms_dbfs"]
            rec["peak_dbfs"] = probe["peak_dbfs"]
            rec["sample_rate"] = probe["sample_rate"]
            rec["channels"] = probe["channels"]
            rec["novelty_score"] = rec["dimensions"]["novelty_tolerance"]
        else:
            rec["dimensions"] = derive_16d_dimensions_from_metadata(
                genre=rec["genre"],
                tags=cand.get("_tags_raw") or rec["mood_tags"],
                duration_sec=rec.get("duration_sec"),
                language=rec["language"],
                region="global_english",
                description=cand.get("_desc_raw") or "",
            )
            rec["feature_confidence"] = {
                dim: (0.0 if dim in NON_INFERABLE_FROM_AUDIO else 0.25)
                for dim in CANONICAL_DIMENSIONS
            }
            rec["non_inferable_from_audio"] = list(NON_INFERABLE_FROM_AUDIO)

        ok_valid, reasons, sanitized = validate_real_catalog_record(rec)
        if not ok_valid:
            return None, f"validator_rejected:{';'.join(reasons)}"
        return sanitized, None

    print(
        f"[probe] starting HTTP Range + miniaudio verification on {len(candidates)} candidates (workers={workers})",
        file=sys.stderr,
        flush=True,
    )
    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
        futures = {pool.submit(_verify_one, cand): idx for idx, cand in enumerate(candidates)}
        ordered_results: Dict[int, Tuple[Optional[Dict[str, Any]], Optional[str]]] = {}
        done_count = 0
        for fut in as_completed(futures):
            idx = futures[fut]
            try:
                ordered_results[idx] = fut.result()
            except Exception as exc:
                ordered_results[idx] = (None, f"worker_exception:{type(exc).__name__}")
            done_count += 1
            if done_count % 50 == 0 or done_count == len(candidates):
                print(
                    f"[probe] progress {done_count}/{len(candidates)}",
                    file=sys.stderr,
                    flush=True,
                )

    for idx in range(len(candidates)):
        rec, err = ordered_results[idx]
        if rec is None:
            probe_failures[err or "unknown_failure"] += 1
            continue
        verified_records.append(rec)
        provenance_counts[rec["feature_provenance"]] += 1
        if len(verified_records) >= target_extended:
            break

    # Final pipeline validation & cross-record deduplication gate
    pipeline = CatalogIngestionPipeline(
        catalog_version=CATALOG_VERSION_M10,
        require_real_audio=True,
        verify_remote_audio=False,
    )
    pipe_res = pipeline.run(
        JsonCatalogAdapter(records=verified_records, source_name="internet_archive")
    )

    source_statuses = {
        "internet_archive": {
            "status": "ok",
            "source_id": "internet_archive",
            "collected_candidates": len(candidates),
            "verified_count": len(pipe_res.accepted_records),
            "probe_failures": dict(probe_failures),
            "feature_provenance_counts": dict(provenance_counts),
            "collect_stats": collect_stats,
        }
    }

    if not dry_run:
        save_real_catalog(
            pipe_res.accepted_records,
            catalog_path=output_path,
            source_statuses=source_statuses,
            quarantined_summary={
                "total": len(pipe_res.quarantined_records) + sum(probe_failures.values()),
                "probe_failures": dict(probe_failures),
                "pipeline_quarantined": len(pipe_res.quarantined_records),
            },
        )

    return {
        "catalog_version": CATALOG_VERSION_M10,
        "output_path": str(output_path),
        "dry_run": dry_run,
        "accepted_extended_count": len(pipe_res.accepted_records),
        "feature_provenance_counts": dict(provenance_counts),
        "probe_failure_count": sum(probe_failures.values()),
        "probe_failures": dict(probe_failures),
        "collect_stats": collect_stats,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build SonicDNA M10 extended real music catalog from verified Internet Archive audio."
    )
    parser.add_argument(
        "--target-extended",
        type=int,
        default=510,
        help="Target count of verified playable extended tracks (default: 510, so 24 + 510 = 534 >= 500).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Concurrent HTTP Range + miniaudio verification workers (default: 8).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_EXTENDED_REAL_CATALOG_PATH,
        help=f"Output extended catalog JSON path (default: {DEFAULT_EXTENDED_REAL_CATALOG_PATH}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Verify and summarize without writing --output.",
    )
    args = parser.parse_args()
    summary = build_extended_catalog(
        target_extended=args.target_extended,
        output_path=args.output,
        workers=args.workers,
        dry_run=bool(args.dry_run),
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
