"""
assessment_audio.py — Original Synthesized Assessment Audio & Catalog Engine (M6).

Synthesizes 24 distinct, polyphonic, lossless 16-bit PCM mono WAV stems
(10.0 seconds @ 22050 Hz) using pure NumPy + stdlib wave/hashlib/json,
standardized to -16.0 dBFS integrated RMS and <= -1.0 dBFS true sample peak.

All audio is 100% original DSP synthesis (CC0-1.0 / SonicDNA Original) with
zero external URLs and zero third-party preview dependencies.
"""

from __future__ import annotations

import hashlib
import json
import math
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np


# ── Constants & Canonical 16 Dimensions ──────────────────────────────────────

SAMPLE_RATE: int = 22050
DURATION_SEC: float = 10.0
NUM_SAMPLES: int = int(SAMPLE_RATE * DURATION_SEC)
CHANNELS: int = 1
SAMPLE_WIDTH_BYTES: int = 2

TARGET_RMS_DBFS: float = -16.0
RMS_TOLERANCE_DB: float = 0.2
VERIFY_RMS_MIN_DBFS: float = -17.0
VERIFY_RMS_MAX_DBFS: float = -15.0
MAX_PEAK_DBFS: float = -1.0

FADE_IN_MS: float = 50.0
FADE_OUT_MS: float = 150.0

PROVENANCE: str = "sonicdna_original_synth_v1"
USAGE_RIGHTS: str = "CC0-1.0 / SonicDNA Original"
AUDIO_QUALITY: str = "pcm_16bit_22050hz_lossless"
CATALOG_SCHEMA_VERSION: str = "1.0.0"

BACKEND_DIR: Path = Path(__file__).resolve().parent
AUDIO_DIR: Path = BACKEND_DIR / "data" / "assessment_audio"
CATALOG_PATH: Path = BACKEND_DIR / "data" / "assessment_catalog.json"

DIMENSION_NAMES: Tuple[str, ...] = (
    "energy",
    "emotional_valence",
    "acoustic_vs_electronic",
    "vocal_vs_instrumental",
    "rhythmic_complexity",
    "melodic_complexity",
    "instrumentation",
    "timbre",
    "production_density",
    "tempo_preference",
    "lyrical_importance",
    "familiarity_preference",
    "cultural_openness",
    "language_preference",
    "novelty_tolerance",
    "atmospheric_preference",
)

DIMENSION_POLARITY: Dict[str, Tuple[str, str]] = {
    "energy": ("calm / meditative", "high-energy / driving"),
    "emotional_valence": ("dark / melancholic", "bright / euphoric"),
    "acoustic_vs_electronic": ("pure acoustic / organic", "pure electronic / synthetic"),
    "vocal_vs_instrumental": ("purely instrumental", "vocal-forward / formant lead"),
    "rhythmic_complexity": ("straight / steady pulse", "syncopated / polyrhythmic"),
    "melodic_complexity": ("minimal motif / drone", "ornate / modal improvisation"),
    "instrumentation": ("solo / minimal voice", "rich multi-layered ensemble"),
    "timbre": ("warm / dark low-pass", "bright / crisp harmonic-rich"),
    "production_density": ("sparse / intimate", "dense / saturated wall-of-sound"),
    "tempo_preference": ("slow (~65 BPM)", "fast (~155 BPM)"),
    "lyrical_importance": ("wordless / texture-first", "vocal cadence / phrasing-led"),
    "familiarity_preference": ("unconventional / unfamiliar", "classic / familiar cadences"),
    "cultural_openness": ("western diatonic", "global scales / traditional rhythms"),
    "language_preference": ("Native / Non-Lyrical Comfort", "Multilingual / Non-Native Prosody"),
    "novelty_tolerance": ("traditional / predictable", "experimental / avant-garde"),
    "atmospheric_preference": ("dry / punchy upfront", "lush / reverb-drenched space"),
}

SCALES: Dict[str, Tuple[float, ...]] = {
    "major": (0.0, 2.0, 4.0, 5.0, 7.0, 9.0, 11.0),
    "natural_minor": (0.0, 2.0, 3.0, 5.0, 7.0, 8.0, 10.0),
    "dorian": (0.0, 2.0, 3.0, 5.0, 7.0, 9.0, 10.0),
    "mixolydian": (0.0, 2.0, 4.0, 5.0, 7.0, 9.0, 10.0),
    "phrygian": (0.0, 1.0, 3.0, 5.0, 7.0, 8.0, 10.0),
    "pentatonic_major": (0.0, 2.0, 4.0, 7.0, 9.0),
    "pentatonic_minor": (0.0, 3.0, 5.0, 7.0, 10.0),
    "hirajoshi": (0.0, 2.0, 3.0, 7.0, 8.0),
    "raga_bhairav": (0.0, 1.0, 4.0, 5.0, 7.0, 8.0, 11.0),
    "bebop_dorian": (0.0, 2.0, 3.0, 4.0, 5.0, 7.0, 9.0, 10.0),
    "microtonal_bp": (0.0, 1.46, 2.93, 4.39, 5.85, 7.31, 8.78, 10.24),
}

VOWEL_FORMANTS: Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = {
    "a": ((730.0, 90.0, 1.0), (1180.0, 120.0, 0.72), (2480.0, 180.0, 0.28)),
    "e": ((460.0, 80.0, 1.0), (1950.0, 130.0, 0.68), (2620.0, 190.0, 0.30)),
    "i": ((300.0, 75.0, 1.0), (2250.0, 140.0, 0.62), (2950.0, 200.0, 0.26)),
    "o": ((490.0, 85.0, 1.0), (910.0, 110.0, 0.70), (2400.0, 175.0, 0.24)),
    "u": ((340.0, 75.0, 1.0), (820.0, 105.0, 0.58), (2280.0, 175.0, 0.20)),
}


# ── Clip Specification ───────────────────────────────────────────────────────

@dataclass(frozen=True)
class ClipSpec:
    asset_id: str
    title: str
    description: str
    assessment_purpose: str
    contrast_group: str
    contrast_pair_id: str
    tempo_bpm: float
    root_midi: int
    scale_name: str
    chord_degrees: Tuple[Tuple[int, ...], ...]
    lead_style: str
    pad_style: str
    bass_style: str
    perc_style: str
    relevant_dimensions: Tuple[str, ...]
    # Normalized synthesis & psychometric parameters in [0.0, 1.0]
    energy_param: float
    valence_param: float
    acoustic_weight: float
    vocal_weight: float
    rhythm_complexity_param: float
    melody_complexity_param: float
    instrumentation_param: float
    timbre_param: float
    density_param: float
    lyrical_param: float
    familiarity_param: float
    cultural_param: float
    language_param: float
    novelty_param: float
    atmosphere_param: float

    def derive_features(self) -> Dict[str, float]:
        """Compute canonical 16 normalized [0.0, 1.0] features directly from DSP synthesis specs."""
        tempo_norm = float(np.clip((self.tempo_bpm - 60.0) / 100.0, 0.0, 1.0))
        features = {
            "energy": round(self.energy_param, 4),
            "emotional_valence": round(self.valence_param, 4),
            "acoustic_vs_electronic": round(self.acoustic_weight, 4),
            "vocal_vs_instrumental": round(self.vocal_weight, 4),
            "rhythmic_complexity": round(self.rhythm_complexity_param, 4),
            "melodic_complexity": round(self.melody_complexity_param, 4),
            "instrumentation": round(self.instrumentation_param, 4),
            "timbre": round(self.timbre_param, 4),
            "production_density": round(self.density_param, 4),
            "tempo_preference": round(tempo_norm, 4),
            "lyrical_importance": round(self.lyrical_param, 4),
            "familiarity_preference": round(self.familiarity_param, 4),
            "cultural_openness": round(self.cultural_param, 4),
            "language_preference": round(self.language_param, 4),
            "novelty_tolerance": round(self.novelty_param, 4),
            "atmospheric_preference": round(self.atmosphere_param, 4),
        }
        return {dim: features[dim] for dim in DIMENSION_NAMES}


# ── 24 Matched-Contrast Assessment Clip Recipes ──────────────────────────────

