"""
independent_catalog.py — Independently Sourced Non-Spotify Music Catalog for SonicDNA.

Provides 260 distinct curated tracks (20 per region across all 13 cultural regions):
- v1: 104 preserved tracks (`ind_001`..`ind_104`, provenance `sonicdna_independent_catalog_v1`)
- v2: 156 original curated tracks (`ind_105`..`ind_260`, provenance `sonicdna_original_catalog_v2`)

Every entry carries full 16-dimension musical profiles, enriched metadata
(`album`, `subgenre`, `duration_sec`, `availability`, `catalog_version`),
mood tags, popularity/novelty tiers, tempo_bpm, and verified local `/audio/...`
preview assets separated cleanly from metadata-only entries.

Contains zero Spotify URIs, zero Spotify API calls, and zero Spotify dependencies.
"""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import unquote

from gemini_adapter import CANONICAL_MUSICAL_DIMENSIONS

CATALOG_VERSION = "2.0.0"
PROVENANCE_TAG = "sonicdna_independent_catalog_v1"
V2_PROVENANCE_TAG = "sonicdna_original_catalog_v2"
USAGE_RIGHTS_TAG = "curated_metadata_local_preview"

CULTURAL_REGIONS: Tuple[str, ...] = (
    "global_english",
    "japan",
    "korea",
    "latin_america",
    "west_africa",
    "south_asia",
    "middle_east",
    "france",
    "nordic",
    "uk",
    "brazil",
    "electronic_underground",
    "classic_jazz_blues",
)

CANONICAL_DIMENSIONS: Tuple[str, ...] = CANONICAL_MUSICAL_DIMENSIONS

_CLIPS_DIR = Path(__file__).resolve().parent / "data" / "clips"

_LOCAL_AUDIO_ASSETS: Dict[str, str] = {
    "ambient": "/audio/Ambient-drone-newage/ambient_drone_newage_01.mp3",
    "ambient_alt": "/audio/Ambientdronenew%20age/ambientdronenew_age_01.mp3",
    "blues": "/audio/blues/blues_01.mp3",
    "bollywood": "/audio/bollywood/bollywood_01.mp3",
    "classical": "/audio/classical/classical_01.mp3",
    "orchestral": "/audio/Dark%20orchestralcinematic/dark_orchestralcinematic_01.mp3",
    "pop": "/audio/Feel-good%20popfunk/feel_good_popfunk_01.mp3",
    "electronic": "/audio/Hard%20electronicEDMdrop/hard_electronicedmdrop_01.mp3",
    "kpop": "/audio/kpop/kpop_01.mp3",
    "indie": "/audio/Melancholic%20indiealt/melancholic_indiealt_01.mp3",
    "hiphop": "/audio/rap-hip-hop/rap_hip_hop_01.mp3",
    "reggae": "/audio/reggae/reggae_01.mp3",
    "acoustic": "/audio/Soft%20acoustic%20singer-songwriter/soft_acoustic_singer_songwriter_01.mp3",
    "latin_1": "/audio/Upbeat%20latinafrobeats/upbeat_latinafrobeats_01.mp3",
    "latin_2": "/audio/Upbeat%20latinafrobeats/upbeat_latinafrobeats_02.mp3",
    "latin_3": "/audio/Upbeat%20latinafrobeats/upbeat_latinafrobeats_03.mp3",
}

_REGION_ALIASES: Dict[str, str] = {
    "global": "global_english",
    "english": "global_english",
    "japanese": "japan",
    "jp": "japan",
    "south_korea": "korea",
    "korean": "korea",
    "kr": "korea",
    "latin": "latin_america",
    "global_spanish": "latin_america",
    "nigeria": "west_africa",
    "afrobeats": "west_africa",
    "ghana": "west_africa",
    "india": "south_asia",
    "india_hindi": "south_asia",
    "india_tamil": "south_asia",
    "india_punjabi": "south_asia",
    "bollywood": "south_asia",
    "arab_world": "middle_east",
    "global_arabic": "middle_east",
    "arabic": "middle_east",
    "french": "france",
    "fr": "france",
    "scandinavia": "nordic",
    "united_kingdom": "uk",
    "british": "uk",
    "brazilian": "brazil",
    "br": "brazil",
    "electronic": "electronic_underground",
    "jazz": "classic_jazz_blues",
    "blues": "classic_jazz_blues",
}


def _clamp01(value: float) -> float:
    return round(max(0.0, min(1.0, float(value))), 3)


def _derive_dimensions(
    *,
    energy: float,
    emotional_valence: float,
    acoustic_vs_electronic: float,
    vocal_vs_instrumental: float,
    rhythmic_complexity: float,
    melodic_complexity: float,
    production_density: float,
    tempo_bpm: int,
    popularity: int,
    novelty_score: float,
    region: str,
    language: str,
    atmospheric_preference: float,
) -> Dict[str, float]:
    """
    Compute a complete, consistent 16-dimension profile for a catalog track.

    NOTE: Tuple specs store raw acousticness (`1.0 = Acoustic`, `0.0 = Electronic`).
    This helper converts it to the canonical SonicDNA polarity:
      `acoustic_vs_electronic`: `0.0 = Acoustic & Organic`, `1.0 = Electronic & Synthetic`
    and derives `instrumentation` and `timbre` coherently with `preference_schema.py`.
    """
    raw_acousticness = _clamp01(acoustic_vs_electronic)
    canonical_ave = _clamp01(1.0 - raw_acousticness)
    tempo_pref = _clamp01((tempo_bpm - 60.0) / 115.0)
    familiarity_pref = _clamp01((popularity - 15.0) / 73.0)
    novelty_tol = _clamp01(novelty_score)
    cultural_open = _clamp01(0.45 if region == "global_english" else 0.72 + (novelty_score * 0.25))
    lang_pref = _clamp01(0.40 if language.lower() == "english" else (0.25 if language.lower() == "instrumental" else 0.85))
    lyrical_imp = _clamp01(vocal_vs_instrumental * 0.85 + (0.05 if language.lower() != "instrumental" else -0.25))
    instrumentation = _clamp01(0.45 * melodic_complexity + 0.35 * production_density + 0.20 * (1.0 - canonical_ave * 0.25))
    timbre = _clamp01(0.55 * canonical_ave + 0.25 * energy + 0.20 * (1.0 - atmospheric_preference))

    return {
        "energy": _clamp01(energy),
        "emotional_valence": _clamp01(emotional_valence),
        "acoustic_vs_electronic": canonical_ave,
        "vocal_vs_instrumental": _clamp01(vocal_vs_instrumental),
        "rhythmic_complexity": _clamp01(rhythmic_complexity),
        "melodic_complexity": _clamp01(melodic_complexity),
        "instrumentation": instrumentation,
        "timbre": timbre,
        "production_density": _clamp01(production_density),
        "tempo_preference": tempo_pref,
        "lyrical_importance": lyrical_imp,
        "familiarity_preference": familiarity_pref,
        "cultural_openness": cultural_open,
        "language_preference": lang_pref,
        "novelty_tolerance": novelty_tol,
        "atmospheric_preference": _clamp01(atmospheric_preference),
    }


