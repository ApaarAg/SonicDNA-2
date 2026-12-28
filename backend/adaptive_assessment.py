"""
SonicDNA Adaptive Assessment Engine (Departments A & C)
-------------------------------------------------------
Deterministic Bayesian (Beta conjugate posterior) + Bradley-Terry pairwise
comparison engine with ceteris-paribus expected information gain clip-pair
selection, >= 28-question conditional & contradiction-probing question bank,
context splitting, undo/step-back snapshots, and confidence-based stopping.

Pure Python + NumPy only (no LLM/Gemini math, no Spotify dependencies).
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any, Literal, Mapping, NamedTuple, Optional, Sequence, Union

import numpy as np
from pydantic import BaseModel, Field

try:
    from preference_schema import (
        CANONICAL_CONTEXT_NAMES,
        ContextPreferenceProfile,
        ContradictionRecord,
        DIMENSION_METADATA,
        DIMENSION_NAMES,
        DimensionEstimate,
        PRIOR_ALPHA,
        PRIOR_BETA,
        PRIOR_SIGMA,
        SonicDNAProfileV2,
        build_profile_v2,
        compute_beta_stats,
        create_empty_dimensions,
        normalize_track_features_to_16d,
    )
except ImportError:
    from backend.preference_schema import (
        CANONICAL_CONTEXT_NAMES,
        ContextPreferenceProfile,
        ContradictionRecord,
        DIMENSION_METADATA,
        DIMENSION_NAMES,
        DimensionEstimate,
        PRIOR_ALPHA,
        PRIOR_BETA,
        PRIOR_SIGMA,
        SonicDNAProfileV2,
        build_profile_v2,
        compute_beta_stats,
        create_empty_dimensions,
        normalize_track_features_to_16d,
    )


COMPARISON_RESPONSES = (
    "prefer_a",
    "prefer_b",
    "like_both",
    "dislike_both",
    "cannot_decide",
    "skip",
)

STOP_REASONS = (
    "early_confidence_reached",
    "max_comparisons_reached",
    "user_finished",
    "continue_uncertain_dimensions",
    "continue_resolve_contradiction",
)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return (low + high) * 0.5
    return max(low, min(high, float(value)))


def _sigmoid(x: float) -> float:
    z = _clamp(x, -20.0, 20.0)
    return 1.0 / (1.0 + math.exp(-z))


# ── Configuration & Models ───────────────────────────────────────────────────


class AssessmentConfig(BaseModel):
    min_comparisons: int = Field(default=8, ge=1)
    normal_min: int = Field(default=12, ge=1)
    normal_max: int = Field(default=20, ge=1)
    max_comparisons: int = Field(default=30, ge=1)
    confidence_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    max_uncertainty: float = Field(default=0.145, ge=0.0, le=1.0)

    # Bradley-Terry + Beta posterior hyperparameters
    bradley_terry_scale: float = Field(default=3.5, gt=0.0)
    base_learning_rate: float = Field(default=2.3, gt=0.0)
    bt_surprise_rate: float = Field(default=2.1, gt=0.0)
    both_learning_rate: float = Field(default=2.2, gt=0.0)
    dislike_both_rate: float = Field(default=2.0, gt=0.0)
    question_learning_rate: float = Field(default=2.6, gt=0.0)


class AudioClip(BaseModel):
    clip_id: str
    asset_id: Optional[str] = None
    title: str
    description: str = ""
    genre_hint: str = ""
    tags: list[str] = Field(default_factory=list)
    region: str = "global"
    language: str = "english"
    audio_url: Optional[str] = None
    file_path: Optional[str] = None
    contrast_group: Optional[str] = None
    contrast_pair_id: Optional[str] = None
    relevant_dimensions: list[str] = Field(default_factory=list)
    provenance: Optional[Any] = None
    usage_rights: Optional[Any] = None
    license_id: Optional[str] = None
    license_url: Optional[str] = None
    attribution: Optional[str] = None
    source_id: Optional[str] = None
    source_url: Optional[str] = None
    experiment_tier: Optional[str] = None
    availability_state: Optional[str] = None
    human_perceptual_validation_status: Optional[str] = None
    integrated_dbfs: Optional[float] = None
    duration_sec: Optional[float] = None
    tempo_bpm: Optional[float] = None
    features: dict[str, float]


class PairSelection(NamedTuple):
    clip_a: AudioClip
    clip_b: AudioClip
    selection_reason: str
    target_dimensions: list[str]


class QuestionOption(BaseModel):
    option_id: str
    label: str
    dimension_deltas: dict[str, float] = Field(default_factory=dict)
    stated_claim: Optional[dict[str, float]] = None
    context_tag: Optional[str] = None


class AdaptiveQuestion(BaseModel):
    question_id: str
    prompt: str
    category: Literal["core", "instrumental_branch", "vocal_branch", "energy_branch", "discovery_branch", "contradiction_probe", "context_probe"]
    target_dimensions: list[str]
    options: list[QuestionOption]
    allow_free_text: bool = True
    trigger_rule: dict[str, Any] = Field(default_factory=dict)


class StoppingEvaluation(BaseModel):
    comparisons_completed: int
    estimated_remaining_range: tuple[int, int]
    mean_confidence: float
    max_uncertainty_observed: float
    uncertain_dimensions: list[str]
    unresolved_contradictions: list[str]
    ready_to_stop: bool
    stop_reason: Literal[
        "early_confidence_reached",
        "max_comparisons_reached",
        "user_finished",
        "continue_uncertain_dimensions",
        "continue_resolve_contradiction",
    ]


class AssessmentState(BaseModel):
    session_id: str = "session_default"
    audio_source: str = "synthetic_controlled"
    seed_artists: list[str] = Field(default_factory=list)
    preferred_languages: list[str] = Field(default_factory=list)
    preferred_regions: list[str] = Field(default_factory=list)
    mood_focus: Optional[str] = None
    dimensions: dict[str, DimensionEstimate] = Field(default_factory=create_empty_dimensions)
    comparisons_completed: int = 0
    skipped_count: int = 0
    replay_count: int = 0
    comparison_history: list[dict[str, Any]] = Field(default_factory=list)
    seen_clip_ids: list[str] = Field(default_factory=list)
    clip_usage_counts: dict[str, int] = Field(default_factory=dict)
    asked_question_ids: list[str] = Field(default_factory=list)
    question_history: list[dict[str, Any]] = Field(default_factory=list)
    stated_claims: dict[str, dict[str, Any]] = Field(default_factory=dict)
    context_evidence: dict[str, dict[str, Any]] = Field(default_factory=dict)
    ambiguous_dimensions: dict[str, float] = Field(default_factory=dict)
    contradictions: list[ContradictionRecord] = Field(default_factory=list)
    resolved_contradiction_ids: list[str] = Field(default_factory=list)
    observation_notes: dict[str, list[str]] = Field(default_factory=dict)
    history_stack: list[dict[str, Any]] = Field(default_factory=list)
    preserved_answer: Optional[dict[str, Any]] = None
    user_finished: bool = False
    processed_interaction_ids: list[str] = Field(default_factory=list)
    config: AssessmentConfig = Field(default_factory=AssessmentConfig)


def _normalize_context_list(values: Optional[Sequence[str]]) -> list[str]:
    """Normalize optional string sequences into a clean, deduplicated list."""
    if not values:
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in values:
        item = str(raw or "").strip()
        if not item:
            continue
        key = item.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(item)
    return cleaned


def create_assessment_state(
    session_id: str = "session_default",
    config: Optional[AssessmentConfig] = None,
    audio_source: str = "synthetic_controlled",
    seed_artists: Optional[Sequence[str]] = None,
    preferred_languages: Optional[Sequence[str]] = None,
    preferred_regions: Optional[Sequence[str]] = None,
    mood_focus: Optional[str] = None,
) -> AssessmentState:
    """Create a fresh adaptive assessment state with symmetric Beta(1.5, 1.5) priors."""
    if audio_source not in ("real_music", "synthetic_controlled"):
        raise ValueError(f"Unsupported audio_source '{audio_source}'. Expected 'real_music' or 'synthetic_controlled'.")
    clean_mood = str(mood_focus).strip() if mood_focus is not None and str(mood_focus).strip() else None
    return AssessmentState(
        session_id=session_id,
        audio_source=audio_source,
        seed_artists=_normalize_context_list(seed_artists),
        preferred_languages=_normalize_context_list(preferred_languages),
        preferred_regions=_normalize_context_list(preferred_regions),
        mood_focus=clean_mood,
        dimensions=create_empty_dimensions(),
        config=config or AssessmentConfig(),
    )


# ── Lightweight Built-In 24-Clip Fallback Catalog ────────────────────────────


def _make_clip(
    clip_id: str,
    title: str,
    description: str,
    genre_hint: str,
    region: str,
    language: str,
    tags: list[str],
    **feats: float,
) -> AudioClip:
    base = {dim: 0.50 for dim in DIMENSION_NAMES}
    base.update(feats)
    norm = {dim: round(_clamp(base[dim], 0.0, 1.0), 4) for dim in DIMENSION_NAMES}
    tempo_bpm = round(55.0 + norm["tempo_preference"] * 115.0, 1)
    return AudioClip(
        clip_id=clip_id,
        asset_id=clip_id,
        title=title,
        description=description,
        genre_hint=genre_hint,
        tags=tags,
        region=region,
        language=language,
        audio_url=f"/assessment-audio/{clip_id}.wav",
        file_path=f"data/clips/{clip_id}.wav",
        duration_sec=12.0,
        integrated_dbfs=-14.0,
        tempo_bpm=tempo_bpm,
        features=norm,
    )


DEFAULT_ASSESSMENT_CATALOG: list[AudioClip] = [
    _make_clip(
        "clip_a01", "Dark Orchestral Elegy", "Slow cinematic strings, deep brass, wordless",
        "Ambient / Cinematic", "europe", "instrumental", ["cinematic", "dark_instrumental"],
        energy=0.32, emotional_valence=0.14, acoustic_vs_electronic=0.28, vocal_vs_instrumental=0.06,
        rhythmic_complexity=0.22, melodic_complexity=0.68, instrumentation=0.86, timbre=0.24,
        production_density=0.66, tempo_preference=0.26, lyrical_importance=0.05, familiarity_preference=0.45,
        cultural_openness=0.55, language_preference=0.50, novelty_tolerance=0.62, atmospheric_preference=0.90,
    ),
    _make_clip(
        "clip_a02", "Solar Afrobeats Pulse", "Warm brass, syncopated percussion, uplifting chorus",
        "Afrobeats / Latin", "west_africa", "yoruba_english", ["afrobeats", "latin", "dance_pop"],
        energy=0.82, emotional_valence=0.88, acoustic_vs_electronic=0.46, vocal_vs_instrumental=0.78,
        rhythmic_complexity=0.84, melodic_complexity=0.54, instrumentation=0.68, timbre=0.48,
        production_density=0.62, tempo_preference=0.72, lyrical_importance=0.48, familiarity_preference=0.54,
        cultural_openness=0.90, language_preference=0.86, novelty_tolerance=0.58, atmospheric_preference=0.24,
    ),
    _make_clip(
        "clip_a03", "Cedar Acoustic Confession", "Intimate fingerpicked guitar, hushed storytelling voice",
        "Folk / Singer-Songwriter", "north_america", "english", ["folk", "acoustic_sad"],
        energy=0.18, emotional_valence=0.32, acoustic_vs_electronic=0.06, vocal_vs_instrumental=0.82,
        rhythmic_complexity=0.22, melodic_complexity=0.48, instrumentation=0.16, timbre=0.18,
        production_density=0.16, tempo_preference=0.28, lyrical_importance=0.90, familiarity_preference=0.62,
        cultural_openness=0.34, language_preference=0.22, novelty_tolerance=0.28, atmospheric_preference=0.44,
    ),
    _make_clip(
        "clip_a04", "High-Voltage Acid Peak", "Relentless synth arpeggio, sharp kick, euphoric drop",
        "EDM / Techno", "europe", "instrumental", ["edm", "electronic", "intense"],
        energy=0.95, emotional_valence=0.48, acoustic_vs_electronic=0.96, vocal_vs_instrumental=0.14,
        rhythmic_complexity=0.66, melodic_complexity=0.42, instrumentation=0.62, timbre=0.88,
        production_density=0.88, tempo_preference=0.88, lyrical_importance=0.08, familiarity_preference=0.42,
        cultural_openness=0.50, language_preference=0.50, novelty_tolerance=0.66, atmospheric_preference=0.42,
    ),
    _make_clip(
        "clip_a05", "Hazy Shoegaze Drift", "Reverb guitars, dreamy buried vocals, bittersweet swirl",
        "Indie / Shoegaze", "uk", "english", ["indie", "shoegaze", "alt"],
        energy=0.54, emotional_valence=0.26, acoustic_vs_electronic=0.40, vocal_vs_instrumental=0.54,
        rhythmic_complexity=0.42, melodic_complexity=0.56, instrumentation=0.64, timbre=0.44,
        production_density=0.86, tempo_preference=0.48, lyrical_importance=0.34, familiarity_preference=0.36,
        cultural_openness=0.52, language_preference=0.40, novelty_tolerance=0.70, atmospheric_preference=0.92,
    ),
    _make_clip(
        "clip_a06", "Cipher Boom-Bap Story", "Crisp drums, dense poetic bars, punchy dry mix",
        "Hip-Hop / Rap", "north_america", "english", ["rap", "spoken_word", "rhythmic"],
        energy=0.70, emotional_valence=0.52, acoustic_vs_electronic=0.66, vocal_vs_instrumental=0.94,
        rhythmic_complexity=0.80, melodic_complexity=0.30, instrumentation=0.40, timbre=0.68,
        production_density=0.52, tempo_preference=0.48, lyrical_importance=0.95, familiarity_preference=0.62,
        cultural_openness=0.44, language_preference=0.24, novelty_tolerance=0.40, atmospheric_preference=0.14,
    ),
    _make_clip(
        "clip_a07", "Sub-Zero Ambient Horizon", "Beatless analog pads, cavernous space, meditative",
        "Ambient / Drone", "nordic", "instrumental", ["ambient", "dark_instrumental"],
        energy=0.10, emotional_valence=0.24, acoustic_vs_electronic=0.78, vocal_vs_instrumental=0.05,
        rhythmic_complexity=0.10, melodic_complexity=0.34, instrumentation=0.30, timbre=0.26,
        production_density=0.44, tempo_preference=0.12, lyrical_importance=0.04, familiarity_preference=0.30,
        cultural_openness=0.60, language_preference=0.50, novelty_tolerance=0.80, atmospheric_preference=0.96,
    ),
    _make_clip(
        "clip_a08", "Velvet Nu-Funk Groove", "Snap bass, bright horns, sunny vocal hooks",
        "Pop / Funk", "north_america", "english", ["dance_pop", "funk", "feel_good"],
        energy=0.78, emotional_valence=0.92, acoustic_vs_electronic=0.54, vocal_vs_instrumental=0.82,
        rhythmic_complexity=0.72, melodic_complexity=0.46, instrumentation=0.64, timbre=0.62,
        production_density=0.68, tempo_preference=0.66, lyrical_importance=0.54, familiarity_preference=0.82,
        cultural_openness=0.44, language_preference=0.26, novelty_tolerance=0.24, atmospheric_preference=0.18,
    ),
    _make_clip(
        "clip_a09", "Acoustic Chamber Jazz Trio", "Upright bass, brushed snare, intricate piano counterpoint",
        "Jazz / Acoustic", "europe", "instrumental", ["jazz", "acoustic"],
        energy=0.38, emotional_valence=0.52, acoustic_vs_electronic=0.08, vocal_vs_instrumental=0.08,
        rhythmic_complexity=0.84, melodic_complexity=0.90, instrumentation=0.46, timbre=0.24,
        production_density=0.26, tempo_preference=0.48, lyrical_importance=0.06, familiarity_preference=0.34,
        cultural_openness=0.72, language_preference=0.50, novelty_tolerance=0.76, atmospheric_preference=0.48,
    ),
    _make_clip(
        "clip_a10", "Modular Synth Poly-Study", "Clean electronic pulses, complex polyrhythm, wordless",
        "IDM / Electronic", "europe", "instrumental", ["electronic", "idm"],
        energy=0.44, emotional_valence=0.50, acoustic_vs_electronic=0.94, vocal_vs_instrumental=0.08,
        rhythmic_complexity=0.86, melodic_complexity=0.84, instrumentation=0.48, timbre=0.78,
        production_density=0.34, tempo_preference=0.50, lyrical_importance=0.06, familiarity_preference=0.24,
        cultural_openness=0.68, language_preference=0.50, novelty_tolerance=0.88, atmospheric_preference=0.50,
    ),
    _make_clip(
        "clip_a11", "Slow Heavy Half-Time Bass", "Crushing sub-bass, slow 70 BPM weight, dark industrial",
        "Dubstep / Doom Electronic", "uk", "instrumental", ["intense", "electronic"],
        energy=0.90, emotional_valence=0.18, acoustic_vs_electronic=0.90, vocal_vs_instrumental=0.12,
        rhythmic_complexity=0.52, melodic_complexity=0.30, instrumentation=0.56, timbre=0.92,
        production_density=0.88, tempo_preference=0.18, lyrical_importance=0.10, familiarity_preference=0.36,
        cultural_openness=0.52, language_preference=0.50, novelty_tolerance=0.74, atmospheric_preference=0.60,
    ),
    _make_clip(
        "clip_a12", "Brisk Acoustic Reel", "Fast nimble acoustic picking, light playful bounce, warm",
        "Acoustic / Celtic Folk", "ireland", "instrumental", ["folk", "acoustic"],
        energy=0.44, emotional_valence=0.78, acoustic_vs_electronic=0.06, vocal_vs_instrumental=0.12,
        rhythmic_complexity=0.64, melodic_complexity=0.72, instrumentation=0.38, timbre=0.26,
        production_density=0.24, tempo_preference=0.86, lyrical_importance=0.08, familiarity_preference=0.58,
        cultural_openness=0.74, language_preference=0.52, novelty_tolerance=0.40, atmospheric_preference=0.26,
    ),
    _make_clip(
        "clip_a13", "Solo Nocturne Piano", "Sparse felt piano, delicate rubato, raw room quiet",
        "Neo-Classical Solo", "japan", "instrumental", ["classical", "acoustic"],
        energy=0.16, emotional_valence=0.38, acoustic_vs_electronic=0.06, vocal_vs_instrumental=0.05,
        rhythmic_complexity=0.24, melodic_complexity=0.74, instrumentation=0.10, timbre=0.16,
        production_density=0.12, tempo_preference=0.24, lyrical_importance=0.04, familiarity_preference=0.46,
        cultural_openness=0.62, language_preference=0.50, novelty_tolerance=0.46, atmospheric_preference=0.68,
    ),
    _make_clip(
        "clip_a14", "Dense Symphonic Wall", "Huge layered orchestra + choir textures, dramatic surge",
        "Orchestral / Post-Classical", "europe", "instrumental", ["classical", "cinematic"],
        energy=0.76, emotional_valence=0.36, acoustic_vs_electronic=0.22, vocal_vs_instrumental=0.22,
        rhythmic_complexity=0.44, melodic_complexity=0.86, instrumentation=0.96, timbre=0.46,
        production_density=0.94, tempo_preference=0.52, lyrical_importance=0.10, familiarity_preference=0.48,
        cultural_openness=0.56, language_preference=0.46, novelty_tolerance=0.52, atmospheric_preference=0.84,
    ),
    _make_clip(
        "clip_a15", "Andean Cumbia Electro", "Spanish vocals, accordion + synth bass, sunny groove",
        "Latin Cumbia Fusion", "latin_america", "spanish", ["latin", "world"],
        energy=0.74, emotional_valence=0.84, acoustic_vs_electronic=0.48, vocal_vs_instrumental=0.76,
        rhythmic_complexity=0.76, melodic_complexity=0.52, instrumentation=0.64, timbre=0.48,
        production_density=0.58, tempo_preference=0.64, lyrical_importance=0.56, familiarity_preference=0.42,
        cultural_openness=0.92, language_preference=0.92, novelty_tolerance=0.64, atmospheric_preference=0.24,
    ),
    _make_clip(
        "clip_a16", "Tokyo Midnight City Pop", "Glossy Rhodes, Japanese vocals, warm nostalgic groove",
        "City Pop / Retro Funk", "east_asia", "japanese", ["funk", "world"],
        energy=0.62, emotional_valence=0.72, acoustic_vs_electronic=0.60, vocal_vs_instrumental=0.80,
        rhythmic_complexity=0.58, melodic_complexity=0.66, instrumentation=0.66, timbre=0.46,
        production_density=0.68, tempo_preference=0.58, lyrical_importance=0.46, familiarity_preference=0.52,
        cultural_openness=0.88, language_preference=0.90, novelty_tolerance=0.56, atmospheric_preference=0.46,
    ),
    _make_clip(
        "clip_a17", "Sufi Qawwali Acoustic", "Handclaps, harmonium, soaring Urdu vocal improvisation",
        "South Asian Devotional", "south_asia", "urdu_hindi", ["world", "acoustic"],
        energy=0.66, emotional_valence=0.62, acoustic_vs_electronic=0.08, vocal_vs_instrumental=0.88,
        rhythmic_complexity=0.82, melodic_complexity=0.88, instrumentation=0.56, timbre=0.32,
        production_density=0.40, tempo_preference=0.60, lyrical_importance=0.82, familiarity_preference=0.32,
        cultural_openness=0.96, language_preference=0.94, novelty_tolerance=0.72, atmospheric_preference=0.42,
    ),
    _make_clip(
        "clip_a18", "Vocal-Chop Club Minimal", "Syllabic vocal chops as percussion, crisp bass, no lyrics",
        "UK Garage / House", "uk", "minimal", ["electronic", "dance_pop"],
        energy=0.72, emotional_valence=0.64, acoustic_vs_electronic=0.86, vocal_vs_instrumental=0.52,
        rhythmic_complexity=0.76, melodic_complexity=0.36, instrumentation=0.44, timbre=0.74,
        production_density=0.58, tempo_preference=0.72, lyrical_importance=0.10, familiarity_preference=0.58,
        cultural_openness=0.56, language_preference=0.54, novelty_tolerance=0.58, atmospheric_preference=0.34,
    ),
    _make_clip(
        "clip_a19", "Raw Garage Punk Riff", "Overdriven guitar, unpolished live drums, urgent shout",
        "Garage / Post-Punk", "north_america", "english", ["metal", "indie"],
        energy=0.90, emotional_valence=0.34, acoustic_vs_electronic=0.20, vocal_vs_instrumental=0.74,
        rhythmic_complexity=0.44, melodic_complexity=0.32, instrumentation=0.46, timbre=0.90,
        production_density=0.34, tempo_preference=0.84, lyrical_importance=0.66, familiarity_preference=0.44,
        cultural_openness=0.36, language_preference=0.22, novelty_tolerance=0.62, atmospheric_preference=0.16,
    ),
    _make_clip(
        "clip_a20", "Microtonal Glitch Collage", "Unconventional tuning, fractured beats, avant-garde",
        "Experimental / Avant-Garde", "global", "instrumental", ["ambient", "electronic"],
        energy=0.52, emotional_valence=0.36, acoustic_vs_electronic=0.84, vocal_vs_instrumental=0.18,
        rhythmic_complexity=0.92, melodic_complexity=0.88, instrumentation=0.58, timbre=0.84,
        production_density=0.64, tempo_preference=0.54, lyrical_importance=0.12, familiarity_preference=0.08,
        cultural_openness=0.86, language_preference=0.78, novelty_tolerance=0.96, atmospheric_preference=0.66,
    ),
    _make_clip(
        "clip_a21", "Classic Warm Soul Ballad", "Silky tenor, upright organ, familiar timeless chord arc",
        "Classic Soul / R&B", "north_america", "english", ["feel_good", "acoustic"],
        energy=0.42, emotional_valence=0.66, acoustic_vs_electronic=0.18, vocal_vs_instrumental=0.88,
        rhythmic_complexity=0.42, melodic_complexity=0.54, instrumentation=0.54, timbre=0.18,
        production_density=0.46, tempo_preference=0.34, lyrical_importance=0.80, familiarity_preference=0.90,
        cultural_openness=0.38, language_preference=0.20, novelty_tolerance=0.14, atmospheric_preference=0.42,
    ),
    _make_clip(
        "clip_a22", "Desert Blues Tuareg", "Hypnotic electric guitar loops, call-and-response Tamasheq",
        "Sahara Blues / World", "north_africa", "tamasheq", ["world", "indie"],
        energy=0.56, emotional_valence=0.48, acoustic_vs_electronic=0.26, vocal_vs_instrumental=0.68,
        rhythmic_complexity=0.74, melodic_complexity=0.64, instrumentation=0.46, timbre=0.48,
        production_density=0.34, tempo_preference=0.54, lyrical_importance=0.56, familiarity_preference=0.26,
        cultural_openness=0.94, language_preference=0.92, novelty_tolerance=0.74, atmospheric_preference=0.52,
    ),
    _make_clip(
        "clip_a23", "Dry Punchy Electro-Pop", "Immediate front-row synth bass, bright hook, tight mix",
        "Synth-Pop / Dance", "europe", "english", ["dance_pop", "feel_good"],
        energy=0.78, emotional_valence=0.82, acoustic_vs_electronic=0.86, vocal_vs_instrumental=0.84,
        rhythmic_complexity=0.54, melodic_complexity=0.42, instrumentation=0.56, timbre=0.78,
        production_density=0.74, tempo_preference=0.70, lyrical_importance=0.58, familiarity_preference=0.84,
        cultural_openness=0.36, language_preference=0.24, novelty_tolerance=0.22, atmospheric_preference=0.12,
    ),
    _make_clip(
        "clip_a24", "Lo-Fi Acoustic Beat Tape", "Dusty vinyl Rhodes, mellow boom-bap, wordless focus loop",
        "Lo-Fi Instrumental", "global", "instrumental", ["ambient", "indie"],
        energy=0.28, emotional_valence=0.50, acoustic_vs_electronic=0.44, vocal_vs_instrumental=0.08,
        rhythmic_complexity=0.48, melodic_complexity=0.44, instrumentation=0.28, timbre=0.22,
        production_density=0.24, tempo_preference=0.36, lyrical_importance=0.05, familiarity_preference=0.72,
        cultural_openness=0.54, language_preference=0.50, novelty_tolerance=0.30, atmospheric_preference=0.68,
    ),
]


def _normalize_catalog_entry(clip_id: str, raw: Union[AudioClip, Mapping[str, Any]]) -> AudioClip:
    if isinstance(raw, AudioClip):
        out = raw.model_copy(deep=True)
        if not out.asset_id:
            out.asset_id = out.clip_id
        return out
    raw_dict = dict(raw)
    cid = str(raw_dict.get("asset_id") or raw_dict.get("clip_id") or clip_id)
    raw_feats = dict(raw_dict.get("features") or raw_dict.get("dimensions") or {})
    tags = [str(t) for t in (raw_dict.get("tags") or raw_dict.get("mood_tags") or [])]
    if "tags" not in raw_feats and tags:
        raw_feats["tags"] = tags
    if "tempo" not in raw_feats and raw_dict.get("tempo_bpm") is not None:
        raw_feats["tempo"] = raw_dict.get("tempo_bpm")
    feats_16d = normalize_track_features_to_16d(raw_feats)

    raw_genre = str(raw_dict.get("genre") or "").strip()
    raw_subgenre = str(raw_dict.get("subgenre") or "").strip()
    genre_hint = str(
        raw_dict.get("genre_hint")
        or (f"{raw_genre} / {raw_subgenre}".strip(" /") if (raw_genre or raw_subgenre) else "")
    )
    artist_name = str(raw_dict.get("artist_name") or "").strip()
    album_name = str(raw_dict.get("album") or "").strip()
    description = str(
        raw_dict.get("description")
        or (f"{artist_name} — {album_name}".strip(" —") if (artist_name or album_name) else "")
    )
    rel_dims = [
        str(d)
        for d in (
            raw_dict.get("relevant_dimensions")
            or ([raw_dict["intended_dimension"]] if raw_dict.get("intended_dimension") else [])
        )
    ]
    raw_dbfs = (
        raw_dict.get("integrated_dbfs")
        if raw_dict.get("integrated_dbfs") is not None
        else raw_dict.get("rms_dbfs")
    )
    return AudioClip(
        clip_id=cid,
        asset_id=str(raw_dict.get("asset_id") or cid),
        title=str(raw_dict.get("title") or cid),
        description=description,
        genre_hint=genre_hint,
        tags=tags,
        region=str(raw_dict.get("region") or "global"),
        language=str(raw_dict.get("language") or "english"),
        audio_url=raw_dict.get("audio_url"),
        file_path=raw_dict.get("file_path"),
        contrast_group=raw_dict.get("contrast_group"),
        contrast_pair_id=raw_dict.get("contrast_pair_id"),
        relevant_dimensions=rel_dims,
        provenance=raw_dict.get("provenance") or raw_dict.get("feature_provenance") or raw_dict.get("source_id"),
        usage_rights=raw_dict.get("usage_rights") or raw_dict.get("license_id"),
        license_id=raw_dict.get("license_id"),
        license_url=raw_dict.get("license_url"),
        attribution=raw_dict.get("attribution"),
        source_id=raw_dict.get("source_id"),
        source_url=raw_dict.get("source_url"),
        experiment_tier=raw_dict.get("experiment_tier"),
        availability_state=raw_dict.get("availability_state"),
        human_perceptual_validation_status=raw_dict.get("human_perceptual_validation_status"),
        integrated_dbfs=float(raw_dbfs) if raw_dbfs is not None else None,
        duration_sec=float(raw_dict["duration_sec"]) if raw_dict.get("duration_sec") is not None else None,
        tempo_bpm=float(raw_dict["tempo_bpm"]) if raw_dict.get("tempo_bpm") is not None else None,
        features=feats_16d,
    )


def _unwrap_catalog_container(data: Any) -> list[AudioClip]:
    if isinstance(data, Mapping) and isinstance(data.get("clips"), list):
        return [
            _normalize_catalog_entry(f"clip_a{i:02d}", item)
            for i, item in enumerate(data["clips"], start=1)
        ]
    if isinstance(data, Mapping):
        return [_normalize_catalog_entry(str(k), v) for k, v in data.items()]
    if isinstance(data, Sequence) and not isinstance(data, (str, bytes)):
        return [
            _normalize_catalog_entry(f"clip_a{i:02d}", item)
            for i, item in enumerate(data, start=1)
        ]
    raise ValueError("Unsupported assessment catalog format")


def load_assessment_catalog(
    catalog: Optional[Union[Sequence[Union[AudioClip, Mapping[str, Any]]], Mapping[str, Any]]] = None,
    audio_source: str = "synthetic_controlled",
    allow_synthetic_fallback: bool = False,
) -> list[AudioClip]:
    """
    Resolve assessment catalog from:
    1) explicit `catalog` argument if provided (supports list, id-map, or {"clips": [...]} envelope),
    2) if `audio_source == "real_music"`: `backend/data/real_assessment_catalog.json` (or explicit fallback
       honestly tagged as `synthetic_controlled_fallback`; raises ValueError if missing and fallback disabled),
    3) if `audio_source == "synthetic_controlled"`: `backend/data/assessment_catalog.json` if present on disk,
       otherwise built-in deterministic 24-clip fallback catalog.
    """
    if catalog is not None:
        return _unwrap_catalog_container(catalog)

    if audio_source not in ("real_music", "synthetic_controlled"):
        raise ValueError(f"Unsupported audio_source '{audio_source}'. Expected 'real_music' or 'synthetic_controlled'.")

    data_dir = Path(__file__).resolve().parent / "data"
    if audio_source == "real_music":
        real_path = data_dir / "real_assessment_catalog.json"
        if real_path.exists():
            with open(real_path, encoding="utf-8") as fh:
                disk_data = json.load(fh)
            clips = _unwrap_catalog_container(disk_data)
            default_tier = str(disk_data.get("experiment_tier") or "real_recording_comparison") if isinstance(disk_data, Mapping) else "real_recording_comparison"
            for clip in clips:
                if not clip.experiment_tier:
                    clip.experiment_tier = default_tier
            return clips
        if not allow_synthetic_fallback:
            raise ValueError("Real assessment catalog (real_assessment_catalog.json) not found.")
        fallback_clips = load_assessment_catalog(catalog=None, audio_source="synthetic_controlled")
        for clip in fallback_clips:
            clip.experiment_tier = "synthetic_controlled_fallback"
        return fallback_clips

    catalog_path = data_dir / "assessment_catalog.json"
    if catalog_path.exists():
        with open(catalog_path, encoding="utf-8") as fh:
            disk_data = json.load(fh)
        clips = _unwrap_catalog_container(disk_data)
        for clip in clips:
            if not clip.experiment_tier:
                clip.experiment_tier = "synthetic_controlled"
        return clips

    out = [clip.model_copy(deep=True) for clip in DEFAULT_ASSESSMENT_CATALOG]
    for clip in out:
        if not clip.experiment_tier:
            clip.experiment_tier = "synthetic_controlled"
    return out


def _resolve_clip(
    clip_or_id: Union[AudioClip, Mapping[str, Any], str],
    catalog: Optional[Union[Sequence[Union[AudioClip, Mapping[str, Any]]], Mapping[str, Any]]] = None,
    audio_source: str = "synthetic_controlled",
) -> AudioClip:
    if isinstance(clip_or_id, AudioClip):
        return clip_or_id
    if isinstance(clip_or_id, Mapping):
        cid = str(clip_or_id.get("asset_id") or clip_or_id.get("clip_id") or "clip")
        return _normalize_catalog_entry(cid, clip_or_id)
    clips = load_assessment_catalog(catalog, audio_source=audio_source)
    for clip in clips:
        if clip.clip_id == str(clip_or_id) or clip.asset_id == str(clip_or_id):
            return clip
    raise ValueError(f"Clip '{clip_or_id}' not found in assessment catalog")


# ── Snapshot Stack & Step-Back ───────────────────────────────────────────────


def _snapshot_state(state: AssessmentState, action_record: dict[str, Any]) -> dict[str, Any]:
    """Capture a deep state snapshot (excluding history_stack) for exact step-back."""
    data = state.model_dump(exclude={"history_stack"})
    return {
        "state_data": copy.deepcopy(data),
        "action_record": copy.deepcopy(action_record),
    }


def step_back(state: AssessmentState, preserve_answer: bool = True) -> dict[str, Any]:
    """
    Pop the most recent comparison or question snapshot, cleanly restoring
    beliefs and optionally exposing the user's prior choice in `preserved_answer`.
    """
    if not state.history_stack:
        state.preserved_answer = None
        return {"restored": False, "preserved_answer": None}

    snap = state.history_stack.pop()
    remaining_stack = state.history_stack
    restored_fields = snap["state_data"]
    prior_action = snap["action_record"]

    for field_name, field_value in restored_fields.items():
        if field_name == "dimensions":
            setattr(state, field_name, {k: DimensionEstimate(**v) for k, v in field_value.items()})
        elif field_name == "contradictions":
            setattr(state, field_name, [ContradictionRecord(**c) for c in field_value])
        elif field_name == "config":
            setattr(state, field_name, AssessmentConfig(**field_value))
        else:
            setattr(state, field_name, copy.deepcopy(field_value))

    state.history_stack = remaining_stack
    state.preserved_answer = copy.deepcopy(prior_action) if preserve_answer else None
    return {
        "restored": True,
        "preserved_answer": state.preserved_answer,
    }


# ── Bradley-Terry + Beta Posterior Pairwise Engine ───────────────────────────


def predict_pair_preference(
    dimensions: Mapping[str, DimensionEstimate],
    clip_a: AudioClip,
    clip_b: AudioClip,
    scale: float = 3.5,
) -> float:
    """Bradley-Terry probability p(A > B) = sigmoid(scale * sum_d (mu_d - 0.5) * (f_A[d] - f_B[d]))."""
    logit = 0.0
    for dim in DIMENSION_NAMES:
        mu_d = dimensions[dim].value
        diff_d = clip_a.features[dim] - clip_b.features[dim]
        logit += (mu_d - 0.5) * diff_d
    return _sigmoid(scale * logit)


def _apply_beta_evidence(
    est: DimensionEstimate,
    target_value: float,
    weight: float,
    increment_evidence: bool = True,
) -> DimensionEstimate:
    if weight <= 0.0:
        return est
    target = _clamp(target_value, 0.02, 0.98)
    new_alpha = est.alpha + weight * target
    new_beta = est.beta + weight * (1.0 - target)
    new_ev = est.evidence_count + (1 if increment_evidence else 0)
    return DimensionEstimate.from_alpha_beta(new_alpha, new_beta, evidence_count=new_ev)


def process_comparison_response(
    state: AssessmentState,
    clip_a: Union[AudioClip, Mapping[str, Any], str],
    clip_b: Union[AudioClip, Mapping[str, Any], str],
    response: str,
    is_replay: bool = False,
    response_time_ms: Optional[int] = None,
    interaction_id: Optional[str] = None,
    catalog: Optional[Union[Sequence[Union[AudioClip, Mapping[str, Any]]], Mapping[str, Any]]] = None,
) -> dict[str, Any]:
    """
    Update 16D Beta posteriors from a pairwise comparison response.

    Guarantees:
    - `is_replay=True` (or duplicate `interaction_id`) does NOT double-count or mutate beliefs.
    - `skip` produces ZERO preference shift, ZERO dislike penalty, and increments `skipped_count` only.
    - `cannot_decide` does NOT bias toward A or B; preserves posterior means while tempering confidence
      and recording targeted diagnostic ambiguity.
    """
    if response not in COMPARISON_RESPONSES:
        raise ValueError(f"Invalid comparison response '{response}'. Expected one of {COMPARISON_RESPONSES}")

    resolved_a = _resolve_clip(clip_a, catalog, audio_source=state.audio_source)
    resolved_b = _resolve_clip(clip_b, catalog, audio_source=state.audio_source)
    p_a_gt_b = predict_pair_preference(
        state.dimensions, resolved_a, resolved_b, scale=state.config.bradley_terry_scale
    )

    # Idempotency / replay guard: replays must never mutate beliefs or double-count
    if is_replay or (interaction_id and interaction_id in state.processed_interaction_ids):
        state.replay_count += 1
        return {
            "mutated": False,
            "is_replay": True,
            "response": response,
            "predicted_p_a_gt_b": round(p_a_gt_b, 6),
        }

    # Capture undo snapshot BEFORE mutating state (including processed_interaction_ids)
    state.history_stack.append(
        _snapshot_state(
            state,
            {
                "type": "comparison",
                "clip_a_id": resolved_a.clip_id,
                "clip_b_id": resolved_b.clip_id,
                "response": response,
                "response_time_ms": response_time_ms,
            },
        )
    )
    if interaction_id:
        state.processed_interaction_ids.append(interaction_id)
    state.preserved_answer = None

    # Track clip usage and seen IDs
    for cid in (resolved_a.clip_id, resolved_b.clip_id):
        if cid not in state.seen_clip_ids:
            state.seen_clip_ids.append(cid)
        state.clip_usage_counts[cid] = state.clip_usage_counts.get(cid, 0) + 1

    # Skip: zero preference shift, zero dislike penalty, increments skipped_count only
    if response == "skip":
        state.skipped_count += 1
        state.comparison_history.append(
            {
                "clip_a_id": resolved_a.clip_id,
                "clip_b_id": resolved_b.clip_id,
                "clip_a_features": dict(resolved_a.features),
                "clip_b_features": dict(resolved_b.features),
                "response": "skip",
                "predicted_p_a_gt_b": round(p_a_gt_b, 6),
                "response_time_ms": response_time_ms,
            }
        )
        return {
            "mutated": True,
            "skipped": True,
            "is_replay": False,
            "response": "skip",
            "predicted_p_a_gt_b": round(p_a_gt_b, 6),
        }

    state.comparisons_completed += 1
    cfg = state.config
    updated_dims: list[str] = []

    if response in ("prefer_a", "prefer_b"):
        winner, loser = (resolved_a, resolved_b) if response == "prefer_a" else (resolved_b, resolved_a)
        p_win = p_a_gt_b if response == "prefer_a" else (1.0 - p_a_gt_b)
        surprise = 1.0 - p_win

        for dim in DIMENSION_NAMES:
            delta = winner.features[dim] - loser.features[dim]
            salience = abs(delta)
            if salience < 0.04:
                continue
            weight = salience * (cfg.base_learning_rate + cfg.bt_surprise_rate * surprise)
            target = _clamp(0.5 + 0.5 * delta + 0.25 * (winner.features[dim] - 0.5), 0.04, 0.96)
            state.dimensions[dim] = _apply_beta_evidence(state.dimensions[dim], target, weight=weight)
            updated_dims.append(dim)
            if salience >= 0.35:
                note = f"Preferred '{winner.title}' over '{loser.title}'"
                state.observation_notes.setdefault(dim, []).append(note)

    elif response == "like_both":
        for dim in DIMENSION_NAMES:
            fa = resolved_a.features[dim]
            fb = resolved_b.features[dim]
            mean_val = 0.5 * (fa + fb)
            agreement = 1.0 - abs(fa - fb)
            extremity = 2.0 * abs(mean_val - 0.5)
            weight = agreement * extremity * cfg.both_learning_rate
            if weight >= 0.06:
                state.dimensions[dim] = _apply_beta_evidence(state.dimensions[dim], mean_val, weight=weight)
                updated_dims.append(dim)
                if weight >= 0.35:
                    state.observation_notes.setdefault(dim, []).append(
                        f"Liked both '{resolved_a.title}' & '{resolved_b.title}'"
                    )

    elif response == "dislike_both":
        for dim in DIMENSION_NAMES:
            fa = resolved_a.features[dim]
            fb = resolved_b.features[dim]
            mean_val = 0.5 * (fa + fb)
            agreement = 1.0 - abs(fa - fb)
            extremity = 2.0 * abs(mean_val - 0.5)
            weight = agreement * extremity * cfg.dislike_both_rate
            if weight >= 0.06:
                away_target = 1.0 - mean_val
                state.dimensions[dim] = _apply_beta_evidence(state.dimensions[dim], away_target, weight=weight)
                updated_dims.append(dim)
                if weight >= 0.35:
                    state.observation_notes.setdefault(dim, []).append(
                        f"Disliked shared trait in '{resolved_a.title}' & '{resolved_b.title}'"
                    )

    elif response == "cannot_decide":
        # Zero directional bias: keep exact posterior mean, temper excess concentration,
        # and flag contrasted dimensions for targeted diagnostic follow-up.
        for dim in DIMENSION_NAMES:
            salience = abs(resolved_a.features[dim] - resolved_b.features[dim])
            if salience < 0.20:
                continue
            state.ambiguous_dimensions[dim] = round(
                state.ambiguous_dimensions.get(dim, 0.0) + salience, 4
            )
            est = state.dimensions[dim]
            total = est.alpha + est.beta
            prior_total = PRIOR_ALPHA + PRIOR_BETA
            if total > prior_total + 1e-6:
                mu = est.alpha / total
                excess = total - prior_total
                tempered_total = prior_total + (1.0 - 0.16 * salience) * excess
                new_alpha = max(1e-4, mu * tempered_total)
                new_beta = max(1e-4, (1.0 - mu) * tempered_total)
                state.dimensions[dim] = DimensionEstimate.from_alpha_beta(
                    new_alpha,
                    new_beta,
                    evidence_count=est.evidence_count,
                )
            updated_dims.append(dim)

    state.comparison_history.append(
        {
            "clip_a_id": resolved_a.clip_id,
            "clip_b_id": resolved_b.clip_id,
            "clip_a_features": dict(resolved_a.features),
            "clip_b_features": dict(resolved_b.features),
            "response": response,
            "predicted_p_a_gt_b": round(p_a_gt_b, 6),
            "updated_dimensions": updated_dims,
            "response_time_ms": response_time_ms,
        }
    )

    detect_contradictions(state, catalog=catalog)
    return {
        "mutated": True,
        "skipped": False,
        "is_replay": False,
        "response": response,
        "predicted_p_a_gt_b": round(p_a_gt_b, 6),
        "updated_dimensions": updated_dims,
    }


# ── Dynamic Pair Selection (Ceteris Paribus Expected Information Gain) ───────


def score_pair(
    state: AssessmentState,
    clip_a: AudioClip,
    clip_b: AudioClip,
) -> tuple[float, list[str]]:
    """
    Score candidate pair (clip_a, clip_b) by expected information gain on
    high-uncertainty dimensions MINUS excessive spread on unrelated dimensions
    (ceteris-paribus penalty) MINUS clip repetition penalty.
    """
    dims = state.dimensions
    u_weights: dict[str, float] = {}
    diffs: dict[str, float] = {}

    for dim in DIMENSION_NAMES:
        est = dims[dim]
        amb_boost = 1.0 + 0.35 * min(2.0, state.ambiguous_dimensions.get(dim, 0.0))
        unprobed_bonus = 0.28 if est.evidence_count == 0 else 0.0
        u_weights[dim] = (est.uncertainty / PRIOR_SIGMA) * amb_boost + unprobed_bonus
        diffs[dim] = abs(clip_a.features[dim] - clip_b.features[dim])

    ranked_dims = sorted(
        DIMENSION_NAMES,
        key=lambda d: (u_weights[d] * diffs[d], diffs[d]),
        reverse=True,
    )
    target_dims = [d for d in ranked_dims[:2] if diffs[d] >= 0.15]
    if not target_dims:
        target_dims = ranked_dims[:2]

    other_dims = [d for d in DIMENSION_NAMES if d not in target_dims]
    primary_gain = sum(u_weights[d] * (diffs[d] ** 1.15) for d in target_dims)
    secondary_gain = 0.22 * sum(u_weights[d] * diffs[d] for d in other_dims)

    # Bradley-Terry Fisher information factor: maximum when p(A > B) ≈ 0.5
    p_a = predict_pair_preference(dims, clip_a, clip_b, scale=state.config.bradley_terry_scale)
    bt_entropy = 4.0 * p_a * (1.0 - p_a)

    # Ceteris-paribus penalty for large L2 spread on non-target dimensions
    other_l2 = math.sqrt(sum(diffs[d] ** 2 for d in other_dims) / max(1, len(other_dims)))
    other_dim_l2_penalty = 0.65 * other_l2

    # Mild repetition penalty + consecutive repeat avoidance
    usage_a = state.clip_usage_counts.get(clip_a.clip_id, 0)
    usage_b = state.clip_usage_counts.get(clip_b.clip_id, 0)
    rep_penalty = 0.18 * (usage_a + usage_b)
    if state.comparison_history:
        last = state.comparison_history[-1]
        last_ids = {last.get("clip_a_id"), last.get("clip_b_id")}
        if clip_a.clip_id in last_ids or clip_b.clip_id in last_ids:
            rep_penalty += 0.35

    score = (primary_gain + secondary_gain) * (0.65 + 0.35 * bt_entropy) - other_dim_l2_penalty - rep_penalty

    # Gentle context-relevance boost when user provided language/region/artist/mood seeds
    # (kept moderate so information gain & contradiction resolution remain primary).
    context_bonus = 0.0
    if state.preferred_languages:
        pref_langs = {lang.lower() for lang in state.preferred_languages}
        for clip in (clip_a, clip_b):
            c_lang = str(getattr(clip, "language", "") or "").strip().lower()
            if c_lang and c_lang in pref_langs:
                context_bonus += 0.08
        if "vocal_vs_instrumental" in target_dims or "cultural_openness" in target_dims:
            context_bonus += 0.06
    if state.preferred_regions:
        pref_regs = {reg.lower() for reg in state.preferred_regions}
        for clip in (clip_a, clip_b):
            c_reg = str(getattr(clip, "region", "") or "").strip().lower()
            if c_reg and c_reg in pref_regs:
                context_bonus += 0.08
    if state.seed_artists and ("vocal_vs_instrumental" in target_dims or "timbre" in target_dims):
        context_bonus += 0.05
    if state.mood_focus:
        mood_l = state.mood_focus.lower()
        if any(k in mood_l for k in ("focus", "study", "calm", "chill", "night")):
            if "energy" in target_dims or "atmospheric_preference" in target_dims:
                context_bonus += 0.07
        elif any(k in mood_l for k in ("workout", "run", "gym", "energy", "party")):
            if "energy" in target_dims or "tempo_preference" in target_dims:
                context_bonus += 0.07
        elif "emotional_valence" in target_dims:
            context_bonus += 0.06

    return float(score + context_bonus), target_dims


def select_next_pair(
    state: AssessmentState,
    catalog: Optional[Union[Sequence[Union[AudioClip, Mapping[str, Any]]], Mapping[str, Any]]] = None,
) -> PairSelection:
    """
    Select the most informative next (clip_a, clip_b) pair from catalog.
    Returns PairSelection(clip_a, clip_b, selection_reason, target_dimensions).
    """
    clips = load_assessment_catalog(catalog, audio_source=state.audio_source)
    if len(clips) < 2:
        raise ValueError("Assessment catalog must contain at least 2 clips")

    seen_pairs = {
        frozenset((entry["clip_a_id"], entry["clip_b_id"]))
        for entry in state.comparison_history
        if "clip_a_id" in entry and "clip_b_id" in entry
    }

    best_score = -float("inf")
    best_pair: Optional[tuple[AudioClip, AudioClip, list[str]]] = None

    for allow_seen in (False, True):
        for i in range(len(clips)):
            for j in range(i + 1, len(clips)):
                ca, cb = clips[i], clips[j]
                if not allow_seen and frozenset((ca.clip_id, cb.clip_id)) in seen_pairs:
                    continue
                pair_score, target_dims = score_pair(state, ca, cb)
                if pair_score > best_score:
                    best_score = pair_score
                    best_pair = (ca, cb, target_dims)
        if best_pair is not None:
            break

    assert best_pair is not None
    clip_a, clip_b, target_dims = best_pair
    labels = [DIMENSION_METADATA[d]["label"] for d in target_dims]
    reason = (
        f"Maximizes expected information gain on {', '.join(labels)} "
        f"while keeping unrelated sonic dimensions balanced."
    )
    return PairSelection(
        clip_a=clip_a,
        clip_b=clip_b,
        selection_reason=reason,
        target_dimensions=target_dims,
    )


# ── Validated Adaptive Question Bank (>= 28 Structured Questions) ────────────


def _opt(
    option_id: str,
    label: str,
    deltas: dict[str, float],
    stated_claim: Optional[dict[str, float]] = None,
    context_tag: Optional[str] = None,
) -> QuestionOption:
    return QuestionOption(
        option_id=option_id,
        label=label,
        dimension_deltas=deltas,
        stated_claim=stated_claim,
        context_tag=context_tag,
    )


VALIDATED_QUESTION_BANK: list[AdaptiveQuestion] = [
    # 1-6: Core Baseline Dimensions
    AdaptiveQuestion(
        question_id="core_vocal_instrumental",
        prompt="When you put music on for yourself, how prominent do you want human vocals to be?",
        category="core",
        target_dimensions=["vocal_vs_instrumental", "lyrical_importance"],
        options=[
            _opt("pure_inst", "Purely instrumental — wordless soundscapes let my mind breathe", {"vocal_vs_instrumental": -0.38, "lyrical_importance": -0.34}, {"vocal_vs_instrumental": 0.12}),
            _opt("voice_texture", "Vocals as texture — a voice in the mix without needing big lyrics", {"vocal_vs_instrumental": 0.06, "lyrical_importance": -0.14}),
            _opt("vocal_led", "Vocal-led songs where melody and phrasing carry the track", {"vocal_vs_instrumental": 0.30, "lyrical_importance": 0.22}, {"vocal_vs_instrumental": 0.80}),
            _opt("lyric_front", "Front-and-center voice and lyrics I can hang onto every line", {"vocal_vs_instrumental": 0.40, "lyrical_importance": 0.40}, {"vocal_vs_instrumental": 0.88}),
        ],
    ),
    AdaptiveQuestion(
        question_id="core_acoustic_electronic",
        prompt="Which sonic world feels closest to home: organic acoustic instruments or synthetic sound design?",
        category="core",
        target_dimensions=["acoustic_vs_electronic", "timbre"],
        options=[
            _opt("pure_acoustic", "Wood, strings, breath, and real rooms — keep electronics minimal", {"acoustic_vs_electronic": -0.38, "timbre": -0.26}, {"acoustic_vs_electronic": 0.14}),
            _opt("warm_hybrid", "Warm hybrid — acoustic core touched with subtle synths", {"acoustic_vs_electronic": -0.10, "timbre": -0.08}),
            _opt("electro_groove", "Electronic textures blended with organic groove", {"acoustic_vs_electronic": 0.18, "timbre": 0.12}),
            _opt("pure_electronic", "Synthesizers, drum machines, and sculpted digital sound design", {"acoustic_vs_electronic": 0.38, "timbre": 0.28}, {"acoustic_vs_electronic": 0.86}),
        ],
    ),
    AdaptiveQuestion(
        question_id="core_energy_intensity",
        prompt="What baseline physical energy do you gravitate toward most days?",
        category="core",
        target_dimensions=["energy", "tempo_preference"],
        options=[
            _opt("still_calm", "Low and weightless — music that lowers my heart rate", {"energy": -0.38, "tempo_preference": -0.26}, {"energy": 0.16}),
            _opt("mid_simmer", "Steady mid-energy simmer — warm momentum without aggression", {"energy": -0.06, "tempo_preference": 0.0}),
            _opt("upbeat_drive", "Upbeat and propulsive — keeps my day moving", {"energy": 0.24, "tempo_preference": 0.22}),
            _opt("high_voltage", "High-voltage impact — intense, surging, loud", {"energy": 0.40, "tempo_preference": 0.28}, {"energy": 0.88}),
        ],
    ),
    AdaptiveQuestion(
        question_id="core_emotional_valence",
        prompt="What emotional color do you reach for most often when choosing music?",
        category="core",
        target_dimensions=["emotional_valence", "atmospheric_preference"],
        options=[
            _opt("dark_shadow", "Dark, brooding, or melancholic — shadows feel honest", {"emotional_valence": -0.38, "atmospheric_preference": 0.22}, {"emotional_valence": 0.16}),
            _opt("bittersweet", "Bittersweet nostalgia — ache mixed with warmth", {"emotional_valence": -0.14, "atmospheric_preference": 0.14}),
            _opt("warm_hopeful", "Grounded warmth and quiet optimism", {"emotional_valence": 0.20, "atmospheric_preference": -0.06}),
            _opt("radiant_joy", "Bright, joyful, celebratory — sunlight in sound", {"emotional_valence": 0.40, "atmospheric_preference": -0.20}, {"emotional_valence": 0.88}),
        ],
    ),
    AdaptiveQuestion(
        question_id="core_rhythm_melody",
        prompt="What grabs your attention first in a track: the rhythmic groove or the harmonic/melodic arc?",
        category="core",
        target_dimensions=["rhythmic_complexity", "melodic_complexity"],
        options=[
            _opt("groove_first", "Syncopated rhythm and pocket — I notice drums and bass immediately", {"rhythmic_complexity": 0.34, "melodic_complexity": -0.10}),
            _opt("melody_first", "Winding melodies and chord changes — harmony hooks me", {"melodic_complexity": 0.36, "rhythmic_complexity": -0.10}),
            _opt("both_intricate", "Both at once — interlocking rhythms and rich harmony", {"rhythmic_complexity": 0.30, "melodic_complexity": 0.30}),
            _opt("minimal_hypnotic", "Simple, hypnotic repetition over complexity", {"rhythmic_complexity": -0.28, "melodic_complexity": -0.28}),
        ],
    ),
    AdaptiveQuestion(
        question_id="core_atmosphere_presence",
        prompt="Do you prefer music that hits dry and right in front of you, or vast and reverberant around you?",
        category="core",
        target_dimensions=["atmospheric_preference", "production_density"],
        options=[
            _opt("dry_punchy", "Dry, crisp, front-row immediacy — every transient clear", {"atmospheric_preference": -0.38, "production_density": -0.12}),
            _opt("balanced_room", "Natural room depth without drowning in reverb", {"atmospheric_preference": -0.06, "production_density": -0.06}),
            _opt("lush_halo", "Lush reverb and floating space around the instruments", {"atmospheric_preference": 0.28, "production_density": 0.18}),
            _opt("cavernous_wall", "Cavernous, immersive atmosphere I can sink inside", {"atmospheric_preference": 0.40, "production_density": 0.28}),
        ],
    ),
    # 7-11: Instrumental Follow-Up Tree (triggered when vocal_vs_instrumental < 0.42)
    AdaptiveQuestion(
        question_id="inst_acoustic_vs_synth",
        prompt="In wordless instrumental music, do you prefer live acoustic ensembles or electronic synthesis?",
        category="instrumental_branch",
        target_dimensions=["acoustic_vs_electronic", "timbre"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "lt", "threshold": 0.42},
        options=[
            _opt("live_acoustic", "Solo piano, strings, or acoustic jazz ensembles", {"acoustic_vs_electronic": -0.36, "timbre": -0.24}),
            _opt("hybrid_score", "Orchestral textures blended with subtle analog electronics", {"acoustic_vs_electronic": 0.0, "timbre": -0.06}),
            _opt("warm_synth", "Warm modular synths, tape loops, and electronic ambience", {"acoustic_vs_electronic": 0.30, "timbre": 0.08}),
            _opt("sharp_electronic", "Crisp IDM, glitch, or driving electronic soundscapes", {"acoustic_vs_electronic": 0.38, "timbre": 0.32}),
        ],
    ),
    AdaptiveQuestion(
        question_id="inst_ambient_vs_rhythmic",
        prompt="Should your instrumental tracks drift weightlessly in atmosphere or lock into a kinetic rhythm?",
        category="instrumental_branch",
        target_dimensions=["atmospheric_preference", "rhythmic_complexity", "tempo_preference"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "lt", "threshold": 0.42},
        options=[
            _opt("beatless_drift", "Beatless or near-beatless — pure drifting atmosphere", {"atmospheric_preference": 0.38, "rhythmic_complexity": -0.34, "tempo_preference": -0.28}),
            _opt("gentle_pulse", "Soft, steady pulse underneath wide textures", {"atmospheric_preference": 0.20, "rhythmic_complexity": -0.08, "tempo_preference": -0.08}),
            _opt("intricate_groove", "Sharp rhythmic interplay like jazz fusion or breakbeats", {"atmospheric_preference": -0.18, "rhythmic_complexity": 0.38, "tempo_preference": 0.16}),
            _opt("driving_motorik", "Relentless forward momentum and locked tempo", {"atmospheric_preference": -0.24, "rhythmic_complexity": 0.20, "tempo_preference": 0.32}),
        ],
    ),
    AdaptiveQuestion(
        question_id="inst_sparse_vs_complex",
        prompt="For instrumental arrangements, do you lean toward sparse solo minimalism or dense multi-layered breadth?",
        category="instrumental_branch",
        target_dimensions=["instrumentation", "production_density", "melodic_complexity"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "lt", "threshold": 0.42},
        options=[
            _opt("solo_minimal", "One or two instruments with lots of silence between notes", {"instrumentation": -0.38, "production_density": -0.34, "melodic_complexity": -0.10}),
            _opt("trio_intimate", "Small chamber or trio interplay where every player is audible", {"instrumentation": -0.12, "production_density": -0.18, "melodic_complexity": 0.24}),
            _opt("rich_ensemble", "Counterpoint across many acoustic or synth voices", {"instrumentation": 0.32, "production_density": 0.20, "melodic_complexity": 0.32}),
            _opt("maximal_wall", "Monumental orchestral or layered sound-wall scale", {"instrumentation": 0.40, "production_density": 0.38, "melodic_complexity": 0.20}),
        ],
    ),
    AdaptiveQuestion(
        question_id="inst_timbre_edge",
        prompt="What instrumental tone feels most magnetic to your ears?",
        category="instrumental_branch",
        target_dimensions=["timbre", "emotional_valence"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "lt", "threshold": 0.42},
        options=[
            _opt("felt_warmth", "Soft felt piano, muted brass, dusty vinyl warmth", {"timbre": -0.36, "emotional_valence": -0.04}),
            _opt("clear_glass", "Clean acoustic resonance and balanced natural tone", {"timbre": 0.04, "emotional_valence": 0.14}),
            _opt("metallic_edge", "Distorted guitars, gritty synths, sharp metallic harmonics", {"timbre": 0.38, "emotional_valence": -0.16}),
        ],
    ),
    AdaptiveQuestion(
        question_id="inst_harmonic_surprise",
        prompt="How adventurous should instrumental chord progressions and scales be?",
        category="instrumental_branch",
        target_dimensions=["melodic_complexity", "novelty_tolerance"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "lt", "threshold": 0.42},
        options=[
            _opt("familiar_loops", "Comforting, cyclical motifs I can zone into effortlessly", {"melodic_complexity": -0.28, "novelty_tolerance": -0.26}),
            _opt("evolving_theme", "A recognizable theme that slowly shifts and unfolds", {"melodic_complexity": 0.16, "novelty_tolerance": 0.10}),
            _opt("unexpected_jazz", "Unexpected key turns, modal shifts, or avant-garde harmony", {"melodic_complexity": 0.38, "novelty_tolerance": 0.34}),
        ],
    ),
    # 12-16: Vocal Follow-Up Tree (triggered when vocal_vs_instrumental > 0.58)
    AdaptiveQuestion(
        question_id="vocal_texture_character",
        prompt="What kind of vocal delivery draws you in fastest?",
        category="vocal_branch",
        target_dimensions=["timbre", "energy", "atmospheric_preference"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "gt", "threshold": 0.58},
        options=[
            _opt("hushed_intimate", "Hushed, breathy, close-mic intimacy", {"timbre": -0.32, "energy": -0.24, "atmospheric_preference": 0.14}),
            _opt("velvet_soul", "Warm, rich, soulful tone with smooth vibrato", {"timbre": -0.24, "energy": 0.04, "atmospheric_preference": -0.06}),
            _opt("crisp_cadence", "Sharp rhythmic cadence, rap flow, or crisp modern pop", {"timbre": 0.28, "energy": 0.24, "atmospheric_preference": -0.24}),
            _opt("gritty_belt", "Raw grit, emotional strain, or soaring high-energy power", {"timbre": 0.34, "energy": 0.34, "atmospheric_preference": -0.10}),
        ],
    ),
    AdaptiveQuestion(
        question_id="vocal_lyrical_depth",
        prompt="How much do the literal meaning and craft of the lyrics matter to your replay value?",
        category="vocal_branch",
        target_dimensions=["lyrical_importance", "melodic_complexity"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "gt", "threshold": 0.58},
        options=[
            _opt("vibe_over_words", "Lyrics barely matter — phonetic melody and mood come first", {"lyrical_importance": -0.38, "melodic_complexity": 0.10}, {"lyrical_importance": 0.15}),
            _opt("hook_lines", "A few memorable chorus lines are enough if the beat hits", {"lyrical_importance": -0.08}),
            _opt("storytelling", "Vivid storytelling, clever wordplay, and emotional specificity", {"lyrical_importance": 0.36, "melodic_complexity": 0.08}, {"lyrical_importance": 0.85}),
            _opt("poetry_first", "Literature in motion — weak lyrics can ruin an otherwise great track", {"lyrical_importance": 0.42}, {"lyrical_importance": 0.92}),
        ],
    ),
    AdaptiveQuestion(
        question_id="vocal_language_openness",
        prompt="How do you feel about vocals in languages you don't speak?",
        category="vocal_branch",
        target_dimensions=["language_preference", "cultural_openness"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "gt", "threshold": 0.58},
        options=[
            _opt("native_only", "I strongly prefer understanding every word immediately", {"language_preference": -0.38, "cultural_openness": -0.20}, {"language_preference": 0.15}),
            _opt("mostly_familiar", "Mostly familiar languages, with rare exceptions for catchy hooks", {"language_preference": -0.12, "cultural_openness": 0.02}),
            _opt("welcome_any", "I love non-native vocals — rhythm and emotion cross borders", {"language_preference": 0.32, "cultural_openness": 0.28}, {"language_preference": 0.82}),
            _opt("seek_multilingual", "I actively seek multilingual and global vocal traditions", {"language_preference": 0.42, "cultural_openness": 0.38}, {"language_preference": 0.90}),
        ],
    ),
    AdaptiveQuestion(
        question_id="vocal_production_density",
        prompt="How should vocals sit inside the production?",
        category="vocal_branch",
        target_dimensions=["production_density", "instrumentation"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "gt", "threshold": 0.58},
        options=[
            _opt("stripped_dry", "Stripped-back acoustic backing — voice bare and exposed", {"production_density": -0.36, "instrumentation": -0.32}),
            _opt("tight_band", "Clean band or beat pocket with breathing room around the voice", {"production_density": -0.08, "instrumentation": 0.04}),
            _opt("stacked_harmonies", "Stacked vocal harmonies, lush synths, and polished layers", {"production_density": 0.34, "instrumentation": 0.24}),
            _opt("submerged_wash", "Voice submerged inside a dense, atmospheric wall of sound", {"production_density": 0.38, "instrumentation": 0.28}),
        ],
    ),
    AdaptiveQuestion(
        question_id="vocal_groove_vs_ballad",
        prompt="Do your favorite vocal tracks make you move or pull you inward?",
        category="vocal_branch",
        target_dimensions=["rhythmic_complexity", "emotional_valence", "tempo_preference"],
        trigger_rule={"dimension": "vocal_vs_instrumental", "op": "gt", "threshold": 0.58},
        options=[
            _opt("inward_slow", "Pull me inward — unhurried, reflective ballads", {"rhythmic_complexity": -0.26, "emotional_valence": -0.20, "tempo_preference": -0.26}),
            _opt("mid_sway", "Easy head-nod sway with emotional lift", {"rhythmic_complexity": 0.10, "emotional_valence": 0.14, "tempo_preference": 0.04}),
            _opt("dance_catharsis", "Full rhythmic bounce — joy or catharsis in motion", {"rhythmic_complexity": 0.34, "emotional_valence": 0.28, "tempo_preference": 0.26}),
        ],
    ),
    # 17-22: Structural, Cultural, Discovery & Tempo/Energy Nuance
    AdaptiveQuestion(
        question_id="disc_familiarity_comfort",
        prompt="When choosing what to play next, how much do you want familiar sonic touchstones vs uncharted territory?",
        category="discovery_branch",
        target_dimensions=["familiarity_preference", "novelty_tolerance"],
        options=[
            _opt("pure_comfort", "Give me familiar comfort patterns I know will hit reliably", {"familiarity_preference": 0.38, "novelty_tolerance": -0.34}, {"familiarity_preference": 0.86, "novelty_tolerance": 0.20}),
            _opt("anchor_plus_twist", "Familiar core with a fresh production twist", {"familiarity_preference": 0.12, "novelty_tolerance": 0.10}),
            _opt("curious_stretch", "Stretch my ears — I enjoy being mildly disoriented at first", {"familiarity_preference": -0.24, "novelty_tolerance": 0.30}),
            _opt("uncharted", "Uncharted territory — surprise me with alien rhythms or structures", {"familiarity_preference": -0.38, "novelty_tolerance": 0.40}, {"familiarity_preference": 0.15, "novelty_tolerance": 0.88}),
        ],
    ),
    AdaptiveQuestion(
        question_id="cult_regional_openness",
        prompt="How excited are you to explore rhythms, scales, and instrumentation outside mainstream Western pop?",
        category="discovery_branch",
        target_dimensions=["cultural_openness", "language_preference", "rhythmic_complexity"],
        options=[
            _opt("home_scene", "I mostly stick to the regional traditions I grew up with", {"cultural_openness": -0.34, "language_preference": -0.24}, {"cultural_openness": 0.18}),
            _opt("occasional_fusion", "I enjoy crossover fusions when the groove feels accessible", {"cultural_openness": 0.10, "rhythmic_complexity": 0.10}),
            _opt("global_crate_digger", "Very excited — Afrobeats, Latin, South Asian, Middle Eastern, East Asian scenes", {"cultural_openness": 0.36, "language_preference": 0.30, "rhythmic_complexity": 0.20}, {"cultural_openness": 0.88}),
        ],
    ),
    AdaptiveQuestion(
        question_id="cult_cross_border_depth",
        prompt="Since you're open to global sounds, what draws you deepest into cross-cultural music?",
        category="context_probe",
        target_dimensions=["cultural_openness", "novelty_tolerance", "lyrical_importance"],
        trigger_rule={"dimension": "cultural_openness", "op": "gt", "threshold": 0.55},
        options=[
            _opt("traditional_roots", "Traditional acoustic instruments and regional vocal phrasing", {"cultural_openness": 0.24, "acoustic_vs_electronic": -0.18, "lyrical_importance": 0.10}),
            _opt("global_club_hybrid", "Modern club hybrids blending regional percussion with electronic bass", {"cultural_openness": 0.22, "novelty_tolerance": 0.18, "acoustic_vs_electronic": 0.16}),
            _opt("indie_crossover", "Independent underground scenes in languages I don't even speak", {"cultural_openness": 0.32, "novelty_tolerance": 0.26, "language_preference": 0.24}),
        ],
    ),
    AdaptiveQuestion(
        question_id="energy_tempo_decouple",
        prompt="Can a song feel intensely powerful to you even at a slow, heavy tempo?",
        category="energy_branch",
        target_dimensions=["energy", "tempo_preference", "timbre"],
        options=[
            _opt("slow_heavy_yes", "Yes — slow, crushing weight hits harder than fast speed", {"energy": 0.24, "tempo_preference": -0.32, "timbre": 0.16}),
            _opt("fast_light_yes", "Actually I love fast, light, nimble tracks that aren't heavy", {"energy": -0.14, "tempo_preference": 0.34, "timbre": -0.10}),
            _opt("both_linked", "For me high energy usually means fast tempo too", {"energy": 0.20, "tempo_preference": 0.24}),
            _opt("low_slow", "I prefer both energy and tempo calm and unhurried", {"energy": -0.28, "tempo_preference": -0.28}),
        ],
    ),
    AdaptiveQuestion(
        question_id="struct_instrumentation_density",
        prompt="Compare these two mixes: raw open space around few instruments vs hyper-polished dense production.",
        category="core",
        target_dimensions=["production_density", "instrumentation", "timbre"],
        options=[
            _opt("raw_sparse", "Raw, unvarnished room sound with minimal layers", {"production_density": -0.36, "instrumentation": -0.28, "timbre": -0.20}, {"production_density": 0.16, "instrumentation": 0.20}),
            _opt("warm_band", "Warm analog studio clarity with moderate layering", {"production_density": -0.06, "instrumentation": 0.12, "timbre": -0.12}),
            _opt("sleek_dense", "Sleek, sculpted, multi-layered modern production", {"production_density": 0.36, "instrumentation": 0.28, "timbre": 0.24}, {"production_density": 0.84}),
        ],
    ),
    AdaptiveQuestion(
        question_id="struct_experimental_tolerance",
        prompt="When a track breaks away from verse-chorus structure into odd time signatures or noise, what's your reaction?",
        category="discovery_branch",
        target_dimensions=["novelty_tolerance", "rhythmic_complexity", "melodic_complexity"],
        options=[
            _opt("prefer_hooks", "I lose patience quickly — give me clear structure and hooks", {"novelty_tolerance": -0.34, "familiarity_preference": 0.24}),
            _opt("subtle_turns", "I appreciate subtle twists inside an accessible frame", {"novelty_tolerance": 0.08, "melodic_complexity": 0.14}),
            _opt("love_leftfield", "I lean in — unusual meters and sonic surprises keep me hooked", {"novelty_tolerance": 0.38, "rhythmic_complexity": 0.24, "melodic_complexity": 0.24}),
        ],
    ),
    AdaptiveQuestion(
        question_id="struct_timbre_warm_vs_bright",
        prompt="Between dusty analog warmth and razor-sharp modern crispness, which texture tires your ears less?",
        category="core",
        target_dimensions=["timbre", "acoustic_vs_electronic"],
        options=[
            _opt("dusty_warm", "Warm tape saturation, mellow lows, rounded edges", {"timbre": -0.38, "acoustic_vs_electronic": -0.14}),
            _opt("balanced_hi_fi", "Natural hi-fi clarity — neither muddy nor piercing", {"timbre": 0.0}),
            _opt("crisp_bright", "Razor-sharp highs, bright synths, or biting distortion", {"timbre": 0.36, "acoustic_vs_electronic": 0.22}),
        ],
    ),
    # 23-27: Context-Splitting Probes (prevent averaging conflicting moods!)
    AdaptiveQuestion(
        question_id="ctx_focus_study",
        prompt="When you need deep focus or study music, what shifts compared to your usual taste?",
        category="context_probe",
        target_dimensions=["vocal_vs_instrumental", "energy", "atmospheric_preference"],
        options=[
            _opt("focus_wordless", "Drop lyrics completely — instrumental, steady, atmospheric", {"vocal_vs_instrumental": -0.20, "atmospheric_preference": 0.16}, context_tag="focus_study"),
            _opt("focus_lofi", "Soft low-energy beats or minimal acoustic loops", {"energy": -0.18, "vocal_vs_instrumental": -0.14}, context_tag="focus_study"),
            _opt("focus_same", "My focus music isn't much different from my everyday listening", {}, context_tag="focus_study"),
        ],
    ),
    AdaptiveQuestion(
        question_id="ctx_exercise_high_energy",
        prompt="During workouts or high-momentum movement, what kind of sound do you switch to?",
        category="context_probe",
        target_dimensions=["energy", "tempo_preference", "rhythmic_complexity"],
        options=[
            _opt("workout_electronic", "Fast, hard-hitting electronic drops or driving tempo", {"energy": 0.22, "tempo_preference": 0.22}, context_tag="exercise_high_energy"),
            _opt("workout_rap_rock", "Aggressive vocals, heavy bass, or fast rhythmic flow", {"energy": 0.20, "rhythmic_complexity": 0.14}, context_tag="exercise_high_energy"),
            _opt("workout_steady", "I don't change much — steady groove works fine", {}, context_tag="exercise_high_energy"),
        ],
    ),
    AdaptiveQuestion(
        question_id="ctx_late_night_unwind",
        prompt="After midnight when winding down alone, what happens to your musical preferences?",
        category="context_probe",
        target_dimensions=["emotional_valence", "energy", "atmospheric_preference"],
        options=[
            _opt("night_dark_ambient", "Slower, darker, more atmospheric and introspective", {"energy": -0.20, "emotional_valence": -0.16, "atmospheric_preference": 0.20}, context_tag="late_night_unwind"),
            _opt("night_warm_acoustic", "Warm, gentle acoustic or soulful ballads", {"energy": -0.18, "acoustic_vs_electronic": -0.14}, context_tag="late_night_unwind"),
            _opt("night_upbeat", "I still stay upbeat or nocturnal-electronic late at night", {"energy": 0.10}, context_tag="late_night_unwind"),
        ],
    ),
    AdaptiveQuestion(
        question_id="ctx_commute_social",
        prompt="In social settings or on a bright daytime commute, what takes priority?",
        category="context_probe",
        target_dimensions=["emotional_valence", "familiarity_preference", "rhythmic_complexity"],
        options=[
            _opt("social_bright_groove", "Brighter mood, danceable groove, and approachable hooks", {"emotional_valence": 0.18, "rhythmic_complexity": 0.16, "familiarity_preference": 0.12}, context_tag="commute_social"),
            _opt("social_lyrical", "Good storytelling or cultural variety to share with others", {"lyrical_importance": 0.12, "cultural_openness": 0.14}, context_tag="commute_social"),
            _opt("social_private", "Headphones on — I keep my personal atmospheric bubble", {"atmospheric_preference": 0.12}, context_tag="commute_social"),
        ],
    ),
    AdaptiveQuestion(
        question_id="ctx_context_sensitivity",
        prompt="Overall, is your music taste one steady core mood, or radically split by what you're doing?",
        category="context_probe",
        target_dimensions=["familiarity_preference", "novelty_tolerance"],
        options=[
            _opt("chameleon", "Radically split — my workout, study, and midnight playlists are totally different worlds", {"novelty_tolerance": 0.12}),
            _opt("anchored_shifts", "Anchored in one core taste, with gentle shifts by hour", {"familiarity_preference": 0.08}),
            _opt("one_core", "Very consistent — I listen to the same sonic world everywhere", {"familiarity_preference": 0.18, "novelty_tolerance": -0.12}),
        ],
    ),
    # 28-32: Contradiction Resolution Probes (triggered when contradictions exist)
    AdaptiveQuestion(
        question_id="probe_contra_acoustic_electronic",
        prompt="We noticed you lean toward acoustic ideals in words, yet gravitated toward electronic clips in audio — what draws you in there?",
        category="contradiction_probe",
        target_dimensions=["acoustic_vs_electronic", "timbre", "production_density"],
        trigger_rule={"contradiction_dimension": "acoustic_vs_electronic"},
        options=[
            _opt("warm_analog_synths", "I enjoy electronic music ONLY when it sounds warm, analog, or organic", {"acoustic_vs_electronic": 0.06, "timbre": -0.22}),
            _opt("electro_rhythm", "It's the rhythmic precision or atmospheric space, not cold synth leads", {"acoustic_vs_electronic": 0.18, "atmospheric_preference": 0.16}),
            _opt("actually_like_electro", "Fair catch — I'm actually more open to electronic music than I assumed", {"acoustic_vs_electronic": 0.28}),
            _opt("still_prefer_acoustic", "That was clip-specific; overall I still strongly prefer acoustic textures", {"acoustic_vs_electronic": -0.28}),
        ],
    ),
    AdaptiveQuestion(
        question_id="probe_contra_vocal_instrumental",
        prompt="Your stated vocal preference differed from the clips you picked — how do vocals actually function for you?",
        category="contradiction_probe",
        target_dimensions=["vocal_vs_instrumental", "lyrical_importance"],
        trigger_rule={"contradiction_dimension": "vocal_vs_instrumental"},
        options=[
            _opt("context_split_vocal", "Depends on context — instrumental for focus, vocals for feeling", {"vocal_vs_instrumental": 0.0}, context_tag="focus_study"),
            _opt("voice_as_inst", "I dislike preachy lyrics, not the human voice used softly as an instrument", {"vocal_vs_instrumental": 0.12, "lyrical_importance": -0.24}),
            _opt("prefer_inst_true", "When I really listen to audio, wordless tracks win for me", {"vocal_vs_instrumental": -0.26}),
            _opt("prefer_vocal_true", "In practice, strong vocals actually pull me in more than I thought", {"vocal_vs_instrumental": 0.26}),
        ],
    ),
    AdaptiveQuestion(
        question_id="probe_contra_energy_tempo",
        prompt="Your picks showed high energy alongside a preference for slower pacing (or vice versa) — which subgenre feel fits best?",
        category="contradiction_probe",
        target_dimensions=["energy", "tempo_preference", "timbre"],
        trigger_rule={"contradiction_dimension": "energy_tempo_tension"},
        options=[
            _opt("heavy_halftime", "Slow & heavy — deep bass, doom, or half-time weight hits hardest", {"energy": 0.24, "tempo_preference": -0.26}),
            _opt("brisk_light", "Fast & airy — quick acoustic or indie tempo without harsh loudness", {"energy": -0.18, "tempo_preference": 0.26}),
            _opt("workout_vs_chill", "That split comes from different moods (workout vs chill)", {}, context_tag="exercise_high_energy"),
        ],
    ),
    AdaptiveQuestion(
        question_id="probe_contra_instrumentation_density",
        prompt="You leaned toward minimal instrumentation yet picked dense layered mixes (or full ensembles raw) — which balance is right?",
        category="contradiction_probe",
        target_dimensions=["instrumentation", "production_density", "atmospheric_preference"],
        trigger_rule={"contradiction_dimension": "instrumentation_density_tension"},
        options=[
            _opt("few_inst_big_reverb", "Few instruments drenched in big atmospheric reverb (like shoegaze/ambient)", {"instrumentation": -0.20, "production_density": 0.22, "atmospheric_preference": 0.28}),
            _opt("many_inst_raw", "Full band or acoustic ensemble recorded raw and unpolished", {"instrumentation": 0.24, "production_density": -0.22}),
            _opt("both_clean", "Actually I just prioritize clear separation regardless of layer count", {"production_density": -0.10}),
        ],
    ),
    AdaptiveQuestion(
        question_id="probe_contra_generic",
        prompt="Some of your audio choices pulled in a different direction from your stated preferences — what explains the contrast?",
        category="contradiction_probe",
        target_dimensions=["novelty_tolerance", "familiarity_preference"],
        trigger_rule={"contradiction_dimension": "any"},
        options=[
            _opt("mood_dependent", "Different listening contexts (focus vs movement vs late night)", {"novelty_tolerance": 0.08}),
            _opt("subgenre_exception", "Specific subgenre exceptions break my usual rules", {"novelty_tolerance": 0.16}),
            _opt("trust_my_ears", "Trust what my ears picked in the audio comparisons", {"novelty_tolerance": 0.10}),
        ],
    ),
]


# ── Contradiction & Context Detector ─────────────────────────────────────────


def _infer_hypothesis(dim: str) -> Literal[
    "subgenre",
    "instrumentation",
    "production",
    "emotional_context",
    "vocal_characteristics",
    "listening_context",
]:
    if dim in ("vocal_vs_instrumental", "lyrical_importance", "language_preference"):
        return "vocal_characteristics"
    if dim in ("instrumentation", "acoustic_vs_electronic"):
        return "instrumentation"
    if dim in ("production_density", "timbre", "atmospheric_preference"):
        return "production"
    if dim in ("energy", "emotional_valence", "tempo_preference"):
        return "emotional_context"
    return "subgenre"


def _resolution_qid_for_dimension(dim: str) -> str:
    if dim == "acoustic_vs_electronic":
        return "probe_contra_acoustic_electronic"
    if dim == "vocal_vs_instrumental":
        return "probe_contra_vocal_instrumental"
    if dim in ("energy", "tempo_preference"):
        return "probe_contra_energy_tempo"
    if dim in ("instrumentation", "production_density"):
        return "probe_contra_instrumentation_density"
    return "probe_contra_generic"


def detect_contradictions(
    state: AssessmentState,
    catalog: Optional[Union[Sequence[Union[AudioClip, Mapping[str, Any]]], Mapping[str, Any]]] = None,
) -> list[ContradictionRecord]:
    """
    Detect:
    1) Stated preference vs audio-observed behavior contradictions
    2) Instrumentation vs production density creative tensions
    3) High-energy vs slow-tempo (or low-energy vs fast-tempo) tensions
    4) Conflicting context signals (kept cleanly separated as ContextPreferenceProfile)
    """
    dims = state.dimensions
    records: list[ContradictionRecord] = []
    resolved_set = set(state.resolved_contradiction_ids)

    # 1. Stated claim vs observed audio/posterior evidence
    for dim, claim in state.stated_claims.items():
        if dim not in dims:
            continue
        est = dims[dim]
        if est.evidence_count < 2:
            continue
        stated_val = _clamp(float(claim.get("value", 0.5)), 0.0, 1.0)
        # Estimate audio-observed direction from salience-weighted comparison history
        obs_val = est.value
        weighted_sum = 0.0
        weight_total = 0.0
        sample_count = 0
        for entry in state.comparison_history:
            resp = entry.get("response")
            if resp not in ("prefer_a", "prefer_b"):
                continue
            if "clip_a_features" in entry and "clip_b_features" in entry:
                f_win = entry["clip_a_features"] if resp == "prefer_a" else entry["clip_b_features"]
                f_lose = entry["clip_b_features"] if resp == "prefer_a" else entry["clip_a_features"]
            else:
                cid = entry["clip_a_id"] if resp == "prefer_a" else entry["clip_b_id"]
                other_cid = entry["clip_b_id"] if resp == "prefer_a" else entry["clip_a_id"]
                try:
                    f_win = _resolve_clip(cid, catalog=catalog, audio_source=state.audio_source).features
                    f_lose = _resolve_clip(other_cid, catalog=catalog, audio_source=state.audio_source).features
                except Exception:
                    continue
            diff = abs(float(f_win.get(dim, 0.5)) - float(f_lose.get(dim, 0.5)))
            if diff >= 0.35:
                weighted_sum += float(f_win.get(dim, 0.5)) * diff
                weight_total += diff
                sample_count += 1
        if sample_count >= 2 and weight_total > 0.0:
            obs_val = weighted_sum / weight_total

        gap = abs(stated_val - obs_val)
        if gap >= 0.30:
            cid = f"contra_stated_{dim}"
            meta = DIMENSION_METADATA[dim]
            records.append(
                ContradictionRecord(
                    id=cid,
                    dimension=dim,
                    stated_preference=round(stated_val, 4),
                    observed_preference=round(obs_val, 4),
                    severity=round(_clamp(gap / 0.85, 0.0, 1.0), 4),
                    hypothesis=_infer_hypothesis(dim),
                    description=(
                        f"Stated {meta['label']} ({stated_val:.2f}) diverges from audio choices ({obs_val:.2f})."
                    ),
                    resolved=cid in resolved_set,
                    resolution_question_id=_resolution_qid_for_dimension(dim),
                )
            )

    # 2. Instrumentation vs production density tension
    inst = dims["instrumentation"]
    prod = dims["production_density"]
    if inst.evidence_count >= 2 and prod.evidence_count >= 2:
        gap = abs(inst.value - prod.value)
        if gap >= 0.36:
            cid = "contra_instrumentation_density"
            records.append(
                ContradictionRecord(
                    id=cid,
                    dimension="production_density",
                    stated_preference=round(inst.value, 4),
                    observed_preference=round(prod.value, 4),
                    severity=round(_clamp(gap / 0.85, 0.0, 1.0), 4),
                    hypothesis="production",
                    description=(
                        f"Instrumentation richness ({inst.value:.2f}) contrasts sharply with "
                        f"production density ({prod.value:.2f}), suggesting atmospheric layering or raw ensemble taste."
                    ),
                    resolved=cid in resolved_set,
                    resolution_question_id="probe_contra_instrumentation_density",
                )
            )

    # 3. High-energy vs tempo tension
    en = dims["energy"]
    tp = dims["tempo_preference"]
    if en.evidence_count >= 2 and tp.evidence_count >= 2:
        gap = abs(en.value - tp.value)
        if gap >= 0.36:
            cid = "contra_energy_tempo"
            records.append(
                ContradictionRecord(
                    id=cid,
                    dimension="tempo_preference",
                    stated_preference=round(en.value, 4),
                    observed_preference=round(tp.value, 4),
                    severity=round(_clamp(gap / 0.85, 0.0, 1.0), 4),
                    hypothesis="subgenre",
                    description=(
                        f"Energy ({en.value:.2f}) diverges from tempo preference ({tp.value:.2f}), "
                        f"pointing to heavy half-time or brisk low-intensity subgenres."
                    ),
                    resolved=cid in resolved_set,
                    resolution_question_id="probe_contra_energy_tempo",
                )
            )

    # 4. Context divergence check (high spread across context_evidence)
    if len(state.context_evidence) >= 2:
        for dim in ("energy", "vocal_vs_instrumental", "emotional_valence", "atmospheric_preference"):
            ctx_vals = [
                (ctx_name, ctx_data["overrides"][dim])
                for ctx_name, ctx_data in state.context_evidence.items()
                if dim in ctx_data.get("overrides", {})
            ]
            if len(ctx_vals) >= 2:
                vals_only = [v for _, v in ctx_vals]
                spread = max(vals_only) - min(vals_only)
                if spread >= 0.25:
                    cid = f"contra_context_{dim}"
                    hi_ctx, hi_val = max(ctx_vals, key=lambda x: x[1])
                    lo_ctx, lo_val = min(ctx_vals, key=lambda x: x[1])
                    records.append(
                        ContradictionRecord(
                            id=cid,
                            dimension=dim,
                            stated_preference=round(lo_val, 4),
                            observed_preference=round(hi_val, 4),
                            severity=round(_clamp(spread / 0.85, 0.0, 1.0), 4),
                            hypothesis="listening_context",
                            description=(
                                f"{DIMENSION_METADATA[dim]['label']} splits cleanly across contexts: "
                                f"{lo_ctx} ({lo_val:.2f}) vs {hi_ctx} ({hi_val:.2f})."
                            ),
                            # Context splits are inherently explained once captured into ContextPreferenceProfile
                            resolved=True,
                            resolution_question_id="ctx_context_sensitivity",
                        )
                    )

    state.contradictions = records
    return records


def build_context_profiles(state: AssessmentState) -> dict[str, ContextPreferenceProfile]:
    """Assemble ContextPreferenceProfile objects from recorded context evidence."""
    profiles: dict[str, ContextPreferenceProfile] = {}
    for ctx_name, data in state.context_evidence.items():
        overrides = {
            dim: round(_clamp(val, 0.0, 1.0), 4)
            for dim, val in (data.get("overrides") or {}).items()
            if dim in DIMENSION_NAMES
        }
        ev_count = int(data.get("evidence_count", 0))
        if overrides:
            highlights = ", ".join(
                f"{DIMENSION_METADATA[d]['label']}: {v:.2f}" for d, v in list(overrides.items())[:3]
            )
            summary = f"{ctx_name} profile calibrated ({highlights})."
        else:
            summary = f"{ctx_name} aligns closely with core baseline."
        profiles[ctx_name] = ContextPreferenceProfile(
            context_name=ctx_name,
            dimension_overrides=overrides,
            evidence_count=ev_count,
            summary=summary,
        )
    return profiles


# ── Adaptive Question Selection & Answer Processing ──────────────────────────


def _question_trigger_matches(state: AssessmentState, q: AdaptiveQuestion) -> tuple[bool, float]:
    """Evaluate deterministic trigger rule for a question; returns (eligible, priority_bonus)."""
    rule = q.trigger_rule or {}
    if not rule:
        return True, 0.0

    if "contradiction_dimension" in rule:
        target = rule["contradiction_dimension"]
        unresolved = [c for c in state.contradictions if not c.resolved]
        if not unresolved:
            return False, 0.0
        if target == "any":
            return True, 2.2
        if target == "energy_tempo_tension" and any(c.id == "contra_energy_tempo" for c in unresolved):
            return True, 3.0
        if target == "instrumentation_density_tension" and any(c.id == "contra_instrumentation_density" for c in unresolved):
            return True, 3.0
        if any(c.dimension == target for c in unresolved):
            return True, 3.2
        return False, 0.0

    dim = rule.get("dimension")
    if dim and dim in state.dimensions:
        est = state.dimensions[dim]
        if est.evidence_count < 1:
            return False, 0.0
        op = rule.get("op")
        thresh = float(rule.get("threshold", 0.5))
        if op == "lt" and est.value < thresh:
            return True, 0.40
        if op == "gt" and est.value > thresh:
            return True, 0.40
        return False, 0.0

    return True, 0.0


def select_next_question(state: AssessmentState) -> Optional[AdaptiveQuestion]:
    """
    Select the next unasked adaptive question from VALIDATED_QUESTION_BANK.
    Never repeats a question in `asked_question_ids`.
    Prioritizes:
      1) Unresolved contradiction probes
      2) Triggered conditional follow-up trees (e.g. vocal vs instrumental branches)
      3) High-uncertainty / unprobed dimensions & context splits
    """
    asked = set(state.asked_question_ids)
    candidates: list[tuple[float, int, AdaptiveQuestion]] = []

    for idx, q in enumerate(VALIDATED_QUESTION_BANK):
        if q.question_id in asked:
            continue
        eligible, trigger_bonus = _question_trigger_matches(state, q)
        if not eligible:
            continue

        # Score by uncertainty of target dimensions + ambiguity boost
        dim_score = 0.0
        for d in q.target_dimensions:
            est = state.dimensions[d]
            u_norm = est.uncertainty / PRIOR_SIGMA
            amb = min(1.5, state.ambiguous_dimensions.get(d, 0.0))
            uncovered = 0.35 if est.evidence_count == 0 else 0.0
            dim_score += u_norm + 0.3 * amb + uncovered
        dim_score /= max(1, len(q.target_dimensions))

        # Slight preference for core questions early, context probes mid-way
        category_bonus = 0.0
        if q.category == "core" and len(asked) < 4:
            category_bonus = 0.45
        elif q.category == "context_probe" and state.comparisons_completed >= 4:
            category_bonus = 0.35

        # Context-relevant probe prioritization when user supplied seeds/preferences
        context_probe_bonus = 0.0
        target_set = set(q.target_dimensions)
        if state.preferred_languages or state.preferred_regions:
            if q.question_id in ("vocal_language_openness", "cult_cross_border_depth", "cult_regional_openness"):
                context_probe_bonus += 1.15
            elif target_set & {"cultural_openness", "language_preference"}:
                context_probe_bonus += 0.75
        if state.seed_artists:
            if target_set & {"familiarity_preference", "timbre", "vocal_vs_instrumental"}:
                context_probe_bonus += 0.40
        if state.mood_focus:
            mood_l = state.mood_focus.lower()
            if any(k in mood_l for k in ("focus", "study")) and q.question_id == "ctx_focus_study":
                context_probe_bonus += 1.15
            elif any(k in mood_l for k in ("workout", "run", "gym", "exercise")) and q.question_id == "ctx_exercise_high_energy":
                context_probe_bonus += 1.15
            elif any(k in mood_l for k in ("night", "calm", "chill", "unwind", "sleep")) and q.question_id == "ctx_late_night_unwind":
                context_probe_bonus += 1.15
            elif any(k in mood_l for k in ("social", "commute", "drive", "party")) and q.question_id == "ctx_commute_social":
                context_probe_bonus += 1.15
            elif target_set & {"emotional_valence", "energy"}:
                context_probe_bonus += 0.40

        # Adaptive follow-up boost when user shows strong vocal/instrumental or cultural openness lean
        vocal_est = state.dimensions["vocal_vs_instrumental"]
        if vocal_est.evidence_count >= 1 and abs(vocal_est.value - 0.5) >= 0.15:
            if vocal_est.value < 0.38 and q.category == "instrumental_branch":
                context_probe_bonus += 0.55
            elif vocal_est.value > 0.62 and q.category == "vocal_branch":
                context_probe_bonus += 0.55
        cult_est = state.dimensions["cultural_openness"]
        if cult_est.evidence_count >= 1 and cult_est.value > 0.62 and q.question_id == "cult_cross_border_depth":
            context_probe_bonus += 0.65

        total_score = trigger_bonus + dim_score + category_bonus + context_probe_bonus
        candidates.append((total_score, -idx, q))

    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return candidates[0][2].model_copy(deep=True)


def _free_text_deltas(text: str) -> dict[str, float]:
    """Deterministic keyword fallback deltas when user provides free text without structured option."""
    lower = text.lower()
    deltas: dict[str, float] = {}
    if any(w in lower for w in ("acoustic", "guitar", "piano", "folk", "wood", "organic")):
        deltas["acoustic_vs_electronic"] = -0.25
    if any(w in lower for w in ("synth", "electronic", "techno", "edm", "bass")):
        deltas["acoustic_vs_electronic"] = 0.25
    if any(w in lower for w in ("instrumental", "wordless", "no lyrics", "ambient")):
        deltas["vocal_vs_instrumental"] = -0.28
    if any(w in lower for w in ("lyrics", "vocals", "singing", "story", "rap")):
        deltas["vocal_vs_instrumental"] = 0.25
        deltas["lyrical_importance"] = 0.22
    if any(w in lower for w in ("fast", "intense", "heavy", "workout", "loud")):
        deltas["energy"] = 0.22
        deltas["tempo_preference"] = 0.18
    if any(w in lower for w in ("calm", "slow", "soft", "chill", "sleep", "unwind")):
        deltas["energy"] = -0.22
        deltas["tempo_preference"] = -0.18
    if any(w in lower for w in ("dark", "sad", "melanchol", "brooding")):
        deltas["emotional_valence"] = -0.22
    if any(w in lower for w in ("happy", "bright", "joy", "uplift", "sunny")):
        deltas["emotional_valence"] = 0.22
    return deltas


def process_question_answer(
    state: AssessmentState,
    question_id: str,
    option_id: Optional[str] = None,
    free_text: Optional[str] = None,
    is_replay: bool = False,
    interaction_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    Apply a structured (and/or free-text) question answer to the assessment state.
    Respects `is_replay=True` idempotency and pushes snapshot for `step_back`.
    """
    question = next((q for q in VALIDATED_QUESTION_BANK if q.question_id == question_id), None)
    if question is None:
        raise ValueError(f"Unknown question_id '{question_id}'")

    if is_replay or (interaction_id and interaction_id in state.processed_interaction_ids):
        state.replay_count += 1
        return {"mutated": False, "is_replay": True, "question_id": question_id}

    chosen_option: Optional[QuestionOption] = None
    if option_id is not None:
        chosen_option = next((o for o in question.options if o.option_id == option_id), None)
        if chosen_option is None:
            raise ValueError(f"Invalid option_id '{option_id}' for question '{question_id}'")

    # Capture undo snapshot BEFORE mutating state (including processed_interaction_ids)
    state.history_stack.append(
        _snapshot_state(
            state,
            {
                "type": "question",
                "question_id": question_id,
                "option_id": option_id,
                "free_text": free_text,
            },
        )
    )
    if interaction_id:
        state.processed_interaction_ids.append(interaction_id)
    state.preserved_answer = None

    if question_id not in state.asked_question_ids:
        state.asked_question_ids.append(question_id)

    deltas: dict[str, float] = {}
    if chosen_option is not None:
        deltas.update(chosen_option.dimension_deltas)
    elif free_text:
        deltas.update(_free_text_deltas(free_text))

    # Context-scoped options update ContextPreferenceProfile without diluting global dimensions
    is_context_scoped = bool(
        chosen_option
        and chosen_option.context_tag
        and not chosen_option.stated_claim
        and question.category in ("context_probe", "contradiction_probe")
    )
    if is_context_scoped and chosen_option is not None:
        ctx_name = chosen_option.context_tag  # type: ignore[assignment]
        ctx_entry = state.context_evidence.setdefault(ctx_name, {"overrides": {}, "evidence_count": 0})
        overrides = dict(ctx_entry["overrides"])
        for dim, delta in deltas.items():
            base_val = state.dimensions[dim].value
            overrides[dim] = round(_clamp(base_val + delta, 0.0, 1.0), 4)
        ctx_entry["overrides"] = overrides
        ctx_entry["evidence_count"] = int(ctx_entry.get("evidence_count", 0)) + 1
    else:
        lr = state.config.question_learning_rate
        for dim, delta in deltas.items():
            if dim not in state.dimensions:
                continue
            target = _clamp(0.5 + delta, 0.04, 0.96)
            weight = max(0.35, min(2.0, abs(delta) * 2.2)) * (lr / 2.0)
            state.dimensions[dim] = _apply_beta_evidence(state.dimensions[dim], target, weight=weight)
            label = chosen_option.label if chosen_option else (free_text or "")[:60]
            state.observation_notes.setdefault(dim, []).append(f"Answered '{question.question_id}': {label}")

    if chosen_option and chosen_option.stated_claim:
        for dim, claimed_val in chosen_option.stated_claim.items():
            state.stated_claims[dim] = {
                "value": _clamp(float(claimed_val), 0.0, 1.0),
                "source_question_id": question_id,
                "option_id": chosen_option.option_id,
                "label": chosen_option.label,
            }

    # Resolve matching contradiction if this was a contradiction probe
    if question.category == "contradiction_probe":
        rule = question.trigger_rule or {}
        target = rule.get("contradiction_dimension")
        for rec in state.contradictions:
            if (
                target == "any"
                or rec.dimension == target
                or (target == "energy_tempo_tension" and rec.id == "contra_energy_tempo")
                or (target == "instrumentation_density_tension" and rec.id == "contra_instrumentation_density")
                or rec.resolution_question_id == question_id
            ):
                if rec.id not in state.resolved_contradiction_ids:
                    state.resolved_contradiction_ids.append(rec.id)

    state.question_history.append(
        {
            "question_id": question_id,
            "option_id": option_id,
            "free_text": free_text,
            "deltas": deltas,
        }
    )

    detect_contradictions(state)
    return {
        "mutated": True,
        "is_replay": False,
        "question_id": question_id,
        "applied_deltas": deltas,
    }


