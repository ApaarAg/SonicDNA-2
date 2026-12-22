"""
gemini_adapter.py — Clean Google Gemini Provider Adapter & Spotify Boundary.

Provides:
  * Strict Spotify Sanitization Boundary (`assert_no_spotify_data`, `sanitize_ai_payload`)
    ensuring zero Spotify track histories, URIs, user IDs, profiles, or Spotify-derived
    seed tracks ever enter Gemini.
  * Environment-driven configuration (`GEMINI_API_KEY` / `GOOGLE_API_KEY`,
    `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_RETRIES`).
  * Timeout enforcement, 429 / 5xx exponential backoff retries, structured Pydantic
    validation, and deterministic offline fallbacks when no key is configured or calls fail.
  * Privacy-preserving `UsageLogEntry` telemetry (omitting prompts, user text, and API keys).
  * Typed methods for all 5 M6 Gemini capabilities:
      1. explain_sonic_dna
      2. rephrase_question
      3. explain_recommendation
      4. describe_characteristics
      5. generate_discovery_narrative
"""

from __future__ import annotations

import copy
import json
import logging
import os
import re
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Deque, Dict, Iterable, List, Optional, Tuple, Type, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel, Field

ENV_PATH = Path(__file__).parent / ".ENV"
load_dotenv(dotenv_path=ENV_PATH)

try:
    from google import genai
    from google.genai import types
    _GENAI_AVAILABLE = True
except ImportError:
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]
    _GENAI_AVAILABLE = False

logger = logging.getLogger("sonicdna.gemini_adapter")

TModel = TypeVar("TModel", bound=BaseModel)

# ── Canonical Constants ───────────────────────────────────────────────────────