# Tuple schema:
# (track_name, artist_name, region, genre, language, mood_tags, popularity, novelty_score,
#  tempo_bpm, asset_key, energy, valence, acoustic_vs_elec, vocal_vs_inst, rhythm_cx, melody_cx, density, atmo)
_CATALOG_SPECS: List[Tuple[Any, ...]] = [
    # ── 1. global_english (8 tracks) ──────────────────────────────────────────
    ("Midnight Horizon", "Velvet Static", "global_english", "indie", "English", ["nocturnal", "chill", "introspective"], 74, 0.28, 108, "indie", 0.48, 0.42, 0.45, 0.72, 0.44, 0.62, 0.54, 0.76),
    ("Golden Hour Echo", "The Harbor Pines", "global_english", "acoustic", "English", ["warm", "calm", "romantic"], 82, 0.18, 92, "acoustic", 0.36, 0.68, 0.90, 0.80, 0.32, 0.58, 0.30, 0.62),
    ("Neon Overdrive", "Pulse Meridian", "global_english", "pop", "English", ["energetic", "upbeat", "party"], 87, 0.16, 124, "pop", 0.86, 0.82, 0.18, 0.78, 0.56, 0.48, 0.78, 0.35),
    ("Concrete Cipher", "Marcus Vance", "global_english", "hip-hop", "English", ["confident", "workout", "rhythmic"], 79, 0.24, 96, "hiphop", 0.74, 0.54, 0.26, 0.92, 0.78, 0.42, 0.68, 0.28),
    ("Stillwater Study", "Claire Bennett", "global_english", "classical", "Instrumental", ["focus", "calm", "healing"], 38, 0.71, 74, "classical", 0.22, 0.46, 0.96, 0.06, 0.38, 0.84, 0.26, 0.88),
    ("Glass Cathedral", "Northbound Ghost", "global_english", "ambient", "Instrumental", ["focus", "atmospheric", "night_drive"], 24, 0.85, 82, "ambient", 0.28, 0.32, 0.38, 0.08, 0.34, 0.66, 0.48, 0.94),
    ("Suburban Lightning", "Paper Tigers", "global_english", "rock", "English", ["energetic", "rage", "workout"], 58, 0.46, 138, "indie", 0.88, 0.48, 0.42, 0.76, 0.64, 0.54, 0.74, 0.34),
    ("Copper Lanterns", "Elena Brooks", "global_english", "folk", "English", ["heartbreak", "acoustic", "melancholic"], 44, 0.61, 84, "acoustic", 0.30, 0.29, 0.92, 0.84, 0.30, 0.68, 0.24, 0.70),

    # ── 2. japan (8 tracks) ───────────────────────────────────────────────────
    ("Shibuya Rainlight", "Haruto Sato", "japan", "city pop", "Japanese", ["upbeat", "night_drive", "warm"], 76, 0.34, 118, "pop", 0.68, 0.74, 0.34, 0.74, 0.62, 0.72, 0.66, 0.58),
    ("Kamo River Dusk", "Aoi Takahashi", "japan", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 31, 0.79, 76, "ambient", 0.20, 0.44, 0.64, 0.08, 0.42, 0.78, 0.32, 0.92),
    ("Tokyo Neon Drift", "Kurokawa", "japan", "electronic", "Japanese", ["energetic", "night_drive", "dance"], 64, 0.48, 128, "electronic", 0.82, 0.58, 0.14, 0.52, 0.70, 0.62, 0.80, 0.66),
    ("Moss Temple Bells", "Kenji Morimoto", "japan", "classical", "Instrumental", ["healing", "calm", "focus"], 19, 0.88, 68, "classical", 0.18, 0.50, 0.94, 0.04, 0.48, 0.86, 0.22, 0.90),
    ("Paper Crane Waltz", "Miyu Kobayashi", "japan", "indie", "Japanese", ["melancholic", "heartbreak", "romantic"], 52, 0.56, 94, "indie", 0.42, 0.36, 0.72, 0.78, 0.46, 0.74, 0.42, 0.72),
    ("Osaka Funk Express", "Ginza Groove", "japan", "jazz fusion", "Japanese", ["celebration", "energetic", "upbeat"], 69, 0.42, 122, "pop", 0.79, 0.80, 0.48, 0.44, 0.82, 0.78, 0.70, 0.40),
    ("Snow on Hakone", "Ren Fujita", "japan", "acoustic", "Japanese", ["chill", "calm", "nocturnal"], 36, 0.74, 80, "acoustic", 0.26, 0.38, 0.88, 0.66, 0.36, 0.70, 0.28, 0.82),
    ("Metro Pulse 2099", "Yuna Hayashi", "japan", "synthpop", "Japanese", ["workout", "energetic", "party"], 81, 0.29, 134, "kpop", 0.88, 0.72, 0.16, 0.76, 0.64, 0.58, 0.82, 0.44),

    # ── 3. korea (8 tracks) ───────────────────────────────────────────────────
    ("Seoul Starlight", "Jimin Park", "korea", "k-pop", "Korean", ["upbeat", "celebration", "party"], 88, 0.17, 122, "kpop", 0.84, 0.85, 0.20, 0.84, 0.62, 0.60, 0.82, 0.36),
    ("Han River Mist", "Seoyeon Lim", "korea", "r&b", "Korean", ["chill", "romantic", "night_drive"], 71, 0.38, 90, "indie", 0.46, 0.48, 0.42, 0.82, 0.54, 0.66, 0.52, 0.74),
    ("Busan Velvet", "Doyun Kang", "korea", "hip-hop", "Korean", ["confident", "workout", "rhythmic"], 66, 0.44, 98, "hiphop", 0.72, 0.56, 0.24, 0.88, 0.76, 0.46, 0.70, 0.34),
    ("Jeju Wind Chimes", "Haneul Choi", "korea", "acoustic", "Korean", ["healing", "calm", "warm"], 42, 0.66, 82, "acoustic", 0.28, 0.58, 0.90, 0.74, 0.34, 0.64, 0.26, 0.78),
    ("Hongdae Afterhours", "Nari Jung", "korea", "indie", "Korean", ["melancholic", "introspective", "nocturnal"], 49, 0.58, 102, "indie", 0.44, 0.34, 0.62, 0.76, 0.48, 0.68, 0.48, 0.76),
    ("Neon Palace", "Vortex Seoul", "korea", "electronic", "Korean", ["energetic", "rage", "workout"], 61, 0.50, 136, "electronic", 0.90, 0.52, 0.12, 0.64, 0.72, 0.50, 0.88, 0.42),
    ("Moonlight over Gyeongbok", "Minjun Seo", "korea", "neo-classical", "Instrumental", ["focus", "calm", "atmospheric"], 22, 0.86, 72, "classical", 0.20, 0.42, 0.95, 0.05, 0.40, 0.86, 0.24, 0.91),
    ("Cherry Blossom Arcade", "Bora Han", "korea", "synthpop", "Korean", ["upbeat", "happy", "party"], 78, 0.30, 126, "kpop", 0.80, 0.86, 0.22, 0.80, 0.58, 0.62, 0.74, 0.40),

    # ── 4. latin_america (8 tracks) ───────────────────────────────────────────
    ("Fuego en la Playa", "Mateo Rivera", "latin_america", "latin pop", "Spanish", ["party", "celebration", "upbeat"], 86, 0.19, 104, "latin_1", 0.84, 0.88, 0.36, 0.82, 0.78, 0.54, 0.76, 0.30),
    ("Andes Sunrise", "Valeria Mendoza", "latin_america", "folk", "Spanish", ["healing", "warm", "acoustic"], 39, 0.68, 88, "acoustic", 0.38, 0.64, 0.92, 0.76, 0.56, 0.74, 0.34, 0.72),
    ("Noche de Bogota", "Camilo Vargas", "latin_america", "salsa", "Spanish", ["energetic", "dance", "celebration"], 72, 0.35, 118, "latin_2", 0.82, 0.84, 0.74, 0.78, 0.88, 0.72, 0.72, 0.26),
    ("Desierto Azul", "Lucia Morales", "latin_america", "indie", "Spanish", ["night_drive", "melancholic", "chill"], 47, 0.60, 96, "indie", 0.46, 0.38, 0.58, 0.74, 0.52, 0.68, 0.48, 0.78),
    ("Ritmo Callejero", "Diego Castillo", "latin_america", "urban latin", "Spanish", ["workout", "confident", "party"], 81, 0.25, 100, "latin_3", 0.80, 0.72, 0.22, 0.86, 0.80, 0.44, 0.78, 0.24),
    ("Havana Nocturne", "Trio Almendra", "latin_america", "bolero", "Spanish", ["romantic", "calm", "warm"], 55, 0.54, 78, "acoustic", 0.32, 0.52, 0.94, 0.78, 0.62, 0.76, 0.32, 0.68),
    ("Patagonia Wind", "Santi Navarro", "latin_america", "ambient", "Instrumental", ["focus", "atmospheric", "calm"], 18, 0.89, 74, "ambient_alt", 0.22, 0.40, 0.68, 0.06, 0.38, 0.72, 0.30, 0.93),
    ("Caribe Dub", "Sol & Tambor", "latin_america", "reggae", "Spanish", ["chill", "warm", "upbeat"], 63, 0.45, 86, "reggae", 0.60, 0.78, 0.54, 0.70, 0.72, 0.52, 0.56, 0.54),

    # ── 5. west_africa (8 tracks) ─────────────────────────────────────────────
    ("Lagos Gold", "Tunde Balogun", "west_africa", "afrobeats", "English/Yoruba", ["celebration", "upbeat", "party"], 85, 0.22, 112, "latin_1", 0.82, 0.88, 0.38, 0.80, 0.84, 0.60, 0.72, 0.32),
    ("Accra Midnight", "Kofi Mensah", "west_africa", "highlife", "Twi/English", ["warm", "romantic", "chill"], 62, 0.48, 106, "latin_2", 0.64, 0.76, 0.72, 0.74, 0.82, 0.70, 0.54, 0.46),
    ("Dakar Horizon", "Amina Diallo", "west_africa", "mbalax", "Wolof", ["energetic", "workout", "celebration"], 45, 0.65, 126, "latin_3", 0.86, 0.78, 0.68, 0.76, 0.94, 0.68, 0.66, 0.30),
    ("Kora in the Rain", "Moussa Kouyate", "west_africa", "acoustic", "Instrumental", ["focus", "healing", "calm"], 26, 0.84, 78, "acoustic", 0.24, 0.54, 0.98, 0.08, 0.74, 0.86, 0.22, 0.86),
    ("Abuja Bounce", "Zainab Bello", "west_africa", "afropop", "Pidgin", ["party", "confident", "upbeat"], 79, 0.30, 114, "pop", 0.78, 0.84, 0.30, 0.82, 0.80, 0.54, 0.70, 0.30),
    ("Bamako Twilight", "Oumar Traore", "west_africa", "desert blues", "Bambara", ["introspective", "night_drive", "blues"], 33, 0.77, 94, "blues", 0.46, 0.44, 0.84, 0.68, 0.76, 0.78, 0.38, 0.74),
    ("Eko Streetlights", "Chidi Okafor", "west_africa", "alte", "English/Igbo", ["chill", "nocturnal", "smooth"], 56, 0.53, 98, "reggae", 0.54, 0.58, 0.46, 0.78, 0.72, 0.58, 0.52, 0.64),
    ("Sahel Pulse", "Femi Adeyemi", "west_africa", "afro-house", "Instrumental", ["workout", "energetic", "dance"], 41, 0.69, 124, "electronic", 0.85, 0.66, 0.26, 0.16, 0.90, 0.56, 0.76, 0.52),

    # ── 6. south_asia (8 tracks) ──────────────────────────────────────────────
    ("Monsoon Courtyard", "Aarav Mehta", "south_asia", "bollywood", "Hindi", ["romantic", "warm", "healing"], 84, 0.21, 96, "bollywood", 0.62, 0.74, 0.64, 0.84, 0.66, 0.76, 0.62, 0.56),
    ("Lahore Express", "Zoya Khan", "south_asia", "punjabi pop", "Punjabi", ["party", "energetic", "workout"], 80, 0.26, 128, "latin_1", 0.88, 0.84, 0.34, 0.82, 0.82, 0.56, 0.78, 0.28),
    ("Raga Morning Mist", "Pandit Dev Sharma", "south_asia", "classical", "Instrumental", ["focus", "calm", "healing"], 21, 0.87, 70, "classical", 0.20, 0.52, 0.98, 0.04, 0.80, 0.92, 0.20, 0.90),
    ("Chennai Coastline", "Karthik Iyer", "south_asia", "tamil indie", "Tamil", ["upbeat", "celebration", "warm"], 68, 0.42, 114, "bollywood", 0.72, 0.80, 0.52, 0.80, 0.74, 0.72, 0.64, 0.44),
    ("Sufi Lantern", "Ruhani Ensemble", "south_asia", "qawwali", "Urdu", ["introspective", "emotional", "warm"], 48, 0.61, 92, "acoustic", 0.52, 0.56, 0.88, 0.86, 0.78, 0.84, 0.48, 0.72),
    ("Mumbai Midnight", "Vikram Rao", "south_asia", "electronic", "Hindi", ["night_drive", "energetic", "chill"], 57, 0.52, 120, "electronic", 0.76, 0.50, 0.22, 0.54, 0.70, 0.62, 0.76, 0.62),
    ("Darjeeling Tea Fog", "Ananya Sen", "south_asia", "indie folk", "Bengali", ["melancholic", "calm", "heartbreak"], 34, 0.75, 82, "indie", 0.32, 0.36, 0.86, 0.78, 0.44, 0.74, 0.30, 0.78),
    ("Jaipur Brass", "Rohan Verma", "south_asia", "bhangra fusion", "Punjabi", ["celebration", "confident", "party"], 73, 0.36, 132, "pop", 0.86, 0.86, 0.44, 0.76, 0.84, 0.60, 0.76, 0.30),

    # ── 7. middle_east (8 tracks) ─────────────────────────────────────────────
    ("Beirut Velvet Night", "Layla Haddad", "middle_east", "arabic pop", "Arabic", ["romantic", "warm", "night_drive"], 77, 0.33, 108, "latin_2", 0.66, 0.68, 0.52, 0.82, 0.74, 0.76, 0.64, 0.54),
    ("Oud of Damascus", "Tariq Al-Mansoor", "middle_east", "classical", "Instrumental", ["focus", "calm", "introspective"], 25, 0.85, 76, "acoustic", 0.24, 0.42, 0.96, 0.06, 0.72, 0.90, 0.22, 0.88),
    ("Cairo Rooftop", "Nour El-Din", "middle_east", "electro-chaabi", "Arabic", ["party", "energetic", "workout"], 71, 0.40, 126, "electronic", 0.86, 0.74, 0.24, 0.76, 0.86, 0.58, 0.80, 0.34),
    ("Petra Stone Echo", "Sami Khoury", "middle_east", "ambient", "Instrumental", ["atmospheric", "focus", "healing"], 17, 0.90, 70, "ambient_alt", 0.20, 0.38, 0.72, 0.06, 0.50, 0.78, 0.30, 0.94),
    ("Tehran Rain", "Darya Shirazi", "middle_east", "indie", "Persian", ["melancholic", "heartbreak", "nocturnal"], 46, 0.63, 90, "indie", 0.40, 0.32, 0.70, 0.76, 0.54, 0.78, 0.44, 0.78),
    ("Bosphorus Breeze", "Kerem Yilmaz", "middle_east", "anatolian funk", "Turkish", ["upbeat", "confident", "groovy"], 64, 0.47, 116, "pop", 0.74, 0.72, 0.56, 0.62, 0.80, 0.74, 0.62, 0.48),
    ("Amman Dawn", "Rania Nassar", "middle_east", "acoustic", "Arabic", ["healing", "calm", "warm"], 39, 0.70, 84, "acoustic", 0.32, 0.56, 0.90, 0.80, 0.48, 0.72, 0.28, 0.74),
    ("Red Sea Pulse", "Omar Farouk", "middle_east", "desert house", "Arabic", ["night_drive", "energetic", "dance"], 58, 0.52, 122, "electronic", 0.78, 0.60, 0.28, 0.44, 0.82, 0.66, 0.74, 0.62),

    # ── 8. france (8 tracks) ──────────────────────────────────────────────────
    ("Seine Nocturne", "Camille Laurent", "france", "chanson", "French", ["romantic", "calm", "warm"], 75, 0.32, 88, "acoustic", 0.38, 0.58, 0.86, 0.86, 0.40, 0.74, 0.36, 0.68),
    ("Montmartre Disco", "Lucas Moreau", "france", "french house", "French", ["party", "upbeat", "dance"], 84, 0.23, 124, "pop", 0.84, 0.82, 0.16, 0.56, 0.66, 0.56, 0.78, 0.42),
    ("Lyon Aftermidnight", "Chloe Girard", "france", "synthpop", "French", ["night_drive", "chill", "stylish"], 62, 0.46, 112, "indie", 0.60, 0.50, 0.28, 0.72, 0.54, 0.64, 0.62, 0.70),
    ("Prelude en Gris", "Henri Delacroix", "france", "classical", "Instrumental", ["focus", "calm", "melancholic"], 28, 0.80, 72, "classical", 0.22, 0.36, 0.96, 0.04, 0.36, 0.88, 0.24, 0.89),
    ("Marseille Flow", "Yanis Belkacem", "france", "hip-hop", "French", ["confident", "workout", "rhythmic"], 78, 0.30, 98, "hiphop", 0.74, 0.56, 0.26, 0.90, 0.78, 0.46, 0.68, 0.32),
    ("Biarritz Mist", "Manon Lefevre", "france", "dream pop", "French", ["chill", "healing", "atmospheric"], 43, 0.65, 96, "ambient", 0.40, 0.48, 0.56, 0.68, 0.42, 0.66, 0.50, 0.84),
    ("Rue Saint-Denis", "Bastille Quartet", "france", "jazz", "Instrumental", ["focus", "warm", "chill"], 35, 0.73, 104, "blues", 0.44, 0.60, 0.88, 0.08, 0.76, 0.82, 0.38, 0.62),
    ("Etoile Electrique", "Soren & Jade", "france", "electro", "French", ["energetic", "workout", "party"], 67, 0.42, 130, "electronic", 0.86, 0.68, 0.14, 0.62, 0.64, 0.54, 0.82, 0.48),

    # ── 9. nordic (8 tracks) ──────────────────────────────────────────────────
    ("Fjord Glass", "Freja Lindqvist", "nordic", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 32, 0.78, 70, "ambient", 0.18, 0.34, 0.62, 0.06, 0.34, 0.74, 0.38, 0.96),
    ("Oslo Winter Sun", "Henrik Solberg", "nordic", "indie", "Norwegian", ["melancholic", "healing", "chill"], 54, 0.55, 96, "indie", 0.44, 0.42, 0.70, 0.76, 0.44, 0.72, 0.46, 0.80),
    ("Stockholm Mirage", "Astrid Holm", "nordic", "electropop", "English", ["upbeat", "party", "celebration"], 83, 0.24, 122, "pop", 0.80, 0.78, 0.20, 0.82, 0.56, 0.62, 0.74, 0.46),
    ("Reykjavik Choir", "Jónas Sigurdsson", "nordic", "post-rock", "Icelandic", ["emotional", "orchestral", "atmospheric"], 46, 0.64, 84, "orchestral", 0.50, 0.38, 0.68, 0.42, 0.52, 0.84, 0.72, 0.92),
    ("Helsinki Terminal", "Mikko Virtanen", "nordic", "techno", "Instrumental", ["night_drive", "workout", "energetic"], 38, 0.72, 132, "electronic", 0.86, 0.40, 0.08, 0.06, 0.72, 0.46, 0.82, 0.70),
    ("Copenhagen Morning", "Sofie Mikkelsen", "nordic", "acoustic", "Danish", ["calm", "warm", "romantic"], 61, 0.48, 86, "acoustic", 0.30, 0.62, 0.92, 0.78, 0.32, 0.66, 0.26, 0.72),
    ("Bergen Timber", "Lars Nyman", "nordic", "neo-classical", "Instrumental", ["focus", "healing", "calm"], 20, 0.88, 68, "classical", 0.16, 0.44, 0.96, 0.04, 0.38, 0.86, 0.22, 0.91),
    ("Malmo Midnight", "Klara Berg", "nordic", "synthwave", "Swedish", ["night_drive", "energetic", "chill"], 69, 0.39, 116, "electronic", 0.70, 0.54, 0.18, 0.68, 0.56, 0.60, 0.70, 0.68),

    # ── 10. uk (8 tracks) ─────────────────────────────────────────────────────
    ("Thames Fog", "Owen Gallagher", "uk", "indie rock", "English", ["melancholic", "night_drive", "confident"], 79, 0.29, 116, "indie", 0.68, 0.44, 0.48, 0.78, 0.56, 0.64, 0.66, 0.60),
    ("Brixton Bassline", "Maya Sterling", "uk", "uk garage", "English", ["party", "energetic", "upbeat"], 75, 0.34, 132, "electronic", 0.84, 0.74, 0.16, 0.70, 0.82, 0.50, 0.74, 0.42),
    ("Cotswold Acoustic", "Callum Reid", "uk", "folk", "English", ["calm", "healing", "warm"], 48, 0.59, 86, "acoustic", 0.28, 0.52, 0.94, 0.82, 0.34, 0.68, 0.24, 0.74),
    ("Manchester Rain", "The Copper Bells", "uk", "shoegaze", "English", ["heartbreak", "atmospheric", "chill"], 39, 0.70, 102, "indie", 0.54, 0.30, 0.42, 0.62, 0.48, 0.68, 0.78, 0.88),
    ("East End Grime", "Toby K", "uk", "hip-hop", "English", ["rage", "workout", "confident"], 72, 0.37, 140, "hiphop", 0.88, 0.46, 0.14, 0.94, 0.80, 0.40, 0.72, 0.26),
    ("Camden Dub", "Kingston-London", "uk", "dub reggae", "English", ["chill", "warm", "focus"], 44, 0.64, 84, "reggae", 0.52, 0.66, 0.50, 0.58, 0.72, 0.54, 0.58, 0.66),
    ("Bristol Trip", "Portway Echo", "uk", "trip-hop", "English", ["nocturnal", "night_drive", "melancholic"], 58, 0.51, 90, "orchestral", 0.46, 0.34, 0.38, 0.66, 0.66, 0.64, 0.64, 0.84),
    ("Brighton Pier", "Phoebe Shaw", "uk", "pop", "English", ["celebration", "happy", "upbeat"], 85, 0.20, 120, "pop", 0.78, 0.86, 0.32, 0.84, 0.52, 0.58, 0.70, 0.38),

    # ── 11. brazil (8 tracks) ─────────────────────────────────────────────────
    ("Ipanema Whisper", "Gabriel Costa", "brazil", "bossa nova", "Portuguese", ["calm", "romantic", "warm"], 76, 0.31, 92, "acoustic", 0.36, 0.70, 0.92, 0.76, 0.78, 0.82, 0.34, 0.66),
    ("Rio Carnival Pulse", "Bateria Sul", "brazil", "samba", "Portuguese", ["celebration", "party", "energetic"], 85, 0.22, 122, "latin_1", 0.90, 0.92, 0.68, 0.78, 0.94, 0.64, 0.78, 0.24),
    ("Bahia Funk", "MC Larissa", "brazil", "baile funk", "Portuguese", ["workout", "party", "confident"], 82, 0.25, 130, "latin_3", 0.88, 0.78, 0.16, 0.84, 0.86, 0.42, 0.76, 0.22),
    ("Sertao Horizon", "Thiago Oliveira", "brazil", "mpb", "Portuguese", ["healing", "warm", "introspective"], 51, 0.57, 94, "acoustic", 0.44, 0.60, 0.86, 0.80, 0.68, 0.78, 0.40, 0.64),
    ("Amazonia Mist", "Caua Ribeiro", "brazil", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 19, 0.88, 72, "ambient_alt", 0.20, 0.46, 0.74, 0.06, 0.48, 0.74, 0.32, 0.94),
    ("Paulista Groove", "Clara Nogueira", "brazil", "nu-disco", "Portuguese", ["upbeat", "dance", "happy"], 68, 0.41, 118, "pop", 0.76, 0.80, 0.34, 0.72, 0.72, 0.62, 0.68, 0.42),
    ("Recife Mangue", "Bruno Tavares", "brazil", "indie", "Portuguese", ["energetic", "confident", "groovy"], 43, 0.66, 112, "latin_2", 0.72, 0.62, 0.52, 0.74, 0.82, 0.66, 0.62, 0.46),
    ("Lagoa Azul", "Beatriz Lima", "brazil", "choro", "Instrumental", ["focus", "warm", "upbeat"], 29, 0.79, 108, "classical", 0.48, 0.72, 0.96, 0.04, 0.84, 0.88, 0.32, 0.54),

    # ── 12. electronic_underground (8 tracks) ─────────────────────────────────
    ("Subterranean Grid", "Klangwerk", "electronic_underground", "techno", "Instrumental", ["workout", "energetic", "night_drive"], 48, 0.66, 134, "electronic", 0.90, 0.36, 0.05, 0.04, 0.78, 0.44, 0.84, 0.72),
    ("Velvet Modular", "Sine & Tape", "electronic_underground", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 22, 0.87, 78, "ambient", 0.24, 0.40, 0.24, 0.06, 0.42, 0.72, 0.46, 0.96),
    ("Warehouse 94", "Static Break", "electronic_underground", "breakbeat", "Instrumental", ["party", "energetic", "rage"], 56, 0.58, 138, "electronic", 0.88, 0.54, 0.08, 0.12, 0.88, 0.48, 0.80, 0.48),
    ("Micro-Dub", "Opal System", "electronic_underground", "dub techno", "Instrumental", ["focus", "night_drive", "chill"], 16, 0.92, 118, "ambient_alt", 0.46, 0.34, 0.12, 0.04, 0.68, 0.52, 0.58, 0.92),
    ("Solaris Acid", "Rave Circuit", "electronic_underground", "acid house", "Instrumental", ["party", "dance", "upbeat"], 62, 0.49, 126, "electronic", 0.84, 0.66, 0.06, 0.10, 0.74, 0.46, 0.76, 0.46),
    ("Glass Polygon", "Aether Node", "electronic_underground", "idm", "Instrumental", ["focus", "introspective", "complex"], 27, 0.84, 112, "ambient", 0.48, 0.42, 0.16, 0.08, 0.92, 0.80, 0.68, 0.80),
    ("Sunset Balearic", "Marina Tape", "electronic_underground", "deep house", "English", ["chill", "warm", "romantic"], 70, 0.39, 120, "pop", 0.66, 0.72, 0.22, 0.46, 0.62, 0.58, 0.64, 0.72),
    ("Liquid Velocity", "Vektor 7", "electronic_underground", "drum and bass", "Instrumental", ["workout", "energetic", "focus"], 53, 0.61, 170, "electronic", 0.92, 0.58, 0.10, 0.14, 0.90, 0.56, 0.82, 0.54),

    # ── 13. classic_jazz_blues (8 tracks) ─────────────────────────────────────
    ("Blue Velvet Quartet", "Arthur Vance", "classic_jazz_blues", "jazz", "Instrumental", ["focus", "chill", "nocturnal"], 64, 0.44, 102, "blues", 0.40, 0.52, 0.92, 0.06, 0.82, 0.88, 0.36, 0.70),
    ("Delta Crossroads", "Big Willie James", "classic_jazz_blues", "blues", "English", ["melancholic", "warm", "confident"], 59, 0.48, 86, "blues", 0.48, 0.40, 0.88, 0.78, 0.62, 0.72, 0.34, 0.58),
    ("52nd Street Bebop", "Dizzy Quintet", "classic_jazz_blues", "bebop", "Instrumental", ["energetic", "upbeat", "complex"], 45, 0.63, 152, "blues", 0.74, 0.70, 0.94, 0.04, 0.94, 0.92, 0.46, 0.36),
    ("Smoky Lounge Ballad", "Evelyn Gray", "classic_jazz_blues", "vocal jazz", "English", ["romantic", "calm", "heartbreak"], 72, 0.36, 74, "acoustic", 0.28, 0.44, 0.92, 0.86, 0.48, 0.78, 0.30, 0.76),
    ("Chicago Electric Shuffle", "Slim & The Horns", "classic_jazz_blues", "chicago blues", "English", ["confident", "upbeat", "party"], 67, 0.40, 118, "blues", 0.72, 0.68, 0.70, 0.74, 0.70, 0.66, 0.54, 0.34),
    ("Modal Midnight", "Miles Quartet", "classic_jazz_blues", "modal jazz", "Instrumental", ["focus", "night_drive", "atmospheric"], 55, 0.54, 96, "orchestral", 0.38, 0.46, 0.90, 0.04, 0.76, 0.86, 0.38, 0.82),
    ("Piedmont Porch", "Blind Boy Thomas", "classic_jazz_blues", "acoustic blues", "English", ["calm", "healing", "warm"], 23, 0.83, 82, "acoustic", 0.26, 0.50, 0.98, 0.76, 0.56, 0.68, 0.18, 0.64),
    ("Harlem Brass Swings", "Count Ellingtonia", "classic_jazz_blues", "swing", "Instrumental", ["celebration", "happy", "party"], 78, 0.30, 134, "classical", 0.76, 0.84, 0.92, 0.06, 0.78, 0.80, 0.62, 0.36),
]


