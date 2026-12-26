"""
real_assessment_audio.py — Real Licensed Internet Archive Audio Builder,
DSP Catalog Seeder & Pair Isolation Auditor (M9).

Downloads verified CC0 / Public Domain / CC-BY 3.0 / CC-BY 4.0 recordings
from Internet Archive (`https://archive.org/metadata/{id}`), verifies license
compliance (strictly ZERO -NC, ZERO -ND, ZERO Spotify), extracts non-silent
musical excerpts normalized to -16.0 dBFS RMS with peak limiting <= -1.0 dBFS
at 22050 Hz mono 16-bit PCM WAV, runs `audio_feature_extractor.py`, audits all
6 real contrast pairs + 12 synthetic pairs from `assessment_catalog.json`,
and produces:
  - `backend/data/real_assessment_audio/real_a01.wav` .. `real_a12.wav` (10.0s)
  - `backend/data/real_assessment_catalog.json`
  - `backend/data/real_catalog_previews/real_cat_01.wav` .. `real_cat_24.wav` (15.0s)
  - `backend/data/real_music_catalog.json`
"""

from __future__ import annotations

import hashlib
import json
import math
import tempfile
import time
import wave
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import miniaudio
import numpy as np
import requests

from audio_feature_extractor import (
    FEATURE_PROVENANCE,
    NON_INFERABLE_FROM_AUDIO,
    extract_audio_features,
)
from independent_catalog import CANONICAL_DIMENSIONS

BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"
REAL_ASSESSMENT_DIR = DATA_DIR / "real_assessment_audio"
REAL_ASSESSMENT_CATALOG_PATH = DATA_DIR / "real_assessment_catalog.json"
REAL_CATALOG_PREVIEWS_DIR = DATA_DIR / "real_catalog_previews"
REAL_MUSIC_CATALOG_PATH = DATA_DIR / "real_music_catalog.json"
SYNTH_ASSESSMENT_CATALOG_PATH = DATA_DIR / "assessment_catalog.json"

SAMPLE_RATE = 22050
CHANNELS = 1
SAMPLE_WIDTH = 2
TARGET_RMS_DBFS = -16.0
MAX_PEAK_DBFS = -1.0
ASSESSMENT_DURATION_SEC = 10.0
CATALOG_DURATION_SEC = 15.0

CONFOUNDING_DELTA_THRESHOLD = 0.20
HUMAN_PERCEPTUAL_VALIDATION_STATUS = "pending_real_listener_study"
REGION_PROVENANCE = "not_specified_by_source"

ALLOWED_LICENSE_PATTERNS: Tuple[str, ...] = (
    "creativecommons.org/publicdomain/zero/",
    "creativecommons.org/publicdomain/mark/",
    "creativecommons.org/licenses/by/",
)

FORBIDDEN_LICENSE_TOKENS: Tuple[str, ...] = (
    "-nc",
    "-nd",
    "by-nc",
    "by-nd",
    "noncommercial",
    "noderivatives",
    "sampling",
    "spotify",
)


@dataclass(frozen=True)
class RealTrackSpec:
    slot_id: str
    item_id: str
    filename: str
    title: str
    artist: str
    album: str
    genre: str
    subgenre: str
    region: str
    language: str
    mood_tags: Tuple[str, ...]
    offset_hint_frac: float
    contrast_group: Optional[str] = None
    intended_dimension: Optional[str] = None
    pair_role: Optional[str] = None
    expected_direction: Optional[str] = None  # "b_gt_a" or "a_gt_b"


# ── 12 Real Assessment Recordings (6 Contrast Pairs, 10.0s each) ─────────────