CLIP_SPECS: Tuple[ClipSpec, ...] = (
    # Pair 1: Acoustic vs Electronic (Mid tempo 100 BPM, warm major)
    ClipSpec(
        asset_id="clip_a01",
        title="Nylon Folk Fingerpick",
        description="Warm plucked acoustic guitar arpeggios, upright wooden bass, and brushed shaker in C major.",
        assessment_purpose="Isolates acoustic organic timbre preference vs synthetic electronics at steady mid-tempo.",
        contrast_group="acoustic_vs_electronic_warm_mid",
        contrast_pair_id="clip_a02",
        tempo_bpm=100.0,
        root_midi=55,
        scale_name="pentatonic_major",
        chord_degrees=((0, 2, 4), (3, 0, 2), (4, 1, 3), (0, 2, 4)),
        lead_style="karplus_pluck",
        pad_style="none",
        bass_style="upright_pluck",
        perc_style="brush_shaker",
        relevant_dimensions=("acoustic_vs_electronic", "timbre", "vocal_vs_instrumental"),
        energy_param=0.46,
        valence_param=0.74,
        acoustic_weight=0.06,
        vocal_weight=0.07,
        rhythm_complexity_param=0.30,
        melody_complexity_param=0.48,
        instrumentation_param=0.42,
        timbre_param=0.44,
        density_param=0.36,
        lyrical_param=0.08,
        familiarity_param=0.80,
        cultural_param=0.28,
        language_param=0.50,
        novelty_param=0.18,
        atmosphere_param=0.28,
    ),
    ClipSpec(
        asset_id="clip_a02",
        title="Analog Synthwave Pulse",
        description="Detuned analog saw chords, warm synth bass pulse, and crisp electronic beat in C major.",
        assessment_purpose="Isolates electronic synthetic timbre preference vs acoustic guitar at matched tempo and harmony.",
        contrast_group="acoustic_vs_electronic_warm_mid",
        contrast_pair_id="clip_a01",
        tempo_bpm=100.0,
        root_midi=55,
        scale_name="pentatonic_major",
        chord_degrees=((0, 2, 4), (3, 0, 2), (4, 1, 3), (0, 2, 4)),
        lead_style="analog_saw",
        pad_style="detuned_supersaw",
        bass_style="analog_acid",
        perc_style="straight_pop",
        relevant_dimensions=("acoustic_vs_electronic", "timbre", "production_density"),
        energy_param=0.54,
        valence_param=0.72,
        acoustic_weight=0.94,
        vocal_weight=0.08,
        rhythm_complexity_param=0.28,
        melody_complexity_param=0.45,
        instrumentation_param=0.52,
        timbre_param=0.68,
        density_param=0.52,
        lyrical_param=0.08,
        familiarity_param=0.76,
        cultural_param=0.18,
        language_param=0.50,
        novelty_param=0.24,
        atmosphere_param=0.42,
    ),
    # Pair 2: Vocal vs Instrumental (82 BPM intimate ballad)
    ClipSpec(
        asset_id="clip_a03",
        title="Formant Soul Ballad",
        description="Expressive vowel-formant singing voice with vibrato over warm plucked chords at 82 BPM.",
        assessment_purpose="Isolates vocal-led lyrical cadence preference against pure instrumental chamber music.",
        contrast_group="vocal_vs_instrumental_intimate",
        contrast_pair_id="clip_a04",
        tempo_bpm=82.0,
        root_midi=53,
        scale_name="major",
        chord_degrees=((0, 2, 4, 6), (5, 0, 2, 4), (3, 5, 0, 2), (4, 6, 1, 3)),
        lead_style="vocal_formant",
        pad_style="warm_sine_pad",
        bass_style="upright_pluck",
        perc_style="brush_shaker",
        relevant_dimensions=("vocal_vs_instrumental", "lyrical_importance", "language_preference"),
        energy_param=0.38,
        valence_param=0.48,
        acoustic_weight=0.18,
        vocal_weight=0.94,
        rhythm_complexity_param=0.24,
        melody_complexity_param=0.56,
        instrumentation_param=0.46,
        timbre_param=0.42,
        density_param=0.38,
        lyrical_param=0.92,
        familiarity_param=0.78,
        cultural_param=0.22,
        language_param=0.12,
        novelty_param=0.16,
        atmosphere_param=0.40,
    ),
    ClipSpec(
        asset_id="clip_a04",
        title="Chamber String Nocturne",
        description="Lyrical bowed cello and viola harmonic voices with plucked harp accompaniment, purely instrumental.",
        assessment_purpose="Isolates pure wordless instrumental sensitivity vs vocal-forward phrasing.",
        contrast_group="vocal_vs_instrumental_intimate",
        contrast_pair_id="clip_a03",
        tempo_bpm=82.0,
        root_midi=53,
        scale_name="major",
        chord_degrees=((0, 2, 4, 6), (5, 0, 2, 4), (3, 5, 0, 2), (4, 6, 1, 3)),
        lead_style="bowed_string",
        pad_style="bowed_drone",
        bass_style="upright_pluck",
        perc_style="none",
        relevant_dimensions=("vocal_vs_instrumental", "lyrical_importance", "acoustic_vs_electronic"),
        energy_param=0.34,
        valence_param=0.45,
        acoustic_weight=0.08,
        vocal_weight=0.04,
        rhythm_complexity_param=0.20,
        melody_complexity_param=0.58,
        instrumentation_param=0.50,
        timbre_param=0.38,
        density_param=0.34,
        lyrical_param=0.05,
        familiarity_param=0.74,
        cultural_param=0.24,
        language_param=0.50,
        novelty_param=0.20,
        atmosphere_param=0.48,
    ),
    # Pair 3: Slow vs Fast Tempo (66 BPM vs 154 BPM electronic)
    ClipSpec(
        asset_id="clip_a05",
        title="Downtempo Chillstep Horizon",
        description="Spacious 66 BPM half-time electronic sub-bass, gentle crystalline synth arpeggios, and soft rim.",
        assessment_purpose="Measures slow-tempo and low-urgency tolerance within an electronic palette.",
        contrast_group="tempo_slow_vs_fast_electronic",
        contrast_pair_id="clip_a06",
        tempo_bpm=66.0,
        root_midi=57,
        scale_name="natural_minor",
        chord_degrees=((0, 2, 4, 6), (5, 0, 2, 4), (3, 5, 0, 2), (4, 6, 1, 3)),
        lead_style="fm_bell",
        pad_style="warm_sine_pad",
        bass_style="sub_sine",
        perc_style="downtempo_halftime",
        relevant_dimensions=("tempo_preference", "energy", "atmospheric_preference"),
        energy_param=0.26,
        valence_param=0.36,
        acoustic_weight=0.90,
        vocal_weight=0.07,
        rhythm_complexity_param=0.26,
        melody_complexity_param=0.38,
        instrumentation_param=0.48,
        timbre_param=0.60,
        density_param=0.40,
        lyrical_param=0.06,
        familiarity_param=0.62,
        cultural_param=0.16,
        language_param=0.50,
        novelty_param=0.34,
        atmosphere_param=0.72,
    ),
    ClipSpec(
        asset_id="clip_a06",
        title="Kinetic Acid Techno Drive",
        description="Relentless 154 BPM resonant synth bassline, driving four-on-the-floor kick, and sharp hi-hats.",
        assessment_purpose="Measures fast-tempo and high-intensity electronic drive preference.",
        contrast_group="tempo_slow_vs_fast_electronic",
        contrast_pair_id="clip_a05",
        tempo_bpm=154.0,
        root_midi=57,
        scale_name="natural_minor",
        chord_degrees=((0, 2, 4), (0, 2, 4), (5, 0, 2), (6, 1, 3)),
        lead_style="analog_saw",
        pad_style="detuned_supersaw",
        bass_style="analog_acid",
        perc_style="acid_four_floor",
        relevant_dimensions=("tempo_preference", "energy", "production_density"),
        energy_param=0.95,
        valence_param=0.46,
        acoustic_weight=0.95,
        vocal_weight=0.06,
        rhythm_complexity_param=0.44,
        melody_complexity_param=0.34,
        instrumentation_param=0.62,
        timbre_param=0.80,
        density_param=0.86,
        lyrical_param=0.06,
        familiarity_param=0.52,
        cultural_param=0.16,
        language_param=0.50,
        novelty_param=0.46,
        atmosphere_param=0.30,
    ),
    # Pair 4: Sparse vs Dense Production (92 BPM D minor)
    ClipSpec(
        asset_id="clip_a07",
        title="Solo Felt Piano Sketch",
        description="Intimate single-instrument muted felt pluck melody with open breathing room and minimal resonance.",
        assessment_purpose="Isolates preference for sparse, uncluttered solo arrangements.",
        contrast_group="production_sparse_vs_dense",
        contrast_pair_id="clip_a08",
        tempo_bpm=92.0,
        root_midi=50,
        scale_name="natural_minor",
        chord_degrees=((0, 2, 4), (3, 5, 0), (5, 0, 2), (4, 6, 1)),
        lead_style="karplus_pluck",
        pad_style="none",
        bass_style="none",
        perc_style="none",
        relevant_dimensions=("production_density", "instrumentation", "energy"),
        energy_param=0.22,
        valence_param=0.30,
        acoustic_weight=0.12,
        vocal_weight=0.05,
        rhythm_complexity_param=0.14,
        melody_complexity_param=0.42,
        instrumentation_param=0.08,
        timbre_param=0.28,
        density_param=0.08,
        lyrical_param=0.05,
        familiarity_param=0.72,
        cultural_param=0.20,
        language_param=0.50,
        novelty_param=0.22,
        atmosphere_param=0.26,
    ),
    ClipSpec(
        asset_id="clip_a08",
        title="Shoegaze Wall of Sound",
        description="Thickly layered detuned synthwash, distorted sub-drone, shimmering bells, and drenched snare hits.",
        assessment_purpose="Isolates tolerance and affinity for dense, saturated multi-layer production.",
        contrast_group="production_sparse_vs_dense",
        contrast_pair_id="clip_a07",
        tempo_bpm=92.0,
        root_midi=50,
        scale_name="natural_minor",
        chord_degrees=((0, 2, 4, 6), (3, 5, 0, 2), (5, 0, 2, 4), (4, 6, 1, 3)),
        lead_style="fm_bell",
        pad_style="detuned_supersaw",
        bass_style="doom_sub",
        perc_style="downtempo_halftime",
        relevant_dimensions=("production_density", "instrumentation", "atmospheric_preference"),
        energy_param=0.74,
        valence_param=0.28,
        acoustic_weight=0.82,
        vocal_weight=0.08,
        rhythm_complexity_param=0.36,
        melody_complexity_param=0.44,
        instrumentation_param=0.90,
        timbre_param=0.58,
        density_param=0.95,
        lyrical_param=0.06,
        familiarity_param=0.48,
        cultural_param=0.22,
        language_param=0.50,
        novelty_param=0.54,
        atmosphere_param=0.92,
    ),
    # Pair 5: Simple vs Complex Rhythm (116 BPM)
    ClipSpec(
        asset_id="clip_a09",
        title="Four-Square Pop Groove",
        description="Locked 4/4 kick-snare backbeat, straight eighth-note bassline, and crisp chord stabs in G major.",
        assessment_purpose="Anchors preference for predictable, straight rhythmic pulse.",
        contrast_group="rhythmic_simple_vs_complex",
        contrast_pair_id="clip_a10",
        tempo_bpm=116.0,
        root_midi=55,
        scale_name="major",
        chord_degrees=((0, 2, 4), (4, 6, 1), (5, 0, 2), (3, 5, 0)),
        lead_style="clavinet_fm",
        pad_style="warm_sine_pad",
        bass_style="slap_fm",
        perc_style="straight_pop",
        relevant_dimensions=("rhythmic_complexity", "familiarity_preference", "energy"),
        energy_param=0.72,
        valence_param=0.78,
        acoustic_weight=0.64,
        vocal_weight=0.08,
        rhythm_complexity_param=0.08,
        melody_complexity_param=0.34,
        instrumentation_param=0.56,
        timbre_param=0.66,
        density_param=0.54,
        lyrical_param=0.08,
        familiarity_param=0.92,
        cultural_param=0.14,
        language_param=0.50,
        novelty_param=0.12,
        atmosphere_param=0.16,
    ),
    ClipSpec(
        asset_id="clip_a10",
        title="Polyrhythmic 7/8 Afro-Fusion",
        description="Interlocking 3-against-4 and 7/8 clave percussion transients with syncopated talking-drum bass.",
        assessment_purpose="Tests affinity for asymmetric meters, syncopation, and polyrhythmic groove.",
        contrast_group="rhythmic_simple_vs_complex",
        contrast_pair_id="clip_a09",
        tempo_bpm=116.0,
        root_midi=55,
        scale_name="mixolydian",
        chord_degrees=((0, 2, 4), (6, 1, 3), (3, 5, 0), (0, 2, 4)),
        lead_style="karplus_pluck",
        pad_style="none",
        bass_style="slap_fm",
        perc_style="afro_clave_7_8",
        relevant_dimensions=("rhythmic_complexity", "cultural_openness", "novelty_tolerance"),
        energy_param=0.76,
        valence_param=0.74,
        acoustic_weight=0.28,
        vocal_weight=0.07,
        rhythm_complexity_param=0.95,
        melody_complexity_param=0.62,
        instrumentation_param=0.70,
        timbre_param=0.62,
        density_param=0.62,
        lyrical_param=0.08,
        familiarity_param=0.24,
        cultural_param=0.84,
        language_param=0.50,
        novelty_param=0.76,
        atmosphere_param=0.20,
    ),
    # Pair 6: Simple vs Complex Melody (108 BPM)
    ClipSpec(
        asset_id="clip_a11",
        title="Minimalist Ostinato Pulse",
        description="Hypnotic two-note repeating marimba-like ostinato anchored over a steady warm minor drone.",
        assessment_purpose="Isolates preference for repetitive minimalist motifs vs intricate melodic solos.",
        contrast_group="melodic_simple_vs_complex",
        contrast_pair_id="clip_a12",
        tempo_bpm=108.0,
        root_midi=52,
        scale_name="pentatonic_minor",
        chord_degrees=((0, 2, 4), (0, 2, 4), (3, 0, 2), (0, 2, 4)),
        lead_style="fm_bell",
        pad_style="warm_sine_pad",
        bass_style="sub_sine",
        perc_style="brush_shaker",
        relevant_dimensions=("melodic_complexity", "production_density", "energy"),
        energy_param=0.44,
        valence_param=0.42,
        acoustic_weight=0.52,
        vocal_weight=0.05,
        rhythm_complexity_param=0.22,
        melody_complexity_param=0.08,
        instrumentation_param=0.24,
        timbre_param=0.48,
        density_param=0.30,
        lyrical_param=0.05,
        familiarity_param=0.64,
        cultural_param=0.26,
        language_param=0.50,
        novelty_param=0.32,
        atmosphere_param=0.52,
    ),
    ClipSpec(
        asset_id="clip_a12",
        title="Bebop Modal Improvisation",
        description="Agile wide-interval horn solo with chromatic triplet runs, walking upright bass, and jazz ride.",
        assessment_purpose="Measures appetite for virtuosic melodic complexity and modal harmonic movement.",
        contrast_group="melodic_simple_vs_complex",
        contrast_pair_id="clip_a11",
        tempo_bpm=108.0,
        root_midi=52,
        scale_name="bebop_dorian",
        chord_degrees=((0, 2, 4, 6), (3, 5, 0, 2), (4, 6, 1, 3), (1, 3, 5, 0)),
        lead_style="fm_horn",
        pad_style="none",
        bass_style="upright_pluck",
        perc_style="jazz_ride",
        relevant_dimensions=("melodic_complexity", "instrumentation", "rhythmic_complexity"),
        energy_param=0.62,
        valence_param=0.58,
        acoustic_weight=0.22,
        vocal_weight=0.05,
        rhythm_complexity_param=0.72,
        melody_complexity_param=0.95,
        instrumentation_param=0.78,
        timbre_param=0.64,
        density_param=0.58,
        lyrical_param=0.06,
        familiarity_param=0.38,
        cultural_param=0.46,
        language_param=0.50,
        novelty_param=0.68,
        atmosphere_param=0.26,
    ),
    # Pair 7: Warm Dark vs Bright Crisp Timbre (96 BPM)
    ClipSpec(
        asset_id="clip_a13",
        title="Subterranean Warm Sub-Drone",
        description="Deep low-pass filtered warm sine harmonies, enveloping sub-bass, and muted felt pulse.",
        assessment_purpose="Isolates preference for dark, warm, sub-heavy low-frequency timbres.",
        contrast_group="timbre_warm_dark_vs_bright",
        contrast_pair_id="clip_a14",
        tempo_bpm=96.0,
        root_midi=48,
        scale_name="natural_minor",
        chord_degrees=((0, 2, 4), (5, 0, 2), (3, 5, 0), (4, 6, 1)),
        lead_style="bowed_string",
        pad_style="warm_sine_pad",
        bass_style="sub_sine",
        perc_style="downtempo_halftime",
        relevant_dimensions=("timbre", "emotional_valence", "atmospheric_preference"),
        energy_param=0.40,
        valence_param=0.16,
        acoustic_weight=0.76,
        vocal_weight=0.06,
        rhythm_complexity_param=0.20,
        melody_complexity_param=0.18,
        instrumentation_param=0.40,
        timbre_param=0.06,
        density_param=0.54,
        lyrical_param=0.06,
        familiarity_param=0.50,
        cultural_param=0.20,
        language_param=0.50,
        novelty_param=0.42,
        atmosphere_param=0.74,
    ),
    ClipSpec(
        asset_id="clip_a14",
        title="Crystalline FM Bell Cascade",
        description="Sparkling high-harmonic FM metallic chimes, airy upper-register partials, and crisp transient ticks.",
        assessment_purpose="Isolates preference for bright, shimmering, high-spectral-centroid timbres.",
        contrast_group="timbre_warm_dark_vs_bright",
        contrast_pair_id="clip_a13",
        tempo_bpm=96.0,
        root_midi=60,
        scale_name="major",
        chord_degrees=((0, 2, 4, 6), (3, 5, 0, 2), (4, 6, 1, 3), (0, 2, 4, 6)),
        lead_style="fm_bell",
        pad_style="detuned_supersaw",
        bass_style="sub_sine",
        perc_style="brush_shaker",
        relevant_dimensions=("timbre", "emotional_valence", "atmospheric_preference"),
        energy_param=0.52,
        valence_param=0.76,
        acoustic_weight=0.84,
        vocal_weight=0.06,
        rhythm_complexity_param=0.34,
        melody_complexity_param=0.54,
        instrumentation_param=0.52,
        timbre_param=0.95,
        density_param=0.52,
        lyrical_param=0.06,
        familiarity_param=0.58,
        cultural_param=0.22,
        language_param=0.50,
        novelty_param=0.48,
        atmosphere_param=0.72,
    ),
    # Pair 8: Traditional vs Experimental Avant-Garde (112 BPM)
    ClipSpec(
        asset_id="clip_a15",
        title="Classic Baroque Plucked Etude",
        description="Predictable tonal I-IV-V-I baroque counterpoint played on bright harpsichord-like plucked strings.",
        assessment_purpose="Anchors traditional tonal order and high familiarity preference.",
        contrast_group="traditional_vs_experimental",
        contrast_pair_id="clip_a16",
        tempo_bpm=112.0,
        root_midi=62,
        scale_name="major",
        chord_degrees=((0, 2, 4), (3, 5, 0), (4, 6, 1), (0, 2, 4)),
        lead_style="karplus_pluck",
        pad_style="bowed_drone",
        bass_style="upright_pluck",
        perc_style="none",
        relevant_dimensions=("novelty_tolerance", "familiarity_preference", "acoustic_vs_electronic"),
        energy_param=0.54,
        valence_param=0.66,
        acoustic_weight=0.10,
        vocal_weight=0.04,
        rhythm_complexity_param=0.26,
        melody_complexity_param=0.64,
        instrumentation_param=0.48,
        timbre_param=0.64,
        density_param=0.44,
        lyrical_param=0.05,
        familiarity_param=0.95,
        cultural_param=0.18,
        language_param=0.50,
        novelty_param=0.05,
        atmosphere_param=0.26,
    ),
    ClipSpec(
        asset_id="clip_a16",
        title="Microtonal Glitch Avant-Garde",
        description="Bohlen-Pierce microtonal intervals, ring-modulated FM bursts, and stochastic metric stutters.",
        assessment_purpose="Directly probes tolerance for avant-garde dissonance, microtonality, and glitch aesthetics.",
        contrast_group="traditional_vs_experimental",
        contrast_pair_id="clip_a15",
        tempo_bpm=112.0,
        root_midi=56,
        scale_name="microtonal_bp",
        chord_degrees=((0, 2, 5), (1, 4, 6), (3, 6, 7), (2, 5, 7)),
        lead_style="microtonal_fm",
        pad_style="detuned_supersaw",
        bass_style="analog_acid",
        perc_style="glitch_stutter",
        relevant_dimensions=("novelty_tolerance", "familiarity_preference", "rhythmic_complexity"),
        energy_param=0.68,
        valence_param=0.34,
        acoustic_weight=0.92,
        vocal_weight=0.06,
        rhythm_complexity_param=0.88,
        melody_complexity_param=0.84,
        instrumentation_param=0.64,
        timbre_param=0.84,
        density_param=0.68,
        lyrical_param=0.06,
        familiarity_param=0.05,
        cultural_param=0.52,
        language_param=0.50,
        novelty_param=0.96,
        atmosphere_param=0.44,
    ),
    # Pair 9: Dry Punchy vs Lush Atmospheric (122 BPM)
    ClipSpec(
        asset_id="clip_a17",
        title="Dry Punchy Funk Pocket",
        description="Upfront slapped FM bass, tight gated snare, and dry staccato clavinet chords with minimal room tail.",
        assessment_purpose="Measures preference for dry, punchy, in-your-face rhythmic clarity.",
        contrast_group="atmospheric_vs_dry_punchy",
        contrast_pair_id="clip_a18",
        tempo_bpm=122.0,
        root_midi=52,
        scale_name="dorian",
        chord_degrees=((0, 2, 4, 6), (3, 5, 0, 2), (0, 2, 4, 6), (4, 6, 1, 3)),
        lead_style="clavinet_fm",
        pad_style="none",
        bass_style="slap_fm",
        perc_style="straight_pop",
        relevant_dimensions=("atmospheric_preference", "energy", "rhythmic_complexity"),
        energy_param=0.82,
        valence_param=0.72,
        acoustic_weight=0.58,
        vocal_weight=0.10,
        rhythm_complexity_param=0.58,
        melody_complexity_param=0.46,
        instrumentation_param=0.58,
        timbre_param=0.74,
        density_param=0.54,
        lyrical_param=0.10,
        familiarity_param=0.76,
        cultural_param=0.26,
        language_param=0.50,
        novelty_param=0.28,
        atmosphere_param=0.05,
    ),
    ClipSpec(
        asset_id="clip_a18",
        title="Cathedral Ambient Choir & Synth",
        description="Expansive multi-tap reverb wash, slow-blooming vocal choir formants, and distant pulsing sub-bass.",
        assessment_purpose="Measures affinity for lush, reverb-drenched atmospheric immersion.",
        contrast_group="atmospheric_vs_dry_punchy",
        contrast_pair_id="clip_a17",
        tempo_bpm=122.0,
        root_midi=52,
        scale_name="dorian",
        chord_degrees=((0, 2, 4, 6), (3, 5, 0, 2), (5, 0, 2, 4), (4, 6, 1, 3)),
        lead_style="vocal_formant",
        pad_style="choir_formant",
        bass_style="sub_sine",
        perc_style="downtempo_halftime",
        relevant_dimensions=("atmospheric_preference", "vocal_vs_instrumental", "production_density"),
        energy_param=0.36,
        valence_param=0.48,
        acoustic_weight=0.66,
        vocal_weight=0.78,
        rhythm_complexity_param=0.22,
        melody_complexity_param=0.40,
        instrumentation_param=0.68,
        timbre_param=0.44,
        density_param=0.72,
        lyrical_param=0.46,
        familiarity_param=0.52,
        cultural_param=0.34,
        language_param=0.50,
        novelty_param=0.48,
        atmosphere_param=0.96,
    ),
    # Pair 10: Global Raga vs Western Pop Anthem (118 BPM)
    ClipSpec(
        asset_id="clip_a19",
        title="Raga Bhairav & Tabla Pulse",
        description="Expressive pitch-bent raga melody over shimmering tanpura fifths and tuned tabla-style percussion.",
        assessment_purpose="Assesses openness to South Asian modal scales, microtonal slides, and non-Western rhythm.",
        contrast_group="global_scales_vs_western_pop",
        contrast_pair_id="clip_a20",
        tempo_bpm=118.0,
        root_midi=56,
        scale_name="raga_bhairav",
        chord_degrees=((0, 4, 7), (0, 4, 7), (3, 0, 4), (0, 4, 7)),
        lead_style="bowed_string",
        pad_style="tanpura_drone",
        bass_style="upright_pluck",
        perc_style="tabla_teental",
        relevant_dimensions=("cultural_openness", "familiarity_preference", "melodic_complexity"),
        energy_param=0.68,
        valence_param=0.60,
        acoustic_weight=0.10,
        vocal_weight=0.10,
        rhythm_complexity_param=0.78,
        melody_complexity_param=0.88,
        instrumentation_param=0.66,
        timbre_param=0.60,
        density_param=0.56,
        lyrical_param=0.14,
        familiarity_param=0.18,
        cultural_param=0.96,
        language_param=0.50,
        novelty_param=0.72,
        atmosphere_param=0.38,
    ),
    ClipSpec(
        asset_id="clip_a20",
        title="Mainstream Western Pop Anthem",
        description="Classic I-V-vi-IV diatonic progression with bright supersaw chords, catchy hook, and four-on-floor clap.",
        assessment_purpose="Anchors mainstream Western pop harmony and high familiarity preference.",
        contrast_group="global_scales_vs_western_pop",
        contrast_pair_id="clip_a19",
        tempo_bpm=118.0,
        root_midi=60,
        scale_name="major",
        chord_degrees=((0, 2, 4), (4, 6, 1), (5, 0, 2), (3, 5, 0)),
        lead_style="analog_saw",
        pad_style="detuned_supersaw",
        bass_style="analog_acid",
        perc_style="straight_pop",
        relevant_dimensions=("familiarity_preference", "cultural_openness", "emotional_valence"),
        energy_param=0.78,
        valence_param=0.88,
        acoustic_weight=0.88,
        vocal_weight=0.14,
        rhythm_complexity_param=0.16,
        melody_complexity_param=0.32,
        instrumentation_param=0.64,
        timbre_param=0.78,
        density_param=0.70,
        lyrical_param=0.20,
        familiarity_param=0.96,
        cultural_param=0.06,
        language_param=0.50,
        novelty_param=0.08,
        atmosphere_param=0.32,
    ),
    # Pair 11: Vocal Prosody / Afro-Clave vs Wordless Pentatonic Koto (Global contrast)
    ClipSpec(
        asset_id="clip_a21",
        title="Afro-Clave Vocal Chant Groove",
        description="Syllabic vocal-formant call-and-response phrases propelled by 3-2 clave percussion and warm bass.",
        assessment_purpose="Captures preference for rhythmic vocal prosody, global groove, and energetic call-response.",
        contrast_group="vocal_prosody_vs_wordless_global",
        contrast_pair_id="clip_a22",
        tempo_bpm=124.0,
        root_midi=57,
        scale_name="pentatonic_minor",
        chord_degrees=((0, 2, 4), (3, 0, 2), (4, 1, 3), (0, 2, 4)),
        lead_style="vocal_formant",
        pad_style="none",
        bass_style="slap_fm",
        perc_style="afro_clave_7_8",
        relevant_dimensions=("language_preference", "vocal_vs_instrumental", "cultural_openness"),
        energy_param=0.84,
        valence_param=0.76,
        acoustic_weight=0.24,
        vocal_weight=0.92,
        rhythm_complexity_param=0.84,
        melody_complexity_param=0.58,
        instrumentation_param=0.66,
        timbre_param=0.66,
        density_param=0.62,
        lyrical_param=0.88,
        familiarity_param=0.34,
        cultural_param=0.90,
        language_param=0.92,
        novelty_param=0.60,
        atmosphere_param=0.22,
    ),
    ClipSpec(
        asset_id="clip_a22",
        title="East Asian Pentatonic Koto Drift",
        description="Delicate Japanese Hirajoshi plucked koto phrases with airy bamboo-style harmonic flute, wordless.",
        assessment_purpose="Isolates tranquil global pentatonic instrumental appreciation without vocal prosody.",
        contrast_group="vocal_prosody_vs_wordless_global",
        contrast_pair_id="clip_a21",
        tempo_bpm=76.0,
        root_midi=57,
        scale_name="hirajoshi",
        chord_degrees=((0, 2, 4), (1, 3, 4), (2, 4, 0), (0, 2, 4)),
        lead_style="karplus_pluck",
        pad_style="bowed_drone",
        bass_style="none",
        perc_style="brush_shaker",
        relevant_dimensions=("cultural_openness", "vocal_vs_instrumental", "acoustic_vs_electronic"),
        energy_param=0.24,
        valence_param=0.44,
        acoustic_weight=0.08,
        vocal_weight=0.04,
        rhythm_complexity_param=0.36,
        melody_complexity_param=0.60,
        instrumentation_param=0.34,
        timbre_param=0.54,
        density_param=0.22,
        lyrical_param=0.06,
        familiarity_param=0.32,
        cultural_param=0.92,
        language_param=0.50,
        novelty_param=0.58,
        atmosphere_param=0.62,
    ),
    # Pair 12: Dark Doom Phrygian vs Sunlit Euphoric Samba
    ClipSpec(
        asset_id="clip_a23",
        title="Doom Cello & Industrial Sub",
        description="Heavy 70 BPM Phrygian bowed bass drone, brooding minor-second tension, and metallic industrial impact.",
        assessment_purpose="Probes affinity for dark emotional valence, tension, and heavy low-end weight.",
        contrast_group="valence_dark_vs_euphoric",
        contrast_pair_id="clip_a24",
        tempo_bpm=70.0,
        root_midi=42,
        scale_name="phrygian",
        chord_degrees=((0, 1, 4), (0, 1, 4), (3, 5, 0), (1, 4, 6)),
        lead_style="bowed_string",
        pad_style="bowed_drone",
        bass_style="doom_sub",
        perc_style="industrial_anvil",
        relevant_dimensions=("emotional_valence", "timbre", "tempo_preference"),
        energy_param=0.60,
        valence_param=0.06,
        acoustic_weight=0.54,
        vocal_weight=0.06,
        rhythm_complexity_param=0.32,
        melody_complexity_param=0.28,
        instrumentation_param=0.52,
        timbre_param=0.18,
        density_param=0.72,
        lyrical_param=0.06,
        familiarity_param=0.32,
        cultural_param=0.36,
        language_param=0.50,
        novelty_param=0.64,
        atmosphere_param=0.66,
    ),
    ClipSpec(
        asset_id="clip_a24",
        title="Sunlit Samba Brass & Marimba",
        description="Jubilant 136 BPM Bb major6/9 samba groove with bouncing surdo, agogo bells, and bright brass fanfare.",
        assessment_purpose="Probes affinity for euphoric major valence, fast kinetic rhythm, and dense festive ensemble.",
        contrast_group="valence_dark_vs_euphoric",
        contrast_pair_id="clip_a23",
        tempo_bpm=136.0,
        root_midi=58,
        scale_name="major",
        chord_degrees=((0, 2, 4, 5), (3, 5, 0, 2), (4, 6, 1, 3), (0, 2, 4, 5)),
        lead_style="fm_horn",
        pad_style="warm_sine_pad",
        bass_style="slap_fm",
        perc_style="samba_surdo",
        relevant_dimensions=("emotional_valence", "energy", "instrumentation"),
        energy_param=0.90,
        valence_param=0.96,
        acoustic_weight=0.30,
        vocal_weight=0.08,
        rhythm_complexity_param=0.74,
        melody_complexity_param=0.66,
        instrumentation_param=0.92,
        timbre_param=0.86,
        density_param=0.82,
        lyrical_param=0.08,
        familiarity_param=0.72,
        cultural_param=0.78,
        language_param=0.50,
        novelty_param=0.36,
        atmosphere_param=0.28,
    ),
)