# ── v2 Catalog Expansion (156 NEW tracks: 12 per region, ind_105..ind_260) ────
# Total across all 13 cultural regions = 104 v1 + 156 v2 = 260 distinct tracks (20 per region).
_CATALOG_SPECS_V2: List[Tuple[Any, ...]] = [
    # ── 1. global_english (+12) ───────────────────────────────────────────────
    ("Paper Skyline", "Sienna Ward", "global_english", "indie", "English", ["chill", "introspective", "warm"], 66, 0.36, 102, "indie", 0.44, 0.56, 0.58, 0.78, 0.42, 0.66, 0.46, 0.72),
    ("Static Horizon", "Devon Cole", "global_english", "alternative rock", "English", ["energetic", "confident", "night_drive"], 71, 0.31, 128, "indie", 0.78, 0.50, 0.36, 0.76, 0.62, 0.58, 0.74, 0.46),
    ("Velvet Courtyard", "Nora Hayes", "global_english", "folk", "English", ["calm", "healing", "romantic"], 37, 0.68, 86, "acoustic", 0.28, 0.58, 0.94, 0.86, 0.34, 0.70, 0.26, 0.74),
    ("Chrome Pulse", "Kairo Bell", "global_english", "synthpop", "English", ["upbeat", "party", "energetic"], 84, 0.20, 122, "pop", 0.84, 0.80, 0.16, 0.74, 0.60, 0.52, 0.78, 0.40),
    ("Harbor Dusk", "Liam Mercer", "global_english", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 21, 0.88, 72, "ambient", 0.18, 0.38, 0.52, 0.06, 0.28, 0.68, 0.38, 0.95),
    ("Broken Compass", "Tessa Monroe", "global_english", "indie folk", "English", ["melancholic", "heartbreak", "nocturnal"], 45, 0.58, 90, "acoustic", 0.34, 0.30, 0.86, 0.88, 0.36, 0.72, 0.30, 0.76),
    ("Night Market Bass", "Julian Pierce", "global_english", "hip-hop", "English", ["workout", "confident", "rhythmic"], 77, 0.27, 94, "hiphop", 0.76, 0.52, 0.20, 0.90, 0.80, 0.44, 0.70, 0.32),
    ("Silver Metronome", "Hannah Frost", "global_english", "neo-classical", "Instrumental", ["focus", "healing", "calm"], 29, 0.77, 78, "classical", 0.24, 0.48, 0.95, 0.04, 0.42, 0.88, 0.24, 0.86),
    ("Daybreak Cassette", "Ollie Grant", "global_english", "pop", "English", ["happy", "upbeat", "celebration"], 83, 0.22, 118, "pop", 0.78, 0.88, 0.32, 0.82, 0.56, 0.54, 0.70, 0.34),
    ("Ironbridge Echo", "Gideon Park", "global_english", "post-rock", "Instrumental", ["atmospheric", "emotional", "focus"], 33, 0.74, 98, "orchestral", 0.54, 0.36, 0.56, 0.08, 0.56, 0.80, 0.72, 0.88),
    ("Cedar & Rain", "Maya Brooks", "global_english", "acoustic", "English", ["warm", "calm", "introspective"], 53, 0.49, 82, "acoustic", 0.30, 0.62, 0.92, 0.82, 0.32, 0.64, 0.26, 0.68),
    ("Afterburn 88", "Victor Hale", "global_english", "electronic", "English", ["workout", "rage", "energetic"], 61, 0.46, 136, "electronic", 0.90, 0.48, 0.12, 0.44, 0.74, 0.50, 0.84, 0.42),

    # ── 2. japan (+12) ────────────────────────────────────────────────────────
    ("Kyoto Lanterns", "Sora Watanabe", "japan", "city pop", "Japanese", ["warm", "upbeat", "romantic"], 73, 0.36, 116, "pop", 0.66, 0.78, 0.38, 0.76, 0.62, 0.74, 0.64, 0.56),
    ("Ueno Fog", "Daiki Endo", "japan", "ambient", "Instrumental", ["focus", "atmospheric", "calm"], 23, 0.86, 70, "ambient_alt", 0.18, 0.36, 0.66, 0.04, 0.34, 0.76, 0.30, 0.94),
    ("Shinjuku Overpass", "Riku Nakamura", "japan", "electronic", "Japanese", ["night_drive", "energetic", "workout"], 62, 0.51, 130, "electronic", 0.84, 0.54, 0.12, 0.48, 0.72, 0.60, 0.82, 0.64),
    ("Cedar Tea Room", "Hina Kato", "japan", "acoustic", "Japanese", ["healing", "calm", "warm"], 40, 0.65, 84, "acoustic", 0.28, 0.56, 0.90, 0.72, 0.36, 0.70, 0.28, 0.78),
    ("Kanazawa Strings", "Takumi Ito", "japan", "neo-classical", "Instrumental", ["focus", "melancholic", "calm"], 26, 0.83, 74, "classical", 0.22, 0.40, 0.96, 0.04, 0.44, 0.90, 0.24, 0.88),
    ("Yokohama Tide", "Emi Tanaka", "japan", "indie", "Japanese", ["nocturnal", "chill", "introspective"], 51, 0.55, 96, "indie", 0.44, 0.42, 0.62, 0.78, 0.48, 0.72, 0.48, 0.74),
    ("Kobe Brass Night", "Shota Yamada", "japan", "jazz fusion", "Instrumental", ["groovy", "energetic", "complex"], 58, 0.52, 126, "blues", 0.76, 0.74, 0.54, 0.06, 0.88, 0.86, 0.66, 0.42),
    ("Akihabara Arcade", "Momo Saito", "japan", "synthpop", "Japanese", ["party", "happy", "upbeat"], 79, 0.30, 128, "kpop", 0.86, 0.84, 0.14, 0.78, 0.66, 0.58, 0.80, 0.38),
    ("Hokkaido Snowfall", "Kaito Mori", "japan", "post-rock", "Instrumental", ["atmospheric", "emotional", "healing"], 30, 0.78, 88, "orchestral", 0.46, 0.38, 0.68, 0.06, 0.52, 0.84, 0.68, 0.90),
    ("Ginza Midnight", "Naomi Aoki", "japan", "r&b", "Japanese", ["romantic", "chill", "smooth"], 68, 0.41, 92, "indie", 0.48, 0.54, 0.44, 0.82, 0.58, 0.72, 0.54, 0.70),
    ("Nagoya Drift", "Taro Fujimoto", "japan", "hip-hop", "Japanese", ["confident", "workout", "rhythmic"], 64, 0.45, 98, "hiphop", 0.74, 0.50, 0.24, 0.88, 0.78, 0.46, 0.68, 0.34),
    ("Okinawa Breeze", "Kana Miyagi", "japan", "folk", "Japanese", ["warm", "happy", "calm"], 34, 0.73, 94, "acoustic", 0.38, 0.72, 0.90, 0.76, 0.52, 0.74, 0.30, 0.66),

    # ── 3. korea (+12) ────────────────────────────────────────────────────────
    ("Incheon Dawn", "Taehyun Yoon", "korea", "r&b", "Korean", ["chill", "romantic", "warm"], 74, 0.35, 90, "indie", 0.46, 0.52, 0.46, 0.84, 0.54, 0.68, 0.50, 0.72),
    ("Itaewon Pulse", "Somin Bae", "korea", "k-pop", "Korean", ["party", "upbeat", "celebration"], 86, 0.19, 124, "kpop", 0.86, 0.86, 0.18, 0.84, 0.64, 0.58, 0.82, 0.34),
    ("Mapo Rainwalk", "Jihun Kwon", "korea", "indie", "Korean", ["melancholic", "introspective", "nocturnal"], 47, 0.59, 98, "indie", 0.42, 0.34, 0.64, 0.78, 0.46, 0.70, 0.44, 0.78),
    ("Gangnam Volt", "Kyra Song", "korea", "electronic", "Korean", ["workout", "energetic", "rage"], 63, 0.49, 134, "electronic", 0.90, 0.50, 0.12, 0.58, 0.74, 0.52, 0.86, 0.40),
    ("Bukchon Courtyard", "Yejin Moon", "korea", "acoustic", "Korean", ["calm", "healing", "warm"], 39, 0.67, 82, "acoustic", 0.28, 0.56, 0.92, 0.76, 0.34, 0.66, 0.26, 0.76),
    ("Daegu Cipher", "Minho Shin", "korea", "hip-hop", "Korean", ["confident", "workout", "rhythmic"], 70, 0.40, 96, "hiphop", 0.74, 0.54, 0.22, 0.90, 0.80, 0.44, 0.70, 0.30),
    ("Seorak Mist", "Haeun Noh", "korea", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 20, 0.89, 68, "ambient", 0.16, 0.40, 0.70, 0.04, 0.32, 0.74, 0.28, 0.94),
    ("Songdo Mirage", "Junseo Hwang", "korea", "synthpop", "Korean", ["night_drive", "upbeat", "stylish"], 75, 0.33, 120, "kpop", 0.78, 0.76, 0.20, 0.78, 0.60, 0.62, 0.74, 0.48),
    ("Gwangju Strings", "Arin Ryu", "korea", "neo-classical", "Instrumental", ["focus", "healing", "emotional"], 24, 0.84, 74, "classical", 0.22, 0.44, 0.95, 0.04, 0.40, 0.88, 0.24, 0.90),
    ("Yeouido Glow", "Suhyun Oh", "korea", "city pop", "Korean", ["happy", "warm", "upbeat"], 72, 0.37, 114, "pop", 0.70, 0.82, 0.34, 0.80, 0.62, 0.68, 0.66, 0.44),
    ("Jinhae Petals", "Chaewon Jang", "korea", "folk", "Korean", ["romantic", "calm", "melancholic"], 43, 0.62, 86, "acoustic", 0.32, 0.46, 0.90, 0.82, 0.36, 0.70, 0.28, 0.72),
    ("Subway Line 2", "Daeun Ko", "korea", "breakbeat", "Instrumental", ["focus", "energetic", "night_drive"], 36, 0.72, 128, "electronic", 0.82, 0.48, 0.14, 0.10, 0.84, 0.54, 0.76, 0.62),

    # ── 4. latin_america (+12) ────────────────────────────────────────────────
    ("Medellin Velvet", "Sofia Herrera", "latin_america", "latin pop", "Spanish", ["romantic", "upbeat", "warm"], 82, 0.24, 102, "latin_1", 0.76, 0.84, 0.36, 0.82, 0.76, 0.58, 0.72, 0.34),
    ("Oaxaca Ember", "Emilio Cruz", "latin_america", "folk", "Spanish", ["warm", "healing", "acoustic"], 38, 0.69, 86, "acoustic", 0.36, 0.62, 0.94, 0.78, 0.58, 0.76, 0.32, 0.70),
    ("Montevideo Rain", "Martina Silva", "latin_america", "indie", "Spanish", ["melancholic", "nocturnal", "chill"], 49, 0.57, 94, "indie", 0.44, 0.36, 0.60, 0.76, 0.50, 0.70, 0.46, 0.78),
    ("Cali Fire", "Andres Gomez", "latin_america", "salsa", "Spanish", ["celebration", "party", "energetic"], 75, 0.33, 122, "latin_2", 0.86, 0.88, 0.72, 0.80, 0.90, 0.74, 0.74, 0.26),
    ("Lima Horizon", "Renata Quispe", "latin_america", "ambient", "Instrumental", ["focus", "atmospheric", "calm"], 20, 0.88, 72, "ambient_alt", 0.20, 0.42, 0.70, 0.06, 0.40, 0.74, 0.30, 0.94),
    ("Barranquilla Bass", "Tomas Diaz", "latin_america", "urban latin", "Spanish", ["workout", "party", "confident"], 80, 0.26, 104, "latin_3", 0.84, 0.74, 0.20, 0.86, 0.82, 0.46, 0.80, 0.24),
    ("San Juan Sunset", "Camila Reyes", "latin_america", "reggae", "Spanish", ["chill", "warm", "happy"], 64, 0.44, 88, "reggae", 0.58, 0.80, 0.56, 0.74, 0.74, 0.56, 0.54, 0.50),
    ("Valparaiso Strings", "Nicolas Soto", "latin_america", "classical", "Instrumental", ["focus", "healing", "calm"], 25, 0.83, 76, "classical", 0.24, 0.48, 0.96, 0.04, 0.46, 0.88, 0.24, 0.86),
    ("Cordoba Groove", "Julieta Vega", "latin_america", "nu-disco", "Spanish", ["upbeat", "dance", "celebration"], 69, 0.40, 120, "pop", 0.78, 0.82, 0.30, 0.76, 0.72, 0.62, 0.70, 0.40),
    ("Atacama Stars", "Gael Fuentes", "latin_america", "electronic", "Spanish", ["night_drive", "atmospheric", "energetic"], 54, 0.55, 124, "electronic", 0.76, 0.52, 0.18, 0.42, 0.72, 0.60, 0.74, 0.68),
    ("Cartagena Breeze", "Isabela Ruiz", "latin_america", "bolero", "Spanish", ["romantic", "calm", "warm"], 56, 0.52, 78, "acoustic", 0.30, 0.54, 0.94, 0.80, 0.60, 0.78, 0.32, 0.66),
    ("Tijuana Noise", "Hector Nunez", "latin_america", "cumbia fusion", "Spanish", ["party", "energetic", "groovy"], 61, 0.47, 112, "latin_2", 0.80, 0.76, 0.44, 0.72, 0.86, 0.64, 0.68, 0.36),

    # ── 5. west_africa (+12) ──────────────────────────────────────────────────
    ("Victoria Island Gold", "Seyi Ogunleye", "west_africa", "afrobeats", "English/Yoruba", ["party", "celebration", "upbeat"], 84, 0.23, 114, "latin_1", 0.84, 0.88, 0.36, 0.82, 0.86, 0.60, 0.74, 0.30),
    ("Kumasi Warmth", "Ama Boateng", "west_africa", "highlife", "Twi/English", ["warm", "happy", "romantic"], 61, 0.49, 108, "latin_2", 0.66, 0.78, 0.74, 0.76, 0.84, 0.72, 0.56, 0.44),
    ("Saint-Louis Tide", "Ibrahima Ndiaye", "west_africa", "mbalax", "Wolof", ["energetic", "workout", "dance"], 43, 0.66, 128, "latin_3", 0.88, 0.76, 0.66, 0.74, 0.95, 0.70, 0.68, 0.28),
    ("Timbuktu Strings", "Salif Cisse", "west_africa", "acoustic", "Instrumental", ["focus", "calm", "healing"], 22, 0.86, 76, "acoustic", 0.22, 0.52, 0.98, 0.06, 0.72, 0.88, 0.20, 0.86),
    ("Lekki Neon", "Tobi Adewale", "west_africa", "alte", "English/Pidgin", ["nocturnal", "chill", "smooth"], 58, 0.51, 98, "reggae", 0.56, 0.60, 0.44, 0.80, 0.74, 0.60, 0.54, 0.62),
    ("Ouaga Horizon", "Fanta Ouedraogo", "west_africa", "desert blues", "Bambara", ["introspective", "melancholic", "warm"], 31, 0.78, 92, "blues", 0.44, 0.46, 0.86, 0.70, 0.78, 0.80, 0.36, 0.74),
    ("Abidjan Groove", "Didier Kone", "west_africa", "afropop", "French/Dioula", ["celebration", "upbeat", "party"], 76, 0.32, 118, "pop", 0.80, 0.84, 0.32, 0.80, 0.82, 0.56, 0.72, 0.32),
    ("Freetown Dub", "Musa Kamara", "west_africa", "reggae", "English", ["chill", "healing", "warm"], 48, 0.60, 86, "reggae", 0.52, 0.68, 0.58, 0.72, 0.74, 0.56, 0.50, 0.58),
    ("Enugu Brass", "Ngozi Eze", "west_africa", "afro-jazz", "Instrumental", ["focus", "groovy", "complex"], 35, 0.74, 110, "blues", 0.62, 0.68, 0.84, 0.08, 0.90, 0.84, 0.52, 0.48),
    ("Kano Pulse", "Yusuf Danjuma", "west_africa", "afro-house", "Instrumental", ["workout", "energetic", "night_drive"], 46, 0.64, 126, "electronic", 0.86, 0.64, 0.24, 0.14, 0.92, 0.58, 0.78, 0.54),
    ("Goree Twilight", "Mariama Fall", "west_africa", "indie", "Wolof/French", ["romantic", "calm", "introspective"], 40, 0.68, 88, "indie", 0.38, 0.50, 0.78, 0.78, 0.66, 0.74, 0.38, 0.72),
    ("Cape Coast Dawn", "Kwame Owusu", "west_africa", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 19, 0.89, 72, "ambient_alt", 0.20, 0.44, 0.72, 0.04, 0.44, 0.76, 0.26, 0.92),

    # ── 6. south_asia (+12) ───────────────────────────────────────────────────
    ("Udaipur Reflection", "Kavya Nair", "south_asia", "bollywood", "Hindi", ["romantic", "healing", "warm"], 81, 0.25, 94, "bollywood", 0.58, 0.72, 0.66, 0.84, 0.64, 0.78, 0.60, 0.58),
    ("Chandigarh Bass", "Arjun Gill", "south_asia", "punjabi pop", "Punjabi", ["workout", "party", "energetic"], 83, 0.24, 130, "latin_1", 0.90, 0.84, 0.30, 0.82, 0.84, 0.54, 0.80, 0.26),
    ("Varanasi Sunrise", "Meera Kulkarni", "south_asia", "classical", "Instrumental", ["focus", "calm", "healing"], 20, 0.88, 68, "classical", 0.18, 0.50, 0.98, 0.04, 0.82, 0.94, 0.18, 0.92),
    ("Madurai Breeze", "Surya Menon", "south_asia", "tamil indie", "Tamil", ["upbeat", "warm", "happy"], 66, 0.43, 112, "bollywood", 0.70, 0.80, 0.54, 0.80, 0.74, 0.74, 0.62, 0.46),
    ("Kochi Rain", "Divya Krishnan", "south_asia", "indie folk", "Malayalam", ["melancholic", "calm", "introspective"], 36, 0.72, 84, "indie", 0.32, 0.38, 0.88, 0.80, 0.46, 0.76, 0.30, 0.78),
    ("Bangalore Modular", "Rishabh Bose", "south_asia", "electronic", "Instrumental", ["focus", "night_drive", "complex"], 44, 0.65, 122, "electronic", 0.74, 0.48, 0.18, 0.08, 0.82, 0.66, 0.74, 0.70),
    ("Amritsar Rhythm", "Simran Kaur", "south_asia", "bhangra fusion", "Punjabi", ["celebration", "party", "confident"], 75, 0.34, 134, "pop", 0.88, 0.86, 0.42, 0.78, 0.86, 0.58, 0.78, 0.28),
    ("Kolkata Evening", "Soham Banerjee", "south_asia", "acoustic", "Bengali", ["romantic", "calm", "warm"], 42, 0.64, 80, "acoustic", 0.30, 0.54, 0.92, 0.82, 0.42, 0.74, 0.26, 0.74),
    ("Hyderabad Qawwali", "Farhan Siddiqui", "south_asia", "qawwali", "Urdu", ["emotional", "introspective", "warm"], 51, 0.58, 96, "acoustic", 0.56, 0.58, 0.86, 0.88, 0.80, 0.86, 0.50, 0.70),
    ("Goa Balearic", "Nisha Desai", "south_asia", "deep house", "Hindi/English", ["chill", "upbeat", "night_drive"], 62, 0.46, 120, "electronic", 0.70, 0.70, 0.24, 0.52, 0.68, 0.60, 0.66, 0.68),
    ("Shillong Clouds", "Ria Lyngdoh", "south_asia", "dream pop", "English/Khasi", ["atmospheric", "chill", "healing"], 33, 0.75, 92, "ambient", 0.36, 0.48, 0.58, 0.68, 0.44, 0.70, 0.48, 0.86),
    ("Pune Tabla Pulse", "Kiran Joshi", "south_asia", "jazz fusion", "Instrumental", ["focus", "groovy", "complex"], 28, 0.80, 108, "blues", 0.58, 0.62, 0.86, 0.06, 0.94, 0.90, 0.46, 0.58),

    # ── 7. middle_east (+12) ──────────────────────────────────────────────────
    ("Alexandria Mist", "Salma Mansour", "middle_east", "arabic pop", "Arabic", ["romantic", "warm", "chill"], 74, 0.35, 104, "latin_2", 0.62, 0.68, 0.54, 0.84, 0.72, 0.78, 0.60, 0.56),
    ("Granada Oud", "Karim Haddad", "middle_east", "classical", "Instrumental", ["focus", "calm", "healing"], 23, 0.86, 74, "acoustic", 0.22, 0.46, 0.96, 0.04, 0.74, 0.92, 0.20, 0.88),
    ("Dubai Skyline", "Ziad Darwish", "middle_east", "electro-chaabi", "Arabic", ["workout", "party", "energetic"], 72, 0.38, 128, "electronic", 0.88, 0.72, 0.22, 0.74, 0.86, 0.56, 0.82, 0.36),
    ("Cappadocia Drift", "Selin Aydin", "middle_east", "ambient", "Instrumental", ["focus", "atmospheric", "calm"], 18, 0.90, 70, "ambient_alt", 0.18, 0.40, 0.74, 0.04, 0.46, 0.78, 0.28, 0.95),
    ("Shiraz Nocturne", "Parisa Kamali", "middle_east", "indie", "Persian", ["melancholic", "heartbreak", "nocturnal"], 44, 0.64, 88, "indie", 0.38, 0.32, 0.72, 0.78, 0.52, 0.80, 0.42, 0.78),
    ("Istanbul Funk", "Emre Kaya", "middle_east", "anatolian funk", "Turkish", ["upbeat", "groovy", "confident"], 67, 0.44, 118, "pop", 0.76, 0.74, 0.54, 0.64, 0.82, 0.76, 0.64, 0.46),
    ("Muscat Lantern", "Huda Al-Harthi", "middle_east", "acoustic", "Arabic", ["warm", "healing", "calm"], 37, 0.71, 82, "acoustic", 0.30, 0.58, 0.92, 0.82, 0.46, 0.74, 0.26, 0.74),
    ("Sinai Horizon", "Bassam Rizk", "middle_east", "desert house", "Arabic", ["night_drive", "energetic", "dance"], 59, 0.50, 124, "electronic", 0.80, 0.62, 0.26, 0.40, 0.84, 0.66, 0.74, 0.64),
    ("Tunis Twilight", "Amira Belhaj", "middle_east", "r&b", "Arabic/French", ["romantic", "chill", "smooth"], 61, 0.48, 92, "indie", 0.48, 0.56, 0.48, 0.82, 0.64, 0.72, 0.52, 0.68),
    ("Isfahan Strings", "Behzad Rahimi", "middle_east", "neo-classical", "Instrumental", ["focus", "emotional", "calm"], 26, 0.82, 76, "classical", 0.26, 0.42, 0.96, 0.04, 0.68, 0.92, 0.24, 0.88),
    ("Riyadh Pulse", "Faisal Al-Saud", "middle_east", "hip-hop", "Arabic", ["confident", "workout", "rhythmic"], 69, 0.41, 98, "hiphop", 0.76, 0.54, 0.22, 0.88, 0.80, 0.48, 0.70, 0.34),
    ("Izmir Sunset", "Defne Demir", "middle_east", "folk", "Turkish", ["warm", "happy", "romantic"], 49, 0.59, 94, "acoustic", 0.42, 0.66, 0.88, 0.78, 0.62, 0.76, 0.34, 0.64),

    # ── 8. france (+12) ───────────────────────────────────────────────────────
    ("Montparnasse Rain", "Claire Dubois", "france", "chanson", "French", ["romantic", "melancholic", "calm"], 71, 0.36, 86, "acoustic", 0.36, 0.52, 0.88, 0.86, 0.42, 0.76, 0.34, 0.70),
    ("Pigalle Disco", "Theo Marchand", "france", "french house", "French", ["party", "upbeat", "dance"], 82, 0.24, 126, "pop", 0.86, 0.84, 0.14, 0.54, 0.68, 0.56, 0.80, 0.40),
    ("Bordeaux Velvet", "Ines Chevalier", "france", "synthpop", "French", ["night_drive", "chill", "romantic"], 64, 0.44, 110, "indie", 0.58, 0.54, 0.30, 0.74, 0.54, 0.66, 0.60, 0.68),
    ("Nocturne en Bleu", "Julien Faure", "france", "classical", "Instrumental", ["focus", "calm", "healing"], 27, 0.81, 70, "classical", 0.20, 0.40, 0.96, 0.04, 0.36, 0.90, 0.22, 0.90),
    ("Belleville Flow", "Karim Bensaid", "france", "hip-hop", "French", ["confident", "workout", "rhythmic"], 76, 0.32, 96, "hiphop", 0.76, 0.54, 0.24, 0.90, 0.80, 0.46, 0.70, 0.30),
    ("Provence Mist", "Lea Garnier", "france", "dream pop", "French", ["healing", "atmospheric", "chill"], 45, 0.63, 94, "ambient", 0.38, 0.50, 0.58, 0.70, 0.42, 0.68, 0.48, 0.84),
    ("Saint-Germain Trio", "Marais Ensemble", "france", "jazz", "Instrumental", ["focus", "warm", "chill"], 34, 0.74, 106, "blues", 0.46, 0.62, 0.90, 0.06, 0.78, 0.84, 0.38, 0.60),
    ("Nantes Electronique", "Romain Perrin", "france", "electro", "French", ["energetic", "workout", "party"], 69, 0.40, 132, "electronic", 0.88, 0.66, 0.14, 0.58, 0.66, 0.54, 0.84, 0.46),
    ("Annecy Dawn", "Amelie Roussel", "france", "acoustic", "French", ["calm", "warm", "happy"], 52, 0.55, 88, "acoustic", 0.32, 0.64, 0.92, 0.80, 0.34, 0.68, 0.26, 0.72),
    ("Lille Afterhours", "Hugo Lemaire", "france", "indie", "French", ["nocturnal", "melancholic", "introspective"], 48, 0.59, 100, "indie", 0.46, 0.36, 0.54, 0.76, 0.48, 0.70, 0.50, 0.76),
    ("Cote d'Azur Dub", "Bastien Vidal", "france", "nu-disco", "French", ["upbeat", "happy", "celebration"], 73, 0.35, 118, "pop", 0.74, 0.80, 0.32, 0.68, 0.68, 0.60, 0.66, 0.44),
    ("Versailles Drone", "Claire & Luc", "france", "ambient", "Instrumental", ["focus", "atmospheric", "calm"], 19, 0.89, 68, "ambient_alt", 0.16, 0.36, 0.62, 0.04, 0.30, 0.72, 0.34, 0.96),

    # ── 9. nordic (+12) ───────────────────────────────────────────────────────
    ("Tromso Aurora", "Ingrid Dahl", "nordic", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 29, 0.81, 68, "ambient", 0.16, 0.38, 0.66, 0.04, 0.32, 0.76, 0.36, 0.96),
    ("Gothenburg Rain", "Elias Strand", "nordic", "indie", "Swedish", ["melancholic", "chill", "healing"], 56, 0.53, 98, "indie", 0.46, 0.40, 0.68, 0.78, 0.46, 0.74, 0.46, 0.80),
    ("Uppsala Glow", "Maja Lind", "nordic", "electropop", "English", ["upbeat", "happy", "party"], 84, 0.22, 124, "pop", 0.82, 0.82, 0.18, 0.82, 0.58, 0.60, 0.76, 0.44),
    ("Akureyri Mist", "Sigrún Jónsdóttir", "nordic", "post-rock", "Icelandic", ["emotional", "atmospheric", "orchestral"], 42, 0.67, 86, "orchestral", 0.52, 0.36, 0.66, 0.38, 0.54, 0.86, 0.74, 0.92),
    ("Turku Pulse", "Aleksi Mäkinen", "nordic", "techno", "Instrumental", ["workout", "night_drive", "energetic"], 39, 0.71, 134, "electronic", 0.88, 0.42, 0.08, 0.06, 0.74, 0.48, 0.82, 0.68),
    ("Aarhus Timber", "Emilie Krogh", "nordic", "acoustic", "Danish", ["calm", "warm", "romantic"], 59, 0.50, 84, "acoustic", 0.28, 0.60, 0.94, 0.80, 0.32, 0.68, 0.24, 0.74),
    ("Lofoten Piano", "Oskar Hauge", "nordic", "neo-classical", "Instrumental", ["focus", "healing", "calm"], 22, 0.86, 70, "classical", 0.18, 0.46, 0.96, 0.04, 0.36, 0.88, 0.22, 0.92),
    ("Vasteras Drift", "Linnea Bergstrom", "nordic", "synthwave", "Swedish", ["night_drive", "energetic", "chill"], 68, 0.40, 118, "electronic", 0.72, 0.56, 0.18, 0.66, 0.58, 0.62, 0.70, 0.66),
    ("Trondheim Brass", "Sondre Vik", "nordic", "jazz", "Instrumental", ["focus", "complex", "warm"], 31, 0.78, 102, "blues", 0.44, 0.54, 0.88, 0.06, 0.78, 0.86, 0.42, 0.72),
    ("Oulu Snow", "Aino Korhonen", "nordic", "folk", "Finnish", ["melancholic", "calm", "introspective"], 35, 0.74, 82, "acoustic", 0.30, 0.38, 0.92, 0.78, 0.36, 0.72, 0.26, 0.80),
    ("Odense Lights", "Kasper Holm", "nordic", "deep house", "English", ["chill", "upbeat", "night_drive"], 65, 0.43, 120, "electronic", 0.68, 0.66, 0.20, 0.46, 0.64, 0.58, 0.64, 0.70),
    ("Kiruna Horizon", "Frej Nystrom", "nordic", "dream pop", "Swedish", ["atmospheric", "romantic", "chill"], 47, 0.61, 96, "indie", 0.42, 0.48, 0.52, 0.70, 0.44, 0.70, 0.54, 0.86),

    # ── 10. uk (+12) ──────────────────────────────────────────────────────────
    ("Soho Midnight", "Alfie Bennett", "uk", "indie rock", "English", ["nocturnal", "confident", "energetic"], 78, 0.30, 120, "indie", 0.72, 0.46, 0.44, 0.78, 0.58, 0.64, 0.68, 0.58),
    ("Hackney Two-Step", "Zara Phillips", "uk", "uk garage", "English", ["party", "upbeat", "dance"], 76, 0.33, 134, "electronic", 0.86, 0.76, 0.14, 0.68, 0.84, 0.52, 0.76, 0.40),
    ("Lake District Mist", "Isla Fraser", "uk", "folk", "English", ["calm", "healing", "warm"], 46, 0.61, 84, "acoustic", 0.26, 0.54, 0.94, 0.84, 0.32, 0.70, 0.22, 0.76),
    ("Sheffield Tape", "The Glass Loom", "uk", "shoegaze", "English", ["atmospheric", "melancholic", "chill"], 38, 0.71, 100, "indie", 0.56, 0.32, 0.40, 0.60, 0.48, 0.70, 0.80, 0.88),
    ("Peckham Bars", "Devon Sterling", "uk", "hip-hop", "English", ["rage", "workout", "confident"], 74, 0.35, 138, "hiphop", 0.88, 0.48, 0.16, 0.94, 0.82, 0.42, 0.72, 0.26),
    ("Notting Hill Dub", "Marcus Reid", "uk", "dub reggae", "English", ["chill", "warm", "focus"], 43, 0.65, 86, "reggae", 0.50, 0.64, 0.52, 0.56, 0.74, 0.54, 0.58, 0.68),
    ("Clifton Suspension", "Harbourline", "uk", "trip-hop", "English", ["nocturnal", "night_drive", "atmospheric"], 57, 0.52, 92, "orchestral", 0.48, 0.36, 0.36, 0.64, 0.68, 0.66, 0.64, 0.84),
    ("Bath Promenade", "Georgie Clarke", "uk", "pop", "English", ["happy", "upbeat", "celebration"], 84, 0.21, 118, "pop", 0.76, 0.86, 0.34, 0.84, 0.54, 0.58, 0.70, 0.38),
    ("Edinburgh Rain", "Hamish Kerr", "uk", "acoustic", "English", ["heartbreak", "melancholic", "calm"], 41, 0.66, 80, "acoustic", 0.28, 0.34, 0.92, 0.84, 0.32, 0.68, 0.24, 0.74),
    ("Glasgow Warehouse", "Cairn Collective", "uk", "techno", "Instrumental", ["workout", "energetic", "night_drive"], 52, 0.58, 132, "electronic", 0.88, 0.44, 0.08, 0.08, 0.78, 0.48, 0.82, 0.66),
    ("Oxford Cloister", "Eleanor Hughes", "uk", "classical", "Instrumental", ["focus", "calm", "healing"], 24, 0.85, 72, "classical", 0.20, 0.44, 0.96, 0.04, 0.38, 0.88, 0.22, 0.90),
    ("Cardiff Velvet", "Rhys Morgan", "uk", "jazz", "Instrumental", ["focus", "warm", "chill"], 33, 0.76, 104, "blues", 0.42, 0.58, 0.90, 0.06, 0.78, 0.84, 0.36, 0.66),

    # ── 11. brazil (+12) ──────────────────────────────────────────────────────
    ("Copacabana Breeze", "Lucas Almeida", "brazil", "bossa nova", "Portuguese", ["calm", "romantic", "warm"], 75, 0.32, 90, "acoustic", 0.34, 0.72, 0.94, 0.78, 0.80, 0.84, 0.32, 0.66),
    ("Salvador Drums", "Axe Collective", "brazil", "samba", "Portuguese", ["celebration", "party", "energetic"], 84, 0.23, 124, "latin_1", 0.90, 0.92, 0.66, 0.76, 0.95, 0.66, 0.78, 0.24),
    ("Carioca Volt", "MC Bianca", "brazil", "baile funk", "Portuguese", ["workout", "party", "confident"], 81, 0.26, 132, "latin_3", 0.88, 0.76, 0.14, 0.84, 0.88, 0.42, 0.78, 0.22),
    ("Minas Morning", "Rafael Mendes", "brazil", "mpb", "Portuguese", ["healing", "warm", "introspective"], 52, 0.56, 92, "acoustic", 0.42, 0.62, 0.88, 0.80, 0.68, 0.80, 0.38, 0.66),
    ("Pantanal Echo", "Marina Souza", "brazil", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 20, 0.88, 70, "ambient_alt", 0.18, 0.46, 0.76, 0.04, 0.46, 0.74, 0.30, 0.94),
    ("Floripa Sun", "Felipe Rocha", "brazil", "nu-disco", "Portuguese", ["upbeat", "happy", "dance"], 70, 0.39, 120, "pop", 0.78, 0.82, 0.32, 0.74, 0.72, 0.62, 0.68, 0.42),
    ("Olinda Groove", "Leticia Barros", "brazil", "indie", "Portuguese", ["energetic", "groovy", "confident"], 44, 0.65, 114, "latin_2", 0.74, 0.64, 0.50, 0.74, 0.84, 0.68, 0.62, 0.46),
    ("Curitiba Choro", "Pedro Carvalho", "brazil", "choro", "Instrumental", ["focus", "warm", "complex"], 28, 0.80, 110, "classical", 0.46, 0.70, 0.96, 0.04, 0.86, 0.90, 0.30, 0.56),
    ("Buzios Dusk", "Giovanna Dias", "brazil", "deep house", "Portuguese", ["chill", "romantic", "night_drive"], 63, 0.45, 118, "electronic", 0.66, 0.68, 0.24, 0.48, 0.70, 0.60, 0.64, 0.68),
    ("Belem Rain", "Igor Ferreira", "brazil", "jazz fusion", "Instrumental", ["focus", "groovy", "complex"], 34, 0.74, 106, "blues", 0.56, 0.66, 0.82, 0.06, 0.88, 0.88, 0.48, 0.54),
    ("Manaus Mist", "Camila Monteiro", "brazil", "folk", "Portuguese", ["calm", "healing", "warm"], 39, 0.68, 86, "acoustic", 0.32, 0.58, 0.92, 0.78, 0.54, 0.74, 0.28, 0.74),
    ("Sao Paulo Cipher", "Matheus Gomes", "brazil", "hip-hop", "Portuguese", ["confident", "workout", "rhythmic"], 73, 0.35, 96, "hiphop", 0.76, 0.54, 0.22, 0.90, 0.82, 0.46, 0.70, 0.30),

    # ── 12. electronic_underground (+12) ──────────────────────────────────────
    ("Bunker Telemetry", "Takt 9", "electronic_underground", "techno", "Instrumental", ["workout", "energetic", "night_drive"], 49, 0.65, 136, "electronic", 0.92, 0.38, 0.06, 0.04, 0.80, 0.46, 0.86, 0.70),
    ("Phase Horizon", "Patchwork Unit", "electronic_underground", "ambient", "Instrumental", ["focus", "calm", "atmospheric"], 21, 0.88, 76, "ambient", 0.22, 0.42, 0.22, 0.04, 0.40, 0.74, 0.44, 0.96),
    ("Sector 4 Break", "Kinetic Tape", "electronic_underground", "breakbeat", "Instrumental", ["party", "energetic", "rage"], 55, 0.59, 140, "electronic", 0.88, 0.52, 0.08, 0.10, 0.90, 0.50, 0.80, 0.46),
    ("Subzero Dub", "Echo Chamber", "electronic_underground", "dub techno", "Instrumental", ["focus", "night_drive", "chill"], 17, 0.91, 116, "ambient_alt", 0.44, 0.36, 0.14, 0.04, 0.70, 0.54, 0.56, 0.92),
    ("Neon Acid", "Analog Drift", "electronic_underground", "acid house", "Instrumental", ["party", "dance", "upbeat"], 63, 0.48, 128, "electronic", 0.86, 0.68, 0.06, 0.08, 0.76, 0.48, 0.76, 0.44),
    ("Fractal Lattice", "Null Vector", "electronic_underground", "idm", "Instrumental", ["focus", "complex", "introspective"], 25, 0.86, 114, "ambient", 0.46, 0.40, 0.14, 0.06, 0.94, 0.82, 0.66, 0.82),
    ("Coastline Warmth", "Solace Tape", "electronic_underground", "deep house", "English", ["chill", "romantic", "warm"], 71, 0.38, 122, "pop", 0.68, 0.74, 0.20, 0.48, 0.64, 0.58, 0.64, 0.70),
    ("Hyperion DnB", "Mach 2", "electronic_underground", "drum and bass", "Instrumental", ["workout", "energetic", "focus"], 51, 0.63, 172, "electronic", 0.94, 0.56, 0.08, 0.12, 0.92, 0.58, 0.84, 0.52),
    ("Tape Loop 07", "Coil & Rust", "electronic_underground", "downtempo", "Instrumental", ["chill", "focus", "nocturnal"], 29, 0.80, 92, "ambient_alt", 0.36, 0.44, 0.28, 0.06, 0.60, 0.64, 0.52, 0.88),
    ("Voltage Gate", "Mono Signal", "electronic_underground", "electro", "Instrumental", ["night_drive", "workout", "energetic"], 46, 0.67, 130, "electronic", 0.84, 0.48, 0.10, 0.10, 0.78, 0.50, 0.78, 0.58),
    ("Amber Haze", "Dawn Modular", "electronic_underground", "melodic house", "Instrumental", ["warm", "night_drive", "chill"], 60, 0.50, 120, "electronic", 0.70, 0.64, 0.18, 0.16, 0.66, 0.66, 0.66, 0.76),
    ("Prism Static", "Helix Nine", "electronic_underground", "uk garage", "Instrumental", ["upbeat", "dance", "groovy"], 58, 0.53, 132, "electronic", 0.82, 0.70, 0.14, 0.20, 0.86, 0.56, 0.72, 0.48),

    # ── 13. classic_jazz_blues (+12) ──────────────────────────────────────────
    ("Velvet Blue Note", "Charles Mercer Trio", "classic_jazz_blues", "jazz", "Instrumental", ["focus", "chill", "nocturnal"], 62, 0.46, 100, "blues", 0.38, 0.54, 0.94, 0.04, 0.82, 0.88, 0.36, 0.72),
    ("Highway 61 Dusk", "Sonny Ray Walker", "classic_jazz_blues", "blues", "English", ["melancholic", "warm", "confident"], 57, 0.50, 84, "blues", 0.46, 0.42, 0.88, 0.78, 0.64, 0.74, 0.34, 0.58),
    ("Birdland Tempo", "Maxine Carter Quartet", "classic_jazz_blues", "bebop", "Instrumental", ["energetic", "upbeat", "complex"], 44, 0.65, 156, "blues", 0.76, 0.72, 0.94, 0.04, 0.95, 0.92, 0.46, 0.34),
    ("Rainy Bistro", "Clara Vaughn", "classic_jazz_blues", "vocal jazz", "English", ["romantic", "calm", "heartbreak"], 70, 0.38, 76, "acoustic", 0.28, 0.46, 0.92, 0.86, 0.48, 0.80, 0.30, 0.76),
    ("Southside Boogie", "Eddie & The Brass", "classic_jazz_blues", "chicago blues", "English", ["confident", "upbeat", "party"], 66, 0.42, 120, "blues", 0.74, 0.70, 0.70, 0.74, 0.72, 0.66, 0.56, 0.34),
    ("Kind of Dusk", "Soren Miles Ensemble", "classic_jazz_blues", "modal jazz", "Instrumental", ["focus", "night_drive", "atmospheric"], 54, 0.55, 94, "orchestral", 0.36, 0.48, 0.90, 0.04, 0.76, 0.88, 0.38, 0.84),
    ("Porch Slide", "Willie Joe Brown", "classic_jazz_blues", "acoustic blues", "English", ["calm", "healing", "warm"], 24, 0.82, 80, "acoustic", 0.26, 0.52, 0.98, 0.76, 0.58, 0.70, 0.18, 0.64),
    ("Savoy Stomp", "Duke Ellingtonia Band", "classic_jazz_blues", "swing", "Instrumental", ["celebration", "happy", "party"], 77, 0.31, 136, "classical", 0.78, 0.86, 0.92, 0.06, 0.80, 0.82, 0.62, 0.34),
    ("Blue Mist Waltz", "Nora & The Saxes", "classic_jazz_blues", "cool jazz", "Instrumental", ["focus", "calm", "romantic"], 48, 0.60, 88, "blues", 0.32, 0.56, 0.94, 0.04, 0.74, 0.86, 0.32, 0.78),
    ("Copperhorn Groove", "Leon Price Sextet", "classic_jazz_blues", "hard bop", "Instrumental", ["energetic", "groovy", "confident"], 41, 0.68, 128, "blues", 0.70, 0.68, 0.90, 0.04, 0.88, 0.88, 0.50, 0.42),
    ("Midnight Organ", "Jimmy Soul Trio", "classic_jazz_blues", "soul jazz", "Instrumental", ["warm", "groovy", "chill"], 59, 0.49, 108, "pop", 0.62, 0.72, 0.76, 0.08, 0.82, 0.78, 0.52, 0.48),
    ("Memphis Lantern", "Bessie Mae Cole", "classic_jazz_blues", "vocal blues", "English", ["emotional", "melancholic", "warm"], 36, 0.72, 78, "acoustic", 0.34, 0.38, 0.90, 0.88, 0.54, 0.74, 0.28, 0.68),
]


