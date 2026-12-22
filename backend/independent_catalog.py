"""
independent_catalog.py — Independently Sourced Non-Spotify Music Catalog for SonicDNA.

Provides >= 90 distinct curated tracks (104 tracks: 8 per region across all
13 cultural regions) with full 16-dimension musical profiles, mood tags,
popularity/novelty tiers, tempo_bpm, and verified local `/audio/...` preview assets.

Contains zero Spotify URIs, zero Spotify API calls, and zero Spotify dependencies.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import unquote

from gemini_adapter import CANONICAL_MUSICAL_DIMENSIONS

PROVENANCE_TAG = "sonicdna_independent_catalog_v1"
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
    """Compute a complete, consistent 16-dimension profile for a catalog track."""
    tempo_pref = _clamp01((tempo_bpm - 60.0) / 115.0)
    familiarity_pref = _clamp01((popularity - 15.0) / 73.0)
    novelty_tol = _clamp01(novelty_score)
    cultural_open = _clamp01(0.45 if region == "global_english" else 0.72 + (novelty_score * 0.25))
    lang_pref = _clamp01(0.40 if language.lower() == "english" else (0.25 if language.lower() == "instrumental" else 0.85))
    lyrical_imp = _clamp01(vocal_vs_instrumental * 0.85 + (0.05 if language.lower() != "instrumental" else -0.25))
    instrumentation = _clamp01(0.35 * acoustic_vs_electronic + 0.35 * melodic_complexity + 0.30 * (1.0 - production_density * 0.3))
    timbre = _clamp01(0.5 * acoustic_vs_electronic + 0.3 * atmospheric_preference + 0.2 * melodic_complexity)

    return {
        "energy": _clamp01(energy),
        "emotional_valence": _clamp01(emotional_valence),
        "acoustic_vs_electronic": _clamp01(acoustic_vs_electronic),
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


def _build_catalog() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for idx, spec in enumerate(_CATALOG_SPECS, start=1):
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

        entry: Dict[str, Any] = {
            "track_id": f"ind_{idx:03d}",
            "provenance": PROVENANCE_TAG,
            "usage_rights": USAGE_RIGHTS_TAG,
            "artist_name": artist_name,
            "track_name": track_name,
            "region": region,
            "genre": genre,
            "language": language,
            "mood_tags": list(mood_tags),
            "popularity": int(popularity),
            "novelty_score": round(float(novelty_score), 3),
            "tempo_bpm": int(tempo_bpm),
            "preview_url": _LOCAL_AUDIO_ASSETS[asset_key],
            "dimensions": dict(dims),
        }
        entry.update(dims)
        items.append(entry)
    return items


INDEPENDENT_CATALOG: List[Dict[str, Any]] = _build_catalog()


def verify_preview_assets_on_disk() -> List[str]:
    """Return any preview_url paths whose local audio asset is missing on disk."""
    missing: List[str] = []
    for track in INDEPENDENT_CATALOG:
        url = str(track.get("preview_url") or "")
        if not url.startswith("/audio/"):
            missing.append(url)
            continue
        rel = unquote(url.removeprefix("/audio/"))
        if not (_CLIPS_DIR / rel).is_file():
            missing.append(url)
    return missing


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
    ]

    # If a specific mood filter matches a subset cleanly, prioritize matching mood tags first
    scored: List[Tuple[float, Dict[str, Any]]] = [
        (_score_candidate(t, mood_tokens=mood_tokens, mode=mode or "balanced"), t)
        for t in pool
    ]
    scored.sort(key=lambda pair: (pair[0], -int(pair[1]["track_id"].split("_")[1])), reverse=True)

    capped = max(0, int(limit or 0))
    return [copy.deepcopy(t) for _, t in scored[:capped]]