# ── Pure-NumPy Musical DSP Engine ────────────────────────────────────────────

def _midi_to_hz(midi_note: float) -> float:
    return 440.0 * (2.0 ** ((midi_note - 69.0) / 12.0))


def _scale_degree_to_hz(root_midi: int, scale_name: str, degree: int, octave_offset: int = 0) -> float:
    intervals = SCALES[scale_name]
    n = len(intervals)
    oct_shift, idx = divmod(degree, n)
    semitones = intervals[idx] + 12.0 * (oct_shift + octave_offset)
    return _midi_to_hz(root_midi + semitones)


def _adsr_envelope(n_samples: int, sr: int, attack_s: float, decay_s: float, sustain: float, release_s: float) -> np.ndarray:
    if n_samples <= 0:
        return np.zeros(0, dtype=np.float64)
    a_n = max(1, min(n_samples, int(attack_s * sr)))
    d_n = max(0, min(n_samples - a_n, int(decay_s * sr)))
    r_n = max(1, min(n_samples - a_n - d_n, int(release_s * sr)))
    s_n = max(0, n_samples - a_n - d_n - r_n)

    parts = [np.linspace(0.0, 1.0, a_n, endpoint=False)]
    if d_n > 0:
        parts.append(np.linspace(1.0, sustain, d_n, endpoint=False))
    if s_n > 0:
        parts.append(np.full(s_n, sustain, dtype=np.float64))
    if r_n > 0:
        parts.append(np.linspace(sustain, 0.0, r_n, endpoint=True))
    env = np.concatenate(parts)
    if len(env) < n_samples:
        env = np.pad(env, (0, n_samples - len(env)))
    return env[:n_samples]