def _asset_available_on_disk(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    if not url.startswith("/audio/"):
        return False
    rel = unquote(url.removeprefix("/audio/"))
    return (_CLIPS_DIR / rel).is_file()


def _build_entry(idx: int, spec: Tuple[Any, ...], *, catalog_version: str, provenance: str) -> Dict[str, Any]:
    (
        track_name,
        artist_name,
        region,
        genre,
        language,
        mood_tags,
        popularity,
        novelty_score,
        tempo_bpm,
        asset_key,
        energy,
        emotional_valence,
        acoustic_vs_electronic,
        vocal_vs_instrumental,
        rhythmic_complexity,
        melodic_complexity,
        production_density,
        atmospheric_preference,
    ) = spec

    dims = _derive_dimensions(
        energy=energy,
        emotional_valence=emotional_valence,
        acoustic_vs_electronic=acoustic_vs_electronic,
        vocal_vs_instrumental=vocal_vs_instrumental,
        rhythmic_complexity=rhythmic_complexity,
        melodic_complexity=melodic_complexity,
        production_density=production_density,
        tempo_bpm=tempo_bpm,
        popularity=popularity,
        novelty_score=novelty_score,
        region=region,
        language=language,
        atmospheric_preference=atmospheric_preference,
    )

    preview_url = _LOCAL_AUDIO_ASSETS.get(asset_key, "")
    availability = "playable" if _asset_available_on_disk(preview_url) else "metadata_only"

    digest = hashlib.sha1(f"{track_name}|{artist_name}|{region}".encode("utf-8")).digest()
    duration_sec = 155 + (digest[0] % 145)  # 155s..299s realistic track duration
    region_title = region.replace("_", " ").title()
    album = f"{region_title} Sessions Vol. {1 + (idx % 4)}"
    subgenre = f"{genre} · {str(mood_tags[0]).replace('_', ' ')}" if mood_tags else genre

    entry: Dict[str, Any] = {
        "track_id": f"ind_{idx:03d}",
        "catalog_version": catalog_version,
        "provenance": provenance,
        "usage_rights": USAGE_RIGHTS_TAG,
        "artist_name": artist_name,
        "track_name": track_name,
        "album": album,
        "region": region,
        "genre": genre,
        "subgenre": subgenre,
        "language": language,
        "mood_tags": list(mood_tags),
        "duration_sec": int(duration_sec),
        "popularity": int(popularity),
        "novelty_score": round(float(novelty_score), 3),
        "tempo_bpm": int(tempo_bpm),
        "acousticness": _clamp01(acoustic_vs_electronic),
        "preview_url": preview_url if availability == "playable" else "",
        "availability": availability,
        "dimensions": dict(dims),
    }
    entry.update(dims)
    return entry


def _build_catalog() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for idx, spec in enumerate(_CATALOG_SPECS, start=1):
        items.append(_build_entry(idx, spec, catalog_version="1.0.0", provenance=PROVENANCE_TAG))
    offset = len(_CATALOG_SPECS)
    for idx, spec in enumerate(_CATALOG_SPECS_V2, start=offset + 1):
        items.append(_build_entry(idx, spec, catalog_version=CATALOG_VERSION, provenance=V2_PROVENANCE_TAG))
    return items


INDEPENDENT_CATALOG: List[Dict[str, Any]] = _build_catalog()


def verify_preview_assets_on_disk() -> List[str]:
    """Return any preview_url paths whose local audio asset is missing on disk."""
    missing: List[str] = []
    for track in INDEPENDENT_CATALOG:
        url = str(track.get("preview_url") or "")
        if not url:
            if track.get("availability") == "playable":
                missing.append(f"{track.get('track_id')}:empty_preview_url")
            continue
        if not url.startswith("/audio/"):
            missing.append(url)
            continue
        rel = unquote(url.removeprefix("/audio/"))
        if not (_CLIPS_DIR / rel).is_file():
            missing.append(url)
    return missing


def detect_catalog_duplicates() -> List[Dict[str, Any]]:
    """Detect duplicate track_ids or normalized (track_name, artist_name) pairs."""
    seen_ids: Dict[str, str] = {}
    seen_pairs: Dict[Tuple[str, str], str] = {}
    duplicates: List[Dict[str, Any]] = []

    for track in INDEPENDENT_CATALOG:
        tid = str(track.get("track_id") or "").strip().lower()
        name = str(track.get("track_name") or "").strip().lower()
        artist = str(track.get("artist_name") or "").strip().lower()
        if tid in seen_ids:
            duplicates.append({"type": "track_id", "value": tid, "track_ids": [seen_ids[tid], tid]})
        else:
            seen_ids[tid] = tid
        pair = (name, artist)
        if pair in seen_pairs:
            duplicates.append({"type": "track_artist", "value": f"{name}|{artist}", "track_ids": [seen_pairs[pair], tid]})
        else:
            seen_pairs[pair] = tid
    return duplicates


def get_catalog_stats() -> Dict[str, Any]:
    """Return structured statistics about the independent music catalog."""
    by_region: Dict[str, int] = {}
    by_version: Dict[str, int] = {}
    by_availability: Dict[str, int] = {}
    by_provenance: Dict[str, int] = {}
    by_genre: Dict[str, int] = {}
    languages: set[str] = set()
    artists: set[str] = set()

    for track in INDEPENDENT_CATALOG:
        r = str(track.get("region") or "unknown")
        by_region[r] = by_region.get(r, 0) + 1
        v = str(track.get("catalog_version") or "unknown")
        by_version[v] = by_version.get(v, 0) + 1
        a = str(track.get("availability") or "unknown")
        by_availability[a] = by_availability.get(a, 0) + 1
        p = str(track.get("provenance") or "unknown")
        by_provenance[p] = by_provenance.get(p, 0) + 1
        g = str(track.get("genre") or "unknown")
        by_genre[g] = by_genre.get(g, 0) + 1
        languages.add(str(track.get("language") or "unknown"))
        artists.add(str(track.get("artist_name") or "unknown"))

    return {
        "catalog_version": CATALOG_VERSION,
        "total_tracks": len(INDEPENDENT_CATALOG),
        "unique_artists": len(artists),
        "unique_languages": len(languages),
        "regions": dict(sorted(by_region.items())),
        "versions": dict(sorted(by_version.items())),
        "availability": dict(sorted(by_availability.items())),
        "provenance": dict(sorted(by_provenance.items())),
        "genres": dict(sorted(by_genre.items())),
        "duplicates_count": len(detect_catalog_duplicates()),
    }


def validate_catalog_integrity() -> Dict[str, Any]:
    """Validate schema completeness, 16D bounds, zero Spotify references, and region balance."""
    required_fields = (
        "track_id",
        "catalog_version",
        "provenance",
        "usage_rights",
        "artist_name",
        "track_name",
        "album",
        "region",
        "genre",
        "subgenre",
        "language",
        "mood_tags",
        "duration_sec",
        "popularity",
        "novelty_score",
        "tempo_bpm",
        "availability",
        "dimensions",
    )
    errors: List[str] = []
    for track in INDEPENDENT_CATALOG:
        tid = str(track.get("track_id") or "<missing>")
        for field in required_fields:
            if field not in track or track[field] is None:
                errors.append(f"{tid}:missing_field:{field}")
        if track.get("availability") not in {"playable", "metadata_only"}:
            errors.append(f"{tid}:invalid_availability:{track.get('availability')}")
        dims = track.get("dimensions") or {}
        for d in CANONICAL_DIMENSIONS:
            if d not in dims:
                errors.append(f"{tid}:missing_dim:{d}")
            else:
                val = float(dims[d])
                if not (0.0 <= val <= 1.0):
                    errors.append(f"{tid}:dim_out_of_bounds:{d}={val}")
        raw_str = " ".join(str(track.get(k) or "") for k in ("track_id", "preview_url", "provenance", "usage_rights")).lower()
        if "spotify" in raw_str:
            errors.append(f"{tid}:forbidden_spotify_reference")

    dups = detect_catalog_duplicates()
    if dups:
        errors.append(f"duplicates_detected:{len(dups)}")

    missing_assets = verify_preview_assets_on_disk()
    if missing_assets:
        errors.append(f"missing_preview_assets:{len(missing_assets)}")

    stats = get_catalog_stats()
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "duplicates": dups,
        "missing_assets": missing_assets,
        "stats": stats,
    }


