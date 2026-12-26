"""
SonicDNA Preference Schema v2.0 (Departments A & C)
---------------------------------------------------
Versioned 16-dimension musical preference representation with Beta posterior
uncertainty tracking, contradiction records, context-specific profiles,
non-hardcoded canonical 7-archetype blending, legacy 7D genome projection,
and explicit vs implicit feedback signal separation.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Literal, Mapping, Optional, Union

from pydantic import BaseModel, Field, field_validator

try:
    from engine import ARCHETYPES, CLUSTER_CENTROIDS
except ImportError:
    from backend.engine import ARCHETYPES, CLUSTER_CENTROIDS


SCHEMA_VERSION = "2.0"

PRIOR_ALPHA = 1.5
PRIOR_BETA = 1.5
PRIOR_SIGMA = math.sqrt((PRIOR_ALPHA * PRIOR_BETA) / (((PRIOR_ALPHA + PRIOR_BETA) ** 2) * (PRIOR_ALPHA + PRIOR_BETA + 1.0)))

DIMENSION_NAMES: tuple[str, ...] = (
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

LEGACY_7D_FEATURES: tuple[str, ...] = (
    "danceability",
    "energy",
    "valence",
    "acousticness",
    "instrumentalness",
    "speechiness",
    "tempo",
)

DIMENSION_METADATA: dict[str, dict[str, str]] = {
    "energy": {
        "label": "Energy Intensity",
        "low_label": "Calm & Ambient",
        "high_label": "High-Voltage & Intense",
        "category": "sonic",
        "description": "Preferred physical intensity, drive, and dynamic punch.",
    },
    "emotional_valence": {
        "label": "Emotional Valence",
        "low_label": "Dark & Melancholic",
        "high_label": "Bright & Uplifting",
        "category": "sonic",
        "description": "Preferred emotional tone from somber introspection to radiant joy.",
    },
    "acoustic_vs_electronic": {
        "label": "Acoustic vs Electronic",
        "low_label": "Acoustic & Organic",
        "high_label": "Electronic & Synthetic",
        "category": "sonic",
        "description": "Balance between live acoustic instruments and synthetic/electronic sound design.",
    },
    "vocal_vs_instrumental": {
        "label": "Vocal vs Instrumental",
        "low_label": "Purely Instrumental",
        "high_label": "Vocal-Centered",
        "category": "sonic",
        "description": "Preference for wordless instrumental focus versus vocal-led expression.",
    },
    "rhythmic_complexity": {
        "label": "Rhythmic Complexity",
        "low_label": "Steady & Minimal Pulse",
        "high_label": "Syncopated & Intricate Groove",
        "category": "structural",
        "description": "Appetite for polyrhythms, syncopation, and kinetic beat variation.",
    },
    "melodic_complexity": {
        "label": "Melodic Complexity",
        "low_label": "Minimal & Repetitive Motifs",
        "high_label": "Intricate Harmonic Motion",
        "category": "structural",
        "description": "Preference for simple hooks versus winding melodies and rich harmony.",
    },
    "instrumentation": {
        "label": "Instrumentation Richness",
        "low_label": "Sparse & Solo",
        "high_label": "Multi-Layered Ensemble",
        "category": "structural",
        "description": "Scale of arrangement from solo/trio minimalism to full ensemble breadth.",
    },
    "timbre": {
        "label": "Timbral Texture",
        "low_label": "Warm & Rounded",
        "high_label": "Crisp, Bright & Edgy",
        "category": "sonic",
        "description": "Preference for warm analog/woody tones versus sharp, glassy, or distorted edges.",
    },
    "production_density": {
        "label": "Production Density",
        "low_label": "Raw & Open Space",
        "high_label": "Dense & Layered Mix",
        "category": "structural",
        "description": "Preference for unpolished room air versus tightly stacked wall-of-sound production.",
    },
    "tempo_preference": {
        "label": "Tempo Pace",
        "low_label": "Slow & Patient",
        "high_label": "Fast & Kinetic",
        "category": "sonic",
        "description": "Preferred rhythmic pace independent of harmonic weight.",
    },
    "lyrical_importance": {
        "label": "Lyrical Importance",
        "low_label": "Texture Over Words",
        "high_label": "Story & Lyric Driven",
        "category": "structural",
        "description": "How strongly storytelling, poetry, and explicit meaning anchor enjoyment.",
    },
    "familiarity_preference": {
        "label": "Familiarity Anchor",
        "low_label": "Uncharted & Surprising",
        "high_label": "Comfort & Familiar Touchstones",
        "category": "discovery",
        "description": "Preference for recognizable patterns and comfort listens versus unknown territory.",
    },
    "cultural_openness": {
        "label": "Cultural Openness",
        "low_label": "Single-Tradition Focus",
        "high_label": "Global & Cross-Cultural",
        "category": "cultural",
        "description": "Appetite for rhythms, scales, and traditions across global music scenes.",
    },
    "language_preference": {
        "label": "Language Openness",
        "low_label": "Native / Familiar Language",
        "high_label": "Multilingual & Non-Native",
        "category": "cultural",
        "description": "Openness to vocals in unfamiliar or multiple languages.",
    },
    "novelty_tolerance": {
        "label": "Novelty Tolerance",
        "low_label": "Conventional & Predictable",
        "high_label": "Experimental & Boundary-Pushing",
        "category": "discovery",
        "description": "Willingness to embrace left-field structures and unfamiliar sonic experiments.",
    },
    "atmospheric_preference": {
        "label": "Atmospheric Immersion",
        "low_label": "Direct & Front-Row Punchy",
        "high_label": "Spacious & Atmospheric",
        "category": "sonic",
        "description": "Preference for dry immediate presence versus cavernous reverb and mood immersion.",
    },
}

CONTRADICTION_HYPOTHESES = (
    "subgenre",
    "instrumentation",
    "production",
    "emotional_context",
    "vocal_characteristics",
    "listening_context",
)

CANONICAL_CONTEXT_NAMES = (
    "focus_study",
    "exercise_high_energy",
    "late_night_unwind",
    "commute_social",
)

EXPLICIT_FEEDBACK_SIGNALS = (
    "like",
    "dislike",
    "save",
    "skip",
    "replay",
    "more_like_this",
    "less_like_this",
    "too_familiar",
    "too_experimental",
)

# Genre feature prototypes in [0, 1] over core 16D dimensions for transparent
# mathematical genre affinity scoring (no hardcoded user lookup).
_GENRE_PROTOTYPES: dict[str, dict[str, float]] = {
    "Ambient / Cinematic": {
        "energy": 0.25, "emotional_valence": 0.28, "acoustic_vs_electronic": 0.55,
        "vocal_vs_instrumental": 0.10, "rhythmic_complexity": 0.22, "melodic_complexity": 0.55,
        "instrumentation": 0.62, "timbre": 0.35, "production_density": 0.58,
        "tempo_preference": 0.25, "lyrical_importance": 0.10, "atmospheric_preference": 0.92,
    },
    "Electronic / Club": {
        "energy": 0.85, "emotional_valence": 0.55, "acoustic_vs_electronic": 0.95,
        "vocal_vs_instrumental": 0.28, "rhythmic_complexity": 0.72, "melodic_complexity": 0.45,
        "instrumentation": 0.65, "timbre": 0.82, "production_density": 0.82,
        "tempo_preference": 0.82, "lyrical_importance": 0.18, "atmospheric_preference": 0.45,
    },
    "Folk / Acoustic": {
        "energy": 0.28, "emotional_valence": 0.42, "acoustic_vs_electronic": 0.08,
        "vocal_vs_instrumental": 0.72, "rhythmic_complexity": 0.30, "melodic_complexity": 0.55,
        "instrumentation": 0.25, "timbre": 0.22, "production_density": 0.20,
        "tempo_preference": 0.35, "lyrical_importance": 0.82, "atmospheric_preference": 0.42,
    },
    "Indie / Alternative": {
        "energy": 0.52, "emotional_valence": 0.38, "acoustic_vs_electronic": 0.42,
        "vocal_vs_instrumental": 0.68, "rhythmic_complexity": 0.48, "melodic_complexity": 0.60,
        "instrumentation": 0.55, "timbre": 0.45, "production_density": 0.55,
        "tempo_preference": 0.52, "lyrical_importance": 0.68, "atmospheric_preference": 0.72,
    },
    "Hip-Hop / Rap": {
        "energy": 0.70, "emotional_valence": 0.52, "acoustic_vs_electronic": 0.72,
        "vocal_vs_instrumental": 0.90, "rhythmic_complexity": 0.78, "melodic_complexity": 0.35,
        "instrumentation": 0.48, "timbre": 0.65, "production_density": 0.62,
        "tempo_preference": 0.52, "lyrical_importance": 0.92, "atmospheric_preference": 0.30,
    },
    "Pop / Funk": {
        "energy": 0.76, "emotional_valence": 0.85, "acoustic_vs_electronic": 0.65,
        "vocal_vs_instrumental": 0.82, "rhythmic_complexity": 0.68, "melodic_complexity": 0.50,
        "instrumentation": 0.60, "timbre": 0.68, "production_density": 0.72,
        "tempo_preference": 0.68, "lyrical_importance": 0.52, "atmospheric_preference": 0.30,
    },
    "Jazz / Fusion": {
        "energy": 0.48, "emotional_valence": 0.55, "acoustic_vs_electronic": 0.22,
        "vocal_vs_instrumental": 0.20, "rhythmic_complexity": 0.88, "melodic_complexity": 0.92,
        "instrumentation": 0.75, "timbre": 0.40, "production_density": 0.45,
        "tempo_preference": 0.54, "lyrical_importance": 0.15, "atmospheric_preference": 0.52,
    },
    "Global / Latin / Afrobeats": {
        "energy": 0.78, "emotional_valence": 0.82, "acoustic_vs_electronic": 0.48,
        "vocal_vs_instrumental": 0.72, "rhythmic_complexity": 0.86, "melodic_complexity": 0.56,
        "instrumentation": 0.68, "timbre": 0.52, "production_density": 0.62,
        "tempo_preference": 0.70, "lyrical_importance": 0.48, "cultural_openness": 0.90,
        "language_preference": 0.85, "atmospheric_preference": 0.32,
    },
    "Rock / Metal / Post-Rock": {
        "energy": 0.88, "emotional_valence": 0.32, "acoustic_vs_electronic": 0.32,
        "vocal_vs_instrumental": 0.55, "rhythmic_complexity": 0.66, "melodic_complexity": 0.62,
        "instrumentation": 0.78, "timbre": 0.88, "production_density": 0.85,
        "tempo_preference": 0.72, "lyrical_importance": 0.55, "atmospheric_preference": 0.48,
    },
    "Neo-Classical / Minimalism": {
        "energy": 0.30, "emotional_valence": 0.40, "acoustic_vs_electronic": 0.12,
        "vocal_vs_instrumental": 0.08, "rhythmic_complexity": 0.36, "melodic_complexity": 0.86,
        "instrumentation": 0.70, "timbre": 0.30, "production_density": 0.40,
        "tempo_preference": 0.36, "lyrical_importance": 0.05, "atmospheric_preference": 0.78,
    },
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return (low + high) * 0.5
    return max(low, min(high, float(value)))


def compute_beta_stats(alpha: float, beta: float, evidence_count: int = 0) -> tuple[float, float, float]:
    """Compute (value, uncertainty, confidence) from Beta(alpha, beta)."""
    a = max(1e-4, float(alpha))
    b = max(1e-4, float(beta))
    total = a + b
    value = _clamp(a / total, 0.0, 1.0)
    sigma = math.sqrt((a * b) / ((total * total) * (total + 1.0)))
    uncertainty = round(_clamp(sigma, 0.0, 1.0), 6)
    if evidence_count == 0 and abs(a - PRIOR_ALPHA) < 1e-9 and abs(b - PRIOR_BETA) < 1e-9:
        confidence = 0.0
    else:
        confidence = round(_clamp(1.0 - (sigma / PRIOR_SIGMA) ** 2, 0.0, 1.0), 6)
    return round(value, 6), uncertainty, confidence


class _DictAccessMixin:
    """Allows dict-style subscripting on Pydantic models for seamless consumer ergonomics."""

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and hasattr(self, key)


class DimensionEstimate(BaseModel):
    value: float = Field(default=0.5, ge=0.0, le=1.0)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence_count: int = Field(default=0, ge=0)
    uncertainty: float = Field(default=round(PRIOR_SIGMA, 6), ge=0.0, le=1.0)
    alpha: float = Field(default=PRIOR_ALPHA, gt=0.0)
    beta: float = Field(default=PRIOR_BETA, gt=0.0)
    last_updated: str = Field(default_factory=_utc_now_iso)

    @field_validator("value", "confidence", "uncertainty", "alpha", "beta")
    @classmethod
    def _ensure_finite(cls, v: float) -> float:
        if not math.isfinite(float(v)):
            raise ValueError("DimensionEstimate numeric fields must be finite")
        return float(v)

    @classmethod
    def prior(cls) -> "DimensionEstimate":
        value, uncertainty, confidence = compute_beta_stats(PRIOR_ALPHA, PRIOR_BETA, evidence_count=0)
        return cls(
            value=value,
            confidence=confidence,
            evidence_count=0,
            uncertainty=uncertainty,
            alpha=PRIOR_ALPHA,
            beta=PRIOR_BETA,
            last_updated=_utc_now_iso(),
        )

    @classmethod
    def from_alpha_beta(
        cls,
        alpha: float,
        beta: float,
        evidence_count: int = 0,
        last_updated: Optional[str] = None,
    ) -> "DimensionEstimate":
        a = max(1e-4, float(alpha))
        b = max(1e-4, float(beta))
        value, uncertainty, confidence = compute_beta_stats(a, b, evidence_count=evidence_count)
        return cls(
            value=value,
            confidence=confidence,
            evidence_count=max(0, int(evidence_count)),
            uncertainty=uncertainty,
            alpha=round(a, 6),
            beta=round(b, 6),
            last_updated=last_updated or _utc_now_iso(),
        )

    def sync_from_beta(self, touch_timestamp: bool = True) -> "DimensionEstimate":
        value, uncertainty, confidence = compute_beta_stats(
            self.alpha, self.beta, evidence_count=self.evidence_count
        )
        self.value = value
        self.uncertainty = uncertainty
        self.confidence = confidence
        if touch_timestamp:
            self.last_updated = _utc_now_iso()
        return self


class ContradictionRecord(BaseModel):
    id: str
    dimension: str
    stated_preference: float = Field(ge=0.0, le=1.0)
    observed_preference: float = Field(ge=0.0, le=1.0)
    severity: float = Field(ge=0.0, le=1.0)
    hypothesis: Literal[
        "subgenre",
        "instrumentation",
        "production",
        "emotional_context",
        "vocal_characteristics",
        "listening_context",
    ]
    description: str
    resolved: bool = False
    resolution_question_id: Optional[str] = None


class ContextPreferenceProfile(BaseModel):
    context_name: str
    dimension_overrides: dict[str, float] = Field(default_factory=dict)
    evidence_count: int = Field(default=0, ge=0)
    summary: str = ""


class ArchetypeBlendEntry(_DictAccessMixin, BaseModel):
    archetype_id: int
    archetype_name: str
    weight: float = Field(ge=0.0, le=1.0)
    fit_score: float = Field(ge=0.0, le=1.0)


class SonicDNAProfileV2(BaseModel):
    schema_version: str = SCHEMA_VERSION
    dimensions: dict[str, DimensionEstimate]
    dominant_characteristics: list[str] = Field(default_factory=list)
    secondary_preferences: list[str] = Field(default_factory=list)
    emotional_tendencies: dict[str, Any] = Field(default_factory=dict)
    instrumentation_preferences: dict[str, Any] = Field(default_factory=dict)
    rhythmic_preferences: dict[str, Any] = Field(default_factory=dict)
    genre_affinities: dict[str, float] = Field(default_factory=dict)
    novelty_tolerance: float = Field(default=0.5, ge=0.0, le=1.0)
    discovery_boundaries: dict[str, Any] = Field(default_factory=dict)
    contradictions: list[ContradictionRecord] = Field(default_factory=list)
    context_profiles: dict[str, ContextPreferenceProfile] = Field(default_factory=dict)
    archetype_blend: list[ArchetypeBlendEntry] = Field(default_factory=list)
    primary_archetype: dict[str, Any] = Field(default_factory=dict)
    secondary_archetype: dict[str, Any] = Field(default_factory=dict)
    explanations: dict[str, str] = Field(default_factory=dict)
    implicit_signals: dict[str, int] = Field(default_factory=lambda: {"skip": 0, "replay": 0})
    short_term_dimensions: dict[str, float] = Field(default_factory=dict)
    seen_event_ids: list[str] = Field(default_factory=list)


def create_empty_dimensions() -> dict[str, DimensionEstimate]:
    """Return all 16 dimensions initialized at the symmetric Beta(1.5, 1.5) prior."""
    return {dim: DimensionEstimate.prior() for dim in DIMENSION_NAMES}


def _extract_dimension_values(profile_or_dims: Union[SonicDNAProfileV2, Mapping[str, Any]]) -> dict[str, float]:
    """Extract normalized [0, 1] floats for all 16 dimensions from multiple input shapes."""
    raw: Mapping[str, Any]
    if isinstance(profile_or_dims, SonicDNAProfileV2):
        raw = profile_or_dims.dimensions
    elif isinstance(profile_or_dims, Mapping) and "dimensions" in profile_or_dims and isinstance(profile_or_dims["dimensions"], Mapping):
        raw = profile_or_dims["dimensions"]
    else:
        raw = profile_or_dims

    values: dict[str, float] = {}
    for dim in DIMENSION_NAMES:
        item = raw.get(dim, 0.5)
        if isinstance(item, DimensionEstimate):
            values[dim] = _clamp(item.value, 0.0, 1.0)
        elif isinstance(item, Mapping):
            values[dim] = _clamp(float(item.get("value", 0.5)), 0.0, 1.0)
        else:
            values[dim] = _clamp(float(item), 0.0, 1.0)
    return values


def _extract_dimensions_map(profile_or_dims: Union[SonicDNAProfileV2, Mapping[str, Any]]) -> dict[str, DimensionEstimate]:
    raw: Mapping[str, Any]
    if isinstance(profile_or_dims, SonicDNAProfileV2):
        raw = profile_or_dims.dimensions
    elif isinstance(profile_or_dims, Mapping) and "dimensions" in profile_or_dims and isinstance(profile_or_dims["dimensions"], Mapping):
        raw = profile_or_dims["dimensions"]
    else:
        raw = profile_or_dims

    result: dict[str, DimensionEstimate] = {}
    for dim in DIMENSION_NAMES:
        item = raw.get(dim)
        if isinstance(item, DimensionEstimate):
            result[dim] = item.model_copy(deep=True)
        elif isinstance(item, Mapping):
            result[dim] = DimensionEstimate(**item)
        elif isinstance(item, (int, float)):
            val = _clamp(float(item), 0.0, 1.0)
            result[dim] = DimensionEstimate.from_alpha_beta(
                alpha=max(0.5, val * 6.0),
                beta=max(0.5, (1.0 - val) * 6.0),
                evidence_count=1,
            )
        else:
            result[dim] = DimensionEstimate.prior()
    return result


def normalize_track_features_to_16d(track_features: Mapping[str, Any]) -> dict[str, float]:
    """
    Normalize either a 16D feature dict or legacy 7D/Spotify-style feature dict
    into a clean [0.0, 1.0] 16-dimension map.
    """
    if not track_features:
        return {dim: 0.5 for dim in DIMENSION_NAMES}

    # Direct 16D entries take precedence
    out: dict[str, float] = {}
    for dim in DIMENSION_NAMES:
        if dim in track_features and track_features[dim] is not None:
            out[dim] = _clamp(float(track_features[dim]), 0.0, 1.0)

    def _legacy_unit(key: str, default: float = 0.5) -> float:
        if key not in track_features or track_features[key] is None:
            return default
        raw = float(track_features[key])
        if key == "tempo":
            # Support BPM [40..200], z-score [-2..2], or already [0..1]
            if 0.0 <= raw <= 1.0:
                return raw
            if -3.5 <= raw <= 3.5:
                return _clamp(0.5 + raw / 4.0, 0.0, 1.0)
            return _clamp((raw - 55.0) / 115.0, 0.0, 1.0)
        if 0.0 <= raw <= 1.0:
            return raw
        return _clamp(0.5 + raw / 4.0, 0.0, 1.0)

    tags = {str(t).strip().lower() for t in (track_features.get("tags") or [])}

    if "energy" not in out:
        out["energy"] = _legacy_unit("energy", 0.5)
    if "emotional_valence" not in out:
        out["emotional_valence"] = _legacy_unit("valence", 0.5)
    if "acoustic_vs_electronic" not in out:
        out["acoustic_vs_electronic"] = _clamp(1.0 - _legacy_unit("acousticness", 0.5), 0.0, 1.0)
    if "vocal_vs_instrumental" not in out:
        out["vocal_vs_instrumental"] = _clamp(1.0 - _legacy_unit("instrumentalness", 0.5), 0.0, 1.0)
    if "tempo_preference" not in out:
        out["tempo_preference"] = _legacy_unit("tempo", 0.5)
    if "rhythmic_complexity" not in out:
        dance = _legacy_unit("danceability", 0.5)
        out["rhythmic_complexity"] = _clamp(0.75 * dance + 0.25 * out["energy"], 0.0, 1.0)
    if "lyrical_importance" not in out:
        speech = _legacy_unit("speechiness", 0.1)
        out["lyrical_importance"] = _clamp(
            0.55 * out["vocal_vs_instrumental"] + 0.45 * min(1.0, speech * 1.8),
            0.0,
            1.0,
        )
    if "melodic_complexity" not in out:
        base = 0.72 if tags & {"jazz", "classical", "world"} else 0.50
        out["melodic_complexity"] = base
    if "instrumentation" not in out:
        if tags & {"classical", "cinematic", "dark_instrumental"}:
            out["instrumentation"] = 0.78
        elif tags & {"folk", "singer_songwriter", "acoustic_sad"}:
            out["instrumentation"] = 0.28
        else:
            out["instrumentation"] = _clamp(0.4 + 0.35 * out["energy"], 0.0, 1.0)
    if "timbre" not in out:
        out["timbre"] = _clamp(0.25 + 0.55 * out["acoustic_vs_electronic"] + 0.20 * out["energy"], 0.0, 1.0)
    if "production_density" not in out:
        out["production_density"] = _clamp(0.20 + 0.45 * out["energy"] + 0.35 * out["acoustic_vs_electronic"], 0.0, 1.0)
    if "familiarity_preference" not in out:
        out["familiarity_preference"] = 0.70 if tags & {"feel_good", "dance_pop"} else (0.28 if tags & {"shoegaze", "ambient"} else 0.50)
    if "cultural_openness" not in out:
        out["cultural_openness"] = 0.85 if tags & {"latin", "afrobeats", "world"} else 0.45
    if "language_preference" not in out:
        out["language_preference"] = 0.82 if tags & {"latin", "afrobeats", "world"} else (0.35 if out["vocal_vs_instrumental"] > 0.6 else 0.50)
    if "novelty_tolerance" not in out:
        out["novelty_tolerance"] = 0.78 if tags & {"ambient", "shoegaze", "jazz", "world"} else (0.32 if tags & {"dance_pop", "feel_good"} else 0.50)
    if "atmospheric_preference" not in out:
        out["atmospheric_preference"] = _clamp(
            0.78 if tags & {"ambient", "shoegaze", "cinematic", "indie"} else (1.0 - 0.55 * _legacy_unit("danceability", 0.5) - 0.25 * out["energy"]),
            0.0,
            1.0,
        )

    return {dim: round(_clamp(out.get(dim, 0.5), 0.0, 1.0), 6) for dim in DIMENSION_NAMES}


def profile_to_legacy_7d_genome(profile_or_dims: Union[SonicDNAProfileV2, Mapping[str, Any]]) -> dict[str, float]:
    """
    Project the 16D [0.0, 1.0] profile cleanly into legacy 7D [-2.0, +2.0] genome space:
    danceability, energy, valence, acousticness, instrumentalness, speechiness, tempo.
    """
    v = _extract_dimension_values(profile_or_dims)

    danceability_unit = (
        0.45 * v["rhythmic_complexity"]
        + 0.25 * v["energy"]
        + 0.15 * (1.0 - v["atmospheric_preference"])
        + 0.15 * v["emotional_valence"]
    )
    speechiness_unit = (
        0.65 * v["lyrical_importance"]
        + 0.20 * v["rhythmic_complexity"]
        + 0.15 * (1.0 - v["melodic_complexity"])
    )

    legacy = {
        "danceability": round(_clamp((danceability_unit - 0.5) * 4.0, -2.0, 2.0), 4),
        "energy": round(_clamp((v["energy"] - 0.5) * 4.0, -2.0, 2.0), 4),
        "valence": round(_clamp((v["emotional_valence"] - 0.5) * 4.0, -2.0, 2.0), 4),
        "acousticness": round(_clamp((0.5 - v["acoustic_vs_electronic"]) * 4.0, -2.0, 2.0), 4),
        "instrumentalness": round(_clamp((0.5 - v["vocal_vs_instrumental"]) * 4.0, -2.0, 2.0), 4),
        "speechiness": round(_clamp((speechiness_unit - 0.5) * 4.0, -2.0, 2.0), 4),
        "tempo": round(_clamp((v["tempo_preference"] - 0.5) * 4.0, -2.0, 2.0), 4),
    }
    return legacy


def _profile_to_full_centroid_vector(v: dict[str, float]) -> dict[str, float]:
    """Extend 7D legacy projection with listening_depth and diversity_score for full 9-axis centroid matching."""
    legacy = profile_to_legacy_7d_genome(v)
    listening_depth_unit = (
        0.40 * v["melodic_complexity"]
        + 0.30 * v["instrumentation"]
        + 0.30 * (1.0 - v["familiarity_preference"])
    )
    diversity_unit = (
        0.40 * v["cultural_openness"]
        + 0.35 * v["novelty_tolerance"]
        + 0.25 * v["language_preference"]
    )
    legacy["listening_depth"] = _clamp((listening_depth_unit - 0.5) * 4.0, -2.0, 2.0)
    legacy["diversity_score"] = _clamp((diversity_unit - 0.5) * 4.0, -2.0, 2.0)
    return legacy


def compute_archetype_blend(
    profile_or_dims: Union[SonicDNAProfileV2, Mapping[str, Any]],
    temperature: float = 3.5,
) -> list[ArchetypeBlendEntry]:
    """
    Mathematically project the 16D preference vector against the canonical 7
    CLUSTER_CENTROIDS in engine.py using cosine similarity + calibrated softmax.
    No hardcoded lookup tables. Weights always sum to 1.0.
    """
    v = _extract_dimension_values(profile_or_dims)
    user_proj = _profile_to_full_centroid_vector(v)
    axis_keys = list(LEGACY_7D_FEATURES) + ["listening_depth", "diversity_score"]
    user_vec = [float(user_proj[k]) for k in axis_keys]
    u_norm = math.sqrt(sum(x * x for x in user_vec))

    raw_sims: list[tuple[int, float]] = []
    for arch_id in sorted(ARCHETYPES.keys()):
        centroid = CLUSTER_CENTROIDS[arch_id]
        c_vec = [float(centroid.get(k, 0.0)) for k in axis_keys]
        c_norm = math.sqrt(sum(y * y for y in c_vec))
        denom = u_norm * c_norm
        sim = (sum(x * y for x, y in zip(user_vec, c_vec)) / denom) if denom > 1e-9 else 0.0
        raw_sims.append((arch_id, _clamp(sim, -1.0, 1.0)))

    # Softmax over cosine similarities
    max_logit = max(sim * temperature for _, sim in raw_sims)
    exps = {arch_id: math.exp(sim * temperature - max_logit) for arch_id, sim in raw_sims}
    exp_sum = sum(exps.values()) or 1.0

    entries: list[ArchetypeBlendEntry] = []
    for arch_id, sim in raw_sims:
        fit_score = round(_clamp((sim + 1.0) / 2.0, 0.0, 1.0), 6)
        weight = round(exps[arch_id] / exp_sum, 6)
        entries.append(
            ArchetypeBlendEntry(
                archetype_id=arch_id,
                archetype_name=ARCHETYPES[arch_id]["name"],
                weight=weight,
                fit_score=fit_score,
            )
        )

    entries.sort(key=lambda item: (-item.weight, -item.fit_score, item.archetype_id))
    # Guarantee exact sum == 1.0 after rounding
    diff = round(1.0 - sum(e.weight for e in entries), 6)
    if entries and abs(diff) > 0:
        entries[0].weight = round(_clamp(entries[0].weight + diff, 0.0, 1.0), 6)
    return entries


def compute_genre_affinities(v: dict[str, float]) -> dict[str, float]:
    """Compute [0.0, 1.0] affinity scores across canonical genre prototypes."""
    affinities: dict[str, float] = {}
    for genre, proto in _GENRE_PROTOTYPES.items():
        sq_err = 0.0
        for dim, target in proto.items():
            sq_err += (v.get(dim, 0.5) - target) ** 2
        rmse = math.sqrt(sq_err / max(1, len(proto)))
        affinities[genre] = round(_clamp(1.0 - 1.55 * rmse, 0.0, 1.0), 4)
    return dict(sorted(affinities.items(), key=lambda kv: (-kv[1], kv[0])))


def _describe_pole(dim: str, val: float) -> str:
    meta = DIMENSION_METADATA[dim]
    if val >= 0.62:
        return meta["high_label"]
    if val <= 0.38:
        return meta["low_label"]
    return f"Balanced {meta['label']}"


def build_profile_v2(
    dimensions: Union[dict[str, DimensionEstimate], Mapping[str, Any]],
    contradictions: Optional[list[ContradictionRecord]] = None,
    context_profiles: Optional[dict[str, ContextPreferenceProfile]] = None,
    observation_notes: Optional[dict[str, list[str]]] = None,
    implicit_signals: Optional[dict[str, int]] = None,
) -> SonicDNAProfileV2:
    """Assemble a complete, self-consistent SonicDNAProfileV2 from 16D estimates."""
    dims_map = _extract_dimensions_map(dimensions)
    v = {dim: dims_map[dim].value for dim in DIMENSION_NAMES}

    # Rank dimensions by decisiveness * confidence to identify dominant & secondary traits
    ranked = sorted(
        DIMENSION_NAMES,
        key=lambda d: (
            abs(v[d] - 0.5) * (0.35 + 0.65 * dims_map[d].confidence),
            dims_map[d].evidence_count,
        ),
        reverse=True,
    )

    dominant_characteristics: list[str] = []
    secondary_preferences: list[str] = []
    for dim in ranked:
        label = _describe_pole(dim, v[dim])
        if abs(v[dim] - 0.5) >= 0.14 and len(dominant_characteristics) < 4:
            dominant_characteristics.append(label)
        elif abs(v[dim] - 0.5) >= 0.07 and len(secondary_preferences) < 4:
            secondary_preferences.append(label)

    if not dominant_characteristics:
        dominant_characteristics = ["Balanced & Exploratory Baseline"]
    if not secondary_preferences:
        secondary_preferences = ["Adaptable Across Contexts"]

    emotional_tendencies = {
        "valence": round(v["emotional_valence"], 4),
        "energy": round(v["energy"], 4),
        "atmospheric_depth": round(v["atmospheric_preference"], 4),
        "profile": f"{_describe_pole('emotional_valence', v['emotional_valence'])} · {_describe_pole('energy', v['energy'])}",
    }
    instrumentation_preferences = {
        "acoustic_vs_electronic": round(v["acoustic_vs_electronic"], 4),
        "vocal_vs_instrumental": round(v["vocal_vs_instrumental"], 4),
        "instrumentation_richness": round(v["instrumentation"], 4),
        "timbre": round(v["timbre"], 4),
        "production_density": round(v["production_density"], 4),
        "summary": (
            f"{_describe_pole('acoustic_vs_electronic', v['acoustic_vs_electronic'])}, "
            f"{_describe_pole('vocal_vs_instrumental', v['vocal_vs_instrumental'])}, "
            f"{_describe_pole('instrumentation', v['instrumentation'])}"
        ),
    }
    rhythmic_preferences = {
        "rhythmic_complexity": round(v["rhythmic_complexity"], 4),
        "tempo_preference": round(v["tempo_preference"], 4),
        "melodic_complexity": round(v["melodic_complexity"], 4),
        "summary": (
            f"{_describe_pole('rhythmic_complexity', v['rhythmic_complexity'])} · "
            f"{_describe_pole('tempo_preference', v['tempo_preference'])}"
        ),
    }
    discovery_boundaries = {
        "familiarity_preference": round(v["familiarity_preference"], 4),
        "novelty_tolerance": round(v["novelty_tolerance"], 4),
        "cultural_openness": round(v["cultural_openness"], 4),
        "language_preference": round(v["language_preference"], 4),
        "comfort_zone_ratio": round(
            _clamp(0.60 * v["familiarity_preference"] + 0.40 * (1.0 - v["novelty_tolerance"]), 0.0, 1.0),
            4,
        ),
    }

    archetype_blend = compute_archetype_blend(dims_map)
    top_entry = archetype_blend[0]
    second_entry = archetype_blend[1]
    top_meta = ARCHETYPES[top_entry.archetype_id]
    second_meta = ARCHETYPES[second_entry.archetype_id]

    primary_archetype = {
        "archetype_id": top_entry.archetype_id,
        "archetype_name": top_entry.archetype_name,
        "weight": top_entry.weight,
        "fit_score": top_entry.fit_score,
        "emoji": top_meta["emoji"],
        "color": top_meta["color"],
        "tagline": top_meta["tagline"],
        "description": top_meta["description"],
        "traits": top_meta["traits"],
        "frontier": top_meta["frontier"],
        "frontier_reason": top_meta["frontier_reason"],
    }
    secondary_archetype = {
        "archetype_id": second_entry.archetype_id,
        "archetype_name": second_entry.archetype_name,
        "weight": second_entry.weight,
        "fit_score": second_entry.fit_score,
        "emoji": second_meta["emoji"],
        "color": second_meta["color"],
        "tagline": second_meta["tagline"],
    }

    notes = observation_notes or {}
    explanations: dict[str, str] = {}
    for dim in DIMENSION_NAMES:
        est = dims_map[dim]
        meta = DIMENSION_METADATA[dim]
        pole = _describe_pole(dim, est.value)
        if est.evidence_count == 0:
            explanations[dim] = (
                f"{meta['label']} remains at the neutral prior ({est.value:.2f}) with no direct evidence yet."
            )
        else:
            extra_note = f" Signals: {'; '.join(notes[dim][-2:])}." if notes.get(dim) else ""
            explanations[dim] = (
                f"{pole} ({est.value:.2f}) inferred from {est.evidence_count} observed response(s) "
                f"at {int(round(est.confidence * 100))}% confidence.{extra_note}"
            )

    genre_affinities = compute_genre_affinities(v)
    return SonicDNAProfileV2(
        schema_version=SCHEMA_VERSION,
        dimensions=dims_map,
        dominant_characteristics=dominant_characteristics,
        secondary_preferences=secondary_preferences,
        emotional_tendencies=emotional_tendencies,
        instrumentation_preferences=instrumentation_preferences,
        rhythmic_preferences=rhythmic_preferences,
        genre_affinities=genre_affinities,
        novelty_tolerance=round(v["novelty_tolerance"], 4),
        discovery_boundaries=discovery_boundaries,
        contradictions=list(contradictions or []),
        context_profiles=dict(context_profiles or {}),
        archetype_blend=archetype_blend,
        primary_archetype=primary_archetype,
        secondary_archetype=secondary_archetype,
        explanations=explanations,
        implicit_signals=dict(implicit_signals or {"skip": 0, "replay": 0}),
    )


def _update_dimension_beta(
    est: DimensionEstimate,
    target_value: float,
    weight: float,
    increment_evidence: bool = True,
) -> DimensionEstimate:
    """Apply a bounded Beta pseudo-count update toward target_value in [0, 1]."""
    if weight <= 0.0:
        return est
    target = _clamp(target_value, 0.02, 0.98)
    new_alpha = est.alpha + weight * target
    new_beta = est.beta + weight * (1.0 - target)
    new_ev = est.evidence_count + (1 if increment_evidence else 0)
    return DimensionEstimate.from_alpha_beta(new_alpha, new_beta, evidence_count=new_ev)


def apply_explicit_feedback_signal(
    profile: SonicDNAProfileV2,
    signal_kind: str,
    track_features: Mapping[str, Any],
    context_tag: Optional[str] = None,
    *,
    event_id: Optional[str] = None,
    weight_multiplier: float = 1.0,
    decay_factor: float = 1.0,
    seen_event_ids: Optional[set[str]] = None,
    isolate_context: bool = False,
) -> SonicDNAProfileV2:
    """
    Apply a listener feedback event onto SonicDNAProfileV2 with M7 hardening.

    Contract:
    - `skip` MUST NOT act as a dislike or shift preference means/confidence.
    - `replay` is recorded as an implicit signal without mutating explicit beliefs.
    - `event_id` + `seen_event_ids` deduplicate repeated deliveries identically.
    - `weight_multiplier` and exponential `decay_factor` in [0, 1] scale updates.
    - `isolate_context=True` updates only the requested `context_tag` profile
      without mutating global long-term dimensions.
    - Long-term Beta posteriors (`dimensions`) stay separated from fast EMA
      short-term preferences (`short_term_dimensions`).
    - Salience gating prevents neutral/unrelated dimensions from drifting.
    """
    if signal_kind not in EXPLICIT_FEEDBACK_SIGNALS:
        raise ValueError(f"Unsupported signal_kind '{signal_kind}'. Expected one of {EXPLICIT_FEEDBACK_SIGNALS}")

    updated = profile.model_copy(deep=True)
    implicit = dict(updated.implicit_signals or {"skip": 0, "replay": 0})

    # Deduplication guard
    persisted_seen = list(updated.seen_event_ids or [])
    norm_event_id = str(event_id).strip() if event_id is not None and str(event_id).strip() else None
    if norm_event_id:
        already_seen = (
            (seen_event_ids is not None and norm_event_id in seen_event_ids)
            or norm_event_id in persisted_seen
        )
        if already_seen:
            return updated
        if seen_event_ids is not None:
            seen_event_ids.add(norm_event_id)
        persisted_seen.append(norm_event_id)
        if len(persisted_seen) > 500:
            persisted_seen = persisted_seen[-500:]
        updated.seen_event_ids = persisted_seen

    # Implicit signals remain strictly separated from explicit preference modeling
    if signal_kind in ("skip", "replay"):
        implicit[signal_kind] = implicit.get(signal_kind, 0) + 1
        updated.implicit_signals = implicit
        return updated

    # Validate effective temporal/signal weighting
    w_mult = max(0.0, float(weight_multiplier)) if math.isfinite(float(weight_multiplier)) else 1.0
    decay = _clamp(float(decay_factor), 0.0, 1.0) if math.isfinite(float(decay_factor)) else 1.0
    effective_scale = w_mult * decay

    feats = normalize_track_features_to_16d(track_features)
    notes: dict[str, list[str]] = {}
    short_term = {
        dim: _clamp(float((updated.short_term_dimensions or {}).get(dim, updated.dimensions[dim].value)), 0.0, 1.0)
        for dim in DIMENSION_NAMES
    }

    if effective_scale <= 1e-6:
        updated.short_term_dimensions = short_term
        return updated

    context_only = bool(isolate_context and context_tag)

    def _update_short_term(dim: str, target_val: float, base_alpha: float) -> None:
        ema_alpha = _clamp(base_alpha * effective_scale, 0.0, 0.55)
        prev = short_term.get(dim, updated.dimensions[dim].value)
        short_term[dim] = round(_clamp(prev + ema_alpha * (target_val - prev), 0.0, 1.0), 6)

    if signal_kind in ("too_familiar", "too_experimental"):
        if signal_kind == "too_familiar":
            fam_target, nov_target = 0.15, 0.82
            note = "Explicit feedback: track felt too familiar"
        else:
            fam_target, nov_target = 0.80, 0.18
            note = "Explicit feedback: track felt too experimental"

        if not context_only:
            updated.dimensions["familiarity_preference"] = _update_dimension_beta(
                updated.dimensions["familiarity_preference"], fam_target, weight=1.5 * effective_scale
            )
            updated.dimensions["novelty_tolerance"] = _update_dimension_beta(
                updated.dimensions["novelty_tolerance"], nov_target, weight=1.5 * effective_scale
            )
            _update_short_term("familiarity_preference", fam_target, 0.42)
            _update_short_term("novelty_tolerance", nov_target, 0.42)
        notes["familiarity_preference"] = [note]
        notes["novelty_tolerance"] = [note]
    else:
        positive_strengths = {
            "like": 0.9,
            "save": 1.2,
            "more_like_this": 1.4,
        }
        negative_strengths = {
            "dislike": 0.9,
            "less_like_this": 1.3,
        }
        is_positive = signal_kind in positive_strengths
        strength = positive_strengths.get(signal_kind) or negative_strengths[signal_kind]

        if not context_only:
            for dim in DIMENSION_NAMES:
                feat_val = feats[dim]
                salience = abs(feat_val - 0.5) * 2.0
                if salience < 0.12:
                    continue
                target = feat_val if is_positive else (1.0 - feat_val)
                w = strength * salience * effective_scale
                updated.dimensions[dim] = _update_dimension_beta(updated.dimensions[dim], target, weight=w)
                _update_short_term(dim, target, base_alpha=0.38 * salience * (strength / 1.0))
                notes[dim] = [f"Explicit '{signal_kind}' feedback"]

        if context_tag:
            ctx = updated.context_profiles.get(
                context_tag,
                ContextPreferenceProfile(context_name=context_tag, dimension_overrides={}, evidence_count=0, summary=""),
            )
            overrides = dict(ctx.dimension_overrides)
            for dim in ("energy", "emotional_valence", "tempo_preference", "vocal_vs_instrumental", "atmospheric_preference"):
                feat_val = feats[dim]
                salience = abs(feat_val - 0.5) * 2.0
                if salience < 0.12:
                    continue
                target = feat_val if is_positive else (1.0 - feat_val)
                prev = overrides.get(dim, updated.dimensions[dim].value)
                base_step = 0.25 if signal_kind in ("save", "more_like_this", "less_like_this") else 0.18
                step = _clamp(base_step * effective_scale, 0.0, 0.50)
                overrides[dim] = round(_clamp(prev + step * (target - prev), 0.0, 1.0), 4)
            ctx.dimension_overrides = overrides
            ctx.evidence_count += 1
            ctx.summary = f"Calibrated from {ctx.evidence_count} explicit '{context_tag}' signal(s)."
            updated.context_profiles[context_tag] = ctx

    rebuilt = build_profile_v2(
        dimensions=updated.dimensions,
        contradictions=updated.contradictions,
        context_profiles=updated.context_profiles,
        observation_notes=notes,
        implicit_signals=implicit,
    )
    rebuilt.short_term_dimensions = short_term
    rebuilt.seen_event_ids = persisted_seen
    # Preserve existing explanations and enrich updated ones
    merged_explanations = dict(profile.explanations)
    for dim, note_list in notes.items():
        if note_list:
            merged_explanations[dim] = rebuilt.explanations[dim]
    rebuilt.explanations = merged_explanations
    return rebuilt


def apply_user_correction(
    profile: SonicDNAProfileV2,
    dimension: str,
    corrected_value: float,
    reason: Optional[str] = None,
) -> SonicDNAProfileV2:
    """Apply an explicit user override/correction on a specific 16D dimension."""
    if dimension not in DIMENSION_NAMES:
        raise ValueError(f"Unknown dimension '{dimension}'. Must be one of {DIMENSION_NAMES}")

    target = _clamp(float(corrected_value), 0.0, 1.0)
    updated = profile.model_copy(deep=True)
    current = updated.dimensions[dimension]

    # Set concentration high enough to reflect explicit user correction while keeping valid Beta bounds
    total_mass = max(14.0, current.alpha + current.beta + 4.0)
    new_alpha = max(0.2, target * total_mass)
    new_beta = max(0.2, (1.0 - target) * total_mass)
    updated.dimensions[dimension] = DimensionEstimate.from_alpha_beta(
        alpha=new_alpha,
        beta=new_beta,
        evidence_count=current.evidence_count + 1,
    )

    # Mark contradictions on this dimension as resolved if user clarified it
    new_contradictions: list[ContradictionRecord] = []
    for rec in updated.contradictions:
        if rec.dimension == dimension and not rec.resolved:
            rec_copy = rec.model_copy(update={"resolved": True})
            new_contradictions.append(rec_copy)
        else:
            new_contradictions.append(rec)

    note = reason or f"User directly calibrated {DIMENSION_METADATA[dimension]['label']} to {target:.2f}"
    rebuilt = build_profile_v2(
        dimensions=updated.dimensions,
        contradictions=new_contradictions,
        context_profiles=updated.context_profiles,
        observation_notes={dimension: [note]},
        implicit_signals=updated.implicit_signals,
    )
    merged_explanations = dict(profile.explanations)
    merged_explanations[dimension] = rebuilt.explanations[dimension]
    rebuilt.explanations = merged_explanations
    return rebuilt


def reset_profile_version(
    profile: Optional[SonicDNAProfileV2] = None,
    target_version: str = SCHEMA_VERSION,
) -> SonicDNAProfileV2:
    """Reset a profile cleanly to a fresh SCHEMA_VERSION prior baseline."""
    _ = profile  # Explicitly ignored on full version reset
    fresh = build_profile_v2(
        dimensions=create_empty_dimensions(),
        contradictions=[],
        context_profiles={},
        implicit_signals={"skip": 0, "replay": 0},
    )
    fresh.schema_version = target_version
    return fresh