def _mix_into(buf: np.ndarray, note: np.ndarray, start_idx: int, gain: float = 1.0) -> None:
    if start_idx >= len(buf) or len(note) == 0:
        return
    if start_idx < 0:
        note = note[-start_idx:]
        start_idx = 0
    end_idx = min(len(buf), start_idx + len(note))
    count = end_idx - start_idx
    if count > 0:
        buf[start_idx:end_idx] += gain * note[:count]


def _spectral_tilt_filter(signal: np.ndarray, sr: int, cutoff_hz: float, slope: float = 1.5) -> np.ndarray:
    """Zero-phase FFT low-pass filter for precise timbral brightness control."""
    n = len(signal)
    if n == 0:
        return signal
    spec = np.fft.rfft(signal)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    cutoff = max(250.0, min(sr * 0.48, cutoff_hz))
    response = 1.0 / (1.0 + (freqs / cutoff) ** (2.0 * slope))
    return np.fft.irfft(spec * response, n=n)


def _synth_karplus_strong(
    freq_hz: float,
    duration_s: float,
    sr: int,
    rng: np.random.Generator,
    brightness: float = 0.5,
    damping: float = 0.995,
) -> np.ndarray:
    """Period-vectorized Karplus-Strong plucked acoustic string synthesis."""
    n_samples = max(16, int(duration_s * sr))
    period = max(2, int(round(sr / max(30.0, freq_hz))))
    # Blend warm sine attack + filtered noise burst for organic pluck
    noise = rng.standard_normal(period)
    t_p = np.arange(period, dtype=np.float64) / period
    exciter = (1.0 - 0.35 * (1.0 - brightness)) * noise + 0.35 * np.sin(2.0 * np.pi * t_p)
    # Pre-smooth exciter inversely with brightness
    if brightness < 0.85:
        alpha = 0.15 + 0.65 * (1.0 - brightness)
        exciter = (1.0 - alpha) * exciter + alpha * np.roll(exciter, 1)

    n_periods = int(math.ceil(n_samples / period))
    blocks = []
    cur = exciter.copy()
    lp_mix = 0.25 + 0.45 * (1.0 - brightness)
    decay = damping - 0.004 * (1.0 - brightness)
    for _ in range(n_periods):
        blocks.append(cur)
        cur = decay * ((1.0 - lp_mix) * cur + lp_mix * np.roll(cur, 1))
    out = np.concatenate(blocks)[:n_samples]
    env = _adsr_envelope(n_samples, sr, 0.003, 0.05, 0.85, min(0.12, duration_s * 0.25))
    return out * env