def get_independent_catalog() -> List[Dict[str, Any]]:
    """Return a deep copy of the full independently sourced catalog."""
    return copy.deepcopy(INDEPENDENT_CATALOG)


def _normalize_region(region: Optional[str]) -> Optional[str]:
    if not region:
        return None
    cleaned = str(region).strip().lower().replace("-", "_").replace(" ", "_")
    if cleaned in {"", "all", "any", "none"}:
        return None
    return _REGION_ALIASES.get(cleaned, cleaned)


def _score_candidate(
    track: Dict[str, Any],
    *,
    mood_tokens: set[str],
    mode: str,
) -> float:
    score = 0.5
    track_moods = {str(m).lower() for m in track.get("mood_tags", [])}
    if mood_tokens:
        overlap = len(mood_tokens & track_moods)
        partial = sum(1 for mt in mood_tokens for tm in track_moods if mt in tm or tm in mt)
        score += overlap * 0.45 + partial * 0.15

    pop_norm = (float(track["popularity"]) - 15.0) / 73.0
    nov = float(track["novelty_score"])
    energy = float(track["energy"])
    atmo = float(track["atmospheric_preference"])
    valence = float(track["emotional_valence"])

    m = (mode or "balanced").strip().lower()
    if m in {"discovery", "exploration", "explore", "deep_discovery"}:
        score += nov * 0.55 + (1.0 - pop_norm) * 0.25
    elif m in {"familiar", "familiarity", "comfort", "hits"}:
        score += pop_norm * 0.60 + (1.0 - nov) * 0.20
    elif m in {"focus", "calm", "study", "ambient"}:
        score += (1.0 - energy) * 0.40 + atmo * 0.35
    elif m in {"workout", "energetic", "party", "rage"}:
        score += energy * 0.50 + valence * 0.20
    elif m in {"healing", "romantic", "chill"}:
        score += (1.0 - abs(energy - 0.38)) * 0.30 + atmo * 0.25
    else:
        # balanced mode blends popularity and novelty smoothly
        score += 0.25 * (1.0 - abs(nov - 0.45)) + 0.15 * pop_norm

    return score


