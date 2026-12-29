"""
M11.12 Personalized Gemini Quote Engine.

Generates concise, original, user-specific musical reflections grounded strictly
in the authenticated user's real SonicDNA profile data (archetype, shadow
archetype, 16D/7D dimensions, preferred genres/languages, mood tags).

Key guarantees:
  * Uses M11.11 GeminiProviderAdapter (bounded retries, jitter, Retry-After,
    model fallback routing, request-ID capture).
  * Never fabricates listening history, statistics, or personality traits.
  * Never leaks private listening history or other users' data across accounts.
  * Bounded per-user recent-quote history + token-overlap similarity check to
    prevent repeated quotes across refreshes and "Compose Another" clicks.
  * Graceful deterministic fallback when Gemini is unavailable or times out.
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, Field

_WORD_RE = re.compile(r"[a-z0-9']+")
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "in", "into", "is", "it", "its", "like", "of", "on", "or", "that", "the",
    "their", "this", "to", "with", "you", "your", "yourself",
})
_MAX_HISTORY_PER_USER = 16
_SIMILARITY_REJECT_THRESHOLD = 0.55

_history_lock = threading.Lock()
_user_quote_history: Dict[str, Deque[str]] = {}
_inflight_lock = threading.Lock()
_inflight_users: set[str] = set()


class PersonalizedQuoteSchema(BaseModel):
    quote: str = Field(..., min_length=12, max_length=240)
    theme: str = Field(default="identity", max_length=60)


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in _WORD_RE.findall(str(text or "").lower())
        if len(tok) >= 3 and tok not in _STOPWORDS
    }


def _jaccard_similarity(a: str, b: str) -> float:
    ta = _content_tokens(a)
    tb = _content_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / float(len(ta | tb))


def _is_too_similar_to_recent(candidate: str, recent: Sequence[str]) -> bool:
    cand_norm = re.sub(r"\s+", " ", str(candidate or "").strip().lower()).strip("\"'")
    if not cand_norm:
        return True
    for prev in recent:
        prev_norm = re.sub(r"\s+", " ", str(prev or "").strip().lower()).strip("\"'")
        if cand_norm == prev_norm:
            return True
        if _jaccard_similarity(cand_norm, prev_norm) >= _SIMILARITY_REJECT_THRESHOLD:
            return True
    return False


def _sanitize_quote_text(raw: str) -> str:
    text = str(raw or "").strip()
    text = re.sub(r"^```(?:json|text)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"\s+", " ", text).strip().strip('"').strip("'").strip("\u201c\u201d\u2018\u2019")
    if len(text) > 220:
        text = text[:217].rsplit(" ", 1)[0].rstrip(",;:") + "."
    return text


def _build_grounded_signals(
    *,
    primary: str,
    shadow: str,
    scores: Optional[Mapping[str, Any]] = None,
    genres: Optional[Sequence[str]] = None,
    languages: Optional[Sequence[str]] = None,
    moods: Optional[Sequence[str]] = None,
) -> Tuple[List[str], Dict[str, Any]]:
    """Build sanitized, strictly grounded profile signals (no fabricated stats)."""
    signals: List[str] = []
    safe_primary = re.sub(r"\s+", " ", str(primary or "").strip())[:80]
    safe_shadow = re.sub(r"\s+", " ", str(shadow or "").strip())[:80]
    if safe_primary:
        signals.append(f"archetype:{safe_primary}")
    if safe_shadow and safe_shadow.lower() != safe_primary.lower():
        signals.append(f"shadow:{safe_shadow}")

    clean_scores: Dict[str, float] = {}
    if isinstance(scores, Mapping):
        for k, v in scores.items():
            try:
                num = float(v)
            except (TypeError, ValueError):
                continue
            if 0.0 <= num <= 100.0:
                clean_k = re.sub(r"[^a-zA-Z0-9_ -]", "", str(k).strip())[:36]
                if clean_k:
                    clean_scores[clean_k] = round(num, 1)
    top_dims = sorted(clean_scores.items(), key=lambda kv: kv[1], reverse=True)[:3]
    for dim_k, dim_v in top_dims:
        signals.append(f"{dim_k}:{dim_v:.0f}")

    clean_genres = [str(g).strip()[:32] for g in (genres or ()) if str(g).strip()][:4]
    clean_langs = [str(l).strip()[:24] for l in (languages or ()) if str(l).strip()][:3]
    clean_moods = [str(m).strip()[:24] for m in (moods or ()) if str(m).strip()][:3]
    if clean_genres:
        signals.append(f"genres:{', '.join(clean_genres)}")
    if clean_langs:
        signals.append(f"languages:{', '.join(clean_langs)}")
    if clean_moods:
        signals.append(f"moods:{', '.join(clean_moods)}")

    context = {
        "primary": safe_primary or "Sonic Explorer",
        "shadow": safe_shadow or safe_primary or "Balanced Listener",
        "top_dimensions": dict(top_dims),
        "genres": clean_genres,
        "languages": clean_langs,
        "moods": clean_moods,
    }
    return signals, context


def _deterministic_quote_candidates(context: Mapping[str, Any]) -> List[Tuple[str, str]]:
    """Generate grounded deterministic reflection variants with zero fabricated facts."""
    primary = str(context.get("primary") or "Sonic Explorer")
    shadow = str(context.get("shadow") or primary)
    langs = list(context.get("languages") or ())
    genres = list(context.get("genres") or ())
    moods = list(context.get("moods") or ())
    top_dims = list((context.get("top_dimensions") or {}).keys())
    dim_a = top_dims[0].replace("_", " ") if top_dims else "texture"
    dim_b = top_dims[1].replace("_", " ") if len(top_dims) > 1 else "contrast"
    genre_str = genres[0] if genres else "unfamiliar corners"
    lang_str = langs[0] if langs else "different borders"
    mood_str = moods[0] if moods else "quiet tension"

    return [
        (f"Your {primary} ear chases {dim_a}, while your {shadow} side waits for {dim_b}.", "duality"),
        (f"Between {primary} clarity and {shadow} drift, you turn {genre_str} into personal weather.", "atmosphere"),
        (f"You listen like a {primary} tracing {mood_str} across {lang_str}.", "horizons"),
        (f"Where most listeners stop at melody, your {primary} instinct follows {dim_a} into {dim_b}.", "depth"),
        (f"Your taste balances {primary} momentum with the quieter patience of {shadow}.", "balance"),
        (f"You treat {genre_str} less like a category and more like a room built for {mood_str}.", "space"),
        (f"Every queue you shape carries a tension between {dim_a} and the pull of {shadow}.", "tension"),
        (f"You reach for songs in {lang_str} that reward attention to {dim_a}.", "craft"),
    ]


def _pick_unique_deterministic(
    user_key: str,
    context: Mapping[str, Any],
    recent: Sequence[str],
) -> Tuple[str, str]:
    candidates = _deterministic_quote_candidates(context)
    # Seed deterministically per user + history length so repeated refreshes vary smoothly
    seed_src = f"{user_key}:{len(recent)}:{context.get('primary')}:{context.get('shadow')}"
    start_idx = int(hashlib.sha256(seed_src.encode("utf-8")).hexdigest()[:8], 16) % len(candidates)
    for offset in range(len(candidates)):
        quote, theme = candidates[(start_idx + offset) % len(candidates)]
        if not _is_too_similar_to_recent(quote, recent):
            return quote, theme
    return candidates[start_idx]


def _get_recent_quotes(user_key: str) -> List[str]:
    with _history_lock:
        hist = _user_quote_history.get(user_key)
        return list(hist) if hist else []


def _record_quote(user_key: str, quote: str) -> None:
    with _history_lock:
        hist = _user_quote_history.get(user_key)
        if hist is None:
            hist = deque(maxlen=_MAX_HISTORY_PER_USER)
            _user_quote_history[user_key] = hist
        hist.append(quote)


def clear_quote_history(user_id: Optional[str] = None) -> None:
    """Clear bounded recent-quote history (for tests or account deletion)."""
    with _history_lock:
        if user_id is None:
            _user_quote_history.clear()
        else:
            _user_quote_history.pop(str(user_id), None)


def generate_personalized_quote(
    *,
    user_id: str,
    primary: str,
    shadow: str = "",
    scores: Optional[Mapping[str, Any]] = None,
    genres: Optional[Sequence[str]] = None,
    languages: Optional[Sequence[str]] = None,
    moods: Optional[Sequence[str]] = None,
    adapter: Any = None,
) -> Dict[str, Any]:
    """
    Generate a unique, grounded musical reflection for `user_id`.

    Uses `gemini_adapter.GeminiProviderAdapter` (M11.11 retry/fallback router)
    when available and falls back deterministically without error or blank state.
    """
    started = time.perf_counter()
    user_key = str(user_id or "anonymous").strip() or "anonymous"
    signals, context = _build_grounded_signals(
        primary=primary,
        shadow=shadow,
        scores=scores,
        genres=genres,
        languages=languages,
        moods=moods,
    )
    recent = _get_recent_quotes(user_key)

    with _inflight_lock:
        already_inflight = user_key in _inflight_users
        if not already_inflight:
            _inflight_users.add(user_key)

    if already_inflight and recent:
        return {
            "message": recent[-1],
            "theme": "recent",
            "source": "inflight_reuse",
            "model": None,
            "fallback_used": True,
            "grounded_signals": signals,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 2),
            "unique_id": hashlib.sha256(recent[-1].encode("utf-8")).hexdigest()[:12],
        }

    try:
        active_adapter = adapter
        if active_adapter is None:
            try:
                from gemini_adapter import GeminiProviderAdapter

                api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
                if api_key:
                    active_adapter = GeminiProviderAdapter(api_key=api_key, timeout_seconds=8.0)
            except Exception:
                active_adapter = None

        if active_adapter is not None and getattr(active_adapter, "is_configured", False):
            avoid_block = ""
            if recent:
                short_avoid = [q[:100] for q in recent[-5:]]
                avoid_block = "Avoid repeating or paraphrasing these recent quotes:\n- " + "\n- ".join(short_avoid)

            prompt = (
                "Write one concise, original, poetic musical reflection (10-18 words) "
                "addressing the listener directly ('You...'). Ground it strictly in ONLY "
                "these verified profile signals (never invent song counts, history, or facts):\n"
                f"{context}\n"
                f"{avoid_block}\n"
                'Return valid JSON matching {"quote": "...", "theme": "one_word"}.'
            )

            def _fallback_model() -> PersonalizedQuoteSchema:
                fq, ft = _pick_unique_deterministic(user_key, context, recent)
                return PersonalizedQuoteSchema(quote=fq, theme=ft)

            try:
                result = active_adapter._execute_structured(
                    task="personalized_reflection_quote",
                    payload={"signals": signals, "recent_count": len(recent)},
                    prompt=prompt,
                    schema=PersonalizedQuoteSchema,
                    fallback_fn=_fallback_model,
                    system_instruction=(
                        "You are SonicDNA's music reflection writer. Output strictly grounded, "
                        "original one-sentence reflections without quotes around the text."
                    ),
                    temperature=0.85,
                )
                cand_quote = _sanitize_quote_text(getattr(result, "quote", ""))
                cand_theme = str(getattr(result, "theme", "identity") or "identity")[:60]
                last_log = (active_adapter.get_usage_logs() or [None])[-1]
                used_gemini = bool(last_log is not None and getattr(last_log, "status", "") == "ok")

                if used_gemini and cand_quote and not _is_too_similar_to_recent(cand_quote, recent):
                    _record_quote(user_key, cand_quote)
                    return {
                        "message": cand_quote,
                        "theme": cand_theme,
                        "source": "gemini",
                        "model": getattr(active_adapter, "last_responding_model", None) or getattr(active_adapter, "model", None),
                        "fallback_used": False,
                        "grounded_signals": signals,
                        "latency_ms": round((time.perf_counter() - started) * 1000.0, 2),
                        "unique_id": hashlib.sha256(f"{user_key}:{cand_quote}:{len(recent)}".encode("utf-8")).hexdigest()[:12],
                    }
            except Exception:
                pass

        # Deterministic grounded fallback (unique per user & refresh)
        fb_quote, fb_theme = _pick_unique_deterministic(user_key, context, recent)
        _record_quote(user_key, fb_quote)
        return {
            "message": fb_quote,
            "theme": fb_theme,
            "source": "deterministic_fallback",
            "model": None,
            "fallback_used": True,
            "grounded_signals": signals,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 2),
            "unique_id": hashlib.sha256(f"{user_key}:{fb_quote}:{len(recent)}".encode("utf-8")).hexdigest()[:12],
        }
    finally:
        with _inflight_lock:
            _inflight_users.discard(user_key)