def _synth_bowed_voice(
    freq_hz: float,
    duration_s: float,
    sr: int,
    rng: np.random.Generator,
    brightness: float = 0.45,
    slide_from_hz: Optional[float] = None,
) -> np.ndarray:
    """Expressive bowed string / reed harmonic voice with vibrato and optional pitch glide."""
    n_samples = max(16, int(duration_s * sr))
    t = np.arange(n_samples, dtype=np.float64) / sr
    if slide_from_hz is not None:
        glide = np.exp(-t / 0.085)
        f_inst = freq_hz + (slide_from_hz - freq_hz) * glide
    else:
        f_inst = np.full(n_samples, freq_hz, dtype=np.float64)
    vib_depth = 0.006 * np.clip((t - 0.10) / 0.18, 0.0, 1.0)
    f_inst = f_inst * (1.0 + vib_depth * np.sin(2.0 * np.pi * 5.2 * t))
    phase = 2.0 * np.pi * np.cumsum(f_inst) / sr

    out = np.zeros(n_samples, dtype=np.float64)
    max_harm = int(min(18, (sr * 0.42) / max(40.0, freq_hz)))
    rolloff = 1.65 - 0.65 * brightness
    for k in range(1, max_harm + 1):
        amp = (1.0 / (k ** rolloff)) * (1.0 if k % 2 == 1 else 0.72)
        out += amp * np.sin(k * phase)
    # Subtle bow rosin noise
    rosin = _spectral_tilt_filter(rng.standard_normal(n_samples), sr, 1800.0 + 2200.0 * brightness)
    out += 0.035 * rosin
    env = _adsr_envelope(n_samples, sr, min(0.11, duration_s * 0.28), 0.12, 0.80, min(0.15, duration_s * 0.25))
    return out * env


def _synth_vocal_formant(
    freq_hz: float,
    duration_s: float,
    sr: int,
    rng: np.random.Generator,
    vowel_pair: Tuple[str, str] = ("a", "o"),
    brightness: float = 0.5,
) -> np.ndarray:
    """Glottal-harmonic vocal formant synthesizer with smooth vowel transition & natural vibrato."""
    n_samples = max(16, int(duration_s * sr))
    t = np.arange(n_samples, dtype=np.float64) / sr
    vib_onset = np.clip((t - 0.11) / 0.18, 0.0, 1.0)
    f0 = freq_hz * (1.0 + 0.009 * vib_onset * np.sin(2.0 * np.pi * 5.5 * t))
    phase = 2.0 * np.pi * np.cumsum(f0) / sr

    morph = np.clip(t / max(0.05, duration_s), 0.0, 1.0)
    v1 = VOWEL_FORMANTS[vowel_pair[0]]
    v2 = VOWEL_FORMANTS[vowel_pair[1]]

    out = np.zeros(n_samples, dtype=np.float64)
    max_harm = int(min(26, (sr * 0.45) / max(60.0, freq_hz)))
    for k in range(1, max_harm + 1):
        fk = k * f0
        formant_gain = np.zeros(n_samples, dtype=np.float64)
        for idx in range(3):
            fc1, bw1, g1 = v1[idx]
            fc2, bw2, g2 = v2[idx]
            fc = fc1 * (1.0 - morph) + fc2 * morph
            bw = bw1 * (1.0 - morph) + bw2 * morph
            g = g1 * (1.0 - morph) + g2 * morph
            formant_gain += g * np.exp(-0.5 * ((fk - fc) / bw) ** 2)
        glottal = 1.0 / (k ** (1.05 - 0.25 * brightness))
        out += glottal * formant_gain * np.sin(k * phase)

    # Gentle vocal breath onset
    breath = _spectral_tilt_filter(rng.standard_normal(n_samples), sr, 2600.0)
    breath_env = _adsr_envelope(n_samples, sr, 0.02, 0.08, 0.15, 0.08)
    out += 0.04 * breath * breath_env

    env = _adsr_envelope(n_samples, sr, 0.045, 0.08, 0.85, min(0.14, duration_s * 0.24))
    return out * env


def _synth_analog_saw(
    freq_hz: float,
    duration_s: float,
    sr: int,
    brightness: float = 0.6,
    detune_cents: float = 10.0,
    attack_s: float = 0.02,
) -> np.ndarray:
    """Band-limited detuned analog supersaw oscillator with harmonic brightness shaping."""
    n_samples = max(16, int(duration_s * sr))
    t = np.arange(n_samples, dtype=np.float64) / sr
    out = np.zeros(n_samples, dtype=np.float64)
    detune_ratios = (1.0, 2.0 ** (detune_cents / 1200.0), 2.0 ** (-detune_cents / 1200.0))
    for ratio in detune_ratios:
        f = freq_hz * ratio
        max_harm = int(min(18, (sr * 0.45) / max(40.0, f)))
        rolloff = 1.45 - 0.60 * brightness
        for k in range(1, max_harm + 1):
            out += (1.0 / (k ** rolloff)) * np.sin(2.0 * np.pi * k * f * t)
    out /= len(detune_ratios)
    env = _adsr_envelope(n_samples, sr, attack_s, 0.10, 0.78, min(0.15, duration_s * 0.25))
    return out * env


def _synth_fm_voice(
    freq_hz: float,
    duration_s: float,
    sr: int,
    mod_ratio: float = 2.0,
    mod_index: float = 2.4,
    decay_s: float = 0.35,
    attack_s: float = 0.006,
    ring_mod_hz: float = 0.0,
) -> np.ndarray:
    """Expressive FM synthesizer for crystalline bells, clavinet, brass horns, and glitch tones."""
    n_samples = max(16, int(duration_s * sr))
    t = np.arange(n_samples, dtype=np.float64) / sr
    index_env = mod_index * np.exp(-t / max(0.03, decay_s))
    modulator = index_env * np.sin(2.0 * np.pi * (freq_hz * mod_ratio) * t)
    carrier = np.sin(2.0 * np.pi * freq_hz * t + modulator)
    if ring_mod_hz > 0.0:
        carrier = 0.6 * carrier + 0.4 * carrier * np.sin(2.0 * np.pi * ring_mod_hz * t)
    env = _adsr_envelope(n_samples, sr, attack_s, min(decay_s, duration_s * 0.5), 0.45, min(0.16, duration_s * 0.3))
    return carrier * env


def _synth_bass_note(freq_hz: float, duration_s: float, sr: int, style: str, brightness: float) -> np.ndarray:
    n_samples = max(16, int(duration_s * sr))
    t = np.arange(n_samples, dtype=np.float64) / sr
    if style == "sub_sine":
        sig = np.sin(2.0 * np.pi * freq_hz * t) + 0.22 * np.sin(4.0 * np.pi * freq_hz * t)
        env = _adsr_envelope(n_samples, sr, 0.025, 0.12, 0.85, min(0.12, duration_s * 0.25))
        return sig * env
    if style == "doom_sub":
        sig = (
            np.sin(2.0 * np.pi * freq_hz * t)
            + 0.45 * np.sin(4.0 * np.pi * freq_hz * t)
            + 0.25 * np.sin(6.0 * np.pi * freq_hz * t)
        )
        sig = np.tanh(1.5 * sig)
        env = _adsr_envelope(n_samples, sr, 0.04, 0.15, 0.88, min(0.18, duration_s * 0.3))
        return sig * env
    if style == "analog_acid":
        sweep = 2.6 * np.exp(-t / 0.14) + 0.6
        mod = sweep * np.sin(2.0 * np.pi * freq_hz * t)
        sig = np.sin(2.0 * np.pi * freq_hz * t + mod) + 0.35 * np.sin(2.0 * np.pi * freq_hz * t)
        env = _adsr_envelope(n_samples, sr, 0.005, 0.12, 0.55, 0.06)
        return sig * env
    if style == "slap_fm":
        return _synth_fm_voice(freq_hz, duration_s, sr, mod_ratio=2.0, mod_index=2.8 + 1.4 * brightness, decay_s=0.14, attack_s=0.004)
    # upright_pluck
    sig = np.sin(2.0 * np.pi * freq_hz * t) + 0.38 * np.exp(-t / 0.12) * np.sin(4.0 * np.pi * freq_hz * t)
    env = _adsr_envelope(n_samples, sr, 0.008, 0.18, 0.45, min(0.14, duration_s * 0.3))
    return sig * env