# ── Confidence-Based Stopping Criteria ───────────────────────────────────────


def evaluate_stopping(
    state: AssessmentState,
    config: Optional[AssessmentConfig] = None,
    user_finished: bool = False,
) -> StoppingEvaluation:
    """
    Evaluate stopping readiness from posterior confidence, dimension uncertainty,
    and unresolved contradictions without assuming a fixed assessment length.
    """
    cfg = config or state.config
    done = state.comparisons_completed
    dims = state.dimensions

    confidences = [dims[d].confidence for d in DIMENSION_NAMES]
    uncertainties = [dims[d].uncertainty for d in DIMENSION_NAMES]
    mean_conf = round(float(np.mean(confidences)), 4)
    max_unc = round(float(np.max(uncertainties)), 4)

    uncertain_dims = [
        d for d in DIMENSION_NAMES
        if dims[d].confidence < cfg.confidence_threshold or dims[d].uncertainty > cfg.max_uncertainty
    ]
    unresolved = [c.id for c in state.contradictions if not c.resolved]
    asked_set = set(state.asked_question_ids)
    has_actionable_probe = any(
        q.category == "contradiction_probe"
        and q.question_id not in asked_set
        and _question_trigger_matches(state, q)[0]
        for q in VALIDATED_QUESTION_BANK
    )

    if user_finished or state.user_finished:
        ready = True
        reason: Literal[
            "early_confidence_reached",
            "max_comparisons_reached",
            "user_finished",
            "continue_uncertain_dimensions",
            "continue_resolve_contradiction",
        ] = "user_finished"
    elif done >= cfg.max_comparisons:
        ready = True
        reason = "max_comparisons_reached"
    elif done < cfg.min_comparisons:
        ready = False
        reason = "continue_uncertain_dimensions"
    elif unresolved and has_actionable_probe:
        ready = False
        reason = "continue_resolve_contradiction"
    elif mean_conf >= cfg.confidence_threshold and max_unc <= cfg.max_uncertainty and len(uncertain_dims) == 0:
        ready = True
        reason = "early_confidence_reached"
    else:
        ready = False
        reason = "continue_uncertain_dimensions"

    if ready:
        rem_range = (0, 0)
    else:
        cap = max(0, cfg.max_comparisons - done)
        min_rem = max(1, max(cfg.min_comparisons - done, math.ceil(len(uncertain_dims) / 3.0)))
        if unresolved and min_rem < 1:
            min_rem = 1
        min_rem = min(min_rem, cap)
        est_needed = max(min_rem, math.ceil(len(uncertain_dims) * 0.9) + (2 if unresolved else 0))
        norm_rem = max(min_rem, cfg.normal_max - done)
        max_rem = min(cap, max(est_needed, norm_rem if done < cfg.normal_max else est_needed))
        rem_range = (int(min_rem), int(max(min_rem, max_rem)))

    return StoppingEvaluation(
        comparisons_completed=done,
        estimated_remaining_range=rem_range,
        mean_confidence=mean_conf,
        max_uncertainty_observed=max_unc,
        uncertain_dimensions=uncertain_dims,
        unresolved_contradictions=unresolved,
        ready_to_stop=ready,
        stop_reason=reason,
    )