def retrieve_candidates(
    region: Optional[str] = None,
    mood: Optional[str] = None,
    mode: Optional[str] = None,
    exclude_ids: Optional[Iterable[str]] = None,
    limit: int = 20,
    playable_only: bool = False,
) -> List[Dict[str, Any]]:
    """
    Query and rank non-Spotify catalog candidates by cultural region, mood,
    and session mode while excluding specified track IDs.
    """
    excluded = {str(x).strip() for x in (exclude_ids or []) if str(x).strip()}
    norm_region = _normalize_region(region)
    mood_tokens = {
        tok
        for tok in str(mood or "").strip().lower().replace("-", " ").replace("_", " ").split()
        if tok
    }

    pool = [
        t for t in INDEPENDENT_CATALOG
        if t["track_id"] not in excluded
        and (norm_region is None or t["region"] == norm_region)
        and (not playable_only or t.get("availability") == "playable")
    ]

    # If a specific mood filter matches a subset cleanly, prioritize matching mood tags first
    scored: List[Tuple[float, Dict[str, Any]]] = [
        (_score_candidate(t, mood_tokens=mood_tokens, mode=mode or "balanced"), t)
        for t in pool
    ]
    scored.sort(key=lambda pair: (pair[0], -int(pair[1]["track_id"].split("_")[1])), reverse=True)

    capped = max(0, int(limit or 0))
    return [copy.deepcopy(t) for _, t in scored[:capped]]