def _synth_drum_hit(kind: str, sr: int, rng: np.random.Generator, brightness: float = 0.5) -> np.ndarray:
    """Synthesize punchy drum/percussion transients."""
    if kind in ("kick", "surdo"):
        dur = 0.28 if kind == "kick" else 0.36
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        f_start = 155.0 if kind == "kick" else 115.0
        f_end = 46.0 if kind == "kick" else 42.0
        freq = f_end + (f_start - f_end) * np.exp(-t / 0.028)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        body = np.sin(phase) * np.exp(-t / (0.11 if kind == "kick" else 0.18))
        click = 0.30 * np.sin(2.0 * np.pi * 1200.0 * t) * np.exp(-t / 0.006)
        return body + click

    if kind in ("snare", "clap"):
        n = int(0.19 * sr)
        t = np.arange(n, dtype=np.float64) / sr
        tone = 0.45 * np.sin(2.0 * np.pi * 185.0 * t) * np.exp(-t / 0.045)
        noise = _spectral_tilt_filter(rng.standard_normal(n), sr, 3500.0 + 3000.0 * brightness)
        decay = 0.065 if kind == "snare" else 0.095
        return tone + 0.65 * noise * np.exp(-t / decay)

    if kind in ("hat", "shaker", "ride"):
        dur = 0.08 if kind == "hat" else (0.11 if kind == "shaker" else 0.24)
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        noise = rng.standard_normal(n)
        # High-pass emphasize crispness
        hp = noise - _spectral_tilt_filter(noise, sr, 2400.0)
        decay = 0.022 if kind == "hat" else (0.042 if kind == "shaker" else 0.085)
        if kind == "ride":
            metallic = 0.35 * np.sin(2.0 * np.pi * 3120.0 * t) + 0.25 * np.sin(2.0 * np.pi * 4680.0 * t)
            return (0.65 * hp + metallic) * np.exp(-t / decay)
        return hp * np.exp(-t / decay)

    if kind in ("clave", "agogo", "rim"):
        n = int(0.11 * sr)
        t = np.arange(n, dtype=np.float64) / sr
        f1 = 1650.0 if kind == "clave" else (1180.0 if kind == "agogo" else 920.0)
        sig = np.sin(2.0 * np.pi * f1 * t) + 0.4 * np.sin(2.0 * np.pi * f1 * 1.58 * t)
        return sig * np.exp(-t / 0.024)

    if kind == "tabla":
        n = int(0.24 * sr)
        t = np.arange(n, dtype=np.float64) / sr
        freq = 125.0 + 135.0 * np.exp(-t / 0.035)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        sig = np.sin(phase) + 0.35 * np.sin(1.59 * phase) + 0.20 * np.sin(2.14 * phase)
        return sig * np.exp(-t / 0.095)

    # industrial_anvil or glitch_burst
    n = int(0.32 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    if kind == "anvil":
        sig = (
            np.sin(2.0 * np.pi * 240.0 * t)
            + 0.6 * np.sin(2.0 * np.pi * 615.0 * t)
            + 0.45 * np.sin(2.0 * np.pi * 1190.0 * t)
        )
        return np.tanh(1.4 * sig) * np.exp(-t / 0.14)
    # glitch
    noise = rng.standard_normal(n)
    burst = np.sin(2.0 * np.pi * rng.uniform(420.0, 2900.0) * t + 3.0 * np.sin(2.0 * np.pi * 180.0 * t))
    return (0.5 * noise + 0.5 * burst) * np.exp(-t / 0.032)


def _apply_reverb(signal: np.ndarray, sr: int, wet: float, decay_s: float, rng: np.random.Generator) -> np.ndarray:
    """FFT-convolved velvet-noise algorithmic reverb for dry-to-cathedral space control."""
    if wet <= 0.01 or decay_s <= 0.05:
        return signal
    ir_len = min(int(decay_s * sr * 1.4), sr * 3)
    if ir_len < 64:
        return signal
    t = np.arange(ir_len, dtype=np.float64) / sr
    # Early reflections + diffuse exponential tail
    ir = rng.standard_normal(ir_len) * np.exp(-t / max(0.05, decay_s * 0.42))
    ir[0] = 0.0
    for tap_ms, tap_gain in ((14.0, 0.45), (29.0, 0.32), (47.0, 0.24), (73.0, 0.18)):
        idx = int(tap_ms * sr / 1000.0)
        if idx < ir_len:
            ir[idx] += tap_gain
    ir = _spectral_tilt_filter(ir, sr, 4200.0)
    ir_norm = np.sqrt(np.sum(ir ** 2))
    if ir_norm > 1e-9:
        ir /= ir_norm
    n_fft = 1 << int(math.ceil(math.log2(len(signal) + ir_len)))
    wet_sig = np.fft.irfft(np.fft.rfft(signal, n_fft) * np.fft.rfft(ir, n_fft), n=n_fft)[: len(signal)]
    return (1.0 - 0.5 * wet) * signal + wet * wet_sig


# ── Rhythm & Arrangement Renderer ────────────────────────────────────────────

def _percussion_events(spec: ClipSpec, rng: np.random.Generator) -> List[Tuple[int, str, float]]:
    """Generate (sample_index, drum_kind, gain) events across the 10-second timeline."""
    style = spec.perc_style
    if style == "none":
        return []

    beat_s = 60.0 / spec.tempo_bpm
    step_s = beat_s / 4.0  # 16th-note grid
    total_steps = int(DURATION_SEC / step_s)
    events: List[Tuple[int, str, float]] = []

    for step in range(total_steps):
        idx = int(round(step * step_s * SAMPLE_RATE))
        if idx >= NUM_SAMPLES:
            break
        pos16 = step % 16

        if style == "straight_pop":
            if pos16 in (0, 8):
                events.append((idx, "kick", 0.90))
            if pos16 in (4, 12):
                events.append((idx, "snare", 0.72))
            if step % 2 == 0:
                events.append((idx, "hat", 0.34))
        elif style == "brush_shaker":
            if pos16 in (0, 10):
                events.append((idx, "kick", 0.35))
            if pos16 in (2, 6, 10, 14):
                events.append((idx, "shaker", 0.28))
        elif style == "downtempo_halftime":
            if pos16 in (0, 10):
                events.append((idx, "kick", 0.78))
            if pos16 == 8:
                events.append((idx, "rim", 0.52))
            if pos16 in (4, 12, 14):
                events.append((idx, "shaker", 0.26))
        elif style == "acid_four_floor":
            if pos16 % 4 == 0:
                events.append((idx, "kick", 1.00))
            if pos16 in (4, 12):
                events.append((idx, "clap", 0.72))
            if pos16 % 4 == 2:
                events.append((idx, "hat", 0.56))
            elif step % 2 == 1:
                events.append((idx, "hat", 0.24))
        elif style == "afro_clave_7_8":
            pos14 = step % 14  # 7/8 asymmetric groove
            if pos14 in (0, 6, 10):
                events.append((idx, "kick", 0.80))
            if pos14 in (0, 3, 6, 8, 12):
                events.append((idx, "clave", 0.65))
            if pos14 in (2, 5, 9, 13):
                events.append((idx, "tabla", 0.55))
            events.append((idx, "shaker", 0.22))
        elif style == "samba_surdo":
            if pos16 in (0, 8):
                events.append((idx, "surdo", 0.88))
            if pos16 in (3, 6, 10, 12, 15):
                events.append((idx, "agogo", 0.55))
            if step % 2 == 0:
                events.append((idx, "shaker", 0.36))
        elif style == "tabla_teental":
            if pos16 in (0, 4, 8, 12):
                events.append((idx, "tabla", 0.74 if pos16 == 0 else 0.56))
            if pos16 in (3, 7, 11, 14):
                events.append((idx, "clave", 0.32))
        elif style == "industrial_anvil":
            if pos16 == 0:
                events.append((idx, "kick", 0.92))
            if pos16 == 8:
                events.append((idx, "anvil", 0.75))
        elif style == "jazz_ride":
            if pos16 in (0, 4, 7, 8, 12, 15):
                events.append((idx, "ride", 0.45 if pos16 % 4 == 0 else 0.32))
            if pos16 in (4, 12):
                events.append((idx, "snare", 0.30))
        elif style == "glitch_stutter":
            if rng.random() < 0.34:
                kind = rng.choice(["glitch", "clave", "kick"])
                events.append((idx, kind, float(rng.uniform(0.35, 0.85))))

    return events


def synthesize_clip(spec: ClipSpec) -> Tuple[np.ndarray, dict]:
    """
    Synthesize 10.0s @ 22050 Hz polyphonic audio for a ClipSpec and master to
    -16.0 dBFS RMS with <= -1.0 dBFS peak and smooth raised-cosine fades.
    Returns (int16_samples, dsp_telemetry).
    """
    seed_val = int(hashlib.sha256(spec.asset_id.encode("utf-8")).hexdigest()[:12], 16)
    rng = np.random.default_rng(seed_val)

    mix = np.zeros(NUM_SAMPLES, dtype=np.float64)
    beat_s = 60.0 / spec.tempo_bpm
    bar_s = beat_s * 4.0
    n_bars = int(math.ceil(DURATION_SEC / bar_s))
    n_chords = len(spec.chord_degrees)

    # 1. Harmonic Pad / Drone / Chord Bed
    if spec.pad_style != "none":
        pad_buf = np.zeros(NUM_SAMPLES, dtype=np.float64)
        for bar in range(n_bars):
            start_s = bar * bar_s
            start_idx = int(round(start_s * SAMPLE_RATE))
            chord = spec.chord_degrees[bar % n_chords]
            chord_dur = min(bar_s * 1.05, DURATION_SEC - start_s + 0.15)
            if chord_dur <= 0.05:
                continue
            for deg in chord:
                hz = _scale_degree_to_hz(spec.root_midi, spec.scale_name, deg, octave_offset=0)
                if spec.pad_style == "warm_sine_pad":
                    voice = _synth_analog_saw(hz, chord_dur, SAMPLE_RATE, brightness=0.18 + 0.25 * spec.timbre_param, detune_cents=5.0, attack_s=0.16)
                elif spec.pad_style == "detuned_supersaw":
                    voice = _synth_analog_saw(hz, chord_dur, SAMPLE_RATE, brightness=0.50 + 0.45 * spec.timbre_param, detune_cents=14.0, attack_s=0.06)
                elif spec.pad_style == "tanpura_drone":
                    voice = _synth_bowed_voice(hz, chord_dur, SAMPLE_RATE, rng, brightness=0.55)
                elif spec.pad_style == "choir_formant":
                    vowel = ("o", "a") if bar % 2 == 0 else ("u", "e")
                    voice = _synth_vocal_formant(hz, chord_dur, SAMPLE_RATE, rng, vowel_pair=vowel, brightness=0.45)
                else:  # bowed_drone
                    voice = _synth_bowed_voice(hz, chord_dur, SAMPLE_RATE, rng, brightness=0.25 + 0.40 * spec.timbre_param)
                _mix_into(pad_buf, voice, start_idx, gain=0.26 / max(1, len(chord) ** 0.5))
        pad_gain = 0.35 + 0.55 * spec.density_param
        mix += pad_gain * pad_buf

    # 2. Bassline Layer
    if spec.bass_style != "none":
        bass_buf = np.zeros(NUM_SAMPLES, dtype=np.float64)
        sub_div = 2 if spec.rhythm_complexity_param < 0.55 else 4
        if spec.tempo_bpm >= 140.0:
            sub_div = 4
        step_s = beat_s / sub_div
        total_steps = int(DURATION_SEC / step_s)
        for step in range(total_steps):
            t_s = step * step_s
            bar_idx = int(t_s / bar_s)
            chord = spec.chord_degrees[bar_idx % n_chords]
            if spec.bass_style in ("sub_sine", "doom_sub") and step % (sub_div * 2) != 0:
                continue
            if spec.rhythm_complexity_param > 0.70 and rng.random() < 0.25:
                continue
            deg = chord[0] if step % 4 == 0 else chord[step % len(chord)]
            hz = _scale_degree_to_hz(spec.root_midi - 12, spec.scale_name, deg, octave_offset=0)
            dur = step_s * (1.8 if spec.bass_style in ("sub_sine", "doom_sub") else 0.90)
            note = _synth_bass_note(hz, dur, SAMPLE_RATE, spec.bass_style, spec.timbre_param)
            _mix_into(bass_buf, note, int(round(t_s * SAMPLE_RATE)), gain=0.50)
        mix += (0.55 + 0.35 * spec.energy_param) * bass_buf

    # 3. Lead / Melodic / Vocal-Formant Layer
    if spec.lead_style != "none":
        lead_buf = np.zeros(NUM_SAMPLES, dtype=np.float64)
        scale_len = len(SCALES[spec.scale_name])
        notes_per_beat = 1 if spec.melody_complexity_param < 0.30 else (2 if spec.melody_complexity_param < 0.75 else 3)
        note_step_s = beat_s / notes_per_beat
        total_notes = int(DURATION_SEC / note_step_s)
        vowels = (("a", "e"), ("o", "a"), ("i", "e"), ("u", "o"))
        prev_hz: Optional[float] = None

        for idx_n in range(total_notes):
            t_s = idx_n * note_step_s
            if spec.lead_style == "vocal_formant" and idx_n % (notes_per_beat * 4) == (notes_per_beat * 4 - 1):
                # Natural breath pause at phrase boundaries
                continue
            if spec.melody_complexity_param < 0.15:
                deg = 0 if idx_n % 2 == 0 else 2
            elif spec.melody_complexity_param > 0.80:
                deg = int(rng.integers(0, scale_len * 2))
            else:
                bar_idx = int(t_s / bar_s)
                chord = spec.chord_degrees[bar_idx % n_chords]
                deg = chord[idx_n % len(chord)] + (scale_len if idx_n % 5 == 0 else 0)

            hz = _scale_degree_to_hz(spec.root_midi + 12, spec.scale_name, deg)
            dur = note_step_s * (0.95 if spec.lead_style in ("vocal_formant", "bowed_string") else 0.82)
            if spec.lead_style == "karplus_pluck":
                voice = _synth_karplus_strong(hz, max(0.35, dur * 1.4), SAMPLE_RATE, rng, brightness=spec.timbre_param)
            elif spec.lead_style == "bowed_string":
                slide = prev_hz if (spec.cultural_param > 0.75 and prev_hz is not None and idx_n % 3 == 1) else None
                voice = _synth_bowed_voice(hz, dur, SAMPLE_RATE, rng, brightness=spec.timbre_param, slide_from_hz=slide)
            elif spec.lead_style == "vocal_formant":
                vp = vowels[idx_n % len(vowels)]
                voice = _synth_vocal_formant(hz * 0.5, dur * 1.1, SAMPLE_RATE, rng, vowel_pair=vp, brightness=spec.timbre_param)
            elif spec.lead_style == "analog_saw":
                voice = _synth_analog_saw(hz, dur, SAMPLE_RATE, brightness=spec.timbre_param, detune_cents=8.0, attack_s=0.012)
            elif spec.lead_style == "fm_bell":
                voice = _synth_fm_voice(hz, max(0.45, dur * 1.3), SAMPLE_RATE, mod_ratio=3.5, mod_index=2.2 + 2.0 * spec.timbre_param, decay_s=0.42)
            elif spec.lead_style == "fm_horn":
                voice = _synth_fm_voice(hz, dur, SAMPLE_RATE, mod_ratio=1.0, mod_index=2.6 + 1.8 * spec.timbre_param, decay_s=0.22, attack_s=0.025)
            elif spec.lead_style == "clavinet_fm":
                voice = _synth_fm_voice(hz, dur * 0.65, SAMPLE_RATE, mod_ratio=2.0, mod_index=3.4, decay_s=0.10, attack_s=0.003)
            else:  # microtonal_fm
                ring_hz = float(rng.uniform(45.0, 260.0)) if spec.novelty_param > 0.7 else 0.0
                voice = _synth_fm_voice(hz, dur * 0.9, SAMPLE_RATE, mod_ratio=2.41, mod_index=3.6, decay_s=0.18, ring_mod_hz=ring_hz)

            _mix_into(lead_buf, voice, int(round(t_s * SAMPLE_RATE)), gain=0.48)
            prev_hz = hz

        mix += (0.65 + 0.35 * spec.instrumentation_param) * lead_buf

    # 4. Percussion Layer
    perc_buf = np.zeros(NUM_SAMPLES, dtype=np.float64)
    for idx, kind, gain in _percussion_events(spec, rng):
        hit = _synth_drum_hit(kind, SAMPLE_RATE, rng, brightness=spec.timbre_param)
        _mix_into(perc_buf, hit, idx, gain=gain)
    mix += (0.45 + 0.55 * spec.energy_param) * perc_buf

    # 5. Global Timbral Tilt & Atmospheric Reverb
    cutoff_hz = 750.0 + 8800.0 * (spec.timbre_param ** 1.35)
    mix = _spectral_tilt_filter(mix, SAMPLE_RATE, cutoff_hz=cutoff_hz, slope=1.2)
    reverb_wet = 0.02 + 0.64 * spec.atmosphere_param
    reverb_decay = 0.12 + 2.55 * spec.atmosphere_param
    mix = _apply_reverb(mix, SAMPLE_RATE, wet=reverb_wet, decay_s=reverb_decay, rng=rng)

    # 6. DC removal + Smooth 50ms Fade-In / 150ms Fade-Out
    mix = mix - np.mean(mix)
    fade_in_n = int(round((FADE_IN_MS / 1000.0) * SAMPLE_RATE))
    fade_out_n = int(round((FADE_OUT_MS / 1000.0) * SAMPLE_RATE))
    mix[:fade_in_n] *= 0.5 * (1.0 - np.cos(np.pi * np.arange(fade_in_n) / fade_in_n))
    mix[-fade_out_n:] *= 0.5 * (1.0 + np.cos(np.pi * np.arange(fade_out_n) / fade_out_n))

    # 7. Iterative Soft-Knee Peak Limiter + Exact -16.0 dBFS RMS Normalization
    target_rms = 10.0 ** (TARGET_RMS_DBFS / 20.0)
    max_peak = 10.0 ** (MAX_PEAK_DBFS / 20.0)
    knee = max_peak * 0.78

    for _ in range(6):
        cur_rms = float(np.sqrt(np.mean(mix ** 2)))
        if cur_rms < 1e-12:
            raise ValueError(f"Synthesized clip {spec.asset_id} produced digital silence")
        mix = mix * (target_rms / cur_rms)
        peak = float(np.max(np.abs(mix)))
        if peak <= max_peak:
            break
        # Transparent soft-knee limiting above knee threshold to cap peaks <= max_peak
        over = np.abs(mix) > knee
        if np.any(over):
            sign = np.sign(mix[over])
            excess = (np.abs(mix[over]) - knee) / max(1e-9, (max_peak - knee))
            mix[over] = sign * (knee + (max_peak - knee) * np.tanh(excess))

    # Final exact RMS scale check; clamp strictly within int16 safe peak range
    cur_rms = float(np.sqrt(np.mean(mix ** 2)))
    mix = mix * (target_rms / cur_rms)
    peak = float(np.max(np.abs(mix)))
    if peak > max_peak:
        # Gently compress excess peaks once more while preserving -16.0 dBFS RMS
        mix = max_peak * np.tanh(mix / max_peak)
        mix = mix * (target_rms / float(np.sqrt(np.mean(mix ** 2))))
        if float(np.max(np.abs(mix))) > max_peak:
            mix = np.clip(mix, -max_peak, max_peak)

    pcm_int16 = np.round(mix * 32767.0).astype(np.int16)

    # Compute telemetry directly from quantized PCM signal
    pcm_norm = pcm_int16.astype(np.float64) / 32768.0
    measured_rms_db = 20.0 * math.log10(float(np.sqrt(np.mean(pcm_norm ** 2))))
    measured_peak_db = 20.0 * math.log10(float(np.max(np.abs(pcm_norm))))
    telemetry = _compute_dsp_telemetry(pcm_norm, SAMPLE_RATE, measured_rms_db, measured_peak_db)
    return pcm_int16, telemetry


def _compute_dsp_telemetry(pcm_norm: np.ndarray, sr: int, rms_db: float, peak_db: float) -> dict:
    spec_mag = np.abs(np.fft.rfft(pcm_norm))
    freqs = np.fft.rfftfreq(len(pcm_norm), 1.0 / sr)
    mag_sum = float(np.sum(spec_mag)) + 1e-12
    centroid_hz = float(np.sum(freqs * spec_mag) / mag_sum)

    frame_len = int(0.1 * sr)  # 100ms frames
    n_frames = len(pcm_norm) // frame_len
    frames = pcm_norm[: n_frames * frame_len].reshape(n_frames, frame_len)
    frame_rms = np.sqrt(np.mean(frames ** 2, axis=1)) + 1e-9
    frame_rms_db = 20.0 * np.log10(frame_rms)
    frame_rms_std_db = float(np.std(frame_rms_db))
    zcr = float(np.mean(np.abs(np.diff(np.signbit(pcm_norm)))))

    return {
        "integrated_dbfs": round(rms_db, 3),
        "peak_dbfs": round(peak_db, 3),
        "crest_factor_db": round(peak_db - rms_db, 3),
        "spectral_centroid_hz": round(centroid_hz, 1),
        "frame_rms_std_db": round(frame_rms_std_db, 3),
        "zero_crossing_rate": round(zcr, 5),
    }


def _write_wav_and_hash(wav_path: Path, pcm_int16: np.ndarray) -> str:
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH_BYTES)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_int16.tobytes())
    return hashlib.sha256(wav_path.read_bytes()).hexdigest()