def build_assessment_profile(state: AssessmentState) -> SonicDNAProfileV2:
    """Compile the current AssessmentState into a validated SonicDNAProfileV2."""
    detect_contradictions(state)
    ctx_profiles = build_context_profiles(state)
    return build_profile_v2(
        dimensions=state.dimensions,
        contradictions=state.contradictions,
        context_profiles=ctx_profiles,
        observation_notes=state.observation_notes,
        implicit_signals={"skip": state.skipped_count, "replay": state.replay_count},
    )


def get_personalized_assessment_insights(state: AssessmentState) -> dict[str, Any]:
    """
    Synthesize personalized discovery insights from the user's current
    AssessmentState responses, dimensions, and optional context seeds.
    """
    dims = state.dimensions
    vocal_val = dims["vocal_vs_instrumental"].value
    lyric_val = dims["lyrical_importance"].value

    if vocal_val <= 0.36:
        vocal_preference_summary = (
            "Instrumental-leaning — gravitates toward wordless textures, arrangement space, and timbre over lead vocals."
        )
    elif vocal_val >= 0.64:
        if lyric_val >= 0.60:
            vocal_preference_summary = (
                "Vocal & lyric-forward — drawn to expressive singing, narrative phrasing, and upfront vocal presence."
            )
        else:
            vocal_preference_summary = (
                "Vocal-led — prefers human voice and melodic phrasing as the central anchor of a track."
            )
    else:
        vocal_preference_summary = (
            "Balanced vocal/instrumental — equally receptive to vocal-led songs and atmospheric instrumental passages."
        )

    ranked_dims = sorted(
        DIMENSION_NAMES,
        key=lambda d: (abs(dims[d].value - 0.5) * (0.5 + 0.5 * dims[d].confidence), dims[d].confidence),
        reverse=True,
    )
    top_dimensions: list[dict[str, Any]] = []
    for dim in ranked_dims[:4]:
        est = dims[dim]
        meta = DIMENSION_METADATA.get(dim, {})
        direction = (
            meta.get("high_label", "high")
            if est.value >= 0.5
            else meta.get("low_label", "low")
        )
        top_dimensions.append(
            {
                "dimension": dim,
                "label": meta.get("label", dim),
                "value": round(est.value, 4),
                "confidence": round(est.confidence, 4),
                "direction": direction,
            }
        )

    hidden_gem_traits: list[str] = []
    if dims["novelty_tolerance"].value >= 0.58:
        hidden_gem_traits.append("High novelty appetite — receptive to fresh, under-the-radar independent releases")
    if dims["cultural_openness"].value >= 0.58 or state.preferred_languages:
        hidden_gem_traits.append("Cross-cultural openness — explores regional scenes beyond mainstream charts")
    if dims["atmospheric_preference"].value >= 0.58:
        hidden_gem_traits.append("Atmospheric depth — values immersive mood and nocturnal production detail")
    if dims["rhythmic_complexity"].value >= 0.58 or dims["melodic_complexity"].value >= 0.58:
        hidden_gem_traits.append("Structural curiosity — welcomes intricate rhythms and unconventional arrangements")
    if dims["familiarity_preference"].value <= 0.42:
        hidden_gem_traits.append("Discovery-first mindset — prefers unfamiliar gems over well-worn radio staples")
    if not hidden_gem_traits:
        top_d = top_dimensions[0] if top_dimensions else {"label": "Sonic Balance", "direction": "balanced"}
        hidden_gem_traits.append(
            f"Curated {top_d['label'].lower()} focus ({top_d['direction']}) — tailored for selective deep-cut discovery"
        )

    prompt_parts: list[str] = []
    if state.mood_focus:
        prompt_parts.append(f"{state.mood_focus} mood")
    if vocal_val <= 0.36:
        prompt_parts.append("instrumental and textural tracks")
    elif vocal_val >= 0.64:
        prompt_parts.append("vocal-led tracks")
    else:
        prompt_parts.append("balanced vocal and instrumental tracks")

    if dims["energy"].value >= 0.62:
        prompt_parts.append("with driving energy")
    elif dims["energy"].value <= 0.38:
        prompt_parts.append("with calm, unhurried pacing")

    if dims["acoustic_vs_electronic"].value <= 0.38:
        prompt_parts.append("and warm acoustic instrumentation")
    elif dims["acoustic_vs_electronic"].value >= 0.62:
        prompt_parts.append("and sculpted electronic production")

    if state.preferred_languages:
        prompt_parts.append(f"in {', '.join(state.preferred_languages[:3])}")
    if state.seed_artists:
        prompt_parts.append(f"inspired by {', '.join(state.seed_artists[:3])}")

    discovery_prompt = "Discover " + " ".join(prompt_parts) + "."

    return {
        "seed_artists": list(state.seed_artists),
        "preferred_languages": list(state.preferred_languages),
        "preferred_regions": list(state.preferred_regions),
        "mood_focus": state.mood_focus,
        "vocal_preference_summary": vocal_preference_summary,
        "top_dimensions": top_dimensions,
        "hidden_gem_traits": hidden_gem_traits,
        "discovery_prompt": discovery_prompt,
    }