REAL_ASSESSMENT_SPECS: Tuple[RealTrackSpec, ...] = (
    # Pair 1: Acoustic vs Electronic
    RealTrackSpec(
        slot_id="real_a01",
        item_id="musopen-chopin",
        filename="Nocturne Op. 9 no. 2 in E flat major.mp3",
        title="Nocturne Op. 9 No. 2 in E-flat major",
        artist="Aaron Dunn (Chopin)",
        album="Musopen - The Complete Chopin Collection",
        genre="classical",
        subgenre="solo piano",
        region="unspecified",
        language="Instrumental",
        mood_tags=("calm", "romantic", "acoustic"),
        offset_hint_frac=0.25,
        contrast_group="real_acoustic_vs_electronic",
        intended_dimension="acoustic_vs_electronic",
        pair_role="acoustic_solo_piano",
        expected_direction="b_gt_a",
    ),
    RealTrackSpec(
        slot_id="real_a02",
        item_id="bonus-beat-blast-2011",
        filename="01 1000 Names - Beat of Today.mp3",
        title="Beat of Today",
        artist="1000 Names",
        album="Bonus Beat Blast 2011",
        genre="electronic",
        subgenre="beats",
        region="unspecified",
        language="Instrumental",
        mood_tags=("electronic", "energetic", "beats"),
        offset_hint_frac=0.55,
        contrast_group="real_acoustic_vs_electronic",
        intended_dimension="acoustic_vs_electronic",
        pair_role="synthetic_electronic",
        expected_direction="b_gt_a",
    ),
    # Pair 2: Sparse vs Dense Production
    RealTrackSpec(
        slot_id="real_a03",
        item_id="analogues-of-infinity",
        filename="01-Good Morning.mp3",
        title="Good Morning",
        artist="Vic Dillahay",
        album="Analogues of Infinity",
        genre="jazz",
        subgenre="solo electric guitar",
        region="unspecified",
        language="Instrumental",
        mood_tags=("sparse", "intimate", "improvised"),
        offset_hint_frac=0.30,
        contrast_group="real_sparse_vs_dense_production",
        intended_dimension="production_density",
        pair_role="sparse_solo_guitar",
        expected_direction="b_gt_a",
    ),
    RealTrackSpec(
        slot_id="real_a04",
        item_id="Incompetech",
        filename="mp3-royaltyfree/Big Rock.mp3",
        title="Big Rock",
        artist="Kevin MacLeod",
        album="Rock harder",
        genre="rock",
        subgenre="rock harder",
        region="unspecified",
        language="Instrumental",
        mood_tags=("dense", "driving", "energetic"),
        offset_hint_frac=0.35,
        contrast_group="real_sparse_vs_dense_production",
        intended_dimension="production_density",
        pair_role="dense_rock_ensemble",
        expected_direction="b_gt_a",
    ),
    # Pair 3: Vocal vs Instrumental
    RealTrackSpec(
        slot_id="real_a05",
        item_id="NicolasFalcon-NicolasFalconaaahh011",
        filename="02TallOakTree.mp3",
        title="Tall Oak Tree",
        artist="Nicolas Falcon",
        album="Nicolas Falcon",
        genre="indie",
        subgenre="indie vocal",
        region="unspecified",
        language="English",
        mood_tags=("vocal", "indie", "acoustic"),
        offset_hint_frac=0.50,
        contrast_group="real_vocal_vs_instrumental",
        intended_dimension="vocal_vs_instrumental",
        pair_role="vocal_lead_indie",
        expected_direction="a_gt_b",
    ),
    RealTrackSpec(
        slot_id="real_a06",
        item_id="bonus-beat-blast-2011",
        filename="05 Anenon - Embers and Ashes.mp3",
        title="Embers and Ashes",
        artist="Anenon",
        album="Bonus Beat Blast 2011",
        genre="ambient",
        subgenre="electronic ambient",
        region="unspecified",
        language="Instrumental",
        mood_tags=("instrumental", "atmospheric", "nocturnal"),
        offset_hint_frac=0.35,
        contrast_group="real_vocal_vs_instrumental",
        intended_dimension="vocal_vs_instrumental",
        pair_role="instrumental_ambient",
        expected_direction="a_gt_b",
    ),
    # Pair 4: Low vs High Energy
    RealTrackSpec(
        slot_id="real_a07",
        item_id="senility",
        filename="02 Senility.mp3",
        title="Senility",
        artist="Jangwa",
        album="Senility",
        genre="ambient",
        subgenre="piano lofi ambient",
        region="unspecified",
        language="Instrumental",
        mood_tags=("calm", "ambient", "meditative"),
        offset_hint_frac=0.30,
        contrast_group="real_low_vs_high_energy",
        intended_dimension="energy",
        pair_role="low_energy_ambient",
        expected_direction="b_gt_a",
    ),
    RealTrackSpec(
        slot_id="real_a08",
        item_id="Incompetech",
        filename="mp3-royaltyfree/A Mission.mp3",
        title="A Mission",
        artist="Kevin MacLeod",
        album="Scoring: Action",
        genre="electronic",
        subgenre="scoring action",
        region="unspecified",
        language="Instrumental",
        mood_tags=("high_energy", "urgent", "percussive"),
        offset_hint_frac=0.40,
        contrast_group="real_low_vs_high_energy",
        intended_dimension="energy",
        pair_role="high_energy_action",
        expected_direction="b_gt_a",
    ),
    # Pair 5: Organic Acoustic Piano vs Synthetic 8-bit Timbre
    RealTrackSpec(
        slot_id="real_a09",
        item_id="musopen-chopin",
        filename="Mazurka Op. 7 no. 4 in A flat major.mp3",
        title="Mazurka Op. 7 No. 4 in A-flat major",
        artist="Aaron Dunn (Chopin)",
        album="Musopen - The Complete Chopin Collection",
        genre="classical",
        subgenre="solo piano",
        region="unspecified",
        language="Instrumental",
        mood_tags=("warm", "organic", "acoustic"),
        offset_hint_frac=0.30,
        contrast_group="real_organic_piano_vs_8bit_timbre",
        intended_dimension="timbre",
        pair_role="warm_acoustic_piano",
        expected_direction="b_gt_a",
    ),
    RealTrackSpec(
        slot_id="real_a10",
        item_id="Incompetech",
        filename="mp3-royaltyfree/8bit Dungeon Boss.mp3",
        title="8bit Dungeon Boss",
        artist="Kevin MacLeod",
        album="Royalty Free",
        genre="chiptune",
        subgenre="8-bit synth",
        region="unspecified",
        language="Instrumental",
        mood_tags=("bright", "synthetic", "arcade"),
        offset_hint_frac=0.35,
        contrast_group="real_organic_piano_vs_8bit_timbre",
        intended_dimension="timbre",
        pair_role="bright_synthetic_chiptune",
        expected_direction="b_gt_a",
    ),
    # Pair 6: Simple Steady Guitar/Ambient vs Complex Percussive Rhythm
    RealTrackSpec(
        slot_id="real_a11",
        item_id="analogues-of-infinity",
        filename="03-Rings Around the Sun.mp3",
        title="Rings Around the Sun",
        artist="Vic Dillahay",
        album="Analogues of Infinity",
        genre="jazz",
        subgenre="solo electric guitar",
        region="unspecified",
        language="Instrumental",
        mood_tags=("steady", "intimate", "improvised"),
        offset_hint_frac=0.35,
        contrast_group="real_simple_steady_vs_complex_rhythm",
        intended_dimension="rhythmic_complexity",
        pair_role="simple_steady_guitar",
        expected_direction="b_gt_a",
    ),
    RealTrackSpec(
        slot_id="real_a12",
        item_id="Incompetech",
        filename="mp3-royaltyfree/Back on Track.mp3",
        title="Back on Track",
        artist="Kevin MacLeod",
        album="Latin Sounds",
        genre="latin",
        subgenre="latin sounds",
        region="unspecified",
        language="Instrumental",
        mood_tags=("percussive", "rhythmic", "upbeat"),
        offset_hint_frac=0.65,
        contrast_group="real_simple_steady_vs_complex_rhythm",
        intended_dimension="rhythmic_complexity",
        pair_role="complex_percussive_rhythm",
        expected_direction="b_gt_a",
    ),
)


# ── 24 Verified Real Playable Catalog Tracks (15.0s previews) ────────────────