def generate_assessment_audio_and_catalog(
    audio_dir: Optional[Path] = None,
    catalog_path: Optional[Path] = None,
) -> dict:
    """Generate all 24 WAV assessment stems and write versioned assessment_catalog.json."""
    target_audio_dir = Path(audio_dir) if audio_dir else AUDIO_DIR
    target_catalog_path = Path(catalog_path) if catalog_path else CATALOG_PATH
    target_audio_dir.mkdir(parents=True, exist_ok=True)

    clips_meta: List[dict] = []
    contrast_groups_seen: List[str] = []

    for spec in CLIP_SPECS:
        filename = f"{spec.asset_id}.wav"
        wav_path = target_audio_dir / filename
        pcm_int16, telemetry = synthesize_clip(spec)
        sha256 = _write_wav_and_hash(wav_path, pcm_int16)

        if spec.contrast_group not in contrast_groups_seen:
            contrast_groups_seen.append(spec.contrast_group)

        clips_meta.append(
            {
                "asset_id": spec.asset_id,
                "file_path": f"data/assessment_audio/{filename}",
                "audio_url": f"/assessment-audio/{filename}",
                "title": spec.title,
                "description": spec.description,
                "provenance": PROVENANCE,
                "usage_rights": USAGE_RIGHTS,
                "duration_sec": round(len(pcm_int16) / SAMPLE_RATE, 4),
                "sample_rate": SAMPLE_RATE,
                "channels": CHANNELS,
                "audio_quality": AUDIO_QUALITY,
                "loudness_normalized": True,
                "integrated_dbfs": telemetry["integrated_dbfs"],
                "peak_dbfs": telemetry["peak_dbfs"],
                "sha256": sha256,
                "tempo_bpm": round(spec.tempo_bpm, 2),
                "features": spec.derive_features(),
                "relevant_dimensions": list(spec.relevant_dimensions),
                "assessment_purpose": spec.assessment_purpose,
                "contrast_group": spec.contrast_group,
                "contrast_pair_id": spec.contrast_pair_id,
                "dsp_metrics": {
                    "crest_factor_db": telemetry["crest_factor_db"],
                    "spectral_centroid_hz": telemetry["spectral_centroid_hz"],
                    "frame_rms_std_db": telemetry["frame_rms_std_db"],
                    "zero_crossing_rate": telemetry["zero_crossing_rate"],
                    "scale_name": spec.scale_name,
                    "lead_style": spec.lead_style,
                    "pad_style": spec.pad_style,
                    "bass_style": spec.bass_style,
                    "perc_style": spec.perc_style,
                },
            }
        )

    catalog = {
        "schema_version": CATALOG_SCHEMA_VERSION,
        "catalog_id": "sonicdna_assessment_audio_v1",
        "provenance": PROVENANCE,
        "usage_rights": USAGE_RIGHTS,
        "dimension_names": list(DIMENSION_NAMES),
        "dimension_polarity": {k: {"low": v[0], "high": v[1]} for k, v in DIMENSION_POLARITY.items()},
        "sample_rate": SAMPLE_RATE,
        "channels": CHANNELS,
        "duration_sec": DURATION_SEC,
        "target_rms_dbfs": TARGET_RMS_DBFS,
        "max_peak_dbfs": MAX_PEAK_DBFS,
        "clip_count": len(clips_meta),
        "contrast_groups": contrast_groups_seen,
        "clips": clips_meta,
    }

    target_catalog_path.parent.mkdir(parents=True, exist_ok=True)
    with open(target_catalog_path, "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, indent=2)
        fh.write("\n")

    return catalog


# ── Public Catalog Loaders & Verification ────────────────────────────────────

def load_assessment_catalog(catalog_path: Optional[Path] = None) -> dict:
    """Load and return the versioned assessment audio catalog JSON."""
    path = Path(catalog_path) if catalog_path else CATALOG_PATH
    if not path.exists():
        raise FileNotFoundError(f"Assessment catalog not found at {path}")
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("clips"), list):
        raise ValueError(f"Invalid assessment catalog schema at {path}")
    return data