CANONICAL_MUSICAL_DIMENSIONS: Tuple[str, ...] = (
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

ADAPTIVE_QUESTION_DIMENSIONS: Tuple[str, ...] = (
    "emotional_context",
    "movement_danceability",
    "tempo_energy",
    "lyric_vs_instrumental",
    "listening_context",
)

APPROVED_DIMENSIONS: frozenset[str] = frozenset(
    CANONICAL_MUSICAL_DIMENSIONS + ADAPTIVE_QUESTION_DIMENSIONS
)

APPROVED_REPHRASE_TEMPLATES: Dict[str, str] = {
    "gentle_reflection": "When you settle into music for yourself, {prompt_core}",
    "sensory_focus": "Focusing purely on how the sound feels, {prompt_core}",
    "context_framing": "Thinking about your everyday listening moments, {prompt_core}",
    "contrast_probe": "Between subtle texture and bold momentum, {prompt_core}",
    "rhythmic_anchor": "Paying attention to pulse and pacing, {prompt_core}",
}

INDEPENDENT_PROVENANCE_VALUES: frozenset[str] = frozenset({
    "sonicdna_independent_catalog_v1",
    "independent_catalog",
    "sonicdna_assessment",
    "sonicdna_adaptive",
    "sonicdna_profile_v2",
})

# Keys that are unconditionally forbidden anywhere in an AI payload
_FORBIDDEN_KEY_EXACT: frozenset[str] = frozenset({
    "spotify_uri",
    "spotify_url",
    "spotify_id",
    "spotify_track_id",
    "spotify_tracks",
    "spotify_user_id",
    "spotify_profile",
    "spotify_history",
    "spotify_listening_history",
    "spotify_top_tracks",
    "spotify_recent_tracks",
    "spotify_access_token",
    "spotify_refresh_token",
    "spotify_connection",
    "spotify_data",
    "track_uri",
})

# History/seed collection keys that must never carry Spotify or unprovenanced track histories
_RESTRICTED_COLLECTION_KEYS: frozenset[str] = frozenset({
    "seed_tracks",
    "listening_history",
    "track_history",
    "recent_tracks",
    "top_tracks",
    "imported_tracks",
})

_SPOTIFY_STRING_MARKERS: Tuple[str, ...] = (
    "spotify:track:",
    "spotify:artist:",
    "spotify:album:",
    "spotify:playlist:",
    "spotify:user:",
    "open.spotify.com",
    "api.spotify.com",
    "p.scdn.co",
    "i.scdn.co",
    "spotifycdn.com",
)


# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class UsageLogEntry(BaseModel):
    timestamp: str
    task: str
    model: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    status: str = "ok"


class SonicDnaExplanationResponse(BaseModel):
    summary: str = Field(..., description="Grounded natural-language explanation of the listener's SonicDNA profile")
    dimension_highlights: List[str] = Field(default_factory=list, description="Key musical dimensions reflected in the profile")
    listening_style: str = Field(..., description="Concise listening style framing")
    grounded_traits: List[str] = Field(default_factory=list, description="Dimension keys referenced in the summary")


class RephrasedQuestionResponse(BaseModel):
    question: str = Field(..., description="Rephrased question text")
    hint: str = Field(default="", description="Clarifying hint grounded in the target dimensions")
    template_id: str = Field(..., description="Approved template identifier used for rephrasing")
    target_dimensions: List[str] = Field(..., description="Validated target dimensions")


class RecommendationExplanationResponse(BaseModel):
    reason: str = Field(..., description="Grounded recommendation reason referencing actual track features and rank factors")
    matched_features: List[str] = Field(default_factory=list, description="Feature or factor names referenced")
    fit_summary: str = Field(..., description="One-sentence fit summary")


class CharacteristicsDescriptionResponse(BaseModel):
    overview: str = Field(..., description="Cohesive musical summary of the supplied characteristics")
    characteristic_notes: Dict[str, str] = Field(default_factory=dict, description="Per-characteristic musical descriptions")
    sonic_signature: str = Field(..., description="Short musical signature label")


class DiscoveryNarrativeResponse(BaseModel):
    narrative: str = Field(..., description="User-facing discovery narrative")
    mode: str = Field(..., description="Discovery mode applied")
    region: str = Field(..., description="Cultural region context")
    exploration_theme: str = Field(..., description="Concise thematic subtitle")


# ── Spotify Sanitization Boundary ─────────────────────────────────────────────

def _is_independent_track_dict(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    prov = str(item.get("provenance") or item.get("source") or "").strip().lower()
    return prov in INDEPENDENT_PROVENANCE_VALUES


def _check_string_for_spotify(value: str, path: str) -> None:
    low = value.lower()
    for marker in _SPOTIFY_STRING_MARKERS:
        if marker in low:
            raise ValueError(f"Spotify reference forbidden in AI payload at {path}")


def assert_no_spotify_data(payload: Any, path: str = "payload") -> None:
    """
    Recursively inspect an AI payload and raise ValueError if any key, value,
    URI, URL, or track collection originates from Spotify.
    """
    if isinstance(payload, BaseModel):
        assert_no_spotify_data(payload.model_dump(), path=path)
        return

    if isinstance(payload, dict):
        seed_source = str(payload.get("seed_source") or payload.get("track_source") or "").strip().lower()
        if "spotify" in seed_source:
            raise ValueError(f"Spotify source forbidden in AI payload at {path}")

        for raw_key, value in payload.items():
            key_str = str(raw_key)
            key_low = key_str.strip().lower()
            child_path = f"{path}.{key_str}"

            if key_low in _FORBIDDEN_KEY_EXACT or "spotify" in key_low:
                raise ValueError(f"Forbidden Spotify key '{key_str}' in AI payload at {child_path}")

            if key_low in {"source", "origin", "provider", "catalog_source"} and isinstance(value, str):
                if "spotify" in value.lower():
                    raise ValueError(f"Forbidden Spotify provider '{value}' in AI payload at {child_path}")

            if key_low in _RESTRICTED_COLLECTION_KEYS:
                if isinstance(value, (list, tuple, set)) and len(value) > 0:
                    for idx, item in enumerate(value):
                        item_path = f"{child_path}[{idx}]"
                        assert_no_spotify_data(item, path=item_path)
                        if not _is_independent_track_dict(item):
                            raise ValueError(
                                f"Unverified or Spotify-sourced track history '{key_str}' forbidden at {item_path}"
                            )
                elif isinstance(value, dict) and len(value) > 0:
                    assert_no_spotify_data(value, path=child_path)
                    if not _is_independent_track_dict(value):
                        raise ValueError(
                            f"Unverified or Spotify-sourced track history '{key_str}' forbidden at {child_path}"
                        )
                elif isinstance(value, str) and value.strip():
                    raise ValueError(
                        f"Raw track history string '{key_str}' forbidden in AI payload at {child_path}"
                    )
                continue

            assert_no_spotify_data(value, path=child_path)
        return

    if isinstance(payload, (list, tuple, set)):
        for idx, item in enumerate(payload):
            assert_no_spotify_data(item, path=f"{path}[{idx}]")
        return

    if isinstance(payload, str):
        _check_string_for_spotify(payload, path)


def _clean_sanitized_value(value: Any, max_str_len: int = 2000) -> Any:
    if isinstance(value, BaseModel):
        return _clean_sanitized_value(value.model_dump(), max_str_len=max_str_len)
    if isinstance(value, dict):
        return {
            str(k): _clean_sanitized_value(v, max_str_len=max_str_len)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_clean_sanitized_value(v, max_str_len=max_str_len) for v in value]
    if isinstance(value, tuple):
        return [_clean_sanitized_value(v, max_str_len=max_str_len) for v in value]
    if isinstance(value, str):
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+", " ", value).strip()
        return cleaned[:max_str_len]
    return copy.deepcopy(value)


def sanitize_ai_payload(payload: Any) -> Any:
    """
    Enforce the Spotify Sanitization Boundary and return a clean deep-copied
    payload safe for Gemini prompt construction. Raises ValueError if any
    Spotify track history, URI, profile, or identifier is detected.
    """
    assert_no_spotify_data(payload)
    return _clean_sanitized_value(payload)


# ── Dimension & Template Validators ───────────────────────────────────────────

def validate_target_dimensions(target_dimensions: Iterable[str]) -> List[str]:
    """Validate requested dimensions against approved canonical/adaptive dimensions."""
    dims = [str(d).strip() for d in (target_dimensions or []) if str(d).strip()]
    if not dims:
        raise ValueError("target_dimensions must contain at least one approved dimension")
    invalid = [d for d in dims if d not in APPROVED_DIMENSIONS]
    if invalid:
        raise ValueError(f"Unapproved or hallucinated dimensions rejected: {invalid}")
    deduped: List[str] = []
    for d in dims:
        if d not in deduped:
            deduped.append(d)
    return deduped


def validate_rephrase_response(
    response: RephrasedQuestionResponse,
    allowed_dimensions: Iterable[str],
    approved_templates: Optional[Iterable[str]] = None,
) -> RephrasedQuestionResponse:
    """
    Verify Gemini's rephrase output introduces zero hallucinated dimensions
    and strictly uses an approved template ID.
    """
    allowed_set = set(validate_target_dimensions(allowed_dimensions))
    template_set = set(approved_templates or APPROVED_REPHRASE_TEMPLATES.keys())

    if response.template_id not in template_set:
        raise ValueError(f"Unapproved rephrase template_id '{response.template_id}'")

    returned_dims = [str(d).strip() for d in (response.target_dimensions or []) if str(d).strip()]
    if not returned_dims:
        raise ValueError("Rephrase response omitted target_dimensions")

    hallucinated = [d for d in returned_dims if d not in APPROVED_DIMENSIONS or d not in allowed_set]
    if hallucinated:
        raise ValueError(f"Hallucinated dimensions in Gemini output rejected: {hallucinated}")

    if not response.question.strip():
        raise ValueError("Rephrase response returned empty question")

    return response


# ── Retry / Error Classification Helpers ──────────────────────────────────────

def _extract_status_code(exc: Exception) -> Optional[int]:
    for attr in ("status_code", "code", "http_status"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
        if isinstance(val, str) and val.isdigit():
            return int(val)
    match = re.search(r"\b(429|500|502|503|504)\b", str(exc))
    if match:
        return int(match.group(1))
    return None


def _is_retryable_error(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, FuturesTimeoutError, ConnectionError, OSError)):
        return True
    code = _extract_status_code(exc)
    if code is not None:
        return code == 429 or 500 <= code < 600
    msg = str(exc).lower()
    retry_tokens = ("429", "rate limit", "resource exhausted", "quota", "503", "502", "504", "500", "unavailable", "timed out", "timeout")
    return any(tok in msg for tok in retry_tokens)


def _extract_token_counts(response: Any) -> Tuple[int, int]:
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return 0, 0
    if isinstance(usage, dict):
        p = int(usage.get("prompt_token_count") or 0)
        o = int(usage.get("candidates_token_count") or usage.get("output_token_count") or 0)
        return p, o
    p = int(getattr(usage, "prompt_token_count", 0) or 0)
    o = int(getattr(usage, "candidates_token_count", 0) or getattr(usage, "output_token_count", 0) or 0)
    return p, o


def _humanize_dimension(dim: str) -> str:
    return dim.replace("_vs_", " vs ").replace("_", " ")


def _coerce_float(val: Any, default: float = 0.5) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


# ── GeminiProviderAdapter ─────────────────────────────────────────────────────

class GeminiProviderAdapter:
    """
    Production Gemini AI adapter enforcing:
      * Gemini-only provider configuration (never Groq)
      * Strict Spotify sanitization boundary
      * Structured Pydantic validation
      * Timeout enforcement and exponential backoff retries for 429/5xx
      * Deterministic offline fallback
      * Privacy-safe UsageLogEntry logging (no prompts, user text, or API keys)
    """

    provider_name: str = "gemini"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        retry_backoff_seconds: float = 0.5,
        client: Any = None,
    ) -> None:
        self.api_key: Optional[str] = (
            api_key
            if api_key is not None
            else (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None)
        )
        self.model: str = (model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()

        raw_timeout = timeout_seconds if timeout_seconds is not None else os.getenv("GEMINI_TIMEOUT_SECONDS", "12.0")
        try:
            self.timeout_seconds: float = max(0.05, float(raw_timeout))
        except (TypeError, ValueError):
            self.timeout_seconds = 12.0

        raw_retries = max_retries if max_retries is not None else os.getenv("GEMINI_MAX_RETRIES", "2")
        try:
            self.max_retries: int = max(0, int(raw_retries))
        except (TypeError, ValueError):
            self.max_retries = 2

        self.retry_backoff_seconds: float = max(0.0, float(retry_backoff_seconds))
        self.usage_logs: Deque[UsageLogEntry] = deque(maxlen=500)
        self.client = client

        if self.client is None and _GENAI_AVAILABLE and self.api_key:
            try:
                http_opts = types.HttpOptions(timeout=int(max(1, round(self.timeout_seconds * 1000))))
                self.client = genai.Client(api_key=self.api_key, http_options=http_opts)
            except Exception as exc:
                logger.warning("[gemini.adapter.init_warn] client_init_failed=%s", type(exc).__name__)
                self.client = None

    @property
    def is_configured(self) -> bool:
        return self.client is not None

    def get_usage_logs(self) -> List[UsageLogEntry]:
        return list(self.usage_logs)

    def _record_usage(
        self,
        *,
        task: str,
        prompt_tokens: int,
        output_tokens: int,
        latency_ms: float,
        status: str,
    ) -> UsageLogEntry:
        entry = UsageLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            task=task,
            model=self.model,
            prompt_tokens=max(0, int(prompt_tokens)),
            output_tokens=max(0, int(output_tokens)),
            latency_ms=round(max(0.0, float(latency_ms)), 2),
            status=status,
        )
        self.usage_logs.append(entry)
        # Strictly omit prompts, user text, and keys from logs
        logger.info(
            "gemini_usage task=%s model=%s prompt_tokens=%d output_tokens=%d latency_ms=%.2f status=%s",
            entry.task,
            entry.model,
            entry.prompt_tokens,
            entry.output_tokens,
            entry.latency_ms,
            entry.status,
        )
        return entry

    def _invoke_with_timeout(
        self,
        *,
        prompt: str,
        system_instruction: Optional[str],
        temperature: float,
        response_schema: Optional[Type[BaseModel]],
    ) -> Any:
        config_kwargs: Dict[str, Any] = {"temperature": temperature}
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = response_schema

        if types is not None:
            config = types.GenerateContentConfig(**config_kwargs)
        else:
            config = config_kwargs

        def _call() -> Any:
            return self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )

        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(_call)
        try:
            return future.result(timeout=self.timeout_seconds)
        except FuturesTimeoutError as exc:
            future.cancel()
            raise TimeoutError(f"Gemini request exceeded timeout of {self.timeout_seconds}s") from exc
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def _execute_structured(
        self,
        *,
        task: str,
        payload: Any,
        prompt: str,
        schema: Type[TModel],
        fallback_fn: Callable[[], TModel],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
        post_validate: Optional[Callable[[TModel], TModel]] = None,
    ) -> TModel:
        # Strict Spotify sanitization gate runs unconditionally, even without API key
        sanitize_ai_payload(payload)

        if not self.client:
            started = time.perf_counter()
            result = fallback_fn()
            self._record_usage(
                task=task,
                prompt_tokens=0,
                output_tokens=0,
                latency_ms=(time.perf_counter() - started) * 1000.0,
                status="fallback",
            )
            return result

        started = time.perf_counter()
        last_status = "error"
        total_attempts = 1 + self.max_retries

        for attempt in range(total_attempts):
            try:
                response = self._invoke_with_timeout(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    response_schema=schema,
                )
                raw_text = (getattr(response, "text", None) or "").strip()
                if raw_text == "INVALID_INPUT":
                    raise ValueError("INVALID_INPUT")
                if not raw_text:
                    raise ValueError("Empty response text from Gemini")
                parsed_obj = json.loads(raw_text)
                validated = schema.model_validate(parsed_obj)
                if post_validate is not None:
                    validated = post_validate(validated)

                p_tok, o_tok = _extract_token_counts(response)
                self._record_usage(
                    task=task,
                    prompt_tokens=p_tok,
                    output_tokens=o_tok,
                    latency_ms=(time.perf_counter() - started) * 1000.0,
                    status="ok",
                )
                return validated
            except TimeoutError:
                last_status = "timeout"
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * (2 ** attempt))
                    continue
                break
            except ValueError as ve:
                if str(ve) == "INVALID_INPUT":
                    self._record_usage(
                        task=task,
                        prompt_tokens=0,
                        output_tokens=0,
                        latency_ms=(time.perf_counter() - started) * 1000.0,
                        status="invalid_input",
                    )
                    raise
                last_status = "validation_error"
                break
            except Exception as exc:
                last_status = "error"
                if _is_retryable_error(exc) and attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * (2 ** attempt))
                    continue
                break

        fallback_result = fallback_fn()
        self._record_usage(
            task=task,
            prompt_tokens=0,
            output_tokens=0,
            latency_ms=(time.perf_counter() - started) * 1000.0,
            status=f"fallback:{last_status}",
        )
        return fallback_result

    def generate_text(
        self,
        *,
        task: str,
        payload: Any,
        prompt: str,
        fallback_fn: Callable[[], str],
        system_instruction: Optional[str] = None,
        temperature: float = 0.4,
    ) -> str:
        """Sanitized free-text generation with timeout, retry, usage logging, and fallback."""
        sanitize_ai_payload(payload)

        if not self.client:
            started = time.perf_counter()
            out = fallback_fn()
            self._record_usage(
                task=task,
                prompt_tokens=0,
                output_tokens=0,
                latency_ms=(time.perf_counter() - started) * 1000.0,
                status="fallback",
            )
            return out

        started = time.perf_counter()
        last_status = "error"
        for attempt in range(1 + self.max_retries):
            try:
                response = self._invoke_with_timeout(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    response_schema=None,
                )
                raw_text = (getattr(response, "text", None) or "").strip()
                if raw_text == "INVALID_INPUT":
                    self._record_usage(
                        task=task,
                        prompt_tokens=0,
                        output_tokens=0,
                        latency_ms=(time.perf_counter() - started) * 1000.0,
                        status="invalid_input",
                    )
                    raise ValueError("INVALID_INPUT")
                if not raw_text:
                    raise ValueError("Empty text response from Gemini")
                p_tok, o_tok = _extract_token_counts(response)
                self._record_usage(
                    task=task,
                    prompt_tokens=p_tok,
                    output_tokens=o_tok,
                    latency_ms=(time.perf_counter() - started) * 1000.0,
                    status="ok",
                )
                return raw_text
            except TimeoutError:
                last_status = "timeout"
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * (2 ** attempt))
                    continue
                break
            except ValueError as ve:
                if str(ve) == "INVALID_INPUT":
                    raise
                last_status = "validation_error"
                break
            except Exception as exc:
                last_status = "error"
                if _is_retryable_error(exc) and attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * (2 ** attempt))
                    continue
                break

        out = fallback_fn()
        self._record_usage(
            task=task,
            prompt_tokens=0,
            output_tokens=0,
            latency_ms=(time.perf_counter() - started) * 1000.0,
            status=f"fallback:{last_status}",
        )
        return out

    def generate_structured(
        self,
        *,
        task: str,
        payload: Any,
        prompt: str,
        schema: Type[TModel],
        fallback_fn: Callable[[], TModel],
        system_instruction: Optional[str] = None,
        temperature: float = 0.3,
        post_validate: Optional[Callable[[TModel], TModel]] = None,
    ) -> TModel:
        """Public sanitized structured generation entrypoint."""
        return self._execute_structured(
            task=task,
            payload=payload,
            prompt=prompt,
            schema=schema,
            fallback_fn=fallback_fn,
            system_instruction=system_instruction,
            temperature=temperature,
            post_validate=post_validate,
        )

    # ── 5 M6 Gemini Capabilities ──────────────────────────────────────────────

    def explain_sonic_dna(self, profile_v2_summary: Dict[str, Any]) -> SonicDnaExplanationResponse:
        """Capability 1: Grounded natural-language explanation of a SonicDNA v2 profile."""
        clean_profile = sanitize_ai_payload(profile_v2_summary or {})
        archetype = str(clean_profile.get("archetype") or "Sonic Explorer")
        shadow = str(clean_profile.get("shadow_archetype") or "Balanced Listener")
        dimensions = clean_profile.get("dimensions") or clean_profile.get("genome") or {}
        if not isinstance(dimensions, dict):
            dimensions = {}

        ranked_dims = sorted(
            ((str(k), _coerce_float(v, 0.5)) for k, v in dimensions.items()),
            key=lambda kv: abs(kv[1] - 0.5),
            reverse=True,
        )
        top_traits = [k for k, _ in ranked_dims[:4]] or ["energy", "emotional_valence"]

        def _fallback() -> SonicDnaExplanationResponse:
            highlights = [
                f"{_humanize_dimension(k).title()} ({round(v * 100) if 0.0 <= v <= 1.0 else round(v, 2)})"
                for k, v in ranked_dims[:3]
            ] or ["Balanced energy and emotional resonance"]
            trait_text = ", ".join(_humanize_dimension(t) for t in top_traits[:3])
            return SonicDnaExplanationResponse(
                summary=(
                    f"Your {archetype} profile, tempered by {shadow} tendencies, "
                    f"is anchored by {trait_text}."
                ),
                dimension_highlights=highlights,
                listening_style=f"{archetype} with {shadow} counterbalance",
                grounded_traits=top_traits,
            )

        prompt = (
            "Explain this SonicDNA listener profile strictly using the provided archetype and numeric dimensions. "
            "Do not invent external facts or unprovided listening history.\n"
            f"Profile Summary: {json.dumps(clean_profile)}"
        )
        return self._execute_structured(
            task="explain_sonic_dna",
            payload=clean_profile,
            prompt=prompt,
            schema=SonicDnaExplanationResponse,
            fallback_fn=_fallback,
            system_instruction="You are a concise music psychologist explaining SonicDNA profile dimensions accurately.",
            temperature=0.35,
        )

    def rephrase_question(
        self,
        base_question: str,
        target_dimensions: List[str],
        listener_context: Optional[Dict[str, Any]] = None,
    ) -> RephrasedQuestionResponse:
        """
        Capability 2: Wording variation ONLY from approved templates and validated
        target dimensions, strictly rejecting any hallucinated new dimension.
        """
        validated_dims = validate_target_dimensions(target_dimensions)
        clean_context = sanitize_ai_payload(listener_context or {})
        clean_base = sanitize_ai_payload({"base_question": base_question})["base_question"]
        if not clean_base:
            raise ValueError("base_question must be non-empty")

        payload = {
            "base_question": clean_base,
            "target_dimensions": validated_dims,
            "listener_context": clean_context,
        }

        def _fallback() -> RephrasedQuestionResponse:
            idx = len(clean_base) % len(APPROVED_REPHRASE_TEMPLATES)
            template_id = list(APPROVED_REPHRASE_TEMPLATES.keys())[idx]
            core = clean_base[0].lower() + clean_base[1:] if len(clean_base) > 1 else clean_base.lower()
            rephrased = APPROVED_REPHRASE_TEMPLATES[template_id].format(prompt_core=core)
            dim_labels = ", ".join(_humanize_dimension(d) for d in validated_dims)
            return RephrasedQuestionResponse(
                question=rephrased[:240],
                hint=f"Focus on your instincts around {dim_labels}.",
                template_id=template_id,
                target_dimensions=list(validated_dims),
            )

        prompt = (
            "Rephrase the base question concisely while preserving its exact meaning.\n"
            f"Base Question: {clean_base}\n"
            f"Allowed Target Dimensions (use ONLY a non-empty subset of these exact keys): {json.dumps(validated_dims)}\n"
            f"Approved Template IDs (choose ONLY one): {json.dumps(list(APPROVED_REPHRASE_TEMPLATES.keys()))}\n"
            f"Listener Context: {json.dumps(clean_context)}"
        )

        return self._execute_structured(
            task="rephrase_question",
            payload=payload,
            prompt=prompt,
            schema=RephrasedQuestionResponse,
            fallback_fn=_fallback,
            system_instruction="Rephrase assessment questions using only the approved template IDs and exact allowed dimensions.",
            temperature=0.4,
            post_validate=lambda resp: validate_rephrase_response(resp, validated_dims, APPROVED_REPHRASE_TEMPLATES.keys()),
        )

    def explain_recommendation(
        self,
        track_meta: Dict[str, Any],
        profile_summary: Dict[str, Any],
        rank_factors: Optional[Dict[str, Any]] = None,
    ) -> RecommendationExplanationResponse:
        """Capability 3: Grounded track recommendation explanation referencing real features and rank factors."""
        payload = sanitize_ai_payload({
            "track_meta": track_meta or {},
            "profile_summary": profile_summary or {},
            "rank_factors": rank_factors or {},
        })
        t_meta = payload["track_meta"]
        p_sum = payload["profile_summary"]
        r_fac = payload["rank_factors"]

        def _fallback() -> RecommendationExplanationResponse:
            track_name = t_meta.get("track_name") or t_meta.get("name") or "This track"
            artist_name = t_meta.get("artist_name") or t_meta.get("artist") or "the artist"
            genre = t_meta.get("genre") or "its genre"
            archetype = p_sum.get("archetype") or "SonicDNA profile"

            matched: List[str] = []
            for key in ("energy", "emotional_valence", "acoustic_vs_electronic", "tempo_bpm", "novelty_score"):
                if key in t_meta and t_meta[key] is not None:
                    matched.append(f"{key}={t_meta[key]}")
            for key, val in sorted(r_fac.items(), key=lambda kv: _coerce_float(kv[1], 0.0), reverse=True)[:2]:
                matched.append(f"{key}={val}")
            if not matched:
                matched = [str(genre)]

            factor_note = ", ".join(matched[:3])
            return RecommendationExplanationResponse(
                reason=f"'{track_name}' by {artist_name} aligns with your {archetype} ({genre}) via {factor_note}.",
                matched_features=matched[:5],
                fit_summary=f"Grounded in {genre} texture and {factor_note}.",
            )

        prompt = (
            "Write a concise, factual explanation of why this track was recommended using ONLY the provided metadata, "
            "profile summary, and rank factors.\n"
            f"Track Metadata: {json.dumps(t_meta)}\n"
            f"Profile Summary: {json.dumps(p_sum)}\n"
            f"Rank Factors: {json.dumps(r_fac)}"
        )
        return self._execute_structured(
            task="explain_recommendation",
            payload=payload,
            prompt=prompt,
            schema=RecommendationExplanationResponse,
            fallback_fn=_fallback,
            system_instruction="Explain music recommendations factually from provided features and rank factors.",
            temperature=0.3,
        )

    def describe_characteristics(
        self,
        characteristics_dict: Dict[str, Any],
    ) -> CharacteristicsDescriptionResponse:
        """Capability 4: Translate numeric or symbolic sonic characteristics into musical descriptions."""
        clean_chars = sanitize_ai_payload(characteristics_dict or {})

        def _fallback() -> CharacteristicsDescriptionResponse:
            notes: Dict[str, str] = {}
            high_traits: List[str] = []
            for k, v in clean_chars.items():
                label = _humanize_dimension(k)
                if isinstance(v, (int, float)):
                    fv = float(v)
                    if k == "tempo_bpm" or (k == "tempo" and fv > 5.0):
                        level = "driving" if fv >= 120 else ("moderate" if fv >= 92 else "unhurried")
                        notes[k] = f"{level.title()} pacing around {round(fv)} BPM"
                    else:
                        norm = max(0.0, min(1.0, (fv + 2.0) / 4.0 if fv < 0.0 or fv > 1.0 else fv))
                        level = "pronounced" if norm >= 0.65 else ("restrained" if norm <= 0.35 else "balanced")
                        notes[k] = f"{level.title()} {label} ({round(norm * 100)}%)"
                        if norm >= 0.65:
                            high_traits.append(label)
                else:
                    notes[k] = f"{label.title()}: {v}"
            signature = " & ".join(high_traits[:2]) if high_traits else "balanced sonic texture"
            overview = (
                f"Characterized by {signature}, balancing "
                f"{len(clean_chars)} musical attributes."
                if clean_chars
                else "Balanced musical profile across core sonic dimensions."
            )
            return CharacteristicsDescriptionResponse(
                overview=overview,
                characteristic_notes=notes,
                sonic_signature=signature,
            )

        prompt = (
            "Translate these sonic characteristics into concise, accurate musical descriptions.\n"
            f"Characteristics: {json.dumps(clean_chars)}"
        )
        return self._execute_structured(
            task="describe_characteristics",
            payload=clean_chars,
            prompt=prompt,
            schema=CharacteristicsDescriptionResponse,
            fallback_fn=_fallback,
            system_instruction="Describe musical characteristics clearly without inventing unsupported traits.",
            temperature=0.3,
        )

    def generate_discovery_narrative(
        self,
        profile_summary: Dict[str, Any],
        mode: str = "discovery",
        region: str = "global_english",
    ) -> DiscoveryNarrativeResponse:
        """Capability 5: User-facing discovery narrative for a mode and cultural region."""
        payload = sanitize_ai_payload({
            "profile_summary": profile_summary or {},
            "mode": str(mode or "discovery").strip() or "discovery",
            "region": str(region or "global_english").strip() or "global_english",
        })
        p_sum = payload["profile_summary"]
        clean_mode = payload["mode"]
        clean_region = payload["region"]

        def _fallback() -> DiscoveryNarrativeResponse:
            archetype = p_sum.get("archetype") or "SonicDNA Explorer"
            region_label = (
                clean_region.replace("_", " ").title()
                if clean_region.lower() not in {"global_english", "none", ""}
                else "Global Horizons"
            )
            mood = p_sum.get("mood")
            mood_clause = f" tuned to a {mood} mood" if mood else ""
            narrative = (
                f"Crafted for your {archetype} identity in {clean_mode} mode, "
                f"this journey explores {region_label}{mood_clause}."
            )
            return DiscoveryNarrativeResponse(
                narrative=narrative,
                mode=clean_mode,
                region=clean_region,
                exploration_theme=f"{region_label} — {clean_mode.title()}",
            )

        prompt = (
            "Write a concise, engaging 2-sentence discovery narrative grounded in this listener profile, mode, and region.\n"
            f"Profile Summary: {json.dumps(p_sum)}\n"
            f"Mode: {clean_mode}\n"
            f"Region: {clean_region}"
        )
        return self._execute_structured(
            task="generate_discovery_narrative",
            payload=payload,
            prompt=prompt,
            schema=DiscoveryNarrativeResponse,
            fallback_fn=_fallback,
            system_instruction="Write vivid yet concise user-facing music discovery narratives.",
            temperature=0.45,
        )