REAL_CATALOG_SPECS: Tuple[RealTrackSpec, ...] = (
    # Classical Solo Piano (CC0)
    RealTrackSpec(
        slot_id="real_cat_01",
        item_id="musopen-chopin",
        filename="Nocturne Op. 9 no. 2 in E flat major.mp3",
        title="Nocturne Op. 9 No. 2 in E-flat major",
        artist="Aaron Dunn (Chopin)",
        album="Musopen - The Complete Chopin Collection",
        genre="classical",
        subgenre="solo piano",
        region="unspecified",
        language="Instrumental",
        mood_tags=("calm", "romantic", "focus"),
        offset_hint_frac=0.55,
    ),
    RealTrackSpec(
        slot_id="real_cat_02",
        item_id="musopen-chopin",
        filename="Fantasie Impromptu Op. 66.mp3",
        title="Fantasie-Impromptu Op. 66",
        artist="Aaron Dunn (Chopin)",
        album="Musopen - The Complete Chopin Collection",
        genre="classical",
        subgenre="solo piano",
        region="unspecified",
        language="Instrumental",
        mood_tags=("energetic", "expressive", "acoustic"),
        offset_hint_frac=0.30,
    ),
    RealTrackSpec(
        slot_id="real_cat_03",
        item_id="musopen-chopin",
        filename="Prelude Op. 28 no. 1.mp3",
        title="Prelude Op. 28 No. 1 in C major",
        artist="Aaron Dunn (Chopin)",
        album="Musopen - The Complete Chopin Collection",
        genre="classical",
        subgenre="solo piano",
        region="unspecified",
        language="Instrumental",
        mood_tags=("bright", "flowing", "acoustic"),
        offset_hint_frac=0.25,
    ),
    # Ambient / Atmospheric / Neoclassical
    RealTrackSpec(
        slot_id="real_cat_04",
        item_id="senility",
        filename="02 Senility.mp3",
        title="Senility",
        artist="Jangwa",
        album="Senility",
        genre="ambient",
        subgenre="piano lofi ambient",
        region="unspecified",
        language="Instrumental",
        mood_tags=("calm", "atmospheric", "melancholic"),
        offset_hint_frac=0.55,
    ),
    RealTrackSpec(
        slot_id="real_cat_05",
        item_id="SweetDream_690",
        filename="SweetDream.mp3",
        title="SweetDream",
        artist="Joel Putman",
        album="SweetDream",
        genre="ambient",
        subgenre="electronic microsample",
        region="unspecified",
        language="Instrumental",
        mood_tags=("dreamy", "focus", "calm"),
        offset_hint_frac=0.50,
    ),
    RealTrackSpec(
        slot_id="real_cat_06",
        item_id="bonus-beat-blast-2011",
        filename="05 Anenon - Embers and Ashes.mp3",
        title="Embers and Ashes",
        artist="Anenon",
        album="Bonus Beat Blast 2011",
        genre="ambient",
        subgenre="electronic ambient",
        region="unspecified",
        language="Instrumental",
        mood_tags=("nocturnal", "atmospheric", "chill"),
        offset_hint_frac=0.55,
    ),
    # Lo-Fi / Chillhop
    RealTrackSpec(
        slot_id="real_cat_07",
        item_id="tokyo-music-walker-moonbeams",
        filename="TokyoMusicWalker-Moonbeams.mp3",
        title="Moonbeams",
        artist="Tokyo Music Walker",
        album="Moonbeams",
        genre="lo-fi",
        subgenre="chillhop instrumental",
        region="unspecified",
        language="Instrumental",
        mood_tags=("chill", "night_drive", "warm"),
        offset_hint_frac=0.35,
    ),
    # Electronic / Chiptune / Beats
    RealTrackSpec(
        slot_id="real_cat_08",
        item_id="Incompetech",
        filename="mp3-royaltyfree/8bit Dungeon Boss.mp3",
        title="8bit Dungeon Boss",
        artist="Kevin MacLeod",
        album="Royalty Free",
        genre="chiptune",
        subgenre="8-bit synth",
        region="unspecified",
        language="Instrumental",
        mood_tags=("energetic", "arcade", "upbeat"),
        offset_hint_frac=0.55,
    ),
    RealTrackSpec(
        slot_id="real_cat_09",
        item_id="Incompetech",
        filename="mp3-royaltyfree/AhDah.mp3",
        title="AhDah",
        artist="Kevin MacLeod",
        album="Medium Electronic",
        genre="electronic",
        subgenre="medium electronic",
        region="unspecified",
        language="Instrumental",
        mood_tags=("electronic", "groove", "rhythmic"),
        offset_hint_frac=0.55,
    ),
    RealTrackSpec(
        slot_id="real_cat_10",
        item_id="Incompetech",
        filename="mp3-royaltyfree/Basement Floor.mp3",
        title="Basement Floor",
        artist="Kevin MacLeod",
        album="Medium Electronic",
        genre="electronic",
        subgenre="medium electronic",
        region="unspecified",
        language="Instrumental",
        mood_tags=("nocturnal", "driving", "electronic"),
        offset_hint_frac=0.35,
    ),
    RealTrackSpec(
        slot_id="real_cat_11",
        item_id="bonus-beat-blast-2011",
        filename="01 1000 Names - Beat of Today.mp3",
        title="Beat of Today",
        artist="1000 Names",
        album="Bonus Beat Blast 2011",
        genre="electronic",
        subgenre="beats",
        region="unspecified",
        language="Instrumental",
        mood_tags=("beats", "rhythmic", "confident"),
        offset_hint_frac=0.35,
    ),
    RealTrackSpec(
        slot_id="real_cat_12",
        item_id="bonus-beat-blast-2011",
        filename="10 Benedek - CRUZIN.mp3",
        title="CRUZIN",
        artist="Benedek",
        album="Bonus Beat Blast 2011",
        genre="electronic",
        subgenre="beats",
        region="unspecified",
        language="Instrumental",
        mood_tags=("funk", "upbeat", "retro"),
        offset_hint_frac=0.35,
    ),
    RealTrackSpec(
        slot_id="real_cat_13",
        item_id="bonus-beat-blast-2011",
        filename="13 Co.fee - Calabash.mp3",
        title="Calabash",
        artist="Co.fee",
        album="Bonus Beat Blast 2011",
        genre="electronic",
        subgenre="beats",
        region="unspecified",
        language="Instrumental",
        mood_tags=("percussive", "groove", "polyrhythmic"),
        offset_hint_frac=0.55,
    ),
    RealTrackSpec(
        slot_id="real_cat_14",
        item_id="bonus-beat-blast-2011",
        filename="52 Onkyovizion - Matsuri Beat.mp3",
        title="Matsuri Beat",
        artist="Onkyovizion",
        album="Bonus Beat Blast 2011",
        genre="electronic",
        subgenre="beats",
        region="unspecified",
        language="Instrumental",
        mood_tags=("percussive", "experimental", "beats"),
        offset_hint_frac=0.35,
    ),
    # Indie Vocal / Singer-Songwriter
    RealTrackSpec(
        slot_id="real_cat_15",
        item_id="NicolasFalcon-NicolasFalconaaahh011",
        filename="01ReliableSource.mp3",
        title="Reliable Source",
        artist="Nicolas Falcon",
        album="Nicolas Falcon",
        genre="indie",
        subgenre="indie vocal",
        region="unspecified",
        language="English",
        mood_tags=("vocal", "indie", "warm"),
        offset_hint_frac=0.55,
    ),
    RealTrackSpec(
        slot_id="real_cat_16",
        item_id="NicolasFalcon-NicolasFalconaaahh011",
        filename="02TallOakTree.mp3",
        title="Tall Oak Tree",
        artist="Nicolas Falcon",
        album="Nicolas Falcon",
        genre="indie",
        subgenre="indie vocal",
        region="unspecified",
        language="English",
        mood_tags=("vocal", "acoustic", "introspective"),
        offset_hint_frac=0.30,
    ),
    RealTrackSpec(
        slot_id="real_cat_17",
        item_id="NicolasFalcon-NicolasFalconaaahh011",
        filename="03AThousandTimes.mp3",
        title="A Thousand Times",
        artist="Nicolas Falcon",
        album="Nicolas Falcon",
        genre="indie",
        subgenre="indie vocal",
        region="unspecified",
        language="English",
        mood_tags=("vocal", "melodic", "heartbreak"),
        offset_hint_frac=0.35,
    ),
    # Jazz & Guitar
    RealTrackSpec(
        slot_id="real_cat_18",
        item_id="Incompetech",
        filename="mp3-royaltyfree/Awesome Call.mp3",
        title="Awesome Call",
        artist="Kevin MacLeod",
        album="Jazz",
        genre="jazz",
        subgenre="jazz",
        region="unspecified",
        language="Instrumental",
        mood_tags=("warm", "groovy", "jazz"),
        offset_hint_frac=0.35,
    ),
    RealTrackSpec(
        slot_id="real_cat_19",
        item_id="Incompetech",
        filename="mp3-royaltyfree/AcidJazz.mp3",
        title="AcidJazz",
        artist="Kevin MacLeod",
        album="Disco and Lounge",
        genre="jazz",
        subgenre="disco and lounge",
        region="unspecified",
        language="Instrumental",
        mood_tags=("groovy", "upbeat", "lounge"),
        offset_hint_frac=0.35,
    ),
    RealTrackSpec(
        slot_id="real_cat_20",
        item_id="analogues-of-infinity",
        filename="03-Rings Around the Sun.mp3",
        title="Rings Around the Sun",
        artist="Vic Dillahay",
        album="Analogues of Infinity",
        genre="jazz",
        subgenre="solo electric guitar",
        region="unspecified",
        language="Instrumental",
        mood_tags=("intimate", "improvised", "warm"),
        offset_hint_frac=0.55,
    ),
    # Folk / World / Latin / Rock
    RealTrackSpec(
        slot_id="real_cat_21",
        item_id="Incompetech",
        filename="mp3-royaltyfree/Achaidh Cheide.mp3",
        title="Achaidh Cheide",
        artist="Kevin MacLeod",
        album="Celtic and Folk",
        genre="folk",
        subgenre="celtic and folk",
        region="unspecified",
        language="Instrumental",
        mood_tags=("acoustic", "folk", "warm"),
        offset_hint_frac=0.55,
    ),
    RealTrackSpec(
        slot_id="real_cat_22",
        item_id="Incompetech",
        filename="mp3-royaltyfree/AngloZulu.mp3",
        title="AngloZulu",
        artist="Kevin MacLeod",
        album="African",
        genre="world",
        subgenre="percussive ensemble",
        region="unspecified",
        language="Instrumental",
        mood_tags=("rhythmic", "percussive", "ensemble"),
        offset_hint_frac=0.35,
    ),
    RealTrackSpec(
        slot_id="real_cat_23",
        item_id="Incompetech",
        filename="mp3-royaltyfree/Back on Track.mp3",
        title="Back on Track",
        artist="Kevin MacLeod",
        album="Latin Sounds",
        genre="latin",
        subgenre="latin sounds",
        region="unspecified",
        language="Instrumental",
        mood_tags=("upbeat", "warm", "dance"),
        offset_hint_frac=0.35,
    ),
    RealTrackSpec(
        slot_id="real_cat_24",
        item_id="Incompetech",
        filename="mp3-royaltyfree/Big Rock.mp3",
        title="Big Rock",
        artist="Kevin MacLeod",
        album="Rock harder",
        genre="rock",
        subgenre="rock harder",
        region="unspecified",
        language="Instrumental",
        mood_tags=("energetic", "workout", "driving"),
        offset_hint_frac=0.55,
    ),
)