def get_clip_by_id(clip_id: str, catalog_path: Optional[Path] = None) -> Optional[dict]:
    """Return metadata for a single assessment clip by asset_id, or None if missing."""
    catalog = load_assessment_catalog(catalog_path=catalog_path)
    for clip in catalog.get("clips", []):
        if clip.get("asset_id") == clip_id:
            return clip
    return None


def verify_assessment_audio_catalog(
    catalog_path: Optional[Path] = None,
    audio_dir: Optional[Path] = None,
) -> dict:
    """
    Validate all 24 WAV clips, audio parameters, loudness normalization, non-silence
    variance, dimension alignment, and absence of external/Spotify references.
    Raises AssertionError if any integrity check fails.
    """
    cat_path = Path(catalog_path) if catalog_path else CATALOG_PATH
    raw_text = cat_path.read_text(encoding="utf-8")
    assert "spotify" not in raw_text.lower(), "Catalog must contain zero Spotify references"

    catalog = load_assessment_catalog(catalog_path=cat_path)
    clips = catalog.get("clips", [])
    assert len(clips) == 24, f"Expected 24 assessment clips, found {len(clips)}"
    assert tuple(catalog.get("dimension_names", ())) == DIMENSION_NAMES, "Canonical 16 DIMENSION_NAMES mismatch"

    base_audio_dir = Path(audio_dir) if audio_dir else AUDIO_DIR
    rms_values: List[float] = []
    peak_values: List[float] = []
    durations: List[float] = []
    frame_stds: List[float] = []
    centroids: List[float] = []
    total_bytes = 0
    seen_ids = set()
    dim_values: Dict[str, List[float]] = {dim: [] for dim in DIMENSION_NAMES}

    required_keys = {
        "asset_id", "file_path", "audio_url", "title", "description", "provenance",
        "usage_rights", "duration_sec", "sample_rate", "channels", "audio_quality",
        "loudness_normalized", "integrated_dbfs", "peak_dbfs", "sha256", "tempo_bpm",
        "features", "relevant_dimensions", "assessment_purpose", "contrast_group",
    }

    for clip in clips:
        missing = required_keys - set(clip.keys())
        assert not missing, f"{clip.get('asset_id')} missing keys: {sorted(missing)}"
        asset_id = clip["asset_id"]
        assert asset_id not in seen_ids, f"Duplicate asset_id: {asset_id}"
        seen_ids.add(asset_id)

        assert clip["provenance"] == PROVENANCE
        assert clip["usage_rights"] == USAGE_RIGHTS
        assert clip["audio_quality"] == AUDIO_QUALITY
        assert clip["loudness_normalized"] is True
        assert clip["audio_url"] == f"/assessment-audio/{asset_id}.wav"
        assert clip["file_path"] == f"data/assessment_audio/{asset_id}.wav"

        features = clip["features"]
        assert tuple(features.keys()) == DIMENSION_NAMES, f"{asset_id} feature keys mismatch"
        for dim, val in features.items():
            assert isinstance(val, (int, float)) and 0.0 <= float(val) <= 1.0, f"{asset_id}.{dim}={val} out of [0,1]"
            dim_values[dim].append(float(val))

        rel_dims = clip["relevant_dimensions"]
        assert 2 <= len(rel_dims) <= 4 and all(d in DIMENSION_NAMES for d in rel_dims), f"{asset_id} invalid relevant_dimensions"

        wav_file = base_audio_dir / f"{asset_id}.wav"
        if not wav_file.exists():
            wav_file = BACKEND_DIR / clip["file_path"]
        assert wav_file.exists(), f"Missing WAV file for {asset_id}: {wav_file}"

        raw_bytes = wav_file.read_bytes()
        total_bytes += len(raw_bytes)
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        assert actual_sha == clip["sha256"], f"SHA-256 mismatch for {asset_id}"

        with wave.open(str(wav_file), "rb") as wf:
            assert wf.getnchannels() == 1, f"{asset_id} must be mono"
            assert wf.getsampwidth() == 2, f"{asset_id} must be 16-bit PCM"
            assert wf.getframerate() == SAMPLE_RATE, f"{asset_id} sample rate mismatch"
            nframes = wf.getnframes()
            duration = nframes / float(wf.getframerate())
            assert 9.95 <= duration <= 10.05, f"{asset_id} duration {duration:.4f}s out of [9.95, 10.05]"
            pcm = np.frombuffer(wf.readframes(nframes), dtype=np.int16).astype(np.float64) / 32768.0

        rms = float(np.sqrt(np.mean(pcm ** 2)))
        peak = float(np.max(np.abs(pcm)))
        assert rms > 1e-4 and peak > 1e-2, f"{asset_id} appears silent"

        rms_db = 20.0 * math.log10(rms)
        peak_db = 20.0 * math.log10(peak)
        assert VERIFY_RMS_MIN_DBFS <= rms_db <= VERIFY_RMS_MAX_DBFS, f"{asset_id} RMS {rms_db:.2f} dBFS out of range"
        assert abs(rms_db - TARGET_RMS_DBFS) <= RMS_TOLERANCE_DB, f"{asset_id} RMS {rms_db:.2f} deviates from -16.0 +-0.2"
        assert peak_db <= MAX_PEAK_DBFS, f"{asset_id} peak {peak_db:.2f} dBFS exceeds -1.0 dBFS"
        assert abs(rms_db - clip["integrated_dbfs"]) <= 0.05, f"{asset_id} catalog integrated_dbfs drift"
        assert abs(peak_db - clip["peak_dbfs"]) <= 0.05, f"{asset_id} catalog peak_dbfs drift"

        telemetry = _compute_dsp_telemetry(pcm, SAMPLE_RATE, rms_db, peak_db)
        assert telemetry["frame_rms_std_db"] > 0.2, f"{asset_id} lacks dynamic musical variation"

        rms_values.append(rms_db)
        peak_values.append(peak_db)
        durations.append(duration)
        frame_stds.append(telemetry["frame_rms_std_db"])
        centroids.append(telemetry["spectral_centroid_hz"])

    # Cross-clip variance checks (proving distinct audio characteristics across the 24 stems)
    assert float(np.std(peak_values)) > 0.15, "Peak dBFS variance across clips is unexpectedly flat"
    assert float(np.std(centroids)) > 150.0, "Spectral centroid variance across clips is too narrow"
    for dim, vals in dim_values.items():
        spread = max(vals) - min(vals)
        assert spread >= 0.70, f"Dimension {dim} has insufficient contrast spread ({spread:.2f})"

    # Polarity alignment assertions (0.0 = instrumental, 1.0 = vocal; 0.50 = language-agnostic neutral)
    by_id = {c["asset_id"]: c for c in clips}
    assert by_id["clip_a03"]["features"]["vocal_vs_instrumental"] >= 0.85, "clip_a03 must be vocal-forward (>= 0.85)"
    assert by_id["clip_a04"]["features"]["vocal_vs_instrumental"] <= 0.15, "clip_a04 must be purely instrumental (<= 0.15)"
    assert by_id["clip_a21"]["features"]["vocal_vs_instrumental"] >= 0.85, "clip_a21 must be vocal-forward (>= 0.85)"
    assert by_id["clip_a21"]["features"]["language_preference"] >= 0.85, "clip_a21 must model non-native vocal prosody"
    assert by_id["clip_a22"]["features"]["vocal_vs_instrumental"] <= 0.15, "clip_a22 must be purely instrumental (<= 0.15)"
    assert abs(by_id["clip_a22"]["features"]["language_preference"] - 0.50) <= 0.05, "clip_a22 must be language-agnostic neutral (~0.50)"

    return {
        "ok": True,
        "clip_count": len(clips),
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 3),
        "duration_min_sec": round(min(durations), 4),
        "duration_max_sec": round(max(durations), 4),
        "rms_dbfs_min": round(min(rms_values), 3),
        "rms_dbfs_max": round(max(rms_values), 3),
        "peak_dbfs_min": round(min(peak_values), 3),
        "peak_dbfs_max": round(max(peak_values), 3),
        "peak_dbfs_std": round(float(np.std(peak_values)), 3),
        "spectral_centroid_min_hz": round(min(centroids), 1),
        "spectral_centroid_max_hz": round(max(centroids), 1),
        "frame_rms_std_min_db": round(min(frame_stds), 3),
        "frame_rms_std_max_db": round(max(frame_stds), 3),
        "spotify_references": 0,
        "contrast_groups_count": len(catalog.get("contrast_groups", [])),
    }


if __name__ == "__main__":
    generate_assessment_audio_and_catalog()
    report = verify_assessment_audio_catalog()
    print(json.dumps(report, indent=2))