def _normalize_license_id(license_url: str) -> str:
    low = (license_url or "").strip().lower()
    for tok in FORBIDDEN_LICENSE_TOKENS:
        if tok in low:
            raise ValueError(f"Forbidden license detected ({tok}): {license_url}")
    if "creativecommons.org/publicdomain/zero/1.0" in low:
        return "CC0-1.0"
    if "creativecommons.org/publicdomain/mark/1.0" in low:
        return "PDM-1.0"
    if "creativecommons.org/licenses/by/4.0" in low:
        return "CC-BY-4.0"
    if "creativecommons.org/licenses/by/3.0" in low:
        return "CC-BY-3.0"
    if not any(pat in low for pat in ALLOWED_LICENSE_PATTERNS):
        raise ValueError(f"Unverified or disallowed license URL: {license_url}")
    return f"CC-BY ({license_url})"


def _build_attribution(spec: RealTrackSpec, license_id: str, license_url: str, item_meta: Dict[str, Any]) -> str:
    if spec.item_id == "Incompetech":
        return (
            f'"{spec.title}" — Music by Kevin MacLeod (incompetech.com). '
            f"Licensed under Creative Commons: By Attribution 3.0 ({license_url})."
        )
    if spec.item_id == "musopen-chopin":
        return (
            f'"{spec.title}" performed by Aaron Dunn (Musopen). '
            f"License: {license_id} ({license_url})."
        )
    creator = spec.artist or str(item_meta.get("creator") or "Internet Archive Contributor")
    return (
        f'"{spec.title}" by {creator} ({spec.album}). '
        f"Licensed under {license_id} ({license_url})."
    )


def _http_get_json(url: str, timeout: int = 20, retries: int = 3) -> Dict[str, Any]:
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, timeout=timeout, headers={"User-Agent": "SonicDNA-M9-AudioPipeline/1.0"})
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def _download_file(url: str, dest_path: Path, timeout: int = 45, retries: int = 3) -> Path:
    if dest_path.exists() and dest_path.stat().st_size > 1024:
        return dest_path
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest_path.with_suffix(dest_path.suffix + ".part")
    last_err: Optional[Exception] = None
    try:
        for attempt in range(retries):
            try:
                with requests.get(
                    url,
                    stream=True,
                    timeout=timeout,
                    headers={"User-Agent": "SonicDNA-M9-AudioPipeline/1.0"},
                ) as resp:
                    resp.raise_for_status()
                    with open(tmp, "wb") as fh:
                        for chunk in resp.iter_content(chunk_size=65536):
                            if chunk:
                                fh.write(chunk)
                    tmp.replace(dest_path)
                return dest_path
            except Exception as exc:
                last_err = exc
                if tmp.exists():
                    tmp.unlink(missing_ok=True)
                time.sleep(1.5 * (attempt + 1))
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
    raise RuntimeError(f"Failed downloading {url}: {last_err}")


def _select_musical_excerpt(
    samples: np.ndarray,
    sr: int,
    duration_sec: float,
    offset_hint_frac: float = 0.30,
) -> np.ndarray:
    """
    Choose a clean non-silent musical excerpt of `duration_sec` away from
    leading/trailing silence, preferring an active region near `offset_hint_frac`.
    """
    target_len = int(round(duration_sec * sr))
    if samples.size <= target_len:
        if samples.size == 0:
            raise ValueError("Decoded audio has 0 samples")
        out = np.zeros(target_len, dtype=np.float64)
        pos = 0
        while pos < target_len:
            take = min(samples.size, target_len - pos)
            out[pos : pos + take] = samples[:take]
            pos += take
        return out

    max_start = samples.size - target_len
    lo = min(max_start, int(samples.size * 0.12))
    hi = max(lo, min(max_start, int(samples.size * 0.78)))
    hint_idx = int(max(lo, min(hi, round(samples.size * offset_hint_frac))))

    step = max(1, int(sr * 1.5))
    candidates = [hint_idx]
    for pos in range(lo, hi + 1, step):
        if abs(pos - hint_idx) >= int(sr * 1.0):
            candidates.append(pos)

    best_pos = hint_idx
    best_score = -1.0
    for pos in candidates:
        seg = samples[pos : pos + target_len]
        rms = float(np.sqrt(np.mean(seg ** 2)))
        if rms < 1e-3:
            continue
        sub_n = sr
        sub_rms = [
            float(np.sqrt(np.mean(seg[k : k + sub_n] ** 2)))
            for k in range(0, target_len - sub_n + 1, sub_n)
        ]
        min_sub = min(sub_rms) if sub_rms else rms
        if min_sub < rms * 0.12:
            continue
        dist_penalty = abs(pos - hint_idx) / max(1, samples.size)
        score = min(1.0, rms * 10.0) * 0.6 + min(1.0, min_sub / (rms + 1e-9)) * 0.4 - dist_penalty * 0.25
        if score > best_score:
            best_score = score
            best_pos = pos

    return samples[best_pos : best_pos + target_len].copy()


def _normalize_excerpt(samples: np.ndarray, sr: int) -> np.ndarray:
    """
    Apply short boundary fades, normalize RMS to -16.0 dBFS, and apply smooth
    transparent peak limiting <= -1.0 dBFS so zero clipping occurs while
    maintaining integrated RMS strictly within [-16.5, -15.5] dBFS.
    """
    x = samples.astype(np.float64) - float(np.mean(samples))
    fade_in = min(x.size // 10, int(0.04 * sr))
    fade_out = min(x.size // 10, int(0.12 * sr))
    if fade_in > 1:
        x[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    if fade_out > 1:
        x[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    target_rms = 10.0 ** (TARGET_RMS_DBFS / 20.0)
    max_peak = 10.0 ** (MAX_PEAK_DBFS / 20.0)

    for _ in range(4):
        cur_rms = float(np.sqrt(np.mean(x ** 2)))
        if cur_rms < 1e-9:
            raise ValueError("Selected excerpt is silent")
        x = x * (target_rms / cur_rms)
        cur_peak = float(np.max(np.abs(x)))
        if cur_peak > max_peak:
            knee = 0.72 * max_peak
            over = np.abs(x) > knee
            if np.any(over):
                sign = np.sign(x[over])
                excess = np.abs(x[over]) - knee
                span = max_peak - knee
                x[over] = sign * (knee + span * np.tanh(excess / span))
        else:
            break

    cur_rms = float(np.sqrt(np.mean(x ** 2)))
    if cur_rms > 1e-9:
        x = x * (target_rms / cur_rms)
    cur_peak = float(np.max(np.abs(x)))
    if cur_peak > max_peak:
        x = x * (max_peak / cur_peak)

    return np.clip(x, -1.0, 1.0)


def _write_mono_wav(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.round(np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _audit_pair_isolation(
    pair_index: int,
    contrast_group: str,
    experiment_tier: str,
    clip_a_id: str,
    clip_b_id: str,
    title_a: str,
    title_b: str,
    intended_dimension: str,
    feat_a: Dict[str, Any],
    feat_b: Dict[str, Any],
    declared_dims_a: Optional[Dict[str, float]] = None,
    declared_dims_b: Optional[Dict[str, float]] = None,
    expected_direction: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compute honest DSP deltas, directional polarity agreement, and confounding
    dimensions for a contrast pair.

    STRICT HONESTY RULE:
    `clean_isolation` is assigned ONLY when:
      1. ZERO confounding dimensions differ by >= CONFOUNDING_DELTA_THRESHOLD, AND
      2. `intended_dimension_delta >= 0.12`, AND
      3. Observed DSP polarity matches `expected_direction` (when specified).
    """
    dsp_a = feat_a["dsp_metrics"]
    dsp_b = feat_b["dsp_metrics"]
    dims_a = feat_a["dimensions"]
    dims_b = feat_b["dimensions"]

    loudness_diff_db = round(abs(float(dsp_a["rms_dbfs"]) - float(dsp_b["rms_dbfs"])), 3)
    tempo_diff_bpm = round(abs(float(dsp_a["tempo_bpm"]) - float(dsp_b["tempo_bpm"])), 2)
    centroid_diff_hz = round(abs(float(dsp_a["spectral_centroid_hz"]) - float(dsp_b["spectral_centroid_hz"])), 2)
    bandwidth_diff_hz = round(abs(float(dsp_a["spectral_bandwidth_hz"]) - float(dsp_b["spectral_bandwidth_hz"])), 2)
    onset_density_diff = round(abs(float(dsp_a["onset_density"]) - float(dsp_b["onset_density"])), 4)
    harmonic_ratio_diff = round(abs(float(dsp_a["harmonic_ratio"]) - float(dsp_b["harmonic_ratio"])), 4)

    all_dim_deltas: Dict[str, float] = {}
    confounding_dims: List[str] = []
    for dim in CANONICAL_DIMENSIONS:
        delta = round(abs(float(dims_a[dim]) - float(dims_b[dim])), 4)
        all_dim_deltas[dim] = delta
        if dim != intended_dimension and delta >= CONFOUNDING_DELTA_THRESHOLD:
            confounding_dims.append(dim)

    val_a = float(dims_a.get(intended_dimension, 0.5))
    val_b = float(dims_b.get(intended_dimension, 0.5))
    intended_delta = all_dim_deltas.get(intended_dimension, 0.0)

    # Infer expected direction from declared metadata on synthetic pairs if not provided
    inferred_direction = expected_direction
    if inferred_direction is None and declared_dims_a and declared_dims_b:
        da = float(declared_dims_a.get(intended_dimension, 0.5))
        db = float(declared_dims_b.get(intended_dimension, 0.5))
        if db > da + 1e-4:
            inferred_direction = "b_gt_a"
        elif da > db + 1e-4:
            inferred_direction = "a_gt_b"

    polarity_matches = True
    if inferred_direction == "b_gt_a":
        polarity_matches = val_b > val_a
    elif inferred_direction == "a_gt_b":
        polarity_matches = val_a > val_b

    declared_intended_delta: Optional[float] = None
    declared_confounders: Optional[List[str]] = None
    if declared_dims_a and declared_dims_b:
        declared_intended_delta = round(
            abs(float(declared_dims_a[intended_dimension]) - float(declared_dims_b[intended_dimension])),
            4,
        )
        declared_confounders = [
            dim
            for dim in CANONICAL_DIMENSIONS
            if dim != intended_dimension
            and abs(float(declared_dims_a[dim]) - float(declared_dims_b[dim])) >= CONFOUNDING_DELTA_THRESHOLD
        ]

    if len(confounding_dims) == 0 and intended_delta >= 0.12 and polarity_matches:
        isolation_status = "clean_isolation"
    elif not polarity_matches:
        isolation_status = "polarity_mismatch_or_confounded"
    elif intended_delta < 0.08:
        isolation_status = "weak_intended_contrast_with_confounding" if confounding_dims else "insufficient_contrast"
    else:
        isolation_status = "multi_dimension_confounding"

    report: Dict[str, Any] = {
        "pair_index": pair_index,
        "contrast_group": contrast_group,
        "experiment_tier": experiment_tier,
        "human_perceptual_validation_status": HUMAN_PERCEPTUAL_VALIDATION_STATUS,
        "clip_a": clip_a_id,
        "clip_b": clip_b_id,
        "title_a": title_a,
        "title_b": title_b,
        "intended_dimension": intended_dimension,
        "intended_dimension_delta": intended_delta,
        "expected_direction": inferred_direction or "unspecified",
        "polarity_matches": polarity_matches,
        "loudness_diff_db": loudness_diff_db,
        "tempo_diff_bpm": tempo_diff_bpm,
        "centroid_diff_hz": centroid_diff_hz,
        "bandwidth_diff_hz": bandwidth_diff_hz,
        "onset_density_diff": onset_density_diff,
        "harmonic_ratio_diff": harmonic_ratio_diff,
        "confounding_dimensions": sorted(confounding_dims),
        "confounding_count": len(confounding_dims),
        "confounding_delta_threshold": CONFOUNDING_DELTA_THRESHOLD,
        "isolation_status": isolation_status,
        "all_dsp_dimension_deltas": all_dim_deltas,
    }
    if declared_intended_delta is not None:
        report["declared_intended_dimension_delta"] = declared_intended_delta
        report["declared_confounding_dimensions"] = sorted(declared_confounders or [])
    return report


audit_m9_pair_isolation = _audit_pair_isolation


def _summarize_pair_tier(pair_reports: List[Dict[str, Any]]) -> Dict[str, int]:
    isolated = sum(1 for p in pair_reports if p["isolation_status"] == "clean_isolation")
    weak = sum(1 for p in pair_reports if p["isolation_status"] == "insufficient_contrast")
    confounded = sum(
        1
        for p in pair_reports
        if p["isolation_status"] not in {"clean_isolation", "insufficient_contrast"}
    )
    return {
        "total_pairs": len(pair_reports),
        "clean_isolation_count": isolated,
        "confounded_count": confounded,
        "weak_contrast_count": weak,
    }


def audit_synthetic_assessment_pairs(
    synth_catalog_path: Path = SYNTH_ASSESSMENT_CATALOG_PATH,
) -> List[Dict[str, Any]]:
    """Re-audit all 12 synthetic pairs from `assessment_catalog.json` using real DSP."""
    payload = json.loads(synth_catalog_path.read_text(encoding="utf-8"))
    clips = payload.get("clips", [])
    clips_by_id = {c["asset_id"]: c for c in clips}
    pairs_out: List[Dict[str, Any]] = []

    for idx in range(1, 25, 2):
        id_a = f"clip_a{idx:02d}"
        id_b = f"clip_a{idx + 1:02d}"
        ca = clips_by_id.get(id_a)
        cb = clips_by_id.get(id_b)
        if not ca or not cb:
            continue

        wav_a = BACKEND_DIR / ca["file_path"]
        wav_b = BACKEND_DIR / cb["file_path"]
        feat_a = extract_audio_features(wav_a)
        feat_b = extract_audio_features(wav_b)
        rel = ca.get("relevant_dimensions") or ["energy"]
        intended_dim = rel[0]

        pairs_out.append(
            _audit_pair_isolation(
                pair_index=(idx + 1) // 2,
                contrast_group=ca.get("contrast_group", f"synth_pair_{(idx + 1) // 2}"),
                experiment_tier="controlled_synthetic_experiment",
                clip_a_id=id_a,
                clip_b_id=id_b,
                title_a=ca.get("title", id_a),
                title_b=cb.get("title", id_b),
                intended_dimension=intended_dim,
                feat_a=feat_a,
                feat_b=feat_b,
                declared_dims_a=ca.get("features"),
                declared_dims_b=cb.get("features"),
            )
        )
    return pairs_out


def build_real_audio_and_catalogs(
    *,
    cache_dir: Optional[Path] = None,
    cleanup_cache: bool = True,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Download verified CC0/PD/CC-BY Internet Archive audio, extract normalized
    10.0s assessment WAVs and 15.0s catalog preview WAVs, analyze all WAVs via
    `audio_feature_extractor`, audit contrast pairs, and write JSON catalogs.
    """
    REAL_ASSESSMENT_DIR.mkdir(parents=True, exist_ok=True)
    REAL_CATALOG_PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)

    own_temp = cache_dir is None
    if own_temp:
        temp_obj = tempfile.TemporaryDirectory(prefix="sonicdna_ia_m9_")
        work_cache = Path(temp_obj.name)
    else:
        temp_obj = None
        work_cache = Path(cache_dir)
        work_cache.mkdir(parents=True, exist_ok=True)

    try:
        all_specs = list(REAL_ASSESSMENT_SPECS) + list(REAL_CATALOG_SPECS)
        item_ids = sorted({s.item_id for s in all_specs})
        item_meta_map: Dict[str, Dict[str, Any]] = {}
        license_info_map: Dict[str, Tuple[str, str]] = {}

        for item_id in item_ids:
            meta_json = _http_get_json(f"https://archive.org/metadata/{item_id}")
            md = meta_json.get("metadata", {})
            lic_url = str(md.get("licenseurl") or "").strip()
            lic_id = _normalize_license_id(lic_url)
            item_meta_map[item_id] = md
            license_info_map[item_id] = (lic_id, lic_url)

        def _process_spec(
            spec: RealTrackSpec,
            out_wav: Path,
            duration_sec: float,
            url_prefix: str,
        ) -> Dict[str, Any]:
            lic_id, lic_url = license_info_map[spec.item_id]
            md = item_meta_map[spec.item_id]
            encoded_name = quote(spec.filename, safe="/")
            download_url = f"https://archive.org/download/{spec.item_id}/{encoded_name}"
            source_url = f"https://archive.org/details/{spec.item_id}"

            local_src = work_cache / spec.item_id / spec.filename.replace("/", "_")
            _download_file(download_url, local_src)

            decoded = miniaudio.decode_file(
                str(local_src),
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=1,
                sample_rate=SAMPLE_RATE,
            )
            full_samples = np.asarray(decoded.samples, dtype=np.float64) / 32768.0
            excerpt = _select_musical_excerpt(
                full_samples,
                SAMPLE_RATE,
                duration_sec=duration_sec,
                offset_hint_frac=spec.offset_hint_frac,
            )
            normalized = _normalize_excerpt(excerpt, SAMPLE_RATE)
            sha256_hex = _write_mono_wav(out_wav, normalized, SAMPLE_RATE)

            extracted = extract_audio_features(out_wav)
            dsp = extracted["dsp_metrics"]
            if dsp["is_silent"] or dsp["is_clipped"]:
                raise RuntimeError(f"DSP gate failed for {out_wav.name}: {dsp}")
            if not (-16.5 <= dsp["rms_dbfs"] <= -15.5) or dsp["peak_dbfs"] > -0.5:
                raise RuntimeError(
                    f"Normalization bounds failed for {out_wav.name}: "
                    f"rms={dsp['rms_dbfs']}, peak={dsp['peak_dbfs']}"
                )

            attribution = _build_attribution(spec, lic_id, lic_url, md)
            return {
                "spec": spec,
                "sha256": sha256_hex,
                "download_url": download_url,
                "source_url": source_url,
                "license_id": lic_id,
                "license_url": lic_url,
                "attribution": attribution,
                "local_audio_url": f"{url_prefix}/{out_wav.name}",
                "relative_file_path": f"data/{out_wav.parent.name}/{out_wav.name}",
                "extracted": extracted,
            }

        # 1. Build 12 Real Assessment Clips (10.0s)
        assessment_clips: List[Dict[str, Any]] = []
        assessment_by_id: Dict[str, Dict[str, Any]] = {}
        for spec in REAL_ASSESSMENT_SPECS:
            out_wav = REAL_ASSESSMENT_DIR / f"{spec.slot_id}.wav"
            res = _process_spec(spec, out_wav, ASSESSMENT_DURATION_SEC, "/real-assessment-audio")
            ext = res["extracted"]
            dsp = ext["dsp_metrics"]

            clip_rec: Dict[str, Any] = {
                "asset_id": spec.slot_id,
                "file_path": res["relative_file_path"],
                "audio_url": res["local_audio_url"],
                "title": spec.title,
                "artist_name": spec.artist,
                "album": spec.album,
                "genre": spec.genre,
                "subgenre": spec.subgenre,
                "region": spec.region,
                "region_provenance": REGION_PROVENANCE,
                "language": spec.language,
                "mood_tags": list(spec.mood_tags),
                "contrast_group": spec.contrast_group,
                "intended_dimension": spec.intended_dimension,
                "pair_role": spec.pair_role,
                "experiment_tier": "real_recording_comparison",
                "human_perceptual_validation_status": HUMAN_PERCEPTUAL_VALIDATION_STATUS,
                "source_id": "internet_archive",
                "source_url": res["source_url"],
                "download_url": res["download_url"],
                "license_id": res["license_id"],
                "license_url": res["license_url"],
                "attribution": res["attribution"],
                "availability_state": "verified_playable",
                "duration_sec": dsp["duration_sec"],
                "sample_rate": dsp["sample_rate"],
                "channels": CHANNELS,
                "rms_dbfs": dsp["rms_dbfs"],
                "peak_dbfs": dsp["peak_dbfs"],
                "sha256": res["sha256"],
                "tempo_bpm": dsp["tempo_bpm"],
                "dsp_metrics": dsp,
                "dimensions": ext["dimensions"],
                "features": ext["dimensions"],
                "feature_confidence": ext["feature_confidence"],
                "feature_provenance": ext["feature_provenance"],
                "non_inferable_from_audio": ext["non_inferable_from_audio"],
                "provenance_note": ext["provenance_note"],
            }
            assessment_clips.append(clip_rec)
            assessment_by_id[spec.slot_id] = clip_rec

        # 2. Pair Isolation Audit (6 Real Pairs + 12 Synthetic Pairs)
        real_pair_reports: List[Dict[str, Any]] = []
        for idx in range(0, len(REAL_ASSESSMENT_SPECS), 2):
            sa = REAL_ASSESSMENT_SPECS[idx]
            sb = REAL_ASSESSMENT_SPECS[idx + 1]
            ca = assessment_by_id[sa.slot_id]
            cb = assessment_by_id[sb.slot_id]
            real_pair_reports.append(
                _audit_pair_isolation(
                    pair_index=(idx // 2) + 1,
                    contrast_group=sa.contrast_group or f"real_pair_{(idx // 2) + 1}",
                    experiment_tier="real_recording_comparison",
                    clip_a_id=sa.slot_id,
                    clip_b_id=sb.slot_id,
                    title_a=sa.title,
                    title_b=sb.title,
                    intended_dimension=sa.intended_dimension or "energy",
                    feat_a={"dsp_metrics": ca["dsp_metrics"], "dimensions": ca["dimensions"]},
                    feat_b={"dsp_metrics": cb["dsp_metrics"], "dimensions": cb["dimensions"]},
                    expected_direction=sa.expected_direction,
                )
            )

        synthetic_pair_reports = audit_synthetic_assessment_pairs()

        assessment_catalog_payload: Dict[str, Any] = {
            "schema_version": "1.0.0",
            "catalog_id": "sonicdna_real_assessment_audio_v1",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "experiment_tier": "real_recording_comparison",
            "human_perceptual_validation_status": HUMAN_PERCEPTUAL_VALIDATION_STATUS,
            "region_provenance": REGION_PROVENANCE,
            "sample_rate": SAMPLE_RATE,
            "channels": CHANNELS,
            "duration_sec": ASSESSMENT_DURATION_SEC,
            "target_rms_dbfs": TARGET_RMS_DBFS,
            "max_peak_dbfs": MAX_PEAK_DBFS,
            "clip_count": len(assessment_clips),
            "real_pair_count": len(real_pair_reports),
            "synthetic_pair_audit_count": len(synthetic_pair_reports),
            "clips": assessment_clips,
            "real_contrast_pairs": real_pair_reports,
            "synthetic_contrast_pairs_audit": synthetic_pair_reports,
            "pair_isolation_summary": {
                "real_recording_comparison": _summarize_pair_tier(real_pair_reports),
                "controlled_synthetic_experiment": _summarize_pair_tier(synthetic_pair_reports),
            },
        }
        REAL_ASSESSMENT_CATALOG_PATH.write_text(
            json.dumps(assessment_catalog_payload, indent=2),
            encoding="utf-8",
        )

        # 3. Build 24 Real Playable Catalog Tracks (15.0s previews)
        catalog_tracks: List[Dict[str, Any]] = []
        for spec in REAL_CATALOG_SPECS:
            out_wav = REAL_CATALOG_PREVIEWS_DIR / f"{spec.slot_id}.wav"
            res = _process_spec(spec, out_wav, CATALOG_DURATION_SEC, "/real-audio")
            ext = res["extracted"]
            dsp = ext["dsp_metrics"]

            track_rec: Dict[str, Any] = {
                "track_id": spec.slot_id,
                "catalog_version": "3.0.0-real-ia",
                "track_name": spec.title,
                "artist_name": spec.artist,
                "album": spec.album,
                "genre": spec.genre,
                "subgenre": spec.subgenre,
                "region": spec.region,
                "region_provenance": REGION_PROVENANCE,
                "language": spec.language,
                "mood_tags": list(spec.mood_tags),
                "duration_sec": dsp["duration_sec"],
                "tempo_bpm": dsp["tempo_bpm"],
                "sample_rate": dsp["sample_rate"],
                "channels": CHANNELS,
                "rms_dbfs": dsp["rms_dbfs"],
                "peak_dbfs": dsp["peak_dbfs"],
                "sha256": res["sha256"],
                "playback_url": res["local_audio_url"],
                "local_audio_url": res["local_audio_url"],
                "preview_url": res["local_audio_url"],
                "file_path": res["relative_file_path"],
                "source_audio_url": res["download_url"],
                "source_url": res["source_url"],
                "source_id": "internet_archive",
                "provenance": "internet_archive_verified_cc",
                "license_id": res["license_id"],
                "license": res["license_id"],
                "license_url": res["license_url"],
                "usage_rights": res["license_id"],
                "attribution": res["attribution"],
                "availability_state": "verified_playable",
                "is_preview": True,
                "popularity": 50,
                "novelty_score": round(float(ext["dimensions"]["novelty_tolerance"]), 4),
                "dsp_metrics": dsp,
                "dimensions": ext["dimensions"],
                "feature_confidence": ext["feature_confidence"],
                "feature_provenance": ext["feature_provenance"],
                "non_inferable_from_audio": ext["non_inferable_from_audio"],
                "provenance_note": ext["provenance_note"],
            }
            catalog_tracks.append(track_rec)

        real_catalog_payload: Dict[str, Any] = {
            "schema_version": "1.0.0",
            "catalog_id": "sonicdna_real_music_catalog_v1",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "source_policy": "internet_archive_cc0_pdm_ccby_only_no_nc_no_nd_no_spotify",
            "region_provenance": REGION_PROVENANCE,
            "feature_provenance": FEATURE_PROVENANCE,
            "non_inferable_from_audio": list(NON_INFERABLE_FROM_AUDIO),
            "track_count": len(catalog_tracks),
            "tracks": catalog_tracks,
        }
        REAL_MUSIC_CATALOG_PATH.write_text(
            json.dumps(real_catalog_payload, indent=2),
            encoding="utf-8",
        )

        return assessment_catalog_payload, real_catalog_payload
    finally:
        if temp_obj is not None and cleanup_cache:
            temp_obj.cleanup()


def main() -> None:
    cache = Path(tempfile.gettempdir()) / "sonicdna_ia_m9_cache"
    assess, catalog = build_real_audio_and_catalogs(cache_dir=cache, cleanup_cache=False)
    print(f"Built {assess['clip_count']} assessment WAVs -> {REAL_ASSESSMENT_CATALOG_PATH}")
    print(f"Built {catalog['track_count']} catalog preview WAVs -> {REAL_MUSIC_CATALOG_PATH}")
    print("Pair isolation summary:", json.dumps(assess["pair_isolation_summary"], indent=2))


if __name__ == "__main__":
    main()
