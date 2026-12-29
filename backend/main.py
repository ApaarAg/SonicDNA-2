# ============================================
# MUSIC TASTE GENOME — Complete API v3.0
# Connects all backend services properly
# ============================================

import asyncio  # <--- Add this line
import html
import inspect
import ipaddress
import json
import logging
import math
import base64
import hashlib
import hmac
import mimetypes
import os,random
import re
import secrets
import sys
import threading
import time
import traceback
import uuid
from collections import deque
from pathlib import Path
from typing import Any, List, Optional, Dict, Sequence
from datetime import datetime, timedelta
from contextlib import asynccontextmanager, contextmanager
from fastapi.responses import JSONResponse, RedirectResponse
import urllib.parse
from urllib.parse import quote_plus, urlparse
import requests
from dotenv import load_dotenv
from fastapi import Body, FastAPI, HTTPException, BackgroundTasks, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from groq import Groq
from pydantic import BaseModel, Field, field_validator

# Load environment variables first. Try .env then .ENV in backend/
# instead of relying on the process working directory.
BASE_DIR = Path(__file__).parent
load_dotenv(dotenv_path=BASE_DIR / ".env")
load_dotenv(dotenv_path=BASE_DIR / ".ENV")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ── Import all services ──────────────────────
import app_database
from sqlalchemy import text
from app_database import (
    get_conn,
    SessionLocal, GenomeSnapshot, PasswordResetToken, User,
    get_or_create_user, save_genome_snapshot, get_user_timeline,
    get_user_by_id, get_snapshot_by_id, migrate_database,
    save_genome_comparison, get_genome_comparisons,
    get_spotify_connection, get_user_spotify_tracks,
    save_spotify_connection, save_spotify_tracks, update_spotify_tokens,
    delete_spotify_connection, count_duplicate_spotify_connections,
    get_or_create_session_user, latest_snapshot_id_for_user,
    find_user_by_display_name, attach_email_to_session_user,
    bump_user_token_version, delete_user_account, get_user_feedback_events,
    save_generated_playlist, get_user_playlists,
    get_user_playlist_by_id, get_playlist_for_owner,
    rename_or_update_playlist, add_track_to_playlist,
    remove_track_from_playlist, reorder_playlist_tracks,
    duplicate_generated_playlist, delete_generated_playlist,
    get_or_create_user_from_spotify, update_user_genome_profile,
    SpotifyAccountConflictError,
    get_taste_drift_history, get_database_status,
    create_assessment_session, get_assessment_session, save_assessment_session,
    log_assessment_event, save_profile_version, get_active_profile_version,
    get_profile_versions, record_preference_feedback, get_user_feedback_summary,
)

from adaptive_assessment import (
    AdaptiveQuestion,
    AssessmentConfig,
    AssessmentState,
    AudioClip,
    PairSelection,
    VALIDATED_QUESTION_BANK,
    build_assessment_profile,
    create_assessment_state,
    evaluate_stopping,
    get_personalized_assessment_insights,
    load_assessment_catalog as aa_load_assessment_catalog,
    process_comparison_response,
    process_question_answer,
    score_pair,
    select_next_pair,
    select_next_question,
    step_back,
)
from assessment_audio import load_assessment_catalog as load_audio_catalog
from gemini_adapter import GeminiProviderAdapter, SonicDnaExplanationResponse
from playback_service import PlaybackService
from real_catalog import get_real_catalog_stats, load_real_catalog

try:
    import music_providers
except ImportError:
    music_providers = None
from preference_schema import (
    ContradictionRecord,
    DIMENSION_METADATA,
    DIMENSION_NAMES,
    DimensionEstimate,
    EXPLICIT_FEEDBACK_SIGNALS,
    SonicDNAProfileV2,
    apply_explicit_feedback_signal,
    apply_user_correction,
    normalize_track_features_to_16d,
    profile_to_legacy_7d_genome,
    reset_profile_version,
)
from nl_discovery import generate_prompt_playlist, run_nl_discovery

from engine import (
    ARCHETYPES, CLUSTER_CENTROIDS, GenomeEngine,
    RADAR_FEATURES, RADAR_LABELS, SHARED_FEATURES,
    analyze_clips_ratings, analyze_open_questions,
    analyze_quiz, _build_profile_from_genome,
    get_adaptive_clips, get_calibration_clips,
)
# SpotifyService from fixed module
from spotify_service_fixed import REGIONS, SpotifyService

from Compatibility import CompatibilityEngine, format_comparison_for_frontend

from Share_link import (
    create_share_links_table, generate_share_link,
    get_share_link_details, complete_share_link,
    get_user_share_links, invalidate_share_link,
    get_share_link_analytics, get_global_viral_stats
)

from Leaderboard import (
    create_city_tracking_table, save_user_location,
    get_city_archetype_distribution, get_top_cities_leaderboard,
    get_archetype_strongholds, get_global_archetype_distribution,
    compare_city_vs_global, generate_city_shareable_text,
    get_city_comparison_headline
)

from playlist_generator import PlaylistGenerator
from spotify_oauth_service import SpotifyOAuthService
from token_security import token_encryption_configured
from adaptive_questions import AdaptiveQuestionService
from clip_rotation import ClipAssetRotator, DynamicClipRotator, clip_distribution_diagnostics, select_round_clip_ids
from gemini_service import gemini_service
from feedback.feedback_models import make_feedback_subject_id, new_feedback_subject_id
from feedback.feedback_store import JsonlFeedbackStore

# ── Schema separation models (serialization boundary only) ────────────────
try:
    from models.response_models import PlaylistResponse
    from models.debug_models import (
        DebugPlayloadEnvelope, RecommendationTrace, FlowEvaluationReport
    )
    _MODELS_AVAILABLE = True
except ImportError:
    _MODELS_AVAILABLE = False  # pragma: no cover

from Email_service import (
    migrate_email_system, queue_email,
    send_comparison_complete_notification,
    send_retake_reminder, send_share_link_created_notification,
    process_email_queue
)
from email_scheduler import (
    start_email_scheduler,
    stop_email_scheduler,
    trigger_recalibration_reminders
)
from genome_verification import run_genome_verification

# ── Taste Drift / Evolution Engine ───────────────────────────────────────────
try:
    from taste_evolution import track_taste_drift, DRIFT_INTERVAL_DAYS as _DRIFT_INTERVAL_DAYS
    _TASTE_EVOLUTION_AVAILABLE = True
except Exception as _te_err:
    print(f"[startup.warn] taste_evolution unavailable: {_te_err}")
    track_taste_drift = None
    _DRIFT_INTERVAL_DAYS = 7
    _TASTE_EVOLUTION_AVAILABLE = False

# ── New Feature Module Routers ────────────────────────────────────────────────
# Each module already declares its own router prefix; we just include them.
try:
    from social_constellation import router as gravity_router
    _GRAVITY_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] social_constellation unavailable: {_e}")
    gravity_router = None
    _GRAVITY_AVAILABLE = False

try:
    from genome_evolution import router as evolution_router
    _EVOLUTION_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] genome_evolution unavailable: {_e}")
    evolution_router = None
    _EVOLUTION_AVAILABLE = False

try:
    from share_manager import router as share_mgr_router, compat_router as compat_invites_router
    _SHARE_MGR_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] share_manager unavailable: {_e}")
    share_mgr_router = None
    compat_invites_router = None
    _SHARE_MGR_AVAILABLE = False

try:
    from music_atlas import router as atlas_router
    _ATLAS_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] music_atlas unavailable: {_e}")
    atlas_router = None
    _ATLAS_AVAILABLE = False

try:
    from leaderboards import router as leaderboard_router
    _LEADERBOARD_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] leaderboards unavailable: {_e}")
    leaderboard_router = None
    _LEADERBOARD_AVAILABLE = False

try:
    from identity_narratives import router as identity_router
    _IDENTITY_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] identity_narratives unavailable: {_e}")
    identity_router = None
    _IDENTITY_AVAILABLE = False

try:
    from recommendations import (
        router as recommendations_router,
        RecommendationService,
        RecRequest,
    )
    _RECOMMENDATIONS_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] recommendations unavailable: {_e}")
    recommendations_router = None
    RecommendationService = None
    RecRequest = None
    _RECOMMENDATIONS_AVAILABLE = False

try:
    from app_database import create_new_module_tables
    _APP_DB_AVAILABLE = True
except Exception as _e:
    print(f"[startup.warn] app_database unavailable: {_e}")
    create_new_module_tables = None
    _APP_DB_AVAILABLE = False

# ── Paths ─────────────────────────────────────
DATA_DIR = Path(__file__).parent / "data"
STATIC_DIR = Path(__file__).parent / "static"
CLIPS_DIR = DATA_DIR / "clips"
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
IMAGES_DIR = Path(__file__).parent.parent / "images"


LOCAL_FRONTEND_FALLBACK = "http://localhost:5500/frontend/index.html"
INSECURE_SESSION_SECRETS = {
    "",
    "sonicdna-local-session-secret",
    "change-me",
    "changeme",
    "secret",
    "password",
}


def _app_environment() -> str:
    return (
        os.getenv("SONICDNA_ENV")
        or os.getenv("APP_ENV")
        or os.getenv("ENV")
        or os.getenv("ENVIRONMENT")
        or os.getenv("NODE_ENV")
        or "development"
    ).strip().lower()


def _is_production_environment() -> bool:
    return _app_environment() in {"production", "prod"}


def _frontend_url() -> Optional[str]:
    return os.getenv("SONICDNA_FRONTEND_URL") or os.getenv("FRONTEND_URL")


def _origin_from_url(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    parsed = urlparse(value)
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")


def _split_csv_env(value: Optional[str]) -> List[str]:
    return [item.strip().rstrip("/") for item in (value or "").split(",") if item.strip()]


def _cors_origins() -> List[str]:
    raw_frontend = os.getenv("FRONTEND_URL") or os.getenv("SONICDNA_FRONTEND_URL") or ""
    frontend_origins = []
    for item in _split_csv_env(raw_frontend):
        orig = _origin_from_url(item) or item
        if orig and orig not in frontend_origins:
            frontend_origins.append(orig)

    configured = _split_csv_env(os.getenv("CORS_ALLOW_ORIGINS"))
    combined = []
    for item in frontend_origins + configured:
        orig = _origin_from_url(item) or item
        if orig and orig not in combined:
            combined.append(orig)

    if _is_production_environment():
        # Strictly accept domains specified in FRONTEND_URL / CORS_ALLOW_ORIGINS; exclude '*' and 'null'
        origins = [orig for orig in combined if orig != "*" and orig != "null"]
        return origins

    # In development/test, return configured origins or wildcard without appending 'null'
    origins = [orig for orig in combined if orig != "null"]
    return origins or ["*"]



def _get_http_logger() -> logging.Logger:
    logger = logging.getLogger("sonicdna.http")
    level_name = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()
    level = getattr(logging, level_name, logging.INFO)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    return logger


_HTTP_LOGGER = _get_http_logger()


def _redact_for_log(value: object) -> str:
    text = str(value)
    text = re.sub(
        r"(?i)(authorization\s*:\s*bearer\s+)[A-Za-z0-9._~+/=-]+",
        r"\1[redacted]",
        text,
    )
    text = re.sub(
        r"(?i)(x-admin-token\s*:\s*)[A-Za-z0-9._~+/=-]+",
        r"\1[redacted]",
        text,
    )
    text = re.sub(
        r"(?i)([\"']?\b(?:access_token|refresh_token|client_secret|session_token|admin_token|api_key|password|secret|SESSION_TOKEN_SECRET|SPOTIFY_TOKEN_ENCRYPTION_KEY|SONICDNA_ADMIN_TOKEN|GEMINI_API_KEY|SPOTIFY_CLIENT_SECRET|SMTP_PASSWORD|EMAIL_API_KEY|RESEND_API_KEY|SENDGRID_API_KEY)\b[\"']?\s*[:=]\s*[\"']?)[^,\"'\s&}]+",
        r"\1[redacted]",
        text,
    )
    text = re.sub(
        r"([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        "[redacted-email]",
        text,
    )
    text = re.sub(
        r"(://)([^:/@\s]+:[^/@\s]+@)",
        r"\1[redacted]@",
        text,
    )
    return text


def _is_local_url(value: Optional[str]) -> bool:
    parsed = urlparse(value or "")
    host = (parsed.hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local")


def _is_https_url(value: Optional[str]) -> bool:
    return urlparse(value or "").scheme == "https"


def validate_deployment_environment() -> dict:
    env = _app_environment()
    production = _is_production_environment()
    errors = []
    warnings = []

    session_secret = os.getenv("SESSION_TOKEN_SECRET") or ""
    admin_token = (os.getenv("SONICDNA_ADMIN_TOKEN") or "").strip()
    frontend_url = _frontend_url() or ""
    cors_origins = _split_csv_env(os.getenv("CORS_ALLOW_ORIGINS"))

    if not session_secret:
        message = "SESSION_TOKEN_SECRET is not set; session tokens will use an unsafe fallback."
        (errors if production else warnings).append(message)
    elif session_secret.strip().lower() in INSECURE_SESSION_SECRETS or len(session_secret) < 32:
        message = "SESSION_TOKEN_SECRET is too weak for production session signing."
        (errors if production else warnings).append(message)

    insecure_admin_tokens = INSECURE_SESSION_SECRETS | {
        "replace-with-strong-admin-token",
        "admin",
        "admin-token",
        "test-admin-token",
    }
    if not admin_token:
        message = "SONICDNA_ADMIN_TOKEN is not set; admin endpoints will fail closed."
        (errors if production else warnings).append(message)
    elif admin_token.lower() in insecure_admin_tokens or "replace-with" in admin_token.lower() or len(admin_token) < 24:
        message = "SONICDNA_ADMIN_TOKEN must be at least 24 characters and not a placeholder in production."
        (errors if production else warnings).append(message)

    if not frontend_url:
        message = "FRONTEND_URL or SONICDNA_FRONTEND_URL is not set; redirects will use a local fallback."
        (errors if production else warnings).append(message)
    elif production and (not _is_https_url(frontend_url) or _is_local_url(frontend_url)):
        errors.append("FRONTEND_URL / SONICDNA_FRONTEND_URL must be a public HTTPS URL in production.")

    if production and "*" in cors_origins:
        errors.append("CORS_ALLOW_ORIGINS must not include '*' in production.")
    if production and not _cors_origins():
        errors.append("Production CORS has no allowed origins configured.")

    db_status = get_database_status()
    if db_status.get("fallback_active") and not bool(os.getenv("SONICDNA_ALLOW_SQLITE_PERSISTENCE")):
        message = (
            f"Production database unreachable: {db_status.get('fallback_reason')}. "
            "Cross-instance persistence requires a reachable PostgreSQL database. "
            "Update DATABASE_URL or verify your managed PostgreSQL instance is running. "
            "To explicitly allow local persistence, set SONICDNA_ALLOW_SQLITE_PERSISTENCE=1."
        )
        if production and os.getenv("SONICDNA_REQUIRE_POSTGRES", "").lower() in {"1", "true", "yes"}:
            errors.append(message)
        else:
            (errors if production and not bool(os.getenv("SONICDNA_ALLOW_SQLITE_PERSISTENCE")) else warnings).append(message)

    return {
        "environment": env,
        "production": production,
        "errors": errors,
        "warnings": warnings,
        "cors_origins": _cors_origins(),
        "database": db_status,
    }


def enforce_deployment_environment() -> dict:
    report = validate_deployment_environment()
    for warning in report["warnings"]:
        print(f"[startup.config.warning] {warning}")
    for error in report["errors"]:
        print(f"[startup.config.error] {error}")
    if report["production"] and report["errors"]:
        raise RuntimeError("Unsafe production configuration: " + "; ".join(report["errors"]))
    return report


def _production_safe_detail(prefix: str, exc: Exception) -> str:
    """Return a generic error message in production, detailed one in development."""
    if _is_production_environment():
        return f"{prefix}."
    return f"{prefix}: {_redact_for_log(exc)}"


def _record_latency(metric: str, duration_ms: float, context: Optional[str] = None) -> None:
    try:
        from monitoring.metrics_store import get_store
        get_store().record_latency(metric, duration_ms)
    except Exception:
        pass
    label = f" context={context}" if context else ""
    print(f"[latency] metric={metric}{label} duration_ms={duration_ms:.2f}")


@contextmanager
def _latency_span(metric: str, context: Optional[str] = None):
    start = time.perf_counter()
    try:
        yield
    finally:
        _record_latency(metric, (time.perf_counter() - start) * 1000, context=context)

# ══════════════════════════════════════════════
# LIFESPAN HANDLER (replaces on_startup/on_shutdown)
# ══════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Modern FastAPI lifespan handler.
    Runs migrations and initialization on startup.
    """
    # STARTUP
    enforce_deployment_environment()
    print("[startup] Running database migrations...")
    try:
        migrate_database()
        print("[startup.ok] Database migrations complete")
    except Exception as e:
        print(f"[startup.warn] Database migration failed: {e}")
    
    try:
        create_share_links_table()
        print("[startup.ok] Share links table ready")
    except Exception as e:
        print(f"[startup.warn] Share links table creation failed: {e}")
    
    try:
        create_city_tracking_table()
        print("[startup.ok] City tracking table ready")
    except Exception as e:
        print(f"[startup.warn] City tracking table creation failed: {e}")
    
    try:
        migrate_email_system()
        print("[startup.ok] Email system migrated")
    except Exception as e:
        print(f"[startup.warn] Email system migration failed: {e}")

    # Create tables for new feature modules (SQLAlchemy-based)
    if create_new_module_tables:
        try:
            create_new_module_tables()
        except Exception as e:
            print(f"[startup.warn] New module table creation failed: {e}")

    try:
        start_email_scheduler()
        print("[startup.ok] Background email reminder scheduler started")
    except Exception as e:
        print(f"[startup.warn] Failed to start email scheduler: {e}")

    # ── Taste Drift background loop ──────────────────────────────────────
    _drift_stop_event: asyncio.Event = asyncio.Event()

    async def _drift_loop() -> None:
        """Repeating asyncio task: runs track_taste_drift() every DRIFT_INTERVAL_DAYS."""
        interval_secs = _DRIFT_INTERVAL_DAYS * 86_400
        while not _drift_stop_event.is_set():
            try:
                if track_taste_drift is not None:
                    await track_taste_drift()
            except Exception as _drift_exc:
                print(f"[drift.warn] Unhandled error in drift loop: {_drift_exc}")
            try:
                await asyncio.wait_for(
                    _drift_stop_event.wait(), timeout=float(interval_secs)
                )
            except asyncio.TimeoutError:
                pass  # Normal: interval elapsed, run again

    _drift_task: Optional[asyncio.Task] = None
    if _TASTE_EVOLUTION_AVAILABLE:
        try:
            _drift_task = asyncio.create_task(_drift_loop())
            print(
                f"[startup.ok] Taste drift scheduler started "
                f"(interval={_DRIFT_INTERVAL_DAYS}d)"
            )
        except Exception as _e:
            print(f"[startup.warn] Taste drift scheduler failed to start: {_e}")
            _drift_task = None

    yield  # App runs here

    # SHUTDOWN
    print("[shutdown] Shutting down gracefully...")
    # Stop drift loop
    _drift_stop_event.set()
    if _drift_task and not _drift_task.done():
        try:
            await asyncio.wait_for(_drift_task, timeout=5.0)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            _drift_task.cancel()
    print("[shutdown.ok] Taste drift scheduler stopped")

    try:
        stop_email_scheduler()
        print("[shutdown.ok] Background email scheduler stopped")
    except Exception as e:
        print(f"[shutdown.warn] Error stopping email scheduler: {e}")

# ── Initialize FastAPI App ────────────────────
app = FastAPI(
    title="Music Taste Genome API",
    version="3.0.0",
    description="Complete API with Compatibility, Leaderboards, and Social Features",
    lifespan=lifespan  # ← FIX: Use modern lifespan instead of on_startup
)


class _SlidingWindowRateLimiter:
    """Thread-safe in-memory per-(scope, key) sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[tuple[str, str], deque[float]] = {}
        self._ops = 0

    def check(self, scope: str, key: str, limit: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        if limit <= 0:
            return True, 0
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket_key = (scope, key)
        with self._lock:
            self._ops += 1
            if self._ops % 500 == 0:
                stale_keys = [
                    k for k, dq in self._buckets.items()
                    if not dq or dq[-1] <= cutoff
                ]
                for k in stale_keys:
                    self._buckets.pop(k, None)
            dq = self._buckets.setdefault(bucket_key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])) + 1)
                return False, retry_after
            dq.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
            self._ops = 0


_rate_limiter = _SlidingWindowRateLimiter()
_SOCIAL_RECOMPUTE_LOCK = threading.Lock()
_SOCIAL_RECOMPUTE_LAST_AT: Dict[str, float] = {}

_AUTH_RATE_LIMIT_PATHS = frozenset({
    "/auth/login",
    "/auth/register",
    "/auth/reset-request",
    "/auth/reset",
})


_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _resolve_request_id(request: Request) -> str:
    raw = (request.headers.get("X-Request-ID") or "").strip()
    if raw and _REQUEST_ID_PATTERN.match(raw):
        return raw
    return uuid.uuid4().hex


def _emit_http_request_log(
    request_id: str,
    method: str,
    path: str,
    status_code: int,
    duration_ms: float,
) -> None:
    payload: Dict[str, Any] = {
        "event": "http_request",
        "request_id": request_id,
        "method": method,
        "path": _redact_for_log(path),
        "status_code": status_code,
        "duration_ms": round(duration_ms, 2),
    }
    if status_code >= 500:
        payload["error_category"] = "server_error"
    elif status_code >= 400:
        payload["error_category"] = "client_error"

    serialized = _redact_for_log(json.dumps(payload, separators=(",", ":"), default=str))
    if status_code >= 500:
        _HTTP_LOGGER.error(serialized)
    elif status_code >= 400:
        _HTTP_LOGGER.warning(serialized)
    else:
        _HTTP_LOGGER.info(serialized)


def _client_ip_for_rate_limit(request: Request) -> str:
    if (os.getenv("SONICDNA_TRUST_PROXY_HEADERS") or "").strip().lower() in {"1", "true", "yes", "on"}:
        xff = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        if xff:
            return xff
    return (request.client.host if request.client and request.client.host else "unknown").strip()


def _configured_rpm(env_name: str, prod_default: int, dev_default: int) -> int:
    raw = (os.getenv(env_name) or "").strip()
    if raw:
        try:
            return int(raw)
        except ValueError:
            pass
    return prod_default if _is_production_environment() else dev_default


def _apply_safety_headers(request: Request, response: Any) -> Any:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")

    forwarded_proto = (request.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
    is_https = request.url.scheme == "https" or forwarded_proto == "https"
    if _is_production_environment() and is_https:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

    request_id = getattr(getattr(request, "state", None), "request_id", None)
    if request_id:
        response.headers["X-Request-ID"] = request_id

    path = request.url.path
    if path.startswith(("/audio", "/assessment-audio", "/real-audio", "/real-assessment-audio", "/static")):
        response.headers.setdefault("Cache-Control", "public, max-age=86400")
    elif path.startswith(("/auth", "/user", "/spotify", "/share", "/feedback", "/admin", "/health", "/ready", "/assessment", "/profile", "/playback", "/catalog", "/validation", "/playlists", "/playlist", "/ai", "/recommendations")):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.middleware("http")
async def production_safety_headers(request: Request, call_next):
    path = request.url.path
    method = request.method.upper()
    request_id = _resolve_request_id(request)
    request.state.request_id = request_id
    start_time = time.perf_counter()

    def _finalize(resp: Any) -> Any:
        _apply_safety_headers(request, resp)
        duration_ms = (time.perf_counter() - start_time) * 1000
        _emit_http_request_log(request_id, method, path, getattr(resp, "status_code", 200), duration_ms)
        return resp

    # In-memory per-IP rate limiting for auth and NL discovery endpoints
    if method == "POST" and path in _AUTH_RATE_LIMIT_PATHS:
        limit = _configured_rpm("SONICDNA_AUTH_RATE_LIMIT_RPM", prod_default=30, dev_default=300)
        allowed, retry_after = _rate_limiter.check("auth", f"{path}:{_client_ip_for_rate_limit(request)}", limit)
        if not allowed:
            resp = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
                headers={"Retry-After": str(retry_after)},
            )
            return _finalize(resp)
    elif method == "POST" and path == "/recommendations/nl":
        limit = _configured_rpm("SONICDNA_NL_RATE_LIMIT_RPM", prod_default=60, dev_default=300)
        allowed, retry_after = _rate_limiter.check("nl", _client_ip_for_rate_limit(request), limit)
        if not allowed:
            resp = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
                headers={"Retry-After": str(retry_after)},
            )
            return _finalize(resp)

    # Cooldown DoS guard for expensive full-table /social/neighbors/{user_id}?recompute=true
    if method == "GET" and path.startswith("/social/neighbors/"):
        recompute_val = (request.query_params.get("recompute") or "").strip().lower()
        if recompute_val in {"1", "true", "yes", "on"} and not _is_valid_admin_request(request):
            target_uid = path.removeprefix("/social/neighbors/").strip("/")
            caller_uid = resolve_session_token(_extract_session_token(None, request))
            if not caller_uid:
                resp = JSONResponse(
                    status_code=401,
                    content={"detail": "Authentication required. Provide a valid session token."},
                )
                return _finalize(resp)
            if str(caller_uid).lower() != target_uid.lower():
                resp = JSONResponse(
                    status_code=403,
                    content={"detail": "Forbidden: session user does not match requested user."},
                )
                return _finalize(resp)
            cooldown = float(os.getenv("SONICDNA_SOCIAL_RECOMPUTE_COOLDOWN_SECONDS") or "60")
            now = time.monotonic()
            with _SOCIAL_RECOMPUTE_LOCK:
                last_at = _SOCIAL_RECOMPUTE_LAST_AT.get(str(caller_uid).lower())
                if last_at is not None and cooldown > 0 and (now - last_at) < cooldown:
                    retry_after = max(1, int(cooldown - (now - last_at)) + 1)
                    resp = JSONResponse(
                        status_code=429,
                        content={"detail": "Neighbor recomputation cooldown active. Please retry later."},
                        headers={"Retry-After": str(retry_after)},
                    )
                    return _finalize(resp)
                _SOCIAL_RECOMPUTE_LAST_AT[str(caller_uid).lower()] = now

    try:
        response = await call_next(request)
    except Exception:
        duration_ms = (time.perf_counter() - start_time) * 1000
        _emit_http_request_log(request_id, method, path, 500, duration_ms)
        raise
    return _finalize(response)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file mounts
mimetypes.add_type("audio/wav", ".wav")
ASSESSMENT_AUDIO_DIR = DATA_DIR / "assessment_audio"
ASSESSMENT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/assessment-audio", StaticFiles(directory=str(ASSESSMENT_AUDIO_DIR)), name="assessment-audio")

REAL_CATALOG_PREVIEWS_DIR = DATA_DIR / "real_catalog_previews"
REAL_CATALOG_PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/real-audio", StaticFiles(directory=str(REAL_CATALOG_PREVIEWS_DIR)), name="real-audio")

REAL_ASSESSMENT_AUDIO_DIR = DATA_DIR / "real_assessment_audio"
REAL_ASSESSMENT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/real-assessment-audio", StaticFiles(directory=str(REAL_ASSESSMENT_AUDIO_DIR)), name="real-assessment-audio")

# Module-level M9/M10 verified playback service
playback_service = PlaybackService(data_dir=DATA_DIR, verify_disk_assets=True)
if (DATA_DIR / "real_music_catalog.json").exists():
    playback_service.load_catalog_file(DATA_DIR / "real_music_catalog.json")
if (DATA_DIR / "real_music_catalog_extended.json").exists():
    playback_service.load_catalog_file(DATA_DIR / "real_music_catalog_extended.json")
if (DATA_DIR / "real_assessment_catalog.json").exists():
    playback_service.load_catalog_file(DATA_DIR / "real_assessment_catalog.json")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

if CLIPS_DIR.exists():
    app.mount("/audio", StaticFiles(directory=str(CLIPS_DIR)), name="audio")

if FRONTEND_DIR.exists():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")
    if (FRONTEND_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="frontend_assets")


@app.get("/env-config.js", include_in_schema=False)
def serve_env_config():
    from fastapi.responses import FileResponse, Response
    cfg_path = FRONTEND_DIR / "env-config.js"
    if cfg_path.exists():
        return FileResponse(str(cfg_path), media_type="application/javascript")
    return Response(content="/* no build-time env override */\n", media_type="application/javascript")


@app.get("/runtime-config.js", include_in_schema=False)
def serve_runtime_config():
    cfg_path = FRONTEND_DIR / "runtime-config.js"
    if cfg_path.exists():
        from fastapi.responses import FileResponse
        return FileResponse(str(cfg_path), media_type="application/javascript")
    raise HTTPException(status_code=404, detail="runtime-config.js not found")

if IMAGES_DIR.exists():
    app.mount("/images", StaticFiles(directory=str(IMAGES_DIR)), name="images")

# ── Register new feature module routers ──────────────────────────────────────
if _GRAVITY_AVAILABLE and gravity_router:
    app.include_router(gravity_router)
    print("[startup.ok] Gravity Network router registered (/social/...)")

if _EVOLUTION_AVAILABLE and evolution_router:
    app.include_router(evolution_router)
    print("[startup.ok] Genome Evolution router registered (/evolution/...)")

if _SHARE_MGR_AVAILABLE and share_mgr_router:
    app.include_router(share_mgr_router)
    print("[startup.ok] Share Manager router registered (/share-manager/...)")

if _SHARE_MGR_AVAILABLE and compat_invites_router:
    app.include_router(compat_invites_router)
    print("[startup.ok] Compatibility Invites router registered (/compatibility/...)")

if _ATLAS_AVAILABLE and atlas_router:
    app.include_router(atlas_router)
    print("[startup.ok] Music Atlas router registered (/atlas/...)")

if _LEADERBOARD_AVAILABLE and leaderboard_router:
    app.include_router(leaderboard_router)
    print("[startup.ok] Leaderboard router registered (/leaderboard/...)")

if _IDENTITY_AVAILABLE and identity_router:
    app.include_router(identity_router)
    print("[startup.ok] Identity Narratives router registered (/identity/...)")

if _RECOMMENDATIONS_AVAILABLE and recommendations_router:
    app.include_router(recommendations_router)
    print("[startup.ok] Recommendations router registered (/recommendations/...)")

try:
    from listener_validation import router as validation_router
    app.include_router(validation_router)
    print("[startup.ok] Listener Validation router registered (/validation/...)")
except Exception as _lv_err:
    print(f"[startup.warn] Listener Validation router unavailable: {_lv_err}")

# ── Initialize Services ───────────────────────

print("[startup] Initializing services...")

try:
    engine = GenomeEngine(lazy=True)
    print("[startup.ok] GenomeEngine loaded")
except Exception as e:
    print(f"[startup.warn] GenomeEngine initialization failed: {e}")
    engine = None

try:
    spotify = SpotifyService()
    print("[startup.ok] SpotifyService authenticated")
except Exception as e:
    print(f"[startup.warn] SpotifyService initialization failed: {e}")
    spotify = None

try:
    groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    print("[startup.ok] Groq client ready")
except Exception as e:
    print(f"[startup.warn] Groq client initialization failed: {e}")
    groq_client = None

# Initialize Phase 2 engines
compatibility_engine = CompatibilityEngine()
playlist_generator = PlaylistGenerator(spotify_service=spotify) if spotify else PlaylistGenerator()
adaptive_question_service = AdaptiveQuestionService.from_env()
gemini_adapter = GeminiProviderAdapter()

print("[startup.ok] All engines initialized")

# ── Load clip metadata ────────────────────────
CLIP_FEATURES_PATH = DATA_DIR / "clip_features.json"
CLIP_FEATURES: dict = {}
if CLIP_FEATURES_PATH.exists():
    with open(CLIP_FEATURES_PATH, encoding="utf-8") as f:
        CLIP_FEATURES = json.load(f)
    print(f"[startup.ok] Loaded {len(CLIP_FEATURES)} clip features")

# ════════════════════════════════════════════
# PYDANTIC MODELS
# ════════════════════════════════════════════

class QuizPayload(BaseModel):
    answers: List[int]

class OpenQuizPayload(BaseModel):
    q1: str
    q2: str = ""
    q3: str = ""
    region: str = "global_english"

class AdaptiveOpenPayload(BaseModel):
    answers: List[str]
    clip_ratings: List[dict] = []
    region: str = "global_english"
    session_token: Optional[str] = None
    user_id: Optional[str] = None

class ClipRating(BaseModel):
    clip_id: str
    rating: float

class ClipRatingsPayload(BaseModel):
    ratings: List[ClipRating]
    region: str = "global_english"
    session_token: Optional[str] = None
    user_id: Optional[str] = None

class AdaptiveQuestionPayload(BaseModel):
    previous_answers: List[str]
    clip_ratings: List[dict]
    covered_dimensions: List[str] = []
    asked_questions: List[str] = []

class AdaptiveClipsPayload(BaseModel):
    existing_ratings: List[dict]
    round_number: int = 2
    session_key: Optional[str] = None

class UserPayload(BaseModel):
    email: str
    display_name: Optional[str] = None

class SessionUserPayload(BaseModel):
    session_token: Optional[str] = None
    user_id: Optional[str] = None
    display_name: Optional[str] = None
    email: Optional[str] = None
    requested_minutes: Optional[int] = None
    target_minutes: Optional[int] = None
    session_type: Optional[str] = None

class SaveSnapshotPayload(BaseModel):
    session_token: Optional[str] = None
    user_id: Optional[str] = None
    result: dict
    region: str = "global_english"

class CompareUsersPayload(BaseModel):
    session_token: Optional[str] = None
    share_code: Optional[str] = None
    display_name: Optional[str] = None
    user_a_id: Optional[str] = None
    user_b_id: Optional[str] = None
    snapshot_a_id: Optional[str] = None
    snapshot_b_id: Optional[str] = None

class ShareLinkPayload(BaseModel):
    session_token: Optional[str] = None
    user_id: Optional[str] = None
    snapshot_id: Optional[str] = None
    expiry_days: int = 30

class CompleteShareLinkPayload(BaseModel):
    share_code: str
    session_token: Optional[str] = None
    invitee_user_id: Optional[str] = None
    invitee_snapshot_id: Optional[str] = None

class LocationPayload(BaseModel):
    user_id: Optional[str] = None
    session_token: Optional[str] = None
    city: str
    country: Optional[str] = None
    region: Optional[str] = None
    ip_address: Optional[str] = None

class PlaylistTrialPayload(BaseModel):
    genome: Dict[str, float]
    playlist_size: int = 12
    target_minutes: Optional[int] = 30
    mode: str = "regional"
    cluster_id: int = 3
    region_key: str = "global_english"
    discovery_ratio: float = 0.5
    mood: Optional[str] = None
    exploration_factor: float = 0.3
    include_explanations: bool = False
    session_type: Optional[str] = None   # flow-engine sequencing profile

class FeedbackEventsPayload(BaseModel):
    session_token: Optional[str] = None
    session_id: Optional[str] = None
    feedback_subject_id: Optional[str] = None
    events: List[dict]


clip_rotator = DynamicClipRotator(CLIP_FEATURES, CLIPS_DIR)
if _is_production_environment():
    SESSION_SECRET = os.getenv("SESSION_TOKEN_SECRET") or ""
    if not SESSION_SECRET:
        raise RuntimeError("SESSION_TOKEN_SECRET is required in production.")
else:
    SESSION_SECRET = os.getenv("SESSION_TOKEN_SECRET") or "sonicdna-local-session-secret"
spotify_oauth = SpotifyOAuthService(SESSION_SECRET)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


SESSION_TOKEN_TTL_SECONDS = int(os.getenv("SESSION_TOKEN_TTL_SECONDS") or str(7 * 24 * 3600))


def make_session_token(
    user_id: str,
    token_version: Optional[int] = None,
    ttl_seconds: Optional[int] = None,
) -> str:
    if token_version is None:
        user = get_user_by_id(str(user_id))
        resolved_ver = int(user.get("token_version") or 1) if user else 1
    else:
        resolved_ver = int(token_version or 1)
    ttl = SESSION_TOKEN_TTL_SECONDS if ttl_seconds is None else int(ttl_seconds)
    body = {
        "uid": str(user_id).lower(),
        "exp": int(time.time()) + ttl,
        "ver": resolved_ver,
    }
    payload = _b64(json.dumps(body, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(SESSION_SECRET.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest()
    return f"sd1.{payload}.{_b64(sig)}"


def resolve_session_token(session_token: Optional[str]) -> Optional[str]:
    if not session_token:
        return None
    try:
        prefix, payload, sig = session_token.split(".", 2)
        if prefix != "sd1" or not payload or not sig:
            return None
        expected = hmac.new(SESSION_SECRET.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64(expected), sig):
            return None
        decoded = _unb64(payload).decode("utf-8").strip()
        if not decoded:
            return None
        if decoded.startswith("{"):
            data = json.loads(decoded)
            if not isinstance(data, dict):
                return None
            uid = str(data.get("uid") or "").strip()
            exp = data.get("exp")
            ver = data.get("ver")
            if not uid:
                return None
            if isinstance(exp, bool) or not isinstance(exp, (int, float)):
                return None
            if int(exp) <= int(time.time()):
                return None
            if isinstance(ver, bool) or not isinstance(ver, int) or ver < 1:
                return None
            user = get_user_by_id(uid)
            if not user or int(user.get("token_version") or 1) != ver:
                return None
            return str(user["id"])

        # Legacy raw-UUID token compatibility: revoked once token_version is bumped above 1
        user = get_user_by_id(decoded)
        if not user or int(user.get("token_version") or 1) != 1:
            return None
        return str(user["id"])
    except Exception:
        return None


def public_user(user: dict) -> dict:
    return {
        "display_name": user.get("display_name") or "Anonymous Listener",
        "is_anonymous": not user.get("email") or str(user.get("email")).endswith("@sonicdna.local"),
    }


def issue_public_session(user: dict) -> dict:
    source_id = str(user.get("id", "")).replace("-", "").upper()
    profile_code = f"SD-{source_id[:6]}" if source_id else "SD-ANON"
    return {
        "session_token": make_session_token(user["id"], token_version=user.get("token_version")),
        "display_name": user.get("display_name") or "Anonymous Listener",
        "email": user.get("email"),
        "profile_code": profile_code,
        "is_new": bool(user.get("is_new")),
        "is_anonymous": bool(user.get("is_anonymous", not user.get("email"))),
    }


def resolve_payload_user(session_token: Optional[str] = None, user_id: Optional[str] = None) -> Optional[str]:
    return resolve_session_token(session_token)


def _extract_session_token(
    session_token: Optional[str] = None,
    request: Optional[Request] = None,
) -> Optional[str]:
    """Extract session token from explicit parameter or Authorization: Bearer header."""
    if session_token:
        return session_token
    if request is not None:
        auth_header = request.headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
            if token:
                return token
        x_tok = (request.headers.get("x-session-token") or "").strip()
        if x_tok:
            return x_tok
    return None


def _require_authenticated_user(
    session_token: Optional[str] = None,
    request: Optional[Request] = None,
    expected_user_id: Optional[str] = None,
) -> str:
    """Resolve and verify a session token, raising 401 on missing/invalid/mismatched user."""
    token = _extract_session_token(session_token, request)
    user_id = resolve_session_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Valid session_token required.")
    if expected_user_id is not None and str(user_id) != str(expected_user_id):
        raise HTTPException(status_code=401, detail="Session token does not match requested user.")
    return user_id


def _require_admin_token(request: Request) -> None:
    """Verify SONICDNA_ADMIN_TOKEN via X-Admin-Token or Authorization: Bearer; always fail closed when unset."""
    expected = (os.getenv("SONICDNA_ADMIN_TOKEN") or "").strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Admin access is disabled: admin token is not configured.",
        )
    provided = (request.headers.get("x-admin-token") or "").strip()
    if not provided:
        auth_header = request.headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            provided = auth_header[7:].strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid admin token.")


def _is_valid_admin_request(request: Request, session_token: Optional[str] = None) -> bool:
    """Return True only when SONICDNA_ADMIN_TOKEN is configured and matched by the request."""
    expected = (os.getenv("SONICDNA_ADMIN_TOKEN") or "").strip()
    if not expected:
        return False
    provided = (request.headers.get("x-admin-token") or "").strip()
    if not provided:
        auth_header = request.headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            cand = auth_header[7:].strip()
            if cand and cand != (session_token or ""):
                provided = cand
    return bool(provided and hmac.compare_digest(provided, expected))


def _feedback_events_path() -> Path:
    configured = os.getenv("SONICDNA_FEEDBACK_EVENTS_PATH")
    return Path(configured) if configured else DATA_DIR / "feedback_events.jsonl"


def _feedback_subject_for(payload: FeedbackEventsPayload) -> str:
    user_id = resolve_session_token(payload.session_token)
    if user_id:
        return make_feedback_subject_id(user_id)
    if payload.feedback_subject_id:
        return str(payload.feedback_subject_id)
    if payload.session_id or payload.session_token:
        return make_feedback_subject_id(payload.session_id or payload.session_token or "")
    return new_feedback_subject_id()


def _safe_feedback_event(raw_event: dict, *, subject: str, session_id: str) -> dict:
    allowed_keys = {
        "event_type",
        "playlist_id",
        "track_id",
        "track_name",
        "artist",
        "position",
        "skip_after_ms",
        "replay_count",
        "source",
        "is_exploration",
        "client_context",
    }
    event = {key: value for key, value in dict(raw_event).items() if key in allowed_keys and value is not None}
    event_type = str(event.get("event_type") or "client_event").strip().lower()
    if not re.match(r"^[a-z0-9_:-]{1,80}$", event_type):
        event_type = "client_event"
    context = event.get("client_context") if isinstance(event.get("client_context"), dict) else {}
    event["event_type"] = event_type
    event["client_context"] = {
        key: value
        for key, value in context.items()
        if isinstance(key, str) and len(key) <= 64
    }
    event["feedback_subject_id"] = subject
    event["session_id"] = session_id
    event["timestamp"] = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    event["privacy"] = {
        "canonical_identity_stored": False,
        "stores_raw_profile": False,
        "intended_use": "offline_analysis_only",
    }
    return event


def _redirect_with_spotify_status(
    return_to: Optional[str],
    status: str,
    detail: str = "",
    session_token: Optional[str] = None,
) -> RedirectResponse:
    frontend_url = os.getenv("FRONTEND_URL", "https://sonic-dna-2.vercel.app")
    base_url = return_to or frontend_url
    if not return_to:
        base_url = base_url.rstrip('/') + '/'
    
    separator = "&" if "?" in base_url else "?"
    query_params = {"spotify": status}
    if detail:
        safe_detail = re.sub(r"[^a-zA-Z0-9_-]", "_", detail.strip())[:64] if status == "error" else detail[:80]
        if safe_detail:
            query_params["detail"] = safe_detail
            if status == "error":
                query_params["spotify_error"] = safe_detail
    if session_token:
        query_params["session_token"] = session_token
    params = urllib.parse.urlencode(query_params)
    return RedirectResponse(f"{base_url}{separator}{params}", status_code=307)


DEMO_LISTENING_PRESETS = {
    "nocturnal_ambient": {
        "label": "Nocturnal Ambient",
        "description": "Atmospheric late-night electronics, neo-classical piano, and spacious downtempo textures.",
        "genres": ["ambient", "electronic", "downtempo", "neo-classical", "idm"],
        "tracks": [
            {
                "id": "demo_na_01",
                "name": "Says",
                "artist": "Nils Frahm",
                "album": "Spaces",
                "genres": ["neo-classical", "ambient"],
                "danceability": 0.31,
                "energy": 0.34,
                "valence": 0.18,
                "acousticness": 0.72,
                "instrumentalness": 0.91,
                "speechiness": 0.03,
                "tempo": 112.0,
                "popularity": 61,
                "duration_ms": 498000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_02",
                "name": "Open Eye Signal",
                "artist": "Jon Hopkins",
                "album": "Immunity",
                "genres": ["electronic", "ambient", "idm"],
                "danceability": 0.56,
                "energy": 0.62,
                "valence": 0.21,
                "acousticness": 0.12,
                "instrumentalness": 0.89,
                "speechiness": 0.04,
                "tempo": 124.0,
                "popularity": 58,
                "duration_ms": 468000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_03",
                "name": "Near Light",
                "artist": "Olafur Arnalds",
                "album": "Living Room Songs",
                "genres": ["neo-classical", "ambient"],
                "danceability": 0.28,
                "energy": 0.22,
                "valence": 0.24,
                "acousticness": 0.88,
                "instrumentalness": 0.94,
                "speechiness": 0.03,
                "tempo": 78.0,
                "popularity": 63,
                "duration_ms": 207000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_04",
                "name": "Untravelled",
                "artist": "Rival Consoles",
                "album": "Persona",
                "genres": ["electronic", "idm", "ambient"],
                "danceability": 0.48,
                "energy": 0.49,
                "valence": 0.19,
                "acousticness": 0.21,
                "instrumentalness": 0.86,
                "speechiness": 0.04,
                "tempo": 106.0,
                "popularity": 46,
                "duration_ms": 286000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_05",
                "name": "On the Nature of Daylight",
                "artist": "Max Richter",
                "album": "The Blue Notebooks",
                "genres": ["neo-classical", "ambient"],
                "danceability": 0.19,
                "energy": 0.18,
                "valence": 0.14,
                "acousticness": 0.92,
                "instrumentalness": 0.95,
                "speechiness": 0.03,
                "tempo": 68.0,
                "popularity": 67,
                "duration_ms": 371000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_06",
                "name": "Roygbiv",
                "artist": "Boards of Canada",
                "album": "Music Has the Right to Children",
                "genres": ["idm", "downtempo", "electronic"],
                "danceability": 0.54,
                "energy": 0.41,
                "valence": 0.36,
                "acousticness": 0.26,
                "instrumentalness": 0.84,
                "speechiness": 0.05,
                "tempo": 92.0,
                "popularity": 59,
                "duration_ms": 151000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_07",
                "name": "Silhouettes (I, II & III)",
                "artist": "Floating Points",
                "album": "Elaenia",
                "genres": ["electronic", "downtempo", "ambient"],
                "danceability": 0.44,
                "energy": 0.46,
                "valence": 0.27,
                "acousticness": 0.35,
                "instrumentalness": 0.88,
                "speechiness": 0.04,
                "tempo": 102.0,
                "popularity": 49,
                "duration_ms": 362000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_08",
                "name": "Blurred",
                "artist": "Kiasmos",
                "album": "Blurred EP",
                "genres": ["ambient", "electronic", "downtempo"],
                "danceability": 0.61,
                "energy": 0.52,
                "valence": 0.29,
                "acousticness": 0.28,
                "instrumentalness": 0.82,
                "speechiness": 0.04,
                "tempo": 118.0,
                "popularity": 55,
                "duration_ms": 305000,
                "is_top_track": True,
            },
            {
                "id": "demo_na_09",
                "name": "Melt!",
                "artist": "Kelly Lee Owens",
                "album": "Inner Song",
                "genres": ["electronic", "ambient", "idm"],
                "danceability": 0.58,
                "energy": 0.55,
                "valence": 0.25,
                "acousticness": 0.14,
                "instrumentalness": 0.69,
                "speechiness": 0.06,
                "tempo": 120.0,
                "popularity": 51,
                "duration_ms": 213000,
                "is_top_track": True,
            },
        ],
    },
    "high_voltage": {
        "label": "High Voltage",
        "description": "Adrenaline-fueled electronic bass, industrial synthwave, and relentless driving rhythms.",
        "genres": ["electronic", "synthwave", "techno", "electro", "industrial"],
        "tracks": [
            {
                "id": "demo_hv_01",
                "name": "Genesis",
                "artist": "Justice",
                "album": "Cross",
                "genres": ["electro", "electronic"],
                "danceability": 0.72,
                "energy": 0.89,
                "valence": 0.44,
                "acousticness": 0.02,
                "instrumentalness": 0.74,
                "speechiness": 0.06,
                "tempo": 117.0,
                "popularity": 74,
                "duration_ms": 234000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_02",
                "name": "Pursuit",
                "artist": "Gesaffelstein",
                "album": "Aleph",
                "genres": ["techno", "industrial", "electronic"],
                "danceability": 0.74,
                "energy": 0.91,
                "valence": 0.28,
                "acousticness": 0.01,
                "instrumentalness": 0.81,
                "speechiness": 0.05,
                "tempo": 126.0,
                "popularity": 66,
                "duration_ms": 247000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_03",
                "name": "Future Club",
                "artist": "Perturbator",
                "album": "Dangerous Days",
                "genres": ["synthwave", "industrial", "electronic"],
                "danceability": 0.65,
                "energy": 0.94,
                "valence": 0.31,
                "acousticness": 0.02,
                "instrumentalness": 0.85,
                "speechiness": 0.04,
                "tempo": 134.0,
                "popularity": 57,
                "duration_ms": 289000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_04",
                "name": "Glue",
                "artist": "Bicep",
                "album": "Bicep",
                "genres": ["electronic", "techno"],
                "danceability": 0.78,
                "energy": 0.83,
                "valence": 0.48,
                "acousticness": 0.05,
                "instrumentalness": 0.68,
                "speechiness": 0.05,
                "tempo": 130.0,
                "popularity": 76,
                "duration_ms": 269000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_05",
                "name": "Delilah (pull me out of this)",
                "artist": "Fred again..",
                "album": "Actual Life 3",
                "genres": ["electronic", "electro"],
                "danceability": 0.81,
                "energy": 0.86,
                "valence": 0.61,
                "acousticness": 0.09,
                "instrumentalness": 0.21,
                "speechiness": 0.11,
                "tempo": 134.0,
                "popularity": 81,
                "duration_ms": 250000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_06",
                "name": "Latch",
                "artist": "Disclosure",
                "album": "Settle",
                "genres": ["electronic", "electro"],
                "danceability": 0.83,
                "energy": 0.78,
                "valence": 0.64,
                "acousticness": 0.07,
                "instrumentalness": 0.12,
                "speechiness": 0.08,
                "tempo": 122.0,
                "popularity": 82,
                "duration_ms": 256000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_07",
                "name": "Baby",
                "artist": "Four Tet",
                "album": "Sixteen Oceans",
                "genres": ["electronic", "techno"],
                "danceability": 0.76,
                "energy": 0.81,
                "valence": 0.55,
                "acousticness": 0.11,
                "instrumentalness": 0.62,
                "speechiness": 0.07,
                "tempo": 129.0,
                "popularity": 64,
                "duration_ms": 264000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_08",
                "name": "Good Lies",
                "artist": "Overmono",
                "album": "Good Lies",
                "genres": ["electronic", "techno"],
                "danceability": 0.79,
                "energy": 0.84,
                "valence": 0.42,
                "acousticness": 0.06,
                "instrumentalness": 0.44,
                "speechiness": 0.09,
                "tempo": 135.0,
                "popularity": 62,
                "duration_ms": 173000,
                "is_top_track": True,
            },
            {
                "id": "demo_hv_09",
                "name": "(It Goes Like) Nanana",
                "artist": "Peggy Gou",
                "album": "I Hear You",
                "genres": ["electronic", "electro", "techno"],
                "danceability": 0.87,
                "energy": 0.88,
                "valence": 0.72,
                "acousticness": 0.04,
                "instrumentalness": 0.29,
                "speechiness": 0.06,
                "tempo": 130.0,
                "popularity": 79,
                "duration_ms": 231000,
                "is_top_track": True,
            },
        ],
    },
    "indie_acoustic": {
        "label": "Indie Acoustic",
        "description": "Intimate songwriting, warm fingerpicked guitars, and understated indie folk storytelling.",
        "genres": ["indie folk", "indie", "singer-songwriter", "acoustic", "chamber folk"],
        "tracks": [
            {
                "id": "demo_ia_01",
                "name": "Motion Sickness",
                "artist": "Phoebe Bridgers",
                "album": "Stranger in the Alps",
                "genres": ["indie", "singer-songwriter", "indie folk"],
                "danceability": 0.52,
                "energy": 0.49,
                "valence": 0.41,
                "acousticness": 0.64,
                "instrumentalness": 0.04,
                "speechiness": 0.04,
                "tempo": 108.0,
                "popularity": 78,
                "duration_ms": 229000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_02",
                "name": "Mystery of Love",
                "artist": "Sufjan Stevens",
                "album": "Call Me by Your Name",
                "genres": ["indie folk", "chamber folk", "singer-songwriter"],
                "danceability": 0.41,
                "energy": 0.29,
                "valence": 0.38,
                "acousticness": 0.91,
                "instrumentalness": 0.14,
                "speechiness": 0.03,
                "tempo": 116.0,
                "popularity": 76,
                "duration_ms": 248000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_03",
                "name": "Holocene",
                "artist": "Bon Iver",
                "album": "Bon Iver",
                "genres": ["indie folk", "chamber folk"],
                "danceability": 0.39,
                "energy": 0.32,
                "valence": 0.24,
                "acousticness": 0.84,
                "instrumentalness": 0.26,
                "speechiness": 0.03,
                "tempo": 148.0,
                "popularity": 74,
                "duration_ms": 336000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_04",
                "name": "Helplessness Blues",
                "artist": "Fleet Foxes",
                "album": "Helplessness Blues",
                "genres": ["indie folk", "chamber folk", "acoustic"],
                "danceability": 0.43,
                "energy": 0.47,
                "valence": 0.46,
                "acousticness": 0.77,
                "instrumentalness": 0.09,
                "speechiness": 0.04,
                "tempo": 124.0,
                "popularity": 65,
                "duration_ms": 303000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_05",
                "name": "Pink Moon",
                "artist": "Nick Drake",
                "album": "Pink Moon",
                "genres": ["acoustic", "singer-songwriter", "indie folk"],
                "danceability": 0.46,
                "energy": 0.19,
                "valence": 0.39,
                "acousticness": 0.94,
                "instrumentalness": 0.31,
                "speechiness": 0.03,
                "tempo": 92.0,
                "popularity": 68,
                "duration_ms": 126000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_06",
                "name": "Simulation Swarm",
                "artist": "Big Thief",
                "album": "Dragon New Warm Mountain I Believe in You",
                "genres": ["indie", "indie folk"],
                "danceability": 0.56,
                "energy": 0.45,
                "valence": 0.52,
                "acousticness": 0.68,
                "instrumentalness": 0.07,
                "speechiness": 0.05,
                "tempo": 106.0,
                "popularity": 67,
                "duration_ms": 252000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_07",
                "name": "Between the Bars",
                "artist": "Elliott Smith",
                "album": "Either/Or",
                "genres": ["singer-songwriter", "acoustic", "indie"],
                "danceability": 0.35,
                "energy": 0.21,
                "valence": 0.22,
                "acousticness": 0.93,
                "instrumentalness": 0.11,
                "speechiness": 0.04,
                "tempo": 82.0,
                "popularity": 71,
                "duration_ms": 141000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_08",
                "name": "Flightless Bird, American Mouth",
                "artist": "Iron & Wine",
                "album": "The Shepherd's Dog",
                "genres": ["indie folk", "acoustic"],
                "danceability": 0.34,
                "energy": 0.26,
                "valence": 0.34,
                "acousticness": 0.89,
                "instrumentalness": 0.18,
                "speechiness": 0.03,
                "tempo": 76.0,
                "popularity": 70,
                "duration_ms": 240000,
                "is_top_track": True,
            },
            {
                "id": "demo_ia_09",
                "name": "Anything",
                "artist": "Adrianne Lenker",
                "album": "songs",
                "genres": ["indie folk", "acoustic", "singer-songwriter"],
                "danceability": 0.44,
                "energy": 0.24,
                "valence": 0.48,
                "acousticness": 0.92,
                "instrumentalness": 0.08,
                "speechiness": 0.04,
                "tempo": 88.0,
                "popularity": 69,
                "duration_ms": 202000,
                "is_top_track": True,
            },
        ],
    },
    "global_rhythm": {
        "label": "Global Rhythm",
        "description": "Percussive afrobeats, Latin grooves, soulful fusion, and sun-drenched global rhythms.",
        "genres": ["afrobeats", "latin", "neo-soul", "amapiano", "world"],
        "tracks": [
            {
                "id": "demo_gr_01",
                "name": "Last Last",
                "artist": "Burna Boy",
                "album": "Love, Damini",
                "genres": ["afrobeats", "world"],
                "danceability": 0.84,
                "energy": 0.72,
                "valence": 0.68,
                "acousticness": 0.14,
                "instrumentalness": 0.02,
                "speechiness": 0.11,
                "tempo": 114.0,
                "popularity": 84,
                "duration_ms": 172000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_02",
                "name": "Time (You and I)",
                "artist": "Khruangbin",
                "album": "Mordechai",
                "genres": ["world", "neo-soul"],
                "danceability": 0.76,
                "energy": 0.67,
                "valence": 0.81,
                "acousticness": 0.24,
                "instrumentalness": 0.46,
                "speechiness": 0.05,
                "tempo": 116.0,
                "popularity": 68,
                "duration_ms": 342000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_03",
                "name": "DESPECHA",
                "artist": "Rosalia",
                "album": "MOTOMAMI +",
                "genres": ["latin", "world"],
                "danceability": 0.91,
                "energy": 0.79,
                "valence": 0.86,
                "acousticness": 0.16,
                "instrumentalness": 0.01,
                "speechiness": 0.09,
                "tempo": 130.0,
                "popularity": 85,
                "duration_ms": 157000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_04",
                "name": "10%",
                "artist": "Kaytranada",
                "album": "BUBBA",
                "genres": ["neo-soul", "afrobeats"],
                "danceability": 0.85,
                "energy": 0.74,
                "valence": 0.74,
                "acousticness": 0.12,
                "instrumentalness": 0.19,
                "speechiness": 0.12,
                "tempo": 108.0,
                "popularity": 75,
                "duration_ms": 186000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_05",
                "name": "Essence",
                "artist": "Wizkid",
                "album": "Made in Lagos",
                "genres": ["afrobeats", "neo-soul"],
                "danceability": 0.79,
                "energy": 0.64,
                "valence": 0.69,
                "acousticness": 0.28,
                "instrumentalness": 0.03,
                "speechiness": 0.08,
                "tempo": 104.0,
                "popularity": 81,
                "duration_ms": 248000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_06",
                "name": "Free Mind",
                "artist": "Tems",
                "album": "For Broken Ears",
                "genres": ["afrobeats", "neo-soul"],
                "danceability": 0.71,
                "energy": 0.59,
                "valence": 0.55,
                "acousticness": 0.38,
                "instrumentalness": 0.05,
                "speechiness": 0.07,
                "tempo": 98.0,
                "popularity": 79,
                "duration_ms": 247000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_07",
                "name": "Titi Me Pregunto",
                "artist": "Bad Bunny",
                "album": "Un Verano Sin Ti",
                "genres": ["latin", "world"],
                "danceability": 0.86,
                "energy": 0.84,
                "valence": 0.77,
                "acousticness": 0.09,
                "instrumentalness": 0.01,
                "speechiness": 0.21,
                "tempo": 107.0,
                "popularity": 86,
                "duration_ms": 243000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_08",
                "name": "Black Classical Music",
                "artist": "Yussef Dayes",
                "album": "Black Classical Music",
                "genres": ["neo-soul", "world"],
                "danceability": 0.68,
                "energy": 0.71,
                "valence": 0.62,
                "acousticness": 0.42,
                "instrumentalness": 0.54,
                "speechiness": 0.06,
                "tempo": 96.0,
                "popularity": 59,
                "duration_ms": 261000,
                "is_top_track": True,
            },
            {
                "id": "demo_gr_09",
                "name": "Calm Down",
                "artist": "Rema",
                "album": "Rave & Roses",
                "genres": ["afrobeats", "amapiano"],
                "danceability": 0.83,
                "energy": 0.77,
                "valence": 0.82,
                "acousticness": 0.34,
                "instrumentalness": 0.02,
                "speechiness": 0.07,
                "tempo": 107.0,
                "popularity": 84,
                "duration_ms": 219000,
                "is_top_track": True,
            },
        ],
    },
}


def _average_tracks(tracks: List[dict], key: str, default: float = 0.5) -> float:
    values = [float(t.get(key)) for t in tracks if t.get(key) is not None]
    return round(sum(values) / len(values), 3) if values else default


def _regional_affinity_from_genres(genres: List[str]) -> str:
    text = " ".join(genres or []).lower()
    markers = {
        "india": ["bollywood", "tamil", "telugu", "punjabi", "desi", "indian", "hindi"],
        "latin_america": ["latin", "reggaeton", "salsa", "bachata"],
        "korea": ["k-pop", "korean"],
        "japan": ["j-pop", "japanese"],
        "arab_world": ["arab", "khaleeji", "egyptian"],
        "africa": ["afrobeats", "afropop", "amapiano", "naija"],
    }
    for region, terms in markers.items():
        if any(term in text for term in terms):
            return region
    return "global"


def _cached_spotify_taste_profile(user_id: str) -> Optional[dict]:
    try:
        tracks = get_user_spotify_tracks(user_id)
    except Exception as e:
        print(f"[spotify.taste.cache_error] user_id={user_id} error={_redact_for_log(e)}")
        return None
    if not tracks:
        return None

    genre_counts = {}
    artists = []
    for track in tracks:
        artist = track.get("artist")
        if artist and artist not in artists:
            artists.append(artist)
        for genre in track.get("genres") or []:
            genre_counts[genre] = genre_counts.get(genre, 0) + 1
    genres = [g for g, _ in sorted(genre_counts.items(), key=lambda item: item[1], reverse=True)[:12]]
    return {
        "genres": genres,
        "artists": artists[:12],
        "top_artists": [{"name": artist, "genres": []} for artist in artists[:12]],
        "top_tracks": tracks[:20],
        "energy_preference": _average_tracks(tracks, "energy"),
        "mood_preference": _average_tracks(tracks, "valence"),
        "danceability_preference": _average_tracks(tracks, "danceability"),
        "regional_affinity": _regional_affinity_from_genres(genres),
        "music_diversity": round(min(1.0, len(genres) / 12.0), 3),
        "embedding_query": " ".join([*genres[:8], *artists[:8], *[t.get("name", "") for t in tracks[:8]]])[:1000],
        "source": "spotify_cache",
    }


def _ensure_spotify_access_token(user_id: str) -> Optional[str]:
    connection = get_spotify_connection(user_id)
    if not connection:
        return None
    if str(connection.get("spotify_user_id") or "").startswith("demo:"):
        return None
    if not spotify_oauth.configured():
        return connection.get("access_token")
    if not spotify_oauth.token_expired(connection):
        return connection.get("access_token")
    if not connection.get("refresh_token"):
        print(f"[spotify.oauth.refresh_missing] user_id={user_id}")
        return None
    try:
        with _latency_span("spotify_api", "spotify_refresh"):
            refreshed = spotify_oauth.refresh_access_token(connection["refresh_token"])
        update_spotify_tokens(
            user_id,
            refreshed["access_token"],
            int(refreshed.get("expires_in") or 3600),
            refreshed.get("refresh_token"),
        )
        return refreshed["access_token"]
    except Exception as e:
        print(f"[spotify.oauth.refresh_failed] user_id={user_id} error={_redact_for_log(e)}")
        return None


def _load_spotify_taste_profile(user_id: str) -> Optional[dict]:
    if not user_id:
        return None
    connection = get_spotify_connection(user_id)
    if not connection:
        return _cached_spotify_taste_profile(user_id)
    if str(connection.get("spotify_user_id") or "").startswith("demo:"):
        return _cached_spotify_taste_profile(user_id)
    if not spotify_oauth.configured():
        return _cached_spotify_taste_profile(user_id)
    access_token = _ensure_spotify_access_token(user_id)
    if not access_token:
        return _cached_spotify_taste_profile(user_id)
    try:
        with _latency_span("spotify_api", "spotify_taste_retrieval"):
            top_artists = spotify_oauth.get_user_top_artists(access_token, limit=20)
            top_tracks = spotify_oauth.get_user_top_tracks(access_token, limit=30)
            recent_tracks = spotify_oauth.get_recent_tracks(access_token, limit=20)

            track_artist_ids = []
            for track in top_tracks[:30]:
                for artist in track.get("artists") or []:
                    artist_id = artist.get("id") if isinstance(artist, dict) else None
                    if artist_id and artist_id not in track_artist_ids:
                        track_artist_ids.append(artist_id)
            known_artist_ids = {a.get("id") for a in top_artists if isinstance(a, dict)}
            missing_artist_ids = [artist_id for artist_id in track_artist_ids if artist_id not in known_artist_ids]
            if missing_artist_ids:
                top_artists = list(top_artists) + spotify_oauth.get_artists(access_token, missing_artist_ids)

        profile = spotify_oauth.build_music_profile(top_tracks, top_artists, recent_tracks)
        save_spotify_tracks(user_id, profile.get("top_tracks", [])[:30], "medium_term")
        return profile
    except Exception as e:
        print(f"[spotify.taste.fetch_failed] user_id={user_id} error={_redact_for_log(e)}")
        return _cached_spotify_taste_profile(user_id)


def _spotify_status_payload(user_id: str, connected: bool = True) -> dict:
    connection = get_spotify_connection(user_id)
    oauth_configured = bool(spotify_oauth and spotify_oauth.configured())
    if not connection:
        return {
            "connected": False,
            "connection_mode": "none",
            "demo_mode": False,
            "oauth_configured": oauth_configured,
            "reconnect_required": False,
            "auth_status": "not_connected",
            "profile_ready": False,
            "top_artists": [],
            "top_genres": [],
            "top_tracks": [],
            "profile": {},
        }

    is_demo = bool(connection and str(connection.get("spotify_user_id") or "").startswith("demo:"))
    reconnect_required = False
    auth_status = "demo_connected" if is_demo else "connected"
    if not is_demo and oauth_configured and spotify_oauth.token_expired(connection):
        if not connection.get("refresh_token"):
            reconnect_required = True
            auth_status = "missing_refresh_token"
        elif not _ensure_spotify_access_token(user_id):
            reconnect_required = True
            auth_status = "refresh_failed"

    profile = _load_spotify_taste_profile(user_id)
    profile_ready = bool((profile or {}).get("top_tracks") or (profile or {}).get("artists") or (profile or {}).get("genres"))
    connected_bool = bool(connected and connection and not reconnect_required)
    payload = {
        "connected": connected_bool,
        "connection_mode": "demo" if is_demo else ("live" if connected_bool else "none"),
        "demo_mode": is_demo,
        "oauth_configured": oauth_configured,
        "reconnect_required": reconnect_required,
        "auth_status": auth_status,
        "profile_ready": profile_ready,
        "top_artists": (profile or {}).get("artists", [])[:5],
        "top_genres": (profile or {}).get("genres", [])[:6],
        "top_tracks": (profile or {}).get("top_tracks", [])[:6],
        "profile": {
            "energy_preference": (profile or {}).get("energy_preference"),
            "mood_preference": (profile or {}).get("mood_preference"),
            "danceability_preference": (profile or {}).get("danceability_preference"),
            "regional_affinity": (profile or {}).get("regional_affinity"),
            "music_diversity": (profile or {}).get("music_diversity"),
        } if profile else {},
    }
    if is_demo:
        payload["preset"] = str(connection.get("spotify_user_id") or "").split("demo:", 1)[1]
    return payload


def sanitized_timeline(user_id: str) -> List[dict]:
    clean = []
    for snap in get_user_timeline(user_id):
        clean.append({
            "taken_at": snap.get("taken_at"),
            "archetype_id": snap.get("archetype_id"),
            "archetype_name": snap.get("archetype_name"),
            "primary_pct": snap.get("primary_pct"),
            "secondary_name": snap.get("secondary_name"),
            "secondary_pct": snap.get("secondary_pct"),
            "genome": snap.get("genome", {}),
            "region": snap.get("region"),
        })
    return clean


def latest_snapshot_or_error(user_id: str, label: str) -> str:
    snapshot_id = latest_snapshot_id_for_user(user_id)
    if not snapshot_id:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "missing_snapshot_for_user",
                "user": label,
                "message": f"Missing saved Sonic DNA snapshot for {label}.",
            },
        )
    return snapshot_id


def drift_response_for_user(user_id: str) -> dict:
    timeline = get_user_timeline(user_id)
    if not timeline:
        return {
            "status": "missing_snapshot_for_user",
            "message": "No Sonic DNA snapshot exists yet.",
            "snapshot_count": 0,
            "baseline_available": False,
        }
    if len(timeline) == 1:
        return {
            "status": "baseline_not_available_yet",
            "message": "Baseline stored. Retake once to unlock drift.",
            "snapshot_count": 1,
            "baseline_available": False,
            "latest": {
                "taken_at": timeline[0].get("taken_at"),
                "archetype_name": timeline[0].get("archetype_name"),
                "genome": timeline[0].get("genome", {}),
            },
        }
    from retention_engine import RetentionEngine
    decision = RetentionEngine().evaluate(timeline[1], timeline[0])
    return {
        "status": "ok",
        "message": "Drift compared against previous snapshot.",
        "snapshot_count": len(timeline),
        "baseline_available": True,
        "previous": {
            "taken_at": timeline[1].get("taken_at"),
            "archetype_name": timeline[1].get("archetype_name"),
        },
        "latest": {
            "taken_at": timeline[0].get("taken_at"),
            "archetype_name": timeline[0].get("archetype_name"),
        },
        "drift": decision,
    }


def standard_comparison_response(comparison: dict, user_a_name: str, user_b_name: str) -> dict:
    formatted = format_comparison_for_frontend(comparison, user_a_name, user_b_name)
    return {
        "score": formatted["score"],
        "tier": formatted["tier"],
        "genome_similarity": comparison["genome_similarity"],
        "archetype_chemistry": comparison["archetype_chemistry"],
        "insights": formatted["insights"],
        "features": formatted["features"],
        "pairing": formatted["pairing"],
        "users": formatted["users"],
    }


def compare_internal(
    user_a_id: str,
    user_b_id: str,
    snapshot_a_id: Optional[str] = None,
    snapshot_b_id: Optional[str] = None,
) -> dict:
    snapshot_a_id = snapshot_a_id or latest_snapshot_or_error(user_a_id, "current_user")
    snapshot_b_id = snapshot_b_id or latest_snapshot_or_error(user_b_id, "comparison_user")
    snapshot_a = get_snapshot_by_id(snapshot_a_id)
    snapshot_b = get_snapshot_by_id(snapshot_b_id)
    if not snapshot_a:
        raise HTTPException(status_code=409, detail={"error": "missing_snapshot_for_user", "user": "current_user"})
    if not snapshot_b:
        raise HTTPException(status_code=409, detail={"error": "missing_snapshot_for_user", "user": "comparison_user"})
    if str(snapshot_a.get("user_id") or "") != str(user_a_id):
        raise HTTPException(status_code=403, detail="Snapshot does not belong to current user.")
    if str(snapshot_b.get("user_id") or "") != str(user_b_id):
        raise HTTPException(status_code=403, detail="Snapshot does not belong to comparison user.")

    comparison = compatibility_engine.calculate_compatibility(snapshot_a, snapshot_b)
    user_a = get_user_by_id(user_a_id) or {}
    user_b = get_user_by_id(user_b_id) or {}
    save_genome_comparison(
        user_a_id,
        user_b_id,
        snapshot_a_id,
        snapshot_b_id,
        {
            "overall_similarity": comparison["overall_score"],
            "genome_similarity": comparison["genome_similarity"],
            "archetype_match": comparison.get("archetype_pairing", {}).get("user_a") == comparison.get("archetype_pairing", {}).get("user_b"),
            "detailed_comparison": comparison,
        },
    )
    return standard_comparison_response(
        comparison,
        user_a.get("display_name") or "You",
        user_b.get("display_name") or "Friend",
    )




# ════════════════════════════════════════════
# CORE ROUTES
# ════════════════════════════════════════════

@app.get("/")
def root(request: Request):
    """API root with all available endpoints, or HTML entrypoint for browsers."""
    accept = request.headers.get("accept", "")
    if accept != "application/json" and request.query_params.get("format") != "json":
        frontend_index = FRONTEND_DIR / "index.html"
        if frontend_index.exists():
            from fastapi.responses import HTMLResponse
            return HTMLResponse(content=frontend_index.read_text(encoding="utf-8"))
    return {
        "name": "Music Taste Genome API",
        "version": "3.0.0",
        "status": "operational",
        "features": [
            "Quiz Analysis (Multiple Choice & Open Questions)",
            "Adaptive Question Flow",
            "Audio Clip Ratings",
            "User Compatibility Comparison",
            "Share Links & Viral Loop",
            "City/Global Leaderboards",
            "Playlist Generation",
            "Email Notifications"
        ],
        "endpoints": {
            "health": "/health",
            "quiz": [
                "/analyze",
                "/analyze_open",
                "/analyze_adaptive",
                "/analyze_combined"
            ],
            "clips": [
                "/clips/round1",
                "/clips/submit"
            ],
            "adaptive": [
                "/adaptive_question"
            ],
            "users": [
                "/user/login",
                "/user/session",
                "/user/save_snapshot",
                "/user/timeline",
                "/user/drift"
            ],
            "compatibility": [
                "/compatibility/compare"
            ],
            "share_links": [
                "/share/create",
                "/share/{share_code}",
                "/share/{share_code}/complete",
                "/share/my"
            ],
            "leaderboard": [
                "/leaderboard/cities",
                "/leaderboard/city/{city}",
                "/leaderboard/archetype/{archetype_id}/strongholds",
                "/leaderboard/global",
                "/leaderboard/user/location"
            ],
            "recommendations": [
                "/recommendations/{cluster_id}/{region_key}"
            ],
            "meta": [
                "/archetypes",
                "/regions"
            ]
        }
    }


@app.get("/health")
@app.get("/health/live")
def health():
    """Lightweight liveness probe."""
    db_status = get_database_status()
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "database_dialect": db_status.get("dialect", "unknown"),
        "services": {
            "genome_engine": engine is not None,
            "spotify_service": spotify is not None,
            "compatibility_engine": True,
            "playlist_generator": playlist_generator is not None,
            "database": bool(db_status.get("connected") or db_status.get("fallback_active")),
        },
        "database": {
            "connected": bool(db_status.get("connected")),
            "dialect": db_status.get("dialect", "unknown"),
            "fallback_active": bool(db_status.get("fallback_active")),
            "persistent_storage": bool(db_status.get("persistent_storage")),
        },
        "data": {
            "users_loaded": engine.users_loaded_count if engine else 0,
            "clips_loaded": len(CLIP_FEATURES),
        },
        "config": {
            "spotify_key_set": bool(os.getenv("SPOTIFY_CLIENT_ID")),
            "smtp_configured": bool(os.getenv("SMTP_USERNAME") or os.getenv("SMTP_USER")),
            "gemini_configured": bool(gemini_service.get_status().get("configured")) if gemini_service else False,
        },
    }


@app.get("/index.html")
def index_html():
    frontend_index = FRONTEND_DIR / "index.html"
    if frontend_index.exists():
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=frontend_index.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="index.html not found")


@app.get("/login.html")
def login_html():
    frontend_login = FRONTEND_DIR / "login.html"
    if frontend_login.exists():
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=frontend_login.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="login.html not found")


@app.get("/reset-password")
def reset_password_page():
    """Serve login/reset-password frontend view so email reset links work directly."""
    frontend_login = FRONTEND_DIR / "login.html"
    if frontend_login.exists():
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=frontend_login.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="login.html not found")


# ════════════════════════════════════════════
# QUIZ ANALYSIS ENDPOINTS
# ════════════════════════════════════════════

def _check_database_readiness() -> Dict[str, Any]:
    """Execute a live database ping (SELECT 1) and return sanitized status + latency."""
    check_fn = getattr(app_database, "check_database_health", None)
    start = time.perf_counter()
    if callable(check_fn):
        try:
            res = check_fn()
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            if isinstance(res, dict):
                return {
                    "ok": bool(res.get("ok", res.get("connected", False))),
                    "latency_ms": res.get("latency_ms", latency_ms),
                }
            return {"ok": bool(res), "latency_ms": latency_ms}
        except Exception:
            return {
                "ok": False,
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
            }
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return {
            "ok": True,
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }
    except Exception:
        return {
            "ok": False,
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }


def _gemini_dependency_status() -> Dict[str, Any]:
    """Return sanitized Gemini readiness status; outages never fail readiness due to deterministic fallback."""
    if gemini_service is None:
        return {"configured": False, "status": "unconfigured", "fallback": "deterministic"}
    try:
        raw = gemini_service.get_status() or {}
    except Exception:
        return {"configured": False, "status": "degraded", "fallback": "deterministic"}

    configured = bool(raw.get("configured", False))
    auth_status = str(raw.get("auth_status") or "").strip().lower()
    last_error = raw.get("last_error_code")
    if not configured:
        dep_status = "unconfigured"
    elif last_error or auth_status in {"error", "invalid", "failed", "unavailable", "rate_limited", "outage"}:
        dep_status = "degraded"
    else:
        dep_status = "ok"

    return {
        "configured": configured,
        "status": dep_status,
        "fallback": "deterministic",
    }


@app.get("/ready")
@app.get("/health/ready")
def readiness():
    """Deployment readiness check with live DB ping and sanitized dependency status."""
    deployment = validate_deployment_environment()
    db_status = get_database_status()
    db_ping = _check_database_readiness()
    db_persistent = db_status["connected"] or bool(os.getenv("SONICDNA_ALLOW_SQLITE_PERSISTENCE")) or not deployment["production"]
    db_ok = bool(db_ping["ok"]) and bool(db_status["connected"] or db_status["fallback_active"])
    gemini_dep = _gemini_dependency_status()

    services = {
        "genome_engine": engine is not None,
        "spotify_service": spotify is not None,
        "playlist_generator": playlist_generator is not None,
        "adaptive_questions": adaptive_question_service is not None,
        "database": db_ok,
    }
    config_ok = not deployment["errors"]
    core_services_ok = services["genome_engine"] and services["playlist_generator"]
    ready = config_ok and core_services_ok and db_persistent and db_ok
    status_code = 200 if ready or not deployment["production"] else 503
    payload = {
        "status": "ready" if ready else "degraded",
        "environment": deployment["environment"],
        "production": deployment["production"],
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "services": services,
        "dependencies": {
            "database": {
                "status": "ok" if db_ok else "degraded",
                "connected": bool(db_ping["ok"]),
                "dialect": db_status.get("dialect", "unknown"),
                "latency_ms": db_ping["latency_ms"],
                "persistent_storage": bool(db_status.get("persistent_storage")),
            },
            "gemini": gemini_dep,
        },
        "database": {
            "connected": bool(db_ping["ok"]) and bool(db_status["connected"]),
            "dialect": db_status["dialect"],
            "fallback_active": db_status["fallback_active"],
            "persistent_storage": db_status["persistent_storage"],
            "latency_ms": db_ping["latency_ms"],
        },
        "config": {
            "errors": len(deployment["errors"]),
            "warnings": len(deployment["warnings"]),
            "cors_origins_configured": len(deployment["cors_origins"]),
        },
    }
    return JSONResponse(payload, status_code=status_code)


@app.post("/analyze")
def analyze(payload: QuizPayload):
    """Legacy multiple choice quiz analysis."""
    if len(payload.answers) != 8:
        raise HTTPException(status_code=400, detail="Exactly 8 answers required.")
    for a in payload.answers:
        if a not in range(1, 6):
            raise HTTPException(status_code=400, detail="Each answer must be 1-5.")
    
    try:
        return analyze_quiz(payload.answers)
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Analysis failed", e))


@app.post("/analyze_open")
def analyze_open(payload: OpenQuizPayload):
    """Open-ended questions via Groq AI."""
    if len(payload.q1.strip()) < 5:
        raise HTTPException(status_code=400, detail="Q1 answer too short.")
    
    try:
        result = analyze_open_questions(
            payload.q1,
            payload.q2 or "Not provided",
            payload.q3 or "Not provided",
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Analysis failed", e))


class MessageRequest(BaseModel):
    primary: str
    shadow: str = ""
    scores: Dict[str, float] = Field(default_factory=dict)
    genres: Optional[List[str]] = None
    languages: Optional[List[str]] = None
    moods: Optional[List[str]] = None
    session_token: Optional[str] = None


@app.post("/message/personalized")
def generate_personalized_message(payload: MessageRequest, request: Request):
    """Generate a unique, grounded musical reflection using M11.12 Quote Engine (Gemini + M11.11 retries/fallback)."""
    from quote_engine import generate_personalized_quote

    # Strictly isolate per-user quote history when authenticated; never leak data across accounts
    resolved_uid = None
    raw_tok = _extract_session_token(payload.session_token, request)
    if raw_tok:
        try:
            resolved_uid = _require_authenticated_user(payload.session_token, request)
        except HTTPException:
            resolved_uid = None

    user_scope = resolved_uid or f"anon:{hashlib.sha256((payload.primary + '|' + (payload.shadow or '')).encode('utf-8')).hexdigest()[:16]}"
    return generate_personalized_quote(
        user_id=user_scope,
        primary=payload.primary,
        shadow=payload.shadow or payload.primary,
        scores=payload.scores,
        genres=payload.genres,
        languages=payload.languages,
        moods=payload.moods,
    )


def is_meaningful_answer(text: str) -> bool:
    text = text.lower().strip()
    if len(text) < 4:
        return False
    if any(smash in text for smash in ["asdf", "qwerty", "zxcv", "qwer", "1234"]):
        return False
    if not re.search(r'[aeiouy]', text):
        return False
    if re.search(r'(.{1,2})\1{4,}', text):
        return False
    return True


@app.post("/analyze_adaptive")
def analyze_adaptive(payload: AdaptiveOpenPayload, request: Request):
    """
    Analyze adaptive quiz submissions with variable-length answers.
    Combines text answers with optional clip ratings.
    """
    answers = [a.strip() for a in payload.answers if a.strip()]
    if not answers:
        raise HTTPException(status_code=400, detail="At least one answer required.")

    valid_answers = [a for a in answers if is_meaningful_answer(a)]
    if len(valid_answers) < len(answers):
        return JSONResponse(status_code=400, content={
            "valid": False,
            "error": "Please enter a meaningful answer about your music preferences to generate your Taste Genome."
        })

    q1 = answers[0] if len(answers) > 0 else "Not provided"
    q2 = answers[1] if len(answers) > 1 else "Not provided"
    q3 = " | ".join(answers[2:]) if len(answers) > 2 else "Not provided"
    user_id = resolve_session_token(_extract_session_token(payload.session_token, request))
    print(
        f"[analysis.adaptive.request] answers={len(answers)} "
        f"clip_ratings={len(payload.clip_ratings or [])} region={payload.region}"
    )

    try:
        clip_genome = {}
        if payload.clip_ratings:
            clip_ratings_objs = [ClipRating(**r) for r in payload.clip_ratings]
            clip_result = analyze_clips_ratings(clip_ratings_objs)
            clip_genome = dict(clip_result.get("genome_features") or {})
            print(
                f"[analysis.adaptive.clips] received={len(payload.clip_ratings)} "
                f"valid={len(clip_result.get('rated_clips') or [])} genome_keys={len(clip_genome)}"
            )

        gemini_profile = None
        if gemini_service:
            try:
                gemini_profile = gemini_service.analyze_psychological_answers(answers, clip_ratings=payload.clip_ratings, user_id=user_id)
                print(f"[analysis.adaptive.gemini_ok] archetype={gemini_profile.archetype}")
            except ValueError as ve:
                if str(ve) == "INVALID_INPUT":
                    raise HTTPException(status_code=400, detail="INVALID_INPUT: Please enter a meaningful answer.")
                print(f"[analysis.adaptive.gemini_fallback] error={_redact_for_log(ve)}")
            except Exception as ge:
                print(f"[analysis.adaptive.gemini_fallback] error={_redact_for_log(ge)}")

        if payload.clip_ratings and gemini_profile:
            try:
                text_genome = gemini_profile.genome.model_dump()
                reasoning = gemini_profile.reasoning

                # Blend: 60% text (Gemini), 40% clips
                final_genome = {}
                for feat in ["danceability", "energy", "valence", "acousticness",
                            "instrumentalness", "speechiness", "tempo"]:
                    text_val = float(text_genome.get(feat, 0.0) or 0.0)
                    clip_val = float(clip_genome.get(feat, 0.0) or 0.0)
                    final_genome[feat] = text_val * 0.6 + clip_val * 0.4

                extra = {
                    "claude_reasoning": reasoning,
                    "text_answers": answers,
                    "clip_ratings_count": len(payload.clip_ratings),
                    "blend_method": "60% text (Gemini) + 40% clips",
                    "psychometric_archetype": gemini_profile.archetype,
                    "shadow_archetype": gemini_profile.shadow_archetype,
                    "psychological_analysis": gemini_profile.psychological_analysis.model_dump(),
                }
                result = _build_profile_from_genome(final_genome, "adaptive_blend", extra)
                print(f"[analysis.adaptive.ok] source=adaptive_blend cluster={result.get('cluster_id')}")
                return result
            except Exception as blend_err:
                print(f"[analysis.adaptive.blend_error] {blend_err}")

        if payload.clip_ratings and groq_client:
            try:
                # Blend clip ratings + text answers
                all_answers_text = "\n".join(f"A{i+1}: {a}" for i, a in enumerate(answers))

                blend_prompt = f"""You are a music taste analyst. Extract a musical genome vector from these answers.

User answers to adaptive music questions:
{all_answers_text}

Return ONLY a valid JSON object with exactly these keys and float values from -2.0 to +2.0:
{{
  "danceability": <float>,
  "energy": <float>,
  "valence": <float>,
  "acousticness": <float>,
  "instrumentalness": <float>,
  "speechiness": <float>,
  "tempo": <float>,
  "reasoning": "<1-2 sentence explanation>"
}}
No markdown, no extra text. Just the JSON."""

                groq_model = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
                msg = groq_client.chat.completions.create(
                    model=groq_model,
                    max_tokens=512,
                    messages=[{"role": "user", "content": blend_prompt}]
                )
                raw = msg.choices[0].message.content.strip()

                try:
                    text_genome = json.loads(raw)
                except json.JSONDecodeError:
                    import re
                    match = re.search(r'\{.*\}', raw, re.DOTALL)
                    text_genome = json.loads(match.group()) if match else {}

                reasoning = text_genome.pop("reasoning", "Your musical genome has been decoded.")

                # Blend: 60% text, 40% clips
                final_genome = {}
                for feat in ["danceability", "energy", "valence", "acousticness",
                            "instrumentalness", "speechiness", "tempo"]:
                    text_val = float(text_genome.get(feat, 0.0) or 0.0)
                    clip_val = float(clip_genome.get(feat, 0.0) or 0.0)
                    final_genome[feat] = text_val * 0.6 + clip_val * 0.4

                extra = {
                    "claude_reasoning": reasoning,
                    "text_answers": answers,
                    "clip_ratings_count": len(payload.clip_ratings),
                    "blend_method": "60% text + 40% clips"
                }
                result = _build_profile_from_genome(final_genome, "adaptive_blend", extra)
                print(f"[analysis.adaptive.ok] source=adaptive_blend cluster={result.get('cluster_id')}")
                return result
            except Exception as provider_error:
                print(f"[analysis.adaptive.provider_fallback] error={_redact_for_log(provider_error)}")
                if clip_genome:
                    extra = {
                        "claude_reasoning": "Provider unavailable; decoded from audio reactions.",
                        "text_answers": answers,
                        "clip_ratings_count": len(payload.clip_ratings),
                        "blend_method": "clip-only fallback",
                    }
                    result = _build_profile_from_genome(clip_genome, "adaptive_clip_fallback", extra)
                    print(f"[analysis.adaptive.ok] source=adaptive_clip_fallback cluster={result.get('cluster_id')}")
                    return result
                raise

        if gemini_profile and not payload.clip_ratings:
            text_genome = gemini_profile.genome.model_dump()
            extra = {
                "claude_reasoning": gemini_profile.reasoning,
                "text_answers": answers,
                "blend_method": "Gemini psychometric profile",
                "psychometric_archetype": gemini_profile.archetype,
                "shadow_archetype": gemini_profile.shadow_archetype,
                "psychological_analysis": gemini_profile.psychological_analysis.model_dump(),
            }
            result = _build_profile_from_genome(text_genome, "adaptive_gemini", extra)
            print(f"[analysis.adaptive.ok] source=adaptive_gemini cluster={result.get('cluster_id')}")
            return result

        if clip_genome:
            extra = {
                "claude_reasoning": "Decoded from audio reactions.",
                "text_answers": answers,
                "clip_ratings_count": len(payload.clip_ratings),
                "blend_method": "clip-only",
            }
            result = _build_profile_from_genome(clip_genome, "adaptive_clip_fallback", extra)
            print(f"[analysis.adaptive.ok] source=adaptive_clip_fallback cluster={result.get('cluster_id')}")
            return result

        # Text-only analysis fallback
        result = analyze_open_questions(q1, q2, q3)
        print(f"[analysis.adaptive.ok] source={result.get('source')} cluster={result.get('cluster_id')}")
        return result

    except Exception as e:
        print(f"[error] analyze_adaptive: {_redact_for_log(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=_production_safe_detail("Adaptive analysis failed", e))


@app.post("/clips/submit")
def submit_clips(payload: ClipRatingsPayload, request: Request):
    """Submit clip ratings and get genome analysis."""
    try:
        return analyze_clips_ratings(payload.ratings)
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Clip analysis failed", e))


def _clip_response(clip_id: str, session_key: str = "", play_index: int = 0) -> Optional[dict]:
    """Build the frontend clip payload, including a playable static audio URL."""
    clip = clip_rotator.response_for(clip_id, session_key=session_key, play_index=play_index)
    if not clip:
        print(f"[clip.warn] Clip unavailable for {clip_id}")
    return clip


def _build_playable_clip_batch(
    clip_ids: List[str],
    requested_count: int,
    session_key: str,
    play_index_offset: int = 0,
    exclude_ids: Optional[set] = None,
) -> List[dict]:
    requested_count = max(0, int(requested_count or 0))
    selected: List[dict] = []
    seen = set(exclude_ids or set())
    failures = []

    for clip_id in clip_ids:
        if clip_id in seen:
            continue
        clip = _clip_response(clip_id, session_key=session_key, play_index=play_index_offset + len(selected))
        seen.add(clip_id)
        if clip:
            selected.append(clip)
        else:
            failures.append(clip_id)
        if len(selected) >= requested_count:
            break

    if len(selected) < requested_count:
        fallback_ids = select_round_clip_ids(
            CLIP_FEATURES,
            requested_count - len(selected),
            session_key=f"{session_key}|backfill",
            exclude_ids=seen,
        )
        for clip_id in fallback_ids:
            clip = _clip_response(clip_id, session_key=session_key, play_index=play_index_offset + len(selected))
            seen.add(clip_id)
            if clip:
                selected.append(clip)
            else:
                failures.append(clip_id)
            if len(selected) >= requested_count:
                break

    print(
        f"[clips.batch] requested={requested_count} received_ids={len(clip_ids)} "
        f"rendered={len(selected)} failures={len(failures)}"
    )
    if failures:
        print(f"[clips.batch.failures] ids={','.join(failures[:12])}")
    return selected


@app.get("/clips/round1")
def get_round1_clips(count: int = 8, session_key: Optional[str] = None, diagnostics: bool = False):
    """Get initial calibration clips for audio rating round."""
    try:
        key = session_key or ""
        requested_count = max(1, min(count, len(CLIP_FEATURES)))
        clip_ids = get_calibration_clips(requested_count, session_key=key)
        clips = _build_playable_clip_batch(clip_ids, requested_count, key)

        if not clips:
            raise HTTPException(status_code=500, detail="No playable clips found")
        
        print(f"[clips.ok] Returning {len(clips)} clips")
        diag = clip_distribution_diagnostics(CLIP_FEATURES, [clip["clip_id"] for clip in clips])
        print(f"Returning {len(clips)} clips coverage={diag['coverage_ratio']} categories={diag['selected_unique_categories']}")
        if diagnostics:
            return {"clips": clips, "diagnostics": diag}
        return clips
        
    except Exception as e:
        print(f"[error] Loading clips: {_redact_for_log(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=_production_safe_detail("Failed to load clips", e))


@app.post("/clips/adaptive")
def get_adaptive_clip_round(payload: AdaptiveClipsPayload):
    """Get follow-up clips based on the user's first round ratings."""
    try:
        n = 2 if payload.round_number >= 2 else 3
        key = payload.session_key or ""
        clip_ids = get_adaptive_clips(payload.existing_ratings, n=n, session_key=key)
        excluded = {str(r.get("clip_id")) for r in payload.existing_ratings if r.get("clip_id")}
        clips = _build_playable_clip_batch(
            clip_ids,
            n,
            key,
            play_index_offset=len(payload.existing_ratings),
            exclude_ids=excluded,
        )

        print(f"[clips.ok] Returning {len(clips)} adaptive clips")
        diag = clip_distribution_diagnostics(CLIP_FEATURES, [clip["clip_id"] for clip in clips])
        return {"clips": clips, "diagnostics": diag}

    except Exception as e:
        print(f"[error] Loading adaptive clips: {_redact_for_log(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=_production_safe_detail("Failed to load adaptive clips", e))


# ── Adaptive Question Flow ───────────────────

MIN_QUESTIONS = 1
MAX_QUESTIONS = 5

@app.post("/adaptive_question")
def get_adaptive_question(payload: AdaptiveQuestionPayload):
    """
    Adaptive question engine that decides if more questions are needed.
    Returns next question or signals completion.
    """
    prev = payload.previous_answers
    ratings = payload.clip_ratings
    qnum = len(prev) + 1

    # Hard caps
    force_continue = qnum <= MIN_QUESTIONS
    if qnum > MAX_QUESTIONS:
        return {"continue": False, "question": "", "hint": "", "question_number": qnum}

    try:
        return adaptive_question_service.next_question(
            previous_answers=prev,
            clip_ratings=ratings,
            covered_dimensions=payload.covered_dimensions,
            asked_questions=payload.asked_questions,
        )
    except Exception as e:
        print(f"adaptive_question service fallback: {e}")
        return AdaptiveQuestionService(provider=None).next_question(
            previous_answers=prev,
            clip_ratings=ratings,
            covered_dimensions=payload.covered_dimensions,
            asked_questions=payload.asked_questions,
        )




# ════════════════════════════════════════════
# USER MANAGEMENT
# ════════════════════════════════════════════

@app.post("/user/login")
def login_or_register(payload: UserPayload):
    """Disabled passwordless email login endpoint."""
    raise HTTPException(
        status_code=403,
        detail="Passwordless email login is disabled. Use /auth/login or /auth/register.",
    )


@app.post("/user/session")
def session_user(payload: SessionUserPayload):
    """Create or reuse a browser/session-scoped user identity."""
    try:
        normalized_email = (payload.email or "").strip().lower()
        if normalized_email and not _is_valid_email(normalized_email):
            raise HTTPException(status_code=400, detail="A valid email address is required.")
        user_id = resolve_session_token(payload.session_token)
        user = get_or_create_session_user(user_id, payload.display_name)
        if normalized_email:
            # Attach email strictly to this session user — never merge into an existing account
            user = attach_email_to_session_user(user["id"], normalized_email, payload.display_name)
        return issue_public_session(user)
    except HTTPException:
        raise
    except ValueError as e:
        if str(e) == "email_already_registered":
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists. Please sign in or reset your password.",
            )
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Session user operation failed", e))


@app.post("/user/update_email")
def update_user_email(payload: SessionUserPayload, request: Request):
    """Update email for an existing session user. Email is optional - users can remain anonymous."""
    try:
        user_id = _require_authenticated_user(
            payload.session_token,
            request,
            expected_user_id=payload.user_id,
        )
        
        if not payload.email:
            raise HTTPException(status_code=400, detail="Email is required for this endpoint.")
        normalized_email = payload.email.strip().lower()
        if not _is_valid_email(normalized_email):
            raise HTTPException(status_code=400, detail="A valid email address is required.")
        
        # Attach email to the existing session user - never creates duplicate or merges accounts
        user = attach_email_to_session_user(user_id, normalized_email, payload.display_name)
        return issue_public_session(user)
    except HTTPException:
        raise
    except ValueError as e:
        if str(e) == "email_already_registered":
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists. Please sign in or reset your password.",
            )
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Email update failed", e))


@app.post("/user/save_snapshot")
def save_snapshot(payload: SaveSnapshotPayload, background_tasks: BackgroundTasks, request: Request):
    """Save quiz result snapshot for a user."""
    try:
        user_id = _require_authenticated_user(payload.session_token, request)
        snapshot_id = save_genome_snapshot(
            user_id,
            payload.result,
            payload.region
        )

        return {
            "saved": True,
            "snapshot_count": len(get_user_timeline(user_id)),
            "drift": drift_response_for_user(user_id),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Save failed", e))


@app.post("/feedback/events")
def record_feedback_events(payload: FeedbackEventsPayload):
    """Record privacy-preserving client feedback events for offline analysis."""
    if not payload.events:
        return {"recorded": 0}
    if len(payload.events) > 50:
        raise HTTPException(status_code=400, detail="Too many feedback events in one request.")

    try:
        subject = _feedback_subject_for(payload)
        if payload.session_id:
            session_id = payload.session_id
        elif payload.session_token:
            session_id = hashlib.sha256(payload.session_token.encode("utf-8")).hexdigest()[:16]
        else:
            session_id = "browser-session"
        store = JsonlFeedbackStore(_feedback_events_path())
        for raw_event in payload.events:
            store.record(_safe_feedback_event(raw_event, subject=subject, session_id=session_id))
        return {"recorded": len(payload.events)}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"[feedback.warning] record_failed={_redact_for_log(exc)}")
        raise HTTPException(status_code=202, detail="Feedback accepted but could not be persisted.")


@app.post("/user/timeline")
def get_timeline(payload: SessionUserPayload, request: Request):
    """Get user's genome evolution timeline."""
    try:
        user_id = _require_authenticated_user(payload.session_token, request)
        timeline = sanitized_timeline(user_id)
        return {"snapshots": timeline, "count": len(timeline)}
    except Exception as e:
        if isinstance(e, HTTPException):
            raise
        raise HTTPException(status_code=500, detail=_production_safe_detail("Timeline fetch failed", e))


@app.post("/user/drift")
def get_drift(payload: SessionUserPayload, request: Request):
    """Compare current user's latest snapshot against the immediate previous snapshot."""
    try:
        user_id = _require_authenticated_user(payload.session_token, request)
        return drift_response_for_user(user_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Drift fetch failed", e))


@app.get("/api/evolution/{user_id}")
def get_evolution_timeline(
    user_id: str,
    request: Request,
    limit: int = 90,
    source: Optional[str] = None,
    session_token: Optional[str] = None,
):
    """
    GET /api/evolution/{user_id}

    Returns a chronological array of TasteDriftSnapshot records for the given
    user, ordered oldest-first and formatted for frontend charting libraries.

    Query params:
      limit  — max rows to return (default 90, ≈3 months of weekly snapshots)
      source — optional filter: "background_spotify" | "quiz" | "manual"

    Response shape::

        {
          "user_id": "...",
          "count": 12,
          "snapshots": [
            {
              "date": "2026-09-12T14:00:00",
              "energy": 0.71,
              "valence": 0.58,
              "danceability": 0.65,
              "acousticness": 0.22,
              "archetype": "The Storm Chaser",
              "source": "background_spotify"
            },
            ...
          ]
        }
    """
    try:
        _require_authenticated_user(session_token, request, expected_user_id=user_id)
        user = get_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")

        rows = get_taste_drift_history(
            user_id=user_id,
            limit=max(1, min(int(limit), 500)),
            source=source or None,
        )

        snapshots = [
            {
                "date": r.get("recorded_at"),
                "energy": r.get("energy"),
                "valence": r.get("valence"),
                "danceability": r.get("danceability"),
                "acousticness": r.get("acousticness"),
                "archetype": r.get("active_archetype"),
                "source": r.get("source"),
            }
            for r in rows
        ]

        return {
            "user_id": user_id,
            "count": len(snapshots),
            "snapshots": snapshots,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=_production_safe_detail("Evolution timeline fetch failed", exc),
        )



# ════════════════════════════════════════════
# AUTH ENDPOINTS — email / password accounts
# ════════════════════════════════════════════

# Optional bcrypt; fall back to pbkdf2_hmac if not installed.
try:
    import bcrypt as _bcrypt
    def _hash_password(password: str) -> str:
        return _bcrypt.hashpw(password.encode(), _bcrypt.gensalt()).decode()
    def _verify_password(password: str, hashed: str) -> bool:
        try:
            return _bcrypt.checkpw(password.encode(), hashed.encode())
        except Exception:
            return False
except ImportError:
    import hashlib as _hashlib, secrets as _secrets
    def _hash_password(password: str) -> str:
        salt = _secrets.token_hex(16)
        key = _hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 260000)
        return f"pbkdf2:{salt}:{key.hex()}"
    def _verify_password(password: str, hashed: str) -> bool:
        try:
            _, salt, stored = hashed.split(":", 2)
            key = _hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 260000)
            return hmac.compare_digest(key.hex(), stored)
        except Exception:
            return False


class AuthRegisterPayload(BaseModel):
    email: str
    password: str
    display_name: Optional[str] = None
    session_token: Optional[str] = None  # elevate anonymous session to account


class AuthLoginPayload(BaseModel):
    email: str
    password: str


class AuthResetRequestPayload(BaseModel):
    email: str


class AuthResetPayload(BaseModel):
    token: str
    new_password: str


class SessionOnlyPayload(BaseModel):
    session_token: Optional[str] = None


class DeleteAccountPayload(BaseModel):
    session_token: Optional[str] = None
    confirm_password: Optional[str] = None


def _get_user_password_hash(user_id: str) -> Optional[str]:
    """Fetch password_hash for a user (None if not set)."""
    try:
        with SessionLocal() as db:
            user = db.query(User).filter(User.id == user_id).first()
            return user.password_hash if user else None
    except Exception:
        return None


def _set_user_password_hash(user_id: str, password_hash: str) -> None:
    """Persist password_hash for a user via SQLAlchemy ORM."""
    try:
        with SessionLocal() as db:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                raise RuntimeError(f"User {user_id} not found")
            user.password_hash = password_hash
            db.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not persist password hash: {exc}") from exc


def _find_user_by_email_strict(email: str) -> Optional[dict]:
    """Return user dict if email matches a non-anonymous account row."""
    try:
        from sqlalchemy import func
        normalized = email.strip().lower()
        with SessionLocal() as db:
            user = db.query(User).filter(func.lower(User.email) == normalized).first()
            if not user:
                return None
            return {
                "id": str(user.id),
                "email": user.email,
                "display_name": user.display_name,
                "created_at": user.created_at.isoformat() if user.created_at else None,
            }
    except Exception:
        return None


def _is_valid_email(email: str) -> bool:
    """Validate basic email structure matching User.validate_email domain requirements."""
    if not email or "@" not in email:
        return False
    local, domain = email.split("@", 1)
    if not local or "." not in domain:
        return False
    host, tld = domain.rsplit(".", 1)
    return bool(host) and bool(tld)


@app.post("/auth/register")
def auth_register(payload: AuthRegisterPayload):
    """
    Register a new account with email + password.
    If `session_token` is provided the anonymous session is elevated
    and its genome snapshots are preserved.
    """
    email = (payload.email or "").strip().lower()
    if not _is_valid_email(email):
        raise HTTPException(status_code=400, detail="A valid email address is required.")
    if not payload.password or len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")

    session_user_id = resolve_session_token(payload.session_token)
    existing = _find_user_by_email_strict(email)
    if existing:
        existing_hash = _get_user_password_hash(existing["id"])
        # Only allow setting a password on a passwordless account when the authenticated caller owns it.
        if existing_hash or not session_user_id or str(session_user_id) != str(existing["id"]):
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists. Please sign in or reset your password.",
            )

    try:
        password_hash = _hash_password(payload.password)
        # Elevate anonymous session if present (or update authenticated owner's display name)
        if session_user_id:
            user = attach_email_to_session_user(session_user_id, email, payload.display_name)
        else:
            user = get_or_create_user(email, payload.display_name or email.split("@")[0])
        _set_user_password_hash(user["id"], password_hash)
        return {**issue_public_session(user), "registered": True}
    except HTTPException:
        raise
    except ValueError as e:
        if str(e) == "email_already_registered":
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists. Please sign in or reset your password.",
            )
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Registration failed", e))


@app.post("/auth/login")
def auth_email_login(payload: AuthLoginPayload):
    """Authenticate with email + password."""
    email = (payload.email or "").strip().lower()
    if not email or not payload.password:
        raise HTTPException(status_code=400, detail="Email and password are required.")

    user = _find_user_by_email_strict(email)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    stored_hash = _get_user_password_hash(user["id"])
    if not stored_hash or not _verify_password(payload.password, stored_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    try:
        return {**issue_public_session(user), "logged_in": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Login failed", e))


@app.post("/auth/reset-request")
def auth_reset_request(payload: AuthResetRequestPayload):
    """Send password reset email (token returned in dev; email in prod)."""
    email = (payload.email or "").strip().lower()
    if not _is_valid_email(email):
        raise HTTPException(status_code=400, detail="A valid email address is required.")
    user = _find_user_by_email_strict(email)
    # Always return 200 to prevent email enumeration
    if not user:
        return {"requested": True, "message": "If that email exists, a reset link has been sent."}

    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(hours=1)
    with SessionLocal() as db:
        db.add(PasswordResetToken(
            token=token,
            user_id=user["id"],
            expires_at=expires_at,
        ))
        db.commit()

    reset_url = f"{_frontend_url() or 'http://localhost:5173'}/reset-password?token={token}"
    display_name = html.escape(user.get("display_name") or "Listener")
    safe_reset_url = html.escape(reset_url, quote=True)
    try:
        queue_email(
            user_id=user["id"],
            recipient_email=email,
            subject="Reset your SonicDNA password",
            body_html=(
                f"<p>Hi {display_name},</p>"
                f"<p>Click <a href=\"{safe_reset_url}\">here</a> to reset your SonicDNA password. "
                "This link expires in 1 hour.</p>"
            ),
            email_type="password_reset",
        )
        process_email_queue()
    except Exception as exc:
        print(f"[auth.reset.email_warn] {_redact_for_log(exc)}")

    return {
        "requested": True,
        "message": "If that email exists, a reset link has been sent.",
        **({"dev_token": token, "dev_reset_url": reset_url} if not _is_production_environment() else {}),
    }


@app.post("/auth/reset")
def auth_reset(payload: AuthResetPayload):
    """Complete a password reset using a valid token."""
    if not payload.new_password or len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters.")

    try:
        new_hash = _hash_password(payload.new_password)
        with SessionLocal() as db:
            entry = db.query(PasswordResetToken).filter(
                PasswordResetToken.token == payload.token
            ).first()
            if not entry or entry.used_at is not None:
                raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
            if datetime.utcnow() > entry.expires_at:
                raise HTTPException(status_code=400, detail="Reset token has expired.")

            user_id = str(entry.user_id)
            user_row = db.query(User).filter(User.id == user_id).first()
            if not user_row:
                raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
            user_row.password_hash = new_hash
            user_row.token_version = int(user_row.token_version or 1) + 1
            entry.used_at = datetime.utcnow()
            db.commit()

        user = get_user_by_id(user_id)
        return {**issue_public_session(user), "password_reset": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Password reset failed", e))


@app.post("/auth/logout")
def auth_logout(
    request: Request,
    payload: Optional[SessionOnlyPayload] = Body(default=None),
    session_token: Optional[str] = None,
):
    """Revoke all active session tokens for the caller by bumping token_version."""
    token = _extract_session_token(
        payload.session_token if (payload and payload.session_token) else session_token,
        request,
    )
    user_id = resolve_session_token(token)
    if user_id:
        bump_user_token_version(user_id)
    return {"logged_out": True}


def _export_user_data(request: Request, session_token: Optional[str] = None) -> JSONResponse:
    user_id = _require_authenticated_user(session_token, request)
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    active_v2 = get_active_profile_version(user_id)
    sanitized_user = {
        "id": user["id"],
        "display_name": user.get("display_name") or "Anonymous Listener",
        "email": user.get("email"),
        "archetype": user.get("archetype"),
        "shadow_archetype": user.get("shadow_archetype"),
        "created_at": user.get("created_at"),
        "last_seen": user.get("last_seen"),
        "is_anonymous": not user.get("email") or str(user.get("email")).endswith("@sonicdna.local"),
        "has_password": bool(_get_user_password_hash(user_id)),
    }
    bundle = {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "user": sanitized_user,
        "profile_v2": active_v2.get("profile") if active_v2 else None,
        "snapshots": get_user_timeline(user_id),
        "playlists": get_user_playlists(user_id),
        "feedback_events": get_user_feedback_events(user_id),
        "share_links": get_user_share_links(user_id, include_expired=True),
    }
    return JSONResponse(content=bundle, headers={"Cache-Control": "no-store"})


@app.get("/auth/export")
def auth_export(request: Request, session_token: Optional[str] = None):
    """Export the authenticated user's sanitized SonicDNA data bundle."""
    return _export_user_data(request, session_token=session_token)


@app.get("/user/export")
def user_export(request: Request, session_token: Optional[str] = None):
    """Alias for GET /auth/export."""
    return _export_user_data(request, session_token=session_token)


def _delete_authenticated_account(
    request: Request,
    payload: Optional[DeleteAccountPayload] = None,
    session_token: Optional[str] = None,
) -> dict:
    token = _extract_session_token(
        payload.session_token if (payload and payload.session_token) else session_token,
        request,
    )
    user_id = _require_authenticated_user(token, request)
    stored_hash = _get_user_password_hash(user_id)
    if stored_hash:
        confirm_password = payload.confirm_password if payload else None
        if not confirm_password:
            raise HTTPException(
                status_code=400,
                detail="confirm_password is required to delete a password-protected account.",
            )
        if not _verify_password(confirm_password, stored_hash):
            raise HTTPException(status_code=401, detail="Invalid password.")
    deleted = delete_user_account(user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"deleted": True, "user_id": user_id}


@app.delete("/auth/me")
def delete_auth_me(
    request: Request,
    payload: Optional[DeleteAccountPayload] = Body(default=None),
    session_token: Optional[str] = None,
):
    """Permanently delete the authenticated user's account and associated data."""
    return _delete_authenticated_account(request, payload=payload, session_token=session_token)


@app.delete("/user/me")
def delete_user_me(
    request: Request,
    payload: Optional[DeleteAccountPayload] = Body(default=None),
    session_token: Optional[str] = None,
):
    """Alias for DELETE /auth/me."""
    return _delete_authenticated_account(request, payload=payload, session_token=session_token)


@app.get("/auth/me")
def auth_me(request: Request, session_token: Optional[str] = None):
    """Return the current user's profile from a session token."""
    token = _extract_session_token(session_token, request)
    user_id = resolve_session_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    snapshot_count = len(get_user_timeline(user_id))
    conn = get_spotify_connection(user_id)
    spotify_mode = (
        "demo"
        if (conn and str(conn.get("spotify_user_id", "")).startswith("demo:"))
        else ("live" if conn else "none")
    )
    active_v2 = get_active_profile_version(user_id)
    return {
        **public_user(user),
        "user_id": user_id,
        "session_token": token,
        "snapshot_count": snapshot_count,
        "has_password": bool(_get_user_password_hash(user_id)),
        "spotify_connected": bool(conn),
        "spotify_mode": spotify_mode,
        "profile_v2": active_v2.get("profile") if active_v2 else None,
        "profile_version": {
            "id": active_v2["id"],
            "version_number": active_v2["version_number"],
            "schema_version": active_v2["schema_version"],
            "source": active_v2["source"],
            "archetype_id": active_v2["archetype_id"],
            "archetype_name": active_v2["archetype_name"],
            "secondary_archetype": active_v2["secondary_archetype"],
            "region": active_v2["region"],
            "created_at": active_v2["created_at"],
        } if active_v2 else None,
    }


@app.get("/user/public/{display_name}")
def get_public_profile(display_name: str):
    """Return a public user profile by display name for public profile pages."""
    user = find_user_by_display_name(display_name)
    if not user:
        raise HTTPException(status_code=404, detail="Profile not found.")
    timeline = sanitized_timeline(user["id"])
    latest = timeline[0] if timeline else None
    return {
        "display_name": user.get("display_name") or display_name,
        "snapshot_count": len(timeline),
        "archetype": latest.get("archetype_name") if latest else None,
        "genome": latest.get("genome") if latest else None,
        "taken_at": latest.get("taken_at") if latest else None,
        "timeline_count": len(timeline),
    }


# ════════════════════════════════════════════
# COMPATIBILITY & SOCIAL COMPARISON
# ════════════════════════════════════════════

@app.post("/compatibility/compare")
def compare_users(payload: CompareUsersPayload, request: Request):
    """
    Compare two users' music genomes.
    Returns detailed compatibility breakdown.
    """
    try:
        user_a_id = _require_authenticated_user(payload.session_token, request)

        user_b_id = None
        snapshot_b_id = None

        if payload.share_code:
            details = get_share_link_details(payload.share_code)
            if not details:
                raise HTTPException(status_code=404, detail="Share link not found")
            user_b_id = details["inviter_user_id"]
            snapshot_b_id = details["inviter_snapshot_id"]
        elif payload.display_name:
            user_b = find_user_by_display_name(payload.display_name)
            if not user_b:
                raise HTTPException(status_code=404, detail={"error": "user_not_found", "message": "No saved listener found with that display name."})
            user_b_id = user_b["id"]
        elif payload.user_b_id:
            raise HTTPException(
                status_code=403,
                detail="Direct user_b_id comparison is disabled. Provide a valid share_code or public display_name.",
            )

        if not user_b_id:
            raise HTTPException(status_code=400, detail="Provide a valid share_code or public display_name.")

        return compare_internal(user_a_id, user_b_id, payload.snapshot_a_id, snapshot_b_id)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"[error] Compatibility comparison: {_redact_for_log(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=_production_safe_detail("Comparison failed", e))


@app.get("/compatibility/{user_a_id}/{user_b_id}")
def get_compatibility(user_a_id: str, user_b_id: str):
    """Get existing compatibility comparison between two users."""
    raise HTTPException(status_code=410, detail="Raw user comparison routes are disabled. Use /compatibility/compare with a session token and share code.")


# ════════════════════════════════════════════
# SHARE LINKS (Viral Loop)
# ════════════════════════════════════════════

@app.post("/share/create")
def create_share(payload: ShareLinkPayload, background_tasks: BackgroundTasks, request: Request):
    """Create a shareable link for a user's quiz result."""
    try:
        user_id = _require_authenticated_user(payload.session_token, request)
        snapshot_id = payload.snapshot_id or latest_snapshot_or_error(user_id, "current_user")
        link = generate_share_link(
            user_id,
            snapshot_id,
            payload.expiry_days
        )
        configured_share_base = (os.getenv("SONIC_SHARE_BASE_URL") or "").strip().rstrip("/")
        full_url = f"{configured_share_base}?share={link['share_code']}" if configured_share_base else None
        
        # Send email notification
        if link["is_new"]:
            background_tasks.add_task(
                send_share_link_created_notification,
                user_id,
                link["share_code"]
            )
        
        return {
            "share_code": link["share_code"],
            "full_url": full_url,
            "expires_at": link.get("expires_at"),
            "is_new": link.get("is_new", False),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Share link creation failed", e))


@app.get("/share/{share_code}")
def get_share(share_code: str):
    """Get share link details by code."""
    try:
        details = get_share_link_details(share_code)
        
        if not details:
            raise HTTPException(status_code=404, detail="Share link not found")
        
        if not details["is_valid"]:
            if details["is_expired"]:
                raise HTTPException(status_code=410, detail="Share link expired")
        
        return {
            "share_code": share_code,
            "status": details["status"],
            "is_valid": details["is_valid"],
            "is_expired": details["is_expired"],
            "is_completed": details["is_completed"],
            "expires_at": details["expires_at"],
            "created_at": details["created_at"],
            "times_accessed": details["times_accessed"],
            "inviter": {
                "display_name": details["inviter"].get("display_name"),
                "archetype_name": details["inviter"].get("archetype_name"),
                "archetype_id": details["inviter"].get("archetype_id"),
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Fetch failed", e))


@app.post("/share/{share_code}/complete")
def complete_share(share_code: str, payload: CompleteShareLinkPayload, background_tasks: BackgroundTasks, request: Request):
    """Mark share link as completed after friend finishes quiz."""
    try:
        invitee_user_id = _require_authenticated_user(payload.session_token, request)
        invitee_snapshot_id = payload.invitee_snapshot_id or latest_snapshot_or_error(invitee_user_id, "current_user")
        invitee_snap = get_snapshot_by_id(invitee_snapshot_id)
        if not invitee_snap:
            raise HTTPException(status_code=409, detail={"error": "missing_snapshot_for_user", "user": "current_user"})
        if str(invitee_snap.get("user_id") or "") != str(invitee_user_id):
            raise HTTPException(status_code=403, detail="Snapshot does not belong to current user.")
        success = complete_share_link(
            share_code,
            invitee_user_id,
            invitee_snapshot_id
        )
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to complete share link")
        
        # Get share link details to trigger compatibility calculation
        details = get_share_link_details(share_code)
        
        if details:
            # Calculate compatibility
            comparison = compare_internal(
                details["inviter_user_id"],
                invitee_user_id,
                details["inviter_snapshot_id"],
                invitee_snapshot_id,
            )
            
            # Send notification to inviter
            invitee = get_user_by_id(invitee_user_id)
            background_tasks.add_task(
                send_comparison_complete_notification,
                details["inviter_user_id"],
                invitee["display_name"] if invitee else "Someone",
                comparison["score"],
                share_code
            )
            
            return {
                "completed": True,
                "compatibility": comparison
            }
        
        return {"completed": True}
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"[error] Complete share: {_redact_for_log(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=_production_safe_detail("Completion failed", e))


@app.get("/share/user/{user_id}")
def get_user_shares(user_id: str, include_expired: bool = False):
    """Get all share links created by a user."""
    raise HTTPException(status_code=410, detail="Raw user share routes are disabled. Use /share/my with a session token.")


@app.post("/share/my")
def get_my_shares(payload: SessionUserPayload, request: Request, include_expired: bool = False):
    """Get share links for the current session without exposing internal user IDs."""
    try:
        user_id = _require_authenticated_user(payload.session_token, request)
        links = get_user_share_links(user_id, include_expired)
        return {"share_links": links, "count": len(links)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Fetch failed", e))


@app.get("/share/analytics/global")
def get_global_analytics():
    """Get platform-wide viral statistics."""
    try:
        stats = get_global_viral_stats()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Global stats fetch failed", e))


@app.get("/share/analytics/{user_id}")
def get_share_analytics(user_id: str):
    """Get viral loop analytics for a user."""
    raise HTTPException(status_code=410, detail="Raw user analytics routes are disabled.")


# ════════════════════════════════════════════
# LEADERBOARD & CITY RANKINGS
# ════════════════════════════════════════════

@app.post("/leaderboard/user/location")
def save_location(payload: LocationPayload, request: Request):
    """Save user's location for leaderboard tracking."""
    try:
        user_id = _require_authenticated_user(
            payload.session_token,
            request,
            expected_user_id=payload.user_id,
        )
        save_user_location(
            user_id,
            payload.city,
            payload.country,
            payload.region,
            payload.ip_address
        )
        return {"saved": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Location save failed", e))


@app.get("/leaderboard/cities")
def get_cities_leaderboard(limit: int = 20, min_users: int = 5):
    """Get leaderboard of top cities."""
    try:
        cities = get_top_cities_leaderboard(limit, min_users)
        return {"cities": cities, "count": len(cities)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Leaderboard fetch failed", e))


@app.get("/leaderboard/archetype/{archetype_id}/strongholds")
def get_archetype_cities(archetype_id: int, limit: int = 10):
    """Get cities where an archetype is most dominant."""
    try:
        if archetype_id not in ARCHETYPES:
            raise HTTPException(status_code=400, detail="Invalid archetype ID")
        
        strongholds = get_archetype_strongholds(archetype_id, limit)
        return {
            "archetype_id": archetype_id,
            "archetype_name": ARCHETYPES[archetype_id]["name"],
            "strongholds": strongholds,
            "count": len(strongholds)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Strongholds fetch failed", e))


@app.get("/leaderboard/compare/{city_a}/{city_b}")
def compare_cities(city_a: str, city_b: str):
    """Compare archetype distributions between two cities."""
    try:
        comparison = get_city_comparison_headline(city_a, city_b)
        
        if not comparison:
            raise HTTPException(status_code=404, detail="Insufficient data for comparison")
        
        return comparison
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("City comparison failed", e))


# ════════════════════════════════════════════
# RECOMMENDATIONS & SPOTIFY
# ════════════════════════════════════════════

def _fallback_tracks(region_key: str, requested_limit: int) -> List[dict]:
    discovery_tracks = playlist_generator._internal_discovery_tracks(region_key, None)
    familiar_tracks = playlist_generator._curated_familiar_seed_tracks(region_key, None)
    tracks = []
    seen = set()
    for track in discovery_tracks + familiar_tracks:
        key = track.get("id") or f"{track.get('name')}|{track.get('artist')}"
        if key in seen:
            continue
        seen.add(key)
        clean_track = dict(track)
        clean_track["preview_url"] = None
        clean_track["playback_url"] = None
        clean_track["audio_url"] = None
        clean_track["playable"] = False
        clean_track["playable_real_audio"] = False
        clean_track["asset_class"] = "illustrative_metadata"
        clean_track["availability_state"] = "metadata_only"
        tracks.append(clean_track)
        if len(tracks) >= requested_limit:
            break
    return tracks


def _fallback_recommendations(cluster_id: int, region_key: str, requested_limit: int, reason: str) -> dict:
    tracks = _fallback_tracks(region_key, requested_limit)
    print(
        f"[recommendations.fallback] reason={reason} region={region_key} "
        f"returned={len(tracks)} requested={requested_limit}"
    )
    return {
        "cluster_id": cluster_id,
        "archetype": ARCHETYPES[cluster_id]["name"],
        "region": region_key,
        "tracks": tracks,
        "count": len(tracks),
        "source": "internal_fallback",
        "fallback_reason": reason,
    }


def _fallback_playlist_response(payload: PlaylistTrialPayload, requested_size: int, reason: str) -> dict:
    tracks = _fallback_tracks(payload.region_key, requested_size)
    region_name = REGIONS.get(payload.region_key, payload.region_key)
    if isinstance(region_name, dict):
        region_name = region_name.get("name", payload.region_key)
    print(
        f"[playlist.fallback] reason={reason} region={payload.region_key} "
        f"returned={len(tracks)} requested={requested_size}"
    )
    return {
        "name": f"{region_name} Genome Playlist",
        "description": "Fallback playlist built from Sonic DNA seed tracks.",
        "tracks": tracks,
        "size": len(tracks),
        "target_minutes": payload.target_minutes,
        "actual_minutes": None,
        "type": "genome_based",
        "source": "internal_fallback",
        "fallback_reason": reason,
    }


_REGION_TO_LANGUAGE_MAP = {
    "india_tamil": "tamil",
    "tamil": "tamil",
    "ta": "tamil",
    "india_hindi": "hindi",
    "hindi": "hindi",
    "hi": "hindi",
    "india_malayalam": "malayalam",
    "malayalam": "malayalam",
    "ml": "malayalam",
    "india_telugu": "telugu",
    "telugu": "telugu",
    "te": "telugu",
    "india_kannada": "kannada",
    "kannada": "kannada",
    "kn": "kannada",
    "india_bengali": "bengali",
    "bengali": "bengali",
    "bn": "bengali",
    "india_punjabi": "punjabi",
    "punjabi": "punjabi",
    "pa": "punjabi",
    "india_marathi": "marathi",
    "marathi": "marathi",
    "mr": "marathi",
    "india_gujarati": "gujarati",
    "gujarati": "gujarati",
    "gu": "gujarati",
    "global_english": "english",
    "english": "english",
    "en": "english",
    "us": "english",
    "uk": "english",
    "spanish": "spanish",
    "latam": "spanish",
    "es": "spanish",
    "arabic": "arabic",
    "mena": "arabic",
    "ar": "arabic",
    "korean": "korean",
    "korea": "korean",
    "kr": "korean",
    "ko": "korean",
    "japanese": "japanese",
    "japan": "japanese",
    "jp": "japanese",
    "ja": "japanese",
    "french": "french",
    "france": "french",
    "fr": "french",
    "portuguese": "portuguese",
    "brazil": "portuguese",
    "pt": "portuguese",
}


def _region_to_language(region: Optional[str]) -> Optional[str]:
    key = str(region or "").strip().lower().replace("-", "_")
    if not key:
        return None
    if key in _REGION_TO_LANGUAGE_MAP:
        return _REGION_TO_LANGUAGE_MAP[key]
    for prefix in ("india_", "global_"):
        if key.startswith(prefix):
            suffix = key[len(prefix):]
            if suffix in _REGION_TO_LANGUAGE_MAP:
                return _REGION_TO_LANGUAGE_MAP[suffix]
    return None


class NLDiscoveryPayload(BaseModel):
    session_token: Optional[str] = None
    query: str
    include_extended: bool = True
    include_external_discovery: bool = False
    limit: int = Field(default=12, ge=1, le=50)
    disliked_tracks: List[str] = Field(default_factory=list)
    disliked_artists: List[str] = Field(default_factory=list)
    region: Optional[str] = None
    language: Optional[str] = None
    allow_multilingual: bool = True
    allow_instrumental: bool = True


@app.get("/ai/gemini/status")
def get_gemini_status():
    """Return sanitized Gemini adapter readiness/auth status without exposing any API key."""
    return gemini_service.get_status()


@app.post("/recommendations/nl")
def nl_discovery_recommendations(payload: NLDiscoveryPayload, request: Request):
    """
    Natural-Language Discovery endpoint:
      Gemini extracts structured intent -> deterministic RecommendationService over
      verified real catalog -> Gemini explains only returned eligible tracks.
    """
    user_id = _require_authenticated_user(payload.session_token, request)
    clean_query = str(payload.query or "").strip()
    if not clean_query:
        raise HTTPException(status_code=400, detail="query must be non-empty.")

    effective_language = (str(payload.language).strip().lower() if payload.language else None) or _region_to_language(payload.region)

    with SessionLocal() as db_session:
        try:
            result = _call_with_supported_kwargs(
                run_nl_discovery,
                db_session,
                user_id=user_id,
                session_token=_extract_session_token(payload.session_token, request),
                query=clean_query,
                include_extended=payload.include_extended,
                include_external_discovery=payload.include_external_discovery,
                limit=payload.limit,
                disliked_tracks=payload.disliked_tracks,
                disliked_artists=payload.disliked_artists,
                region=payload.region,
                language=effective_language,
                allow_multilingual=payload.allow_multilingual,
                allow_instrumental=payload.allow_instrumental,
            )
            if isinstance(result, dict):
                result.setdefault("language", effective_language)
                result.setdefault("allow_multilingual", payload.allow_multilingual)
                result.setdefault("allow_instrumental", payload.allow_instrumental)
            return result
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@app.get("/recommendations/similar/{track_id}")
def get_similar_catalog_tracks(
    track_id: str,
    request: Request,
    session_token: Optional[str] = None,
    limit: int = Query(default=8, ge=1, le=50),
    include_extended: bool = True,
):
    """Return sonically similar verified real-catalog tracks for a seed `track_id`."""
    _require_authenticated_user(session_token, request)
    loaded = load_real_catalog(include_invalid=False, include_extended=include_extended)
    catalog_tracks = list(loaded.get("tracks") or [])
    seed_track = next(
        (t for t in catalog_tracks if str(t.get("track_id") or "").strip() == str(track_id).strip()),
        None,
    )
    if seed_track is None:
        raise HTTPException(status_code=404, detail=f"Track '{track_id}' not found in verified real catalog.")

    similar = playlist_generator.find_similar_tracks(
        seed_track,
        candidate_tracks=catalog_tracks,
        limit=limit,
    )
    return {
        "seed_track": seed_track,
        "tracks": similar,
        "count": len(similar),
    }


@app.get("/recommendations/{cluster_id}/{region_key}")
def get_recommendations(cluster_id: int, region_key: str, limit: int = 20) -> dict:
    """Helper used as playlist fallback and for legacy test compatibility."""
    if spotify:
        try:
            tracks = spotify.search_regional_tracks(cluster_id, region_key, limit=limit)
            if tracks:
                return {
                    "cluster_id": cluster_id,
                    "archetype": ARCHETYPES[cluster_id]["name"],
                    "region": region_key,
                    "tracks": tracks,
                    "count": len(tracks),
                    "source": "spotify_regional",
                }
        except Exception as e:
            print(f"[recommendations.error] Spotify regional search failed: {e}")
    
    return _fallback_recommendations(cluster_id, region_key, limit, "spotify_unavailable")



_YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_EMBED_ID_RE = re.compile(
    r"^https://www\.(?:youtube-nocookie|youtube)\.com/embed/([A-Za-z0-9_-]{11})(?:[?#].*)?$"
)
_YOUTUBE_WATCH_ID_RE = re.compile(
    r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})(?:[&#?]|$)"
)
_CANONICAL_PLAYABILITY_STATUSES = {
    "playable",
    "metadata_only",
    "unavailable",
    "embedding_restricted",
    "region_restricted",
    "verification_pending",
    "provider_error",
}
_YOUTUBE_ERROR_CODE_MAP: Dict[int, Dict[str, Any]] = {
    2: {
        "playability_status": "unavailable",
        "failure_reason": "invalid_video_id",
        "message": "Invalid YouTube video identifier.",
        "recoverable": False,
    },
    5: {
        "playability_status": "provider_error",
        "failure_reason": "html5_player_error",
        "message": "YouTube HTML5 player encountered a playback error.",
        "recoverable": True,
    },
    100: {
        "playability_status": "unavailable",
        "failure_reason": "video_not_found",
        "message": "This video was removed or marked private on YouTube.",
        "recoverable": False,
    },
    101: {
        "playability_status": "embedding_restricted",
        "failure_reason": "embedding_disabled_by_owner",
        "message": "The video owner disabled embedded playback.",
        "recoverable": False,
    },
    150: {
        "playability_status": "embedding_restricted",
        "failure_reason": "embedding_disabled_by_owner",
        "message": "The video owner disabled embedded playback.",
        "recoverable": False,
    },
}


def _is_safe_artwork_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    raw = value.strip()
    if not raw:
        return False
    try:
        from artwork_engine import is_valid_artwork_url  # type: ignore

        return bool(is_valid_artwork_url(raw))
    except ImportError:
        return False


def _extract_youtube_video_id(track: dict) -> Optional[str]:
    if not isinstance(track, dict):
        return None
    for key in ("video_id", "youtube_video_id"):
        val = track.get(key)
        if isinstance(val, str):
            cand = val.strip()
            if _YOUTUBE_VIDEO_ID_RE.match(cand):
                return cand
    embed_url = track.get("embed_url")
    if isinstance(embed_url, str):
        m = _YOUTUBE_EMBED_ID_RE.match(embed_url.strip())
        if m:
            return m.group(1)
    for key in ("external_url", "source_url"):
        val = track.get(key)
        if isinstance(val, str):
            m = _YOUTUBE_WATCH_ID_RE.search(val.strip())
            if m:
                return m.group(1)
    return None


def _resolve_track_artwork_meta(track: dict) -> Dict[str, Any]:
    """Resolve artwork provenance strictly via artwork_engine (fail closed on untrusted/malicious URLs)."""
    try:
        from artwork_engine import resolve_track_artwork  # type: ignore

        resolved = resolve_track_artwork(track)
        if isinstance(resolved, dict):
            url = resolved.get("artwork_url")
            if url and _is_safe_artwork_url(url):
                return {
                    "artwork_url": str(url).strip(),
                    "artwork_source": resolved.get("artwork_source") or "artwork_engine",
                    "artwork_verified": bool(resolved.get("artwork_verified", False)),
                }
            return {
                "artwork_url": None,
                "artwork_source": resolved.get("artwork_source") or "none",
                "artwork_verified": False,
            }
    except ImportError:
        pass

    vid = _extract_youtube_video_id(track)
    if vid:
        return {
            "artwork_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "artwork_source": "youtube_thumbnail",
            "artwork_verified": True,
        }

    return {
        "artwork_url": None,
        "artwork_source": None,
        "artwork_verified": False,
    }


def _resolve_playability_status(track: dict, *, is_verified_real: bool = False) -> str:
    explicit = str(track.get("playability_status") or "").strip().lower()
    if explicit in _CANONICAL_PLAYABILITY_STATUSES:
        return explicit

    err_code = track.get("error_code")
    if isinstance(err_code, int) and err_code in _YOUTUBE_ERROR_CODE_MAP:
        return str(_YOUTUBE_ERROR_CODE_MAP[err_code]["playability_status"])

    avail = str(track.get("availability_state") or "").strip().lower()
    if avail in {"verified_playable", "verified_preview_only"} or is_verified_real:
        return "playable"
    if avail == "region_restricted":
        return "region_restricted"
    if avail == "embedding_restricted":
        return "embedding_restricted"
    if avail == "verification_pending":
        return "verification_pending"
    if avail in {"temporarily_unavailable", "unavailable", "quarantined"}:
        return "unavailable"
    if avail == "provider_error":
        return "provider_error"

    mode = str(track.get("playback_mode") or "").strip().lower()
    embed_url = track.get("embed_url")
    if mode == "youtube_embed" and isinstance(embed_url, str) and _YOUTUBE_EMBED_ID_RE.match(embed_url.strip()):
        return "playable"

    return "metadata_only"


def _build_safe_ytmusic_url(
    track_id: str = "",
    title: str = "",
    artist: str = "",
    video_id: Optional[str] = None,
) -> str:
    vid = (video_id or "").strip()
    if _YOUTUBE_VIDEO_ID_RE.match(vid):
        return f"https://music.youtube.com/watch?v={vid}"
    q = f"{title} {artist}".strip() or track_id.strip()
    if q:
        return f"https://music.youtube.com/search?q={quote_plus(q)}"
    return "https://music.youtube.com"


def _normalize_user_recommendation_track(
    track: dict,
    idx: int,
    default_bpm: Optional[float] = None,
) -> dict:
    spotify_uri = track.get("spotify_uri") or track.get("uri")
    track_id = track.get("id")
    if not track_id and isinstance(spotify_uri, str) and spotify_uri.startswith("spotify:track:"):
        track_id = spotify_uri.split(":")[-1]
    title = track.get("title") or track.get("track_name") or track.get("name") or "Unknown Track"
    artist = track.get("artist") or track.get("artist_name") or "Unknown Artist"
    raw_bpm = track.get("bpm") or track.get("tempo") or default_bpm
    bpm = round(float(raw_bpm)) if raw_bpm is not None else (104 + (idx * 4) % 32)
    match_score = track.get("match_score")
    if match_score is None:
        match_score = max(70, 97 - idx)

    is_verified_real = (
        track.get("asset_class") == "verified_real_recording"
        and str(track.get("availability_state") or "").strip() in {"verified_playable", "verified_preview_only"}
        and bool(track.get("playable_real_audio"))
        and bool(track.get("playback_url") or track.get("audio_url"))
    )
    if is_verified_real:
        playback_url = track.get("playback_url") or track.get("audio_url")
        audio_url = playback_url
        preview_url = None
        playable = True
        playable_real_audio = True
        asset_class = "verified_real_recording"
        availability_state = str(track.get("availability_state"))
    else:
        playback_url = None
        audio_url = None
        preview_url = None
        playable = False
        playable_real_audio = False
        asset_class = "illustrative_metadata"
        availability_state = "metadata_only"

    normalized_uri = (
        spotify_uri
        if (isinstance(spotify_uri, str) and spotify_uri.strip())
        else (f"sonicdna:track:{track_id}" if track_id else None)
    )
    artwork_meta = _resolve_track_artwork_meta(track)
    playability_status = _resolve_playability_status(track, is_verified_real=is_verified_real)
    safe_album_image = artwork_meta["artwork_url"]
    return {
        "id": track_id,
        "track_id": track.get("track_id") or track_id,
        "title": title,
        "name": title,
        "artist": artist,
        "preview_url": preview_url,
        "playback_url": playback_url,
        "audio_url": audio_url,
        "playable": playable,
        "playable_real_audio": playable_real_audio,
        "playability_status": playability_status,
        "asset_class": asset_class,
        "availability_state": availability_state,
        "is_preview": bool(track.get("is_preview", False)) if is_verified_real else False,
        "duration_sec": track.get("duration_sec"),
        "license_id": track.get("license_id") if is_verified_real else None,
        "license_url": track.get("license_url") if is_verified_real else None,
        "attribution": track.get("attribution") if is_verified_real else None,
        "source_id": track.get("source_id") if is_verified_real else None,
        "source_url": track.get("source_url") if is_verified_real else None,
        "provenance": track.get("provenance"),
        "region_provenance": track.get("region_provenance"),
        "feature_provenance": track.get("feature_provenance"),
        "mime_type": track.get("mime_type") if is_verified_real else None,
        "spotify_url": None,
        "spotify_uri": normalized_uri,
        "bpm": bpm,
        "match_score": match_score,
        "reason": track.get("reason") or "Aligned with your sonic profile.",
        "genre": track.get("genre") or "ambient",
        "duration_ms": track.get("duration_ms") or 180000,
        "album_image": safe_album_image,
        "artwork_url": artwork_meta["artwork_url"],
        "artwork_source": artwork_meta["artwork_source"],
        "artwork_verified": artwork_meta["artwork_verified"],
        "popularity": track.get("popularity"),
        "vocal_status": track.get("vocal_status"),
        "language": track.get("language"),
    }


@app.get("/recommendations/{user_id}")
def get_user_recommendations(
    user_id: str,
    request: Request,
    session_token: Optional[str] = None,
):
    token = _extract_session_token(session_token, request)
    _require_authenticated_user(token, request, expected_user_id=user_id)

    with SessionLocal() as db_session:
        snap = (
            db_session.query(GenomeSnapshot)
            .filter(GenomeSnapshot.user_id == user_id)
            .order_by(GenomeSnapshot.taken_at.desc())
            .first()
        )
        archetype_id = snap.archetype_id if (snap and snap.archetype_id is not None) else 2
        if archetype_id not in ARCHETYPES:
            archetype_id = 2
        archetype = ARCHETYPES[archetype_id]["name"]
        region = snap.region if (snap and snap.region) else "global_english"

        default_bpm = None
        if snap and isinstance(snap.genome_json, dict):
            tempo_val = snap.genome_json.get("tempo")
            if isinstance(tempo_val, (int, float)):
                default_bpm = tempo_val if tempo_val > 20 else round(120.0 + float(tempo_val) * 20.0)

        if snap is not None and _RECOMMENDATIONS_AVAILABLE and RecommendationService and RecRequest:
            try:
                rec_result = RecommendationService(db_session).generate(
                    RecRequest(user_id=user_id, session_token=token, use_cache=True)
                )
                tracks_out = [
                    _normalize_user_recommendation_track(t, idx, default_bpm=default_bpm)
                    for idx, t in enumerate(rec_result.get("tracks", []))
                ]
                return {
                    "success": True,
                    "archetype": archetype,
                    "archetype_id": archetype_id,
                    "tracks": tracks_out,
                    "narrative": rec_result.get("narrative"),
                    "recommendation_id": rec_result.get("recommendation_id"),
                    "cached": rec_result.get("cached", False),
                    "playlist_url": None,
                }
            except HTTPException:
                raise
            except Exception as e:
                print(f"[recommendations.user] RecommendationService failed, falling back: {_redact_for_log(e)}")

    fallback_reason = "no_genome_snapshot" if snap is None else "recommendation_service_unavailable"
    fallback = _fallback_recommendations(archetype_id, region, 20, fallback_reason)
    tracks_out = [
        _normalize_user_recommendation_track(t, idx, default_bpm=default_bpm)
        for idx, t in enumerate(fallback.get("tracks", []))
    ]
    return {
        "success": True,
        "archetype": archetype,
        "archetype_id": archetype_id,
        "tracks": tracks_out,
        "playlist_url": None,
    }


class PlaylistRequest(BaseModel):
    user_id: Optional[str] = None
    session_token: Optional[str] = None
    name: str
    track_uris: list[str] = []

# ════════════════════════════════════════════
# METADATA ENDPOINTS
# ════════════════════════════════════════════


@app.get("/archetypes")
def get_archetypes():
    """Get all archetype definitions."""
    return {"archetypes": ARCHETYPES}


@app.get("/regions")
def get_regions():
    """Get all available music regions."""
    return {"regions": REGIONS}


# ════════════════════════════════════════════
# BACKGROUND TASKS
# ════════════════════════════════════════════

@app.post("/admin/process_email_queue")
def process_emails(request: Request, max_batch: int = 10):
    """
    Manually trigger email queue processing.
    In production, this should be called by a cron job.
    """
    _require_admin_token(request)
    try:
        process_email_queue(max_batch)
        return {"processed": True, "max_batch": max_batch}
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Email processing failed", e))


# ── Monitoring (dev-only health endpoint) ─────────────────────────────────
try:
    from monitoring import generate_health_report as _gen_health
    from monitoring.metrics_store import is_monitoring_enabled as _mon_enabled
    _MONITORING_ROUTE_AVAILABLE = True
except ImportError:
    _MONITORING_ROUTE_AVAILABLE = False


@app.get("/admin/health")
def get_health_report(request: Request):
    """Dev-only health report with rolling metrics and anomaly detection."""
    _require_admin_token(request)
    if not _MONITORING_ROUTE_AVAILABLE:
        raise HTTPException(status_code=501, detail="Monitoring module not available")
    if not _mon_enabled():
        raise HTTPException(status_code=403, detail="Monitoring disabled in this environment")
    try:
        report = _gen_health()
        return report.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=_production_safe_detail("Health report failed", e))


# ════════════════════════════════════════════
# ERROR HANDLERS
# ════════════════════════════════════════════

def _sanitize_json_safe(obj: Any) -> Any:
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else str(obj)
    if isinstance(obj, dict):
        return {str(k): _sanitize_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json_safe(v) for v in obj]
    return obj


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(request, exc: RequestValidationError):
    """Return 422 JSON even when request payloads contain non-JSON-compliant floats like NaN/Infinity."""
    return JSONResponse(
        status_code=422,
        content={"detail": _sanitize_json_safe(exc.errors())},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors."""
    print(f"[error] Unhandled: {_redact_for_log(exc)}")
    print(traceback.format_exc())
    
    payload = {
        "error": "Internal server error",
        "message": "An internal error occurred." if _is_production_environment() else str(exc),
    }
    if not _is_production_environment():
        payload["type"] = type(exc).__name__
    return JSONResponse(payload, status_code=500)


def _format_real_playlist_track(t: dict, idx: int) -> dict:
    item = dict(t)
    tid = str(item.get("track_id") or item.get("id") or "").strip()
    title = str(item.get("track_name") or item.get("name") or "").strip()
    artist = str(item.get("artist_name") or item.get("artist") or "").strip()
    pb = item.get("playback_url") or item.get("audio_url")
    item.setdefault("id", tid)
    item.setdefault("name", title)
    item.setdefault("artist", artist)
    item.setdefault("track_id", tid)
    item.setdefault("track_name", title)
    item.setdefault("artist_name", artist)
    item.setdefault("audio_url", pb)
    item.setdefault("position", idx)
    return item


def _generate_user_playlist_internal(
    cluster_id: int,
    user_id: str,
    playlist_size: int = 20,
    target_minutes: Optional[int] = None,
    include_explanations: bool = False,
    session_type: Optional[str] = None,
    mood: Optional[str] = None,
    discovery_ratio: float = 0.5,
    exploration_ratio: float = 0.0,
    strict_duration: bool = True,
):
    timeline = get_user_timeline(user_id)
    if not timeline:
        raise HTTPException(status_code=404, detail="No genome data for user")

    latest = timeline[0]
    genome = latest["genome"]
    taste_profile = _load_spotify_taste_profile(user_id) if get_spotify_connection(user_id) else None
    tracks = (taste_profile or {}).get("top_tracks") or (get_user_spotify_tracks(user_id) if get_spotify_connection(user_id) else [])

    # When Spotify tracks are not connected, generate directly over the verified 534-track real catalog
    if not tracks:
        active_pv = get_active_profile_version(user_id)
        if active_pv and isinstance(active_pv.get("profile"), dict):
            profile_16d = active_pv["profile"]
        else:
            profile_16d = {"dimensions": normalize_track_features_to_16d(genome or {})}

        fam_mode = (
            "unfamiliar"
            if (discovery_ratio >= 0.7 or exploration_ratio >= 0.15)
            else ("familiar" if discovery_ratio <= 0.3 else "balanced")
        )
        prog_mode = (
            "cooldown"
            if mood in {"calm", "sad", "melancholic"}
            else ("gradual_build" if session_type == "focus" else "steady")
        )
        real_pool = load_real_catalog(include_invalid=False, include_extended=True).get("tracks") or []
        effective_target_minutes = target_minutes if strict_duration else None
        result = playlist_generator.generate_intelligent_playlist(
            candidate_tracks=real_pool,
            profile_16d=profile_16d,
            mood=mood,
            activity="studying" if session_type == "focus" else None,
            energy_progression=prog_mode,
            familiarity_mode=fam_mode,
            target_minutes=effective_target_minutes,
            max_tracks=playlist_size,
        )
        formatted_tracks = [
            _format_real_playlist_track(t, idx)
            for idx, t in enumerate(result.get("tracks") or [], start=1)
        ]
        playlist_name = result.get("name") or "My SonicDNA Real Playlist"
        description = (
            f"Curated {session_type or 'genome'} session ({len(formatted_tracks)} verified real recordings)."
        )
        saved_id = None
        try:
            saved_id = save_generated_playlist(
                user_id=user_id,
                playlist_name=playlist_name,
                playlist_type=session_type or "genome_based",
                tracks=formatted_tracks,
                description=description,
                genome_snapshot_id=latest.get("id"),
                source_type="adaptive_dna",
                energy_curve=result.get("energy_progression", prog_mode),
                mood=result.get("mood") or mood,
                activity=result.get("activity"),
                duration_minutes=target_minutes or result.get("actual_minutes"),
            )
        except Exception as e:
            print(f"[warning] Failed to save generated real playlist to DB: {e}")

        resp_payload = {
            "id": saved_id,
            "playlist_id": saved_id,
            "playlist_name": playlist_name,
            "description": description,
            "tracks": formatted_tracks,
            "size": len(formatted_tracks),
            "cluster_id": cluster_id,
            "type": session_type or "genome_based",
            "target_minutes": target_minutes,
            "actual_minutes": result.get("actual_minutes"),
            "estimated_total_seconds": result.get("estimated_total_seconds"),
            "shortfall": result.get("shortfall", False),
            "flow_summary": result.get("flow_summary"),
            "transition_scores": result.get("transition_scores"),
        }
        if include_explanations:
            resp_payload["recommendation_explanations"] = [
                {
                    "track_id": t.get("track_id"),
                    "track_name": t.get("track_name"),
                    "artist": t.get("artist_name"),
                    "primary_reason": t.get("reason"),
                }
                for t in formatted_tracks
            ]
        return resp_payload

    from user_profile_encoder import get_user_embedding
    user_embedding = get_user_embedding(
        spotify_taste_profile=taste_profile,
        quiz_genome=genome,
        clip_genome=genome,
        archetype={"name": latest.get("archetype_name")},
        embedding_ranker=getattr(spotify, "embedding_ranker", None) if spotify else None,
    )

    result = playlist_generator.generate_regional_genome_playlist(
        user_tracks=tracks,
        genome=genome,
        cluster_id=cluster_id,
        region_key=latest.get("region", "global_english"),
        playlist_size=playlist_size,
        target_minutes=target_minutes,
        taste_profile=taste_profile,
        user_embedding=user_embedding,
        include_explanations=include_explanations,
        session_type=session_type,
        mood=mood,
        discovery_ratio=discovery_ratio,
        exploration_ratio=exploration_ratio,
    )

    # Persist generated playlist to database
    try:
        save_generated_playlist(
            user_id=user_id,
            playlist_name=result.get("name") or "My Genome Playlist",
            playlist_type=session_type or result.get("type", "genome_based"),
            tracks=result.get("tracks") or [],
            description=result.get("description") or "",
            genome_snapshot_id=latest.get("id"),
        )
    except Exception as e:
        print(f"[warning] Failed to save generated playlist to DB: {e}")

    # ── Serialization boundary: project to response schema ───────────────────
    if _MODELS_AVAILABLE:
        playlist_resp = PlaylistResponse.from_playlist(
            result, include_explanations=include_explanations
        )
        response = playlist_resp.to_dict()
        response["playlist_name"] = response.pop("name", result.get("name"))
    else:
        response = {
            "playlist_name": result["name"],
            "description": result.get("description", ""),
            "tracks": result["tracks"],
            "size": len(result["tracks"]),
            "target_minutes": result.get("target_minutes"),
            "actual_minutes": result.get("actual_minutes"),
            "type": result.get("type", "genome_based"),
        }
        if include_explanations and result.get("recommendation_explanations"):
            response["recommendation_explanations"] = result["recommendation_explanations"]
    return response


@app.post("/playlist/session/{cluster_id}")
def generate_session_playlist(
    cluster_id: int,
    payload: SessionUserPayload,
    request: Request,
    playlist_size: int = 20,
    target_minutes: Optional[int] = None,
    include_explanations: bool = False,
):
    user_id = _require_authenticated_user(payload.session_token, request)
    explicit_minutes = target_minutes or payload.target_minutes or payload.requested_minutes
    with _latency_span("recommendation_total", "playlist_session"):
        return _generate_user_playlist_internal(
            cluster_id=cluster_id,
            user_id=user_id,
            playlist_size=playlist_size,
            target_minutes=explicit_minutes,
            include_explanations=include_explanations,
            session_type=payload.session_type,
            strict_duration=explicit_minutes is not None,
        )


@app.post("/playlist/seasonal")
def generate_seasonal_playlist(
    payload: SessionUserPayload,
    request: Request,
    playlist_size: int = 20,
    include_explanations: bool = False,
):
    user_id = _require_authenticated_user(payload.session_token, request)

    timeline = get_user_timeline(user_id)
    if not timeline:
        raise HTTPException(status_code=404, detail="No genome data for user")
    archetype_id = timeline[0].get("archetype_id")
    cluster_id = archetype_id if archetype_id is not None else 3

    # Determine seasonal mood
    month = datetime.now().month
    if month in [12, 1, 2]:
        seasonal_mood = "calm"
    elif month in [3, 4, 5]:
        seasonal_mood = "focused"
    elif month in [6, 7, 8]:
        seasonal_mood = "energetic"
    else:
        seasonal_mood = "sad"

    explicit_minutes = payload.target_minutes or payload.requested_minutes
    target_minutes = explicit_minutes or 30

    with _latency_span("recommendation_total", "playlist_seasonal"):
        return _generate_user_playlist_internal(
            cluster_id=cluster_id,
            user_id=user_id,
            playlist_size=playlist_size,
            target_minutes=target_minutes,
            include_explanations=include_explanations,
            session_type="seasonal",
            mood=seasonal_mood,
            strict_duration=explicit_minutes is not None,
        )


@app.post("/playlist/discovery")
def generate_discovery_playlist(
    payload: SessionUserPayload,
    request: Request,
    playlist_size: int = 20,
    include_explanations: bool = False,
):
    user_id = _require_authenticated_user(payload.session_token, request)

    timeline = get_user_timeline(user_id)
    if not timeline:
        raise HTTPException(status_code=404, detail="No genome data for user")
    archetype_id = timeline[0].get("archetype_id")
    cluster_id = archetype_id if archetype_id is not None else 3

    explicit_minutes = payload.target_minutes or payload.requested_minutes
    target_minutes = explicit_minutes or 30

    with _latency_span("recommendation_total", "playlist_discovery"):
        return _generate_user_playlist_internal(
            cluster_id=cluster_id,
            user_id=user_id,
            playlist_size=playlist_size,
            target_minutes=target_minutes,
            include_explanations=include_explanations,
            session_type="discovery",
            discovery_ratio=0.8,
            exploration_ratio=0.20,
            strict_duration=explicit_minutes is not None,
        )


@app.get("/playlist/my")
def get_my_playlists(request: Request, session_token: Optional[str] = None):
    """Return saved generated playlists for the authenticated user."""
    user_id = _require_authenticated_user(session_token, request)
    playlists = get_user_playlists(user_id)
    return {"playlists": playlists, "count": len(playlists)}


# ── M10 Saved Playlist Intelligence & Complete CRUD APIs ──────────────────────


class PlaylistPromptGeneratePayload(BaseModel):
    session_token: Optional[str] = None
    query: Optional[str] = None
    playlist_name: Optional[str] = None
    mood: Optional[str] = None
    activity: Optional[str] = None
    energy_target: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    energy_progression: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    language: Optional[str] = None
    context_tag: Optional[str] = None
    familiarity_mode: Optional[str] = None
    target_minutes: Optional[int] = Field(default=None, ge=1, le=600)
    max_tracks: int = Field(default=12, ge=1, le=50)
    seed_track_ids: List[str] = Field(default_factory=list)
    disliked_tracks: List[str] = Field(default_factory=list)
    disliked_artists: List[str] = Field(default_factory=list)
    include_extended: bool = True
    save: bool = True
    use_sonic_dna: bool = True


class PlaylistCreatePayload(BaseModel):
    session_token: Optional[str] = None
    playlist_name: str
    description: Optional[str] = None
    tracks: List[Dict[str, Any]] = Field(default_factory=list)
    playlist_type: str = "custom"
    source_type: str = "manual"
    energy_curve: str = "steady"
    mood: Optional[str] = None
    activity: Optional[str] = None
    duration_minutes: Optional[float] = None


class PlaylistUpdatePayload(BaseModel):
    session_token: Optional[str] = None
    playlist_name: Optional[str] = None
    description: Optional[str] = None
    mood: Optional[str] = None
    activity: Optional[str] = None
    energy_curve: Optional[str] = None


class PlaylistAddTrackPayload(BaseModel):
    session_token: Optional[str] = None
    track_id: Optional[str] = None
    track: Optional[Dict[str, Any]] = None
    allow_duplicate: bool = False


class PlaylistReorderPayload(BaseModel):
    session_token: Optional[str] = None
    ordered_track_ids: List[str]


class PlaylistDuplicatePayload(BaseModel):
    session_token: Optional[str] = None
    new_name: Optional[str] = None


class PlaylistRegeneratePayload(BaseModel):
    session_token: Optional[str] = None
    keep_custom_edits: bool = False
    mood: Optional[str] = None
    activity: Optional[str] = None
    energy_target: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    energy_progression: Optional[str] = None
    genres: Optional[List[str]] = None
    language: Optional[str] = None
    familiarity_mode: Optional[str] = None
    target_minutes: Optional[int] = Field(default=None, ge=1, le=600)
    max_tracks: Optional[int] = Field(default=None, ge=1, le=50)
    include_extended: bool = True


def _resolve_verified_track_payload(
    *,
    track_id: Optional[str] = None,
    track: Optional[Dict[str, Any]] = None,
) -> dict:
    """Resolve and validate a track against verified real catalog & security guards."""
    loaded = load_real_catalog(include_invalid=False, include_extended=True)
    by_id = {
        str(t.get("track_id") or "").strip(): t
        for t in (loaded.get("tracks") or [])
        if t.get("track_id")
    }

    if track is None:
        tid = str(track_id or "").strip()
        if not tid:
            raise ValueError("Either track_id or track payload is required.")
        if tid in by_id:
            return dict(by_id[tid])
        pb_rec = playback_service.get_record(tid)
        if pb_rec is not None:
            if not PlaylistGenerator._m10_is_eligible_track(pb_rec, set(), set()):
                raise ValueError(f"Track '{tid}' is not eligible for playlist inclusion.")
            return dict(pb_rec)
        raise LookupError(f"Track '{tid}' not found in verified catalog.")

    candidate = dict(track)
    tid = str(track_id or candidate.get("track_id") or candidate.get("id") or "").strip()
    if tid and tid in by_id and not (candidate.get("playback_url") or candidate.get("audio_url")):
        merged = dict(by_id[tid])
        merged.update({k: v for k, v in candidate.items() if v is not None})
        candidate = merged
    if tid and not candidate.get("track_id"):
        candidate["track_id"] = tid

    if not PlaylistGenerator._m10_is_eligible_track(candidate, set(), set()):
        raise ValueError("Track rejected by safety/licensing eligibility guard.")

    tname = str(candidate.get("track_name") or candidate.get("name") or "").strip()
    tartist = str(candidate.get("artist_name") or candidate.get("artist") or "").strip()
    if not tname or not tartist:
        raise ValueError("Track must include track_name and artist_name.")
    return candidate


@app.post("/playlists/generate-from-prompt")
def generate_playlist_from_prompt_route(payload: PlaylistPromptGeneratePayload, request: Request):
    """Generate and optionally persist an intelligent playlist from NL prompt or structured controls."""
    user_id = _require_authenticated_user(payload.session_token, request)
    if (
        payload.query is not None
        and not str(payload.query).strip()
        and not payload.mood
        and not payload.activity
        and not payload.genres
        and not payload.seed_track_ids
        and payload.energy_target is None
        and not payload.context_tag
    ):
        raise HTTPException(status_code=400, detail="query cannot be blank when no structured criteria are given.")

    try:
        return generate_prompt_playlist(
            user_id=user_id,
            query=payload.query,
            playlist_name=payload.playlist_name,
            mood=payload.mood,
            activity=payload.activity,
            energy_target=payload.energy_target,
            energy_progression=payload.energy_progression,
            genres=payload.genres,
            language=payload.language,
            context_tag=payload.context_tag,
            familiarity_mode=payload.familiarity_mode,
            target_minutes=payload.target_minutes,
            max_tracks=payload.max_tracks,
            seed_track_ids=payload.seed_track_ids,
            disliked_tracks=payload.disliked_tracks,
            disliked_artists=payload.disliked_artists,
            include_extended=payload.include_extended,
            save=payload.save,
            use_sonic_dna=payload.use_sonic_dna,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/playlists")
def create_saved_playlist(payload: PlaylistCreatePayload, request: Request):
    """Create and persist a custom playlist for the authenticated owner."""
    user_id = _require_authenticated_user(payload.session_token, request)
    clean_name = str(payload.playlist_name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="playlist_name cannot be empty.")

    validated_tracks: List[dict] = []
    for raw_t in payload.tracks:
        if not isinstance(raw_t, dict):
            raise HTTPException(status_code=400, detail="Each track entry must be an object.")
        try:
            if not (raw_t.get("track_name") or raw_t.get("name")) and (raw_t.get("track_id") or raw_t.get("id")):
                resolved = _resolve_verified_track_payload(
                    track_id=str(raw_t.get("track_id") or raw_t.get("id")),
                    track=None,
                )
            else:
                resolved = _resolve_verified_track_payload(track=raw_t)
            validated_tracks.append(resolved)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    pl_id = save_generated_playlist(
        user_id=user_id,
        playlist_name=clean_name,
        tracks=validated_tracks,
        playlist_type=payload.playlist_type,
        description=payload.description,
        source_type=payload.source_type,
        energy_curve=payload.energy_curve,
        mood=payload.mood,
        activity=payload.activity,
        duration_minutes=payload.duration_minutes,
    )
    playlist = get_playlist_for_owner(pl_id, user_id)
    return {"playlist": playlist}


@app.get("/playlists")
def list_owner_playlists(request: Request, session_token: Optional[str] = None):
    """List all saved playlists owned by the authenticated user."""
    user_id = _require_authenticated_user(session_token, request)
    playlists = get_user_playlists(user_id)
    return {"playlists": playlists, "count": len(playlists)}


@app.get("/playlists/{playlist_id}")
def get_owner_playlist(playlist_id: str, request: Request, session_token: Optional[str] = None):
    """Fetch a single saved playlist enforcing strict ownership."""
    user_id = _require_authenticated_user(session_token, request)
    try:
        playlist = get_playlist_for_owner(playlist_id, user_id)
        return {"playlist": playlist}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.patch("/playlists/{playlist_id}")
def update_owner_playlist(playlist_id: str, payload: PlaylistUpdatePayload, request: Request):
    """Update metadata on an owned saved playlist."""
    user_id = _require_authenticated_user(payload.session_token, request)
    try:
        updated = rename_or_update_playlist(
            playlist_id,
            user_id,
            playlist_name=payload.playlist_name,
            description=payload.description,
            mood=payload.mood,
            activity=payload.activity,
            energy_curve=payload.energy_curve,
        )
        return {"playlist": updated}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/playlists/{playlist_id}/tracks")
def add_playlist_track(playlist_id: str, payload: PlaylistAddTrackPayload, request: Request):
    """Add a verified track to an owned playlist with duplicate protection."""
    user_id = _require_authenticated_user(payload.session_token, request)
    try:
        get_playlist_for_owner(playlist_id, user_id)
        verified_track = _resolve_verified_track_payload(
            track_id=payload.track_id,
            track=payload.track,
        )
        updated = add_track_to_playlist(
            playlist_id,
            user_id,
            verified_track,
            allow_duplicate=payload.allow_duplicate,
        )
        return {"playlist": updated}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        msg = str(exc)
        code = status.HTTP_409_CONFLICT if "duplicate" in msg.lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg)


@app.delete("/playlists/{playlist_id}/tracks/{item_ref}")
def delete_playlist_track(
    playlist_id: str,
    item_ref: str,
    request: Request,
    session_token: Optional[str] = None,
):
    """Remove a track from an owned playlist by `track_id` or 1-based position index."""
    user_id = _require_authenticated_user(session_token, request)
    try:
        existing = get_playlist_for_owner(playlist_id, user_id)
        tracks = existing.get("tracks") or []
        has_matching_id = any(
            str(t.get("track_id") or t.get("id") or "").strip() == str(item_ref).strip()
            for t in tracks
            if isinstance(t, dict)
        )
        if has_matching_id:
            updated = remove_track_from_playlist(playlist_id, user_id, track_id=item_ref)
        elif str(item_ref).strip().isdigit() and int(str(item_ref).strip()) >= 1:
            updated = remove_track_from_playlist(playlist_id, user_id, position=int(str(item_ref).strip()))
        else:
            raise LookupError(f"Track '{item_ref}' not found in playlist.")
        return {"playlist": updated}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put("/playlists/{playlist_id}/reorder")
def reorder_owner_playlist(playlist_id: str, payload: PlaylistReorderPayload, request: Request):
    """Reorder tracks in an owned playlist after validating exact permutation."""
    user_id = _require_authenticated_user(payload.session_token, request)
    try:
        updated = reorder_playlist_tracks(playlist_id, user_id, payload.ordered_track_ids)
        return {"playlist": updated}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/playlists/{playlist_id}/duplicate")
def duplicate_owner_playlist(
    playlist_id: str,
    request: Request,
    payload: Optional[PlaylistDuplicatePayload] = None,
    session_token: Optional[str] = None,
):
    """Duplicate an owned playlist into a new persisted playlist."""
    tok = (payload.session_token if payload else None) or session_token
    user_id = _require_authenticated_user(tok, request)
    try:
        cloned = duplicate_generated_playlist(
            playlist_id,
            user_id,
            new_name=(payload.new_name if payload else None),
        )
        return {"playlist": cloned}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/playlists/{playlist_id}")
def delete_owner_playlist(
    playlist_id: str,
    request: Request,
    session_token: Optional[str] = None,
):
    """Delete an owned saved playlist."""
    user_id = _require_authenticated_user(session_token, request)
    try:
        deleted = delete_generated_playlist(playlist_id, user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Playlist {playlist_id} not found")
        return {"deleted": True, "playlist_id": playlist_id}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.post("/playlists/{playlist_id}/regenerate")
def regenerate_owner_playlist(
    playlist_id: str,
    request: Request,
    payload: Optional[PlaylistRegeneratePayload] = None,
    session_token: Optional[str] = None,
):
    """Regenerate track selection/sequence over verified real catalog and persist."""
    tok = (payload.session_token if payload else None) or session_token
    user_id = _require_authenticated_user(tok, request)
    try:
        existing = get_playlist_for_owner(playlist_id, user_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))

    p = payload or PlaylistRegeneratePayload()
    eff_mood = p.mood if p.mood is not None else existing.get("mood")
    eff_activity = p.activity if p.activity is not None else existing.get("activity")
    eff_prog = p.energy_progression if p.energy_progression is not None else (existing.get("energy_curve") or "steady")
    eff_max_tracks = p.max_tracks if p.max_tracks is not None else max(8, len(existing.get("tracks") or []) or 12)
    eff_target_minutes = (
        p.target_minutes
        if p.target_minutes is not None
        else (int(round(existing["duration_minutes"])) if existing.get("duration_minutes") else None)
    )

    try:
        regen = generate_prompt_playlist(
            user_id=user_id,
            query=existing.get("prompt_summary") or None,
            playlist_name=existing.get("name"),
            mood=eff_mood,
            activity=eff_activity,
            energy_target=p.energy_target,
            energy_progression=eff_prog,
            genres=p.genres or (),
            language=p.language,
            familiarity_mode=p.familiarity_mode,
            target_minutes=eff_target_minutes,
            max_tracks=eff_max_tracks,
            include_extended=p.include_extended,
            save=False,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    new_tracks = list((regen.get("playlist") or {}).get("tracks") or [])
    if p.keep_custom_edits and existing.get("tracks"):
        kept = list(existing.get("tracks") or [])
        seen_ids = {
            str(t.get("track_id") or t.get("id") or "").strip().lower()
            for t in kept
            if isinstance(t, dict)
        }
        for cand in new_tracks:
            if len(kept) >= eff_max_tracks:
                break
            cid = str(cand.get("track_id") or cand.get("id") or "").strip().lower()
            if cid and cid in seen_ids:
                continue
            if cid:
                seen_ids.add(cid)
            kept.append(cand)
        final_tracks = kept
    else:
        final_tracks = new_tracks

    updated = rename_or_update_playlist(
        playlist_id,
        user_id,
        tracks=final_tracks,
        mood=eff_mood,
        activity=eff_activity,
        energy_curve=eff_prog,
        duration_minutes=eff_target_minutes if eff_target_minutes is not None else existing.get("duration_minutes"),
        is_custom_edited=bool(p.keep_custom_edits and existing.get("is_custom_edited")),
    )
    return {
        "playlist": updated,
        "flow_summary": regen.get("flow_summary") or {},
        "transition_scores": regen.get("transition_scores") or [],
        "estimated_total_seconds": regen.get("estimated_total_seconds", 0.0),
        "shortfall": regen.get("shortfall", False),
    }


@app.get("/playlist/{cluster_id}/{user_id}")
def generate_user_playlist(
    cluster_id: int,
    user_id: str,
    playlist_size: int = 20,
    target_minutes: Optional[int] = None
):
    """
    Generate personalized playlist based on user's genome.
    Returns tracks matching their archetype.
    """
    raise HTTPException(status_code=410, detail="Raw user playlist routes are disabled. Use /playlist/session/{cluster_id}.")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid session.")
    try:
        # Get user's latest snapshot to extract genome
        timeline = get_user_timeline(user_id)
        if not timeline:
            raise HTTPException(status_code=404, detail="No genome data for user")
        
        latest = timeline[0]
        genome = latest["genome"]
        
        # Get user's Spotify tracks if available
        tracks = get_user_spotify_tracks(user_id) if get_spotify_connection(user_id) else []
        
        if not tracks:
            # Fallback: use recommendations endpoint
            region = latest.get("region", "global_english")
            return get_recommendations(cluster_id, region, playlist_size)
        
        # Generate playlist using PlaylistGenerator
        result = playlist_generator.generate_regional_genome_playlist(
            user_tracks=tracks,
            genome=genome,
            cluster_id=cluster_id,
            region_key=latest.get("region", "global_english"),
            playlist_size=playlist_size,
            target_minutes=target_minutes
        )
        
        return {
            "playlist_name": result["name"],
            "description": result.get("description", ""),
            "tracks": result["tracks"],
            "size": len(result["tracks"]),
            "target_minutes": result.get("target_minutes"),
            "actual_minutes": result.get("actual_minutes"),
            "type": result.get("type", "genome_based")
        }
        
    except Exception as e:
        print(f"[error] Playlist generation: {_redact_for_log(e)}")
        # Fallback to recommendations
        return get_recommendations(cluster_id, "global_english", playlist_size)


# Synthetic tracks removed - using real Spotify API only


@app.post("/playlist/trial")
def generate_trial_playlist(payload: PlaylistTrialPayload):
    """
    Trial endpoint using REAL Spotify data.
    Requires valid Spotify API credentials.
    """
    if payload.region_key not in REGIONS:
        raise HTTPException(status_code=400, detail=f"Unknown region: {payload.region_key}")

    if payload.target_minutes:
        estimated_size = int(payload.target_minutes / 3.5)
        size = max(5, min(estimated_size, 50))
    else:
        size = max(5, min(payload.playlist_size, 30))

    if not spotify:
        return _fallback_playlist_response(payload, size, "spotify_unavailable")
    
    if not _is_production_environment():
        print("\n" + "="*60)
        print("[playlist.trial] TRIAL PLAYLIST GENERATION")
        print("="*60)
        print(f"Region: {payload.region_key}")
        print(f"Cluster: {payload.cluster_id}")
        print(f"Discovery ratio: {payload.discovery_ratio}")
        print(f"Target minutes: {payload.target_minutes}")
    
    # Use real PlaylistGenerator with real Spotify service
    from user_profile_encoder import get_user_embedding
    trial_generator = PlaylistGenerator(spotify_service=spotify)
    trial_user_embedding = get_user_embedding(
        quiz_genome=payload.genome,
        clip_genome=payload.genome,
        embedding_ranker=getattr(spotify, "embedding_ranker", None),
    )
    
    try:
        with _latency_span("recommendation_total", "playlist_trial"):
            result = trial_generator.generate_regional_genome_playlist(
                user_tracks=[],  # Generator injects curated familiar seeds for trial.
                genome=payload.genome,
                cluster_id=max(0, min(payload.cluster_id, 6)),
                region_key=payload.region_key,
                playlist_size=size,
                discovery_ratio=payload.discovery_ratio,
                target_minutes=payload.target_minutes,
                mood=payload.mood,
                user_embedding=trial_user_embedding,
                exploration_ratio=payload.exploration_factor,
                include_explanations=payload.include_explanations,
                session_type=payload.session_type,
            )
        
        if not _is_production_environment():
            print(f"[playlist.ok] Generated {len(result['tracks'])} tracks")
            for i, track in enumerate(result['tracks'][:3], 1):
                print(f"  {i}. {track['name']} - {track['artist']}")

        # ── Debug envelope (env-gated, never user-facing) ─────────────────────
        if _MODELS_AVAILABLE:
            try:
                from flow_evaluation import is_flow_debug_enabled
                if is_flow_debug_enabled():
                    raw_flow = result.get("flow_report")
                    debug_envelope = DebugPlayloadEnvelope(
                        recommendation_trace=RecommendationTrace.from_playlist(result),
                        flow_report=FlowEvaluationReport.from_raw(raw_flow) if raw_flow else None,
                    )
                    print(f"[debug.envelope] trace_tracks={len(debug_envelope.recommendation_trace.track_traces if debug_envelope.recommendation_trace else [])}")
            except Exception as _dbg_err:
                print(f"[debug.envelope.warn] {_dbg_err}")

        # ── Serialization boundary: project to response schema ────────────────
        if _MODELS_AVAILABLE:
            playlist_resp = PlaylistResponse.from_playlist(
                result, include_explanations=payload.include_explanations
            )
            return playlist_resp.to_dict()
        return result
        
    except Exception as e:
        print(f"[error] Trial playlist generation failed: {_redact_for_log(e)}")
        import traceback
        traceback.print_exc()
        return _fallback_playlist_response(payload, size, "spotify_error")
@app.get("/auth/login")
def auth_login(
    request: Request,
    session_token: Optional[str] = None,
    return_to: Optional[str] = None,
    format: Optional[str] = None,
):
    """
    Initiate Spotify OAuth authentication.
    Supports unauthenticated logins (creating/fetching users) as well as
    linking to an existing session.
    """
    with _latency_span("auth_api", "auth_login"):
        if not spotify_oauth or not spotify_oauth.configured():
            raise HTTPException(status_code=503, detail="Spotify OAuth is not configured.")
        resolved_token = _extract_session_token(session_token, request)
        state = spotify_oauth.make_state(session_token=resolved_token, return_to=return_to)
        url = spotify_oauth.authorization_url(state)
        if format == "json":
            return {"url": url, "state": state}
        return RedirectResponse(url)


@app.get("/auth/callback")
def auth_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    format: Optional[str] = None,
):
    """
    Handle Spotify OAuth callback.
    Provisions or finds user in Supabase PostgreSQL via get_or_create_user_from_spotify(),
    stores encrypted connection tokens, issues a signed session token, and redirects
    to frontend.
    """
    with _latency_span("auth_api", "auth_callback"):
        state_payload = spotify_oauth.parse_state(state or "")
        return_to = (state_payload or {}).get("return_to")
        if error:
            return _redirect_with_spotify_status(return_to, "error", error)
        if not state_payload:
            raise HTTPException(status_code=400, detail="Invalid Spotify OAuth state.")
        if not code:
            return _redirect_with_spotify_status(return_to, "error", "missing_code")

        user_id: Optional[str] = None
        try:
            token_data = spotify_oauth.exchange_code(code, state)
            current_user = spotify_oauth.get_current_user(token_data["access_token"])

            # 1. Check if an existing session token was provided in state
            user_id = resolve_session_token(state_payload.get("session_token"))
            if not user_id:
                # 2. Provision or fetch existing user from Spotify record in Supabase PostgreSQL
                user = get_or_create_user_from_spotify(
                    spotify_user_id=current_user["id"],
                    display_name=current_user.get("display_name"),
                    email=current_user.get("email"),
                )
                user_id = user["id"]

            existing_connection = get_spotify_connection(user_id)
            refresh_token = token_data.get("refresh_token") or (existing_connection or {}).get("refresh_token")
            if not refresh_token:
                print(f"[auth.callback.missing_refresh_token] user_id={user_id}")
                return _redirect_with_spotify_status(return_to, "error", "missing_refresh_token")

            save_spotify_connection(
                user_id=user_id,
                spotify_user_id=current_user["id"],
                access_token=token_data["access_token"],
                refresh_token=refresh_token,
                expires_in=int(token_data.get("expires_in") or 3600),
            )
            try:
                _load_spotify_taste_profile(user_id)
            except Exception as profile_error:
                print(f"[auth.callback.profile_warning] user_id={user_id} error={_redact_for_log(profile_error)}")

            session_token = make_session_token(user_id)
            return _redirect_with_spotify_status(return_to, "connected", session_token=session_token)
        except SpotifyAccountConflictError:
            print(f"[auth.callback.already_linked] user_id={user_id or 'unknown'}")
            if format == "json":
                return JSONResponse(
                    status_code=409,
                    content={
                        "detail": "This Spotify account is already linked to another SonicDNA user.",
                        "spotify_error": "already_linked",
                    },
                )
            return _redirect_with_spotify_status(return_to, "error", "already_linked")
        except Exception as e:
            print(f"[auth.callback.failed] error={_redact_for_log(e)}")
            return _redirect_with_spotify_status(return_to, "error", "connection_failed")


@app.get("/callback")
def legacy_spotify_callback(code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None):
    return auth_callback(code=code, state=state, error=error)


@app.get("/api/debug/verify-genome")
@app.post("/api/debug/verify-genome")
def api_verify_genome(request: Request):
    """
    Run end-to-end database genome persistence diagnostics.
    Tests mock user insert, sanitizer cleansing, and in-place profile updates without duplication.
    """
    _require_admin_token(request)
    with _latency_span("debug_api", "verify_genome"):
        result = run_genome_verification()
        status_code = 200 if result.get("status") == "passed" else 500
        return JSONResponse(status_code=status_code, content=result)


@app.post("/api/email/trigger-reminders")
def api_trigger_email_reminders(request: Request, min_days: int = 7, force: bool = False):
    """
    Trigger scheduled Taste Genome recalibration reminder emails.
    """
    _require_admin_token(request)
    with _latency_span("email_api", "trigger_reminders"):
        result = trigger_recalibration_reminders(min_days_since_calibration=min_days, force=force)
        return result


@app.post("/recommendations/playlist")
def create_playlist(payload: PlaylistRequest, request: Request):
    user_id = _require_authenticated_user(
        payload.session_token,
        request,
        expected_user_id=payload.user_id,
    )
    conn = get_spotify_connection(user_id)
    if not conn or not conn.get("access_token"):
        return {"success": False, "export": True, "error": "No Spotify token"}
    if str(conn.get("spotify_user_id") or "").startswith("demo:"):
        return {
            "success": False,
            "demo_mode": True,
            "error": "Spotify export requires a live Spotify OAuth connection (Demo Mode is active).",
        }

    # Refresh token if expired using shared helper
    token = _ensure_spotify_access_token(user_id)
    if not token:
        raise HTTPException(
            status_code=401,
            detail="Spotify connection needs re-authentication.",
        )
    user_spotify_id = conn["spotify_user_id"]

    try:
        # 1. Create playlist
        res = spotify_oauth._post(
            token,
            f"users/{user_spotify_id}/playlists",
            json_data={"name": payload.name, "public": False, "description": "Generated by SonicDNA"},
        )
        if "id" in res:
            playlist_id = res["id"]
            playlist_url = res["external_urls"]["spotify"]

            # 2. Add tracks if provided
            if payload.track_uris:
                spotify_oauth._post(
                    token,
                    f"playlists/{playlist_id}/tracks",
                    json_data={"uris": payload.track_uris},
                )

            return {"success": True, "playlist_id": playlist_id, "playlist_url": playlist_url}
        return {"success": False, "error": "Failed to create playlist"}
    except Exception as e:
        print(f"[playlist] Error: {_redact_for_log(e)}")
        raise HTTPException(status_code=500, detail=_production_safe_detail("Failed to create playlist", e))


# ════════════════════════════════════════════
# M6 ADAPTIVE ASSESSMENT, PROFILE v2 & FEEDBACK ROUTES
# ════════════════════════════════════════════

class AssessmentStartPayload(BaseModel):
    session_token: Optional[str] = None
    user_id: Optional[str] = None
    region: str = "global_english"
    mode: str = "standard"
    min_comparisons: int = 8
    max_comparisons: int = 30
    audio_source: Optional[str] = "real_music"
    seed_artists: Optional[List[str]] = None
    preferred_languages: Optional[List[str]] = None
    preferred_regions: Optional[List[str]] = None
    mood_focus: Optional[str] = None


class PlaybackResolvePayload(BaseModel):
    session_token: Optional[str] = None
    track_id: Optional[str] = None
    track: Optional[Dict[str, Any]] = None
    verify_disk_assets: Optional[bool] = True


class PlaybackErrorReportPayload(BaseModel):
    session_token: Optional[str] = None
    track_id: str
    reason: str = "playback_stream_error"
    error_code: Optional[int] = None
    provider: Optional[str] = None
    title: Optional[str] = None
    artist: Optional[str] = None
    video_id: Optional[str] = None


class PlaybackRecoverPayload(BaseModel):
    session_token: Optional[str] = None
    track_id: str
    new_playback_url: Optional[str] = None
    new_availability_state: Optional[str] = None
    error_code: Optional[int] = None
    provider: Optional[str] = None
    title: Optional[str] = None
    artist: Optional[str] = None
    video_id: Optional[str] = None
    failed_video_ids: Optional[List[str]] = None
    language: Optional[str] = None


_playback_recovery_lock = threading.Lock()
_playback_recovery_in_flight: set[str] = set()


class AssessmentComparePayload(BaseModel):
    session_token: Optional[str] = None
    assessment_id: str
    clip_a_id: str
    clip_b_id: str
    response: str
    is_replay: bool = False
    response_time_ms: Optional[int] = None
    interaction_id: Optional[str] = None


class AssessmentAnswerPayload(BaseModel):
    session_token: Optional[str] = None
    assessment_id: str
    question_id: str
    option_id: Optional[str] = None
    free_text: Optional[str] = None
    is_replay: bool = False
    interaction_id: Optional[str] = None


class AssessmentBackPayload(BaseModel):
    session_token: Optional[str] = None
    assessment_id: str


class AssessmentCompletePayload(BaseModel):
    session_token: Optional[str] = None
    assessment_id: str
    force_complete: bool = False
    region: str = "global_english"


class ProfileCorrectPayload(BaseModel):
    session_token: Optional[str] = None
    dimension: str
    corrected_value: float = Field(..., ge=0.0, le=1.0)
    reason: Optional[str] = None


class ProfileResetPayload(BaseModel):
    session_token: Optional[str] = None
    region: Optional[str] = None


class FeedbackSignalPayload(BaseModel):
    session_token: Optional[str] = None
    track_id: str
    track_name: str = ""
    artist_name: str = ""
    signal_kind: str
    context_tag: Optional[str] = None
    track_features: Optional[Dict[str, Any]] = None


def serialize_assessment_state(state: AssessmentState) -> str:
    """Serialize AssessmentState cleanly into JSON preserving all nested models and history_stack."""
    return json.dumps(state.model_dump(mode="json"))


def deserialize_assessment_state(raw_state: Any) -> AssessmentState:
    """Reconstruct AssessmentState with DimensionEstimate, ContradictionRecord, and AssessmentConfig models."""
    if isinstance(raw_state, AssessmentState):
        return raw_state
    data = json.loads(raw_state) if isinstance(raw_state, str) else dict(raw_state or {})
    if isinstance(data.get("dimensions"), dict):
        data["dimensions"] = {
            k: (v if isinstance(v, DimensionEstimate) else DimensionEstimate(**v))
            for k, v in data["dimensions"].items()
        }
    if isinstance(data.get("contradictions"), list):
        data["contradictions"] = [
            c if isinstance(c, ContradictionRecord) else ContradictionRecord(**c)
            for c in data["contradictions"]
        ]
    if isinstance(data.get("config"), dict):
        data["config"] = AssessmentConfig(**data["config"])
    return AssessmentState.model_validate(data)


def _serialize_pair(pair_sel: PairSelection) -> dict:
    return {
        "clip_a": pair_sel.clip_a.model_dump(mode="json"),
        "clip_b": pair_sel.clip_b.model_dump(mode="json"),
        "selection_reason": pair_sel.selection_reason,
        "target_dimensions": list(pair_sel.target_dimensions),
    }


def _serialize_question(q: AdaptiveQuestion, state: AssessmentState) -> dict:
    q_dict = q.model_dump(mode="json")
    rephrased_prompt = q.prompt
    hint = None
    if gemini_adapter is not None:
        try:
            valid_dims = [d for d in q.target_dimensions if d in DIMENSION_NAMES] or ["energy"]
            rephrased = gemini_adapter.rephrase_question(
                base_question=q.prompt,
                target_dimensions=valid_dims,
                listener_context={"comparisons_completed": state.comparisons_completed},
            )
            rephrased_prompt = rephrased.question
            hint = rephrased.hint
        except Exception as exc:
            print(f"[assessment.rephrase.fallback] {_redact_for_log(exc)}")
    q_dict["rephrased_prompt"] = rephrased_prompt
    if hint:
        q_dict["hint"] = hint
    return q_dict


def _serialize_dimensions(state: AssessmentState) -> dict:
    return {dim: state.dimensions[dim].model_dump(mode="json") for dim in DIMENSION_NAMES}


def _build_assessment_progress(state: AssessmentState, user_finished: bool = False) -> dict:
    stopping = evaluate_stopping(state, user_finished=user_finished)
    prog = stopping.model_dump(mode="json")
    prog["questions_answered"] = len(state.asked_question_ids)
    prog["skipped_count"] = state.skipped_count
    prog["replay_count"] = state.replay_count
    prog["min_comparisons"] = state.config.min_comparisons
    prog["max_comparisons"] = state.config.max_comparisons
    return prog


def _load_owned_assessment(assessment_id: str, user_id: str, *, allow_completed: bool = False) -> dict:
    row = get_assessment_session(assessment_id)
    if not row:
        raise HTTPException(status_code=404, detail="Assessment session not found.")
    if str(row["user_id"]) != str(user_id):
        raise HTTPException(status_code=403, detail="Assessment session belongs to another user.")
    if not allow_completed and row.get("status") == "completed":
        raise HTTPException(status_code=409, detail="Assessment session is already completed.")
    return row


def _resolve_clip_from_catalog(clip_id: str, catalog: List[AudioClip]) -> Optional[AudioClip]:
    for c in catalog:
        if c.clip_id == clip_id or c.asset_id == clip_id:
            return c
    return None


def _generate_dna_explanation(profile_v2: SonicDNAProfileV2, region: str) -> SonicDnaExplanationResponse:
    primary_arch = dict(profile_v2.primary_archetype or {})
    secondary_arch = dict(profile_v2.secondary_archetype or {})
    dim_values = {dim: round(profile_v2.dimensions[dim].value, 4) for dim in DIMENSION_NAMES}
    summary_payload = {
        "archetype": primary_arch.get("archetype_name") or "Sonic Explorer",
        "shadow_archetype": secondary_arch.get("archetype_name") or "Balanced Listener",
        "dimensions": dim_values,
        "dominant_characteristics": profile_v2.dominant_characteristics,
        "secondary_preferences": profile_v2.secondary_preferences,
        "genre_affinities": profile_v2.genre_affinities,
        "region": region,
    }
    return gemini_adapter.explain_sonic_dna(summary_payload)


def _sync_legacy_snapshot_from_v2(user_id: str, profile_v2: SonicDNAProfileV2, region: str) -> str:
    genome_7d = profile_to_legacy_7d_genome(profile_v2)
    primary_arch = dict(profile_v2.primary_archetype or {})
    secondary_arch = dict(profile_v2.secondary_archetype or {})
    primary_id = primary_arch.get("archetype_id")
    if primary_id is None:
        primary_id = 0
    primary_id = int(primary_id)
    primary_name = primary_arch.get("archetype_name") or ARCHETYPES.get(primary_id, {}).get("name", "")
    secondary_name = secondary_arch.get("archetype_name") or "Balanced Listener"
    primary_pct = round(float(primary_arch.get("weight", 0.5) or 0.5) * 100.0, 1)
    secondary_pct = round(float(secondary_arch.get("weight", 0.2) or 0.2) * 100.0, 1)

    snapshot_payload = {
        "source": "adaptive_assessment_v2",
        "cluster_id": primary_id,
        "archetype": {
            "id": primary_id,
            "cluster_id": primary_id,
            "name": primary_name,
        },
        "archetype_name": primary_name,
        "genome_features": genome_7d,
        "dual_identity": {
            "primary_pct": primary_pct,
            "secondary_pct": secondary_pct,
            "secondary_archetype": {"name": secondary_name},
        },
    }
    return save_genome_snapshot(user_id, snapshot_payload, region=region or "global_english")


def _build_unified_profile_response(
    profile_v2: SonicDNAProfileV2,
    *,
    profile_version_id: str,
    version_number: int,
    region: str,
    assessment_id: Optional[str] = None,
    source: str = "adaptive_assessment",
    dna_explanation: Optional[SonicDnaExplanationResponse] = None,
    stopping: Optional[Any] = None,
) -> dict:
    p_dict = profile_v2.model_dump(mode="json")
    primary_arch = dict(profile_v2.primary_archetype or {})
    secondary_arch = dict(profile_v2.secondary_archetype or {})

    primary_id = primary_arch.get("archetype_id")
    if primary_id is None:
        primary_id = 0
    primary_id = int(primary_id)

    arch_meta = ARCHETYPES.get(primary_id, {})
    primary_name = primary_arch.get("archetype_name") or arch_meta.get("name", "Sonic Explorer")
    secondary_name = secondary_arch.get("archetype_name") or "Balanced Listener"
    primary_pct = round(float(primary_arch.get("weight", 0.5) or 0.5) * 100.0, 1)
    secondary_pct = round(float(secondary_arch.get("weight", 0.2) or 0.2) * 100.0, 1)

    explanation = dna_explanation or _generate_dna_explanation(profile_v2, region)
    genome_7d = profile_to_legacy_7d_genome(profile_v2)

    archetype_obj = {
        "id": primary_id,
        "cluster_id": primary_id,
        "name": primary_name,
        "emoji": primary_arch.get("emoji") or arch_meta.get("emoji", ""),
        "color": primary_arch.get("color") or arch_meta.get("color", ""),
        "tagline": primary_arch.get("tagline") or arch_meta.get("tagline", ""),
        "description": primary_arch.get("description") or arch_meta.get("description", ""),
        "traits": primary_arch.get("traits") or arch_meta.get("traits", []),
        "frontier": primary_arch.get("frontier") or arch_meta.get("frontier", ""),
        "frontier_reason": primary_arch.get("frontier_reason") or arch_meta.get("frontier_reason", ""),
    }

    reading = {
        "primary": primary_arch.get("description") or explanation.summary,
        "shadow": f"{secondary_name}: {secondary_arch.get('tagline') or explanation.listening_style}",
        "quote": primary_arch.get("tagline") or explanation.summary,
    }

    dna_narrative = {
        "summary": explanation.summary,
        "dimension_highlights": list(explanation.dimension_highlights),
        "listening_style": explanation.listening_style,
        "grounded_traits": list(explanation.grounded_traits),
    }

    response = {
        **p_dict,
        "cluster_id": primary_id,
        "archetype_id": primary_id,
        "archetype": archetype_obj,
        "archetype_name": primary_name,
        "primary_archetype": primary_arch,
        "secondary_archetype": secondary_arch,
        "archetype_blend": p_dict.get("archetype_blend", []),
        "primary_pct": primary_pct,
        "secondary_pct": secondary_pct,
        "genome_7d": genome_7d,
        "genome_features": genome_7d,
        "profile_version_id": profile_version_id,
        "version_number": version_number,
        "source": source,
        "region": region,
        "assessment_id": assessment_id,
        "reading": reading,
        "dna_narrative": dna_narrative,
    }
    if stopping is not None:
        response["stopping"] = stopping.model_dump(mode="json") if hasattr(stopping, "model_dump") else stopping
    return response


@app.get("/catalog/real")
def get_real_music_catalog(
    availability_state: Optional[str] = None,
    genre: Optional[str] = None,
    source_id: Optional[str] = None,
    search: Optional[str] = None,
    include_extended: bool = True,
    limit: int = Query(50, ge=1, le=200),
):
    """Return verified real licensed catalog tracks strictly from real_catalog.py."""
    loaded = load_real_catalog(include_invalid=False, include_extended=include_extended)
    tracks = list(loaded.get("tracks") or [])

    if availability_state:
        target_state = availability_state.strip().lower()
        tracks = [t for t in tracks if str(t.get("availability_state") or "").strip().lower() == target_state]
    if genre:
        target_genre = genre.strip().lower()
        tracks = [
            t
            for t in tracks
            if target_genre in str(t.get("genre") or "").lower()
            or target_genre in str(t.get("subgenre") or "").lower()
        ]
    if source_id:
        target_src = source_id.strip().lower()
        tracks = [t for t in tracks if str(t.get("source_id") or "").strip().lower() == target_src]
    if search and search.strip():
        q = search.strip().lower()
        tracks = [
            t
            for t in tracks
            if q in str(t.get("track_name") or "").lower()
            or q in str(t.get("artist_name") or "").lower()
            or q in str(t.get("genre") or "").lower()
            or q in str(t.get("subgenre") or "").lower()
            or q in str(t.get("album") or "").lower()
        ]

    sliced = tracks[:limit]
    if not loaded.get("exists"):
        empty_reason = "real_music_catalog_not_built"
    elif not sliced:
        empty_reason = "no_matching_tracks"
    else:
        empty_reason = None

    return {
        "catalog_version": loaded.get("schema_version", "1.0.0"),
        "include_extended": include_extended,
        "total_tracks": len(sliced),
        "total_matching": len(tracks),
        "stats": loaded.get("stats") or get_real_catalog_stats(include_extended=include_extended),
        "tracks": sliced,
        "empty_reason": empty_reason,
    }


def _enrich_resolution_response(resolution: Any, record: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    res_dict = resolution.to_dict()
    is_quarantined = res_dict.get("availability_state") == "quarantined"
    rec = record or {}
    artwork_meta = _resolve_track_artwork_meta(rec) if rec else {"artwork_url": None, "artwork_source": None, "artwork_verified": False}
    res_dict["license_url"] = None if is_quarantined else rec.get("license_url")
    res_dict["source_url"] = None if is_quarantined else rec.get("source_url")
    res_dict["playability_status"] = _resolve_playability_status(
        {**rec, "availability_state": res_dict.get("availability_state")},
        is_verified_real=bool(res_dict.get("playable")),
    )
    res_dict["artwork_url"] = None if is_quarantined else artwork_meta["artwork_url"]
    res_dict["artwork_source"] = None if is_quarantined else artwork_meta["artwork_source"]
    res_dict["artwork_verified"] = False if is_quarantined else artwork_meta["artwork_verified"]
    if is_quarantined:
        res_dict["embed_url"] = None
        res_dict["external_url"] = None
    return {
        "resolution": res_dict,
        **res_dict,
    }


@app.post("/playback/resolve")
def resolve_playback(payload: PlaybackResolvePayload, request: Request):
    """
    Resolve a track or track_id through PlaybackService with disk asset verification
    strictly enforced (`verify_disk_assets=True` cannot be bypassed by caller payload).
    """
    token = _extract_session_token(payload.session_token, request)
    caller_user_id = resolve_session_token(token) if token else None

    tid = str(payload.track_id or "").strip()
    if payload.track is not None:
        rec = dict(payload.track)
        if tid and not rec.get("track_id") and not rec.get("asset_id"):
            rec["track_id"] = tid
        resolution = playback_service.resolve_track(rec, user_id=caller_user_id)
        return _enrich_resolution_response(resolution, rec)

    if not tid or not playback_service.has_record(tid):
        raise HTTPException(status_code=404, detail="Track not found in verified playback catalog.")

    rec = playback_service.get_record(tid) or {}
    resolution = playback_service.resolve_by_id(tid, user_id=caller_user_id)
    return _enrich_resolution_response(resolution, rec)


@app.post("/playback/report-error")
def report_playback_error(payload: PlaybackErrorReportPayload, request: Request):
    """
    Record a transient playback error for a catalog track (authenticated users only).
    Normal users record a per-user error so they cannot DoS/poison the global catalog
    for other listeners; only admins (or confirmed missing disk files) mark globally.
    Also normalizes YouTube IFrame error codes (2, 5, 100, 101, 150) safely.
    """
    user_id = _require_authenticated_user(payload.session_token, request)
    tid = str(payload.track_id or "").strip()
    yt_meta = _YOUTUBE_ERROR_CODE_MAP.get(payload.error_code) if payload.error_code is not None else None
    is_external_yt = (
        yt_meta is not None
        or str(payload.provider or "").strip().lower() in {"youtube", "ytmusic", "youtube_embed"}
        or bool(payload.video_id)
    )
    if not tid or not playback_service.has_record(tid):
        if is_external_yt:
            status_val = yt_meta["playability_status"] if yt_meta else "provider_error"
            failure_reason = yt_meta["failure_reason"] if yt_meta else (payload.reason or "youtube_playback_error")
            message = yt_meta["message"] if yt_meta else "Embedded YouTube playback failed."
            recoverable = bool(yt_meta["recoverable"]) if yt_meta else False
            return {
                "ok": True,
                "track_id": tid,
                "playable": False,
                "playability_status": status_val,
                "error_code": payload.error_code,
                "failure_reason": failure_reason,
                "error_reason": failure_reason,
                "message": message,
                "recoverable": recoverable,
                "recovered": False,
                "replacement_candidate": None,
                "external_url": _build_safe_ytmusic_url(
                    track_id=tid,
                    title=payload.title or "",
                    artist=payload.artist or "",
                    video_id=payload.video_id,
                ),
            }
        raise HTTPException(status_code=404, detail="Track not found in verified playback catalog.")

    rec = playback_service.get_record(tid) or {}
    disk_check = playback_service.resolve_by_id(tid)
    token = _extract_session_token(payload.session_token, request)
    is_admin = _is_valid_admin_request(request, session_token=token)
    missing_on_disk = (
        not disk_check.playable
        and str(disk_check.error_reason or "").startswith("audio_file_missing:")
    )

    if is_admin or missing_on_disk:
        resolution = playback_service.report_playback_error(tid, reason=payload.reason)
    else:
        resolution = playback_service.report_playback_error(
            tid,
            reason=payload.reason,
            user_id=user_id,
        )
    out = _enrich_resolution_response(resolution, rec)
    out["ok"] = True
    out["error_code"] = payload.error_code
    out["playability_status"] = (
        yt_meta["playability_status"]
        if yt_meta
        else _resolve_playability_status(
            {**rec, "availability_state": out.get("availability_state")},
            is_verified_real=bool(out.get("playable")),
        )
    )
    out["failure_reason"] = yt_meta["failure_reason"] if yt_meta else (out.get("error_reason") or payload.reason)
    if yt_meta:
        out["message"] = yt_meta["message"]
        out["recoverable"] = bool(yt_meta["recoverable"])
    if not out.get("external_url") and is_external_yt:
        out["external_url"] = _build_safe_ytmusic_url(
            track_id=tid,
            title=payload.title or str(rec.get("title") or ""),
            artist=payload.artist or str(rec.get("artist") or ""),
            video_id=payload.video_id or _extract_youtube_video_id(rec),
        )
    return out


@app.post("/playback/recover")
def recover_playback(payload: PlaybackRecoverPayload, request: Request):
    """
    Recover a catalog track from transient playback error (authenticated users only).
    Normal users can only clear their own per-user error and re-verify the existing server
    asset. Updating `new_playback_url` or setting a custom `new_availability_state`
    requires admin authorization via `X-Admin-Token`.
    For YouTube IFrame errors (2, 5, 100, 101, 150), returns structured non-fabricated
    status, failure reason, optional replacement_candidate (only when recovered=True),
    and safe external YouTube Music handoff link.
    """
    user_id = _require_authenticated_user(payload.session_token, request)
    tid = str(payload.track_id or "").strip()
    yt_meta = _YOUTUBE_ERROR_CODE_MAP.get(payload.error_code) if payload.error_code is not None else None
    is_external_yt = (
        yt_meta is not None
        or str(payload.provider or "").strip().lower() in {"youtube", "ytmusic", "youtube_embed"}
        or bool(payload.video_id)
    )
    if not tid or not playback_service.has_record(tid):
        if is_external_yt:
            import playback_service as _ps_mod

            status_val, classified_reason = _ps_mod.classify_youtube_error(payload.error_code)
            if payload.error_code is None and not yt_meta:
                status_val = "unavailable"
                classified_reason = "external_stream_unavailable"
            fallback_url = _build_safe_ytmusic_url(
                track_id=tid,
                title=payload.title or "",
                artist=payload.artist or "",
                video_id=payload.video_id,
            )
            message = yt_meta["message"] if yt_meta else "No verified in-app replacement stream is available."
            inflight_key = f"{user_id}:{tid}:{payload.video_id or ''}"
            with _playback_recovery_lock:
                already_in_flight = inflight_key in _playback_recovery_in_flight
                if not already_in_flight:
                    _playback_recovery_in_flight.add(inflight_key)
            if already_in_flight:
                return {
                    "ok": True,
                    "track_id": tid,
                    "playable": False,
                    "recovered": False,
                    "recovery_in_progress": True,
                    "replacement_candidate": None,
                    "playability_status": "verification_pending",
                    "error_code": payload.error_code,
                    "failure_reason": "recovery_already_in_progress",
                    "error_reason": "recovery_already_in_progress",
                    "message": "Playback recovery is already in progress for this track.",
                    "external_url": fallback_url,
                }
            try:
                rec_result: Dict[str, Any] = {}
                clean_title = str(payload.title or "").strip()
                clean_artist = str(payload.artist or "").strip()
                if clean_title:
                    track_input: Dict[str, Any] = {
                        "track_id": tid,
                        "track_name": clean_title,
                        "title": clean_title,
                        "artist_name": clean_artist,
                        "artist": clean_artist,
                        "video_id": payload.video_id or "",
                        "provider": payload.provider or "youtube_embed",
                        "language": payload.language or "",
                    }
                    failed_ids = [str(v).strip() for v in (payload.failed_video_ids or ()) if str(v).strip()]
                    if payload.video_id and str(payload.video_id).strip() not in failed_ids:
                        failed_ids.append(str(payload.video_id).strip())
                    rec_result = _ps_mod.recover_playback_track(
                        track_input,
                        error_code=payload.error_code,
                        failure_reason=classified_reason,
                        failed_video_ids=failed_ids,
                        max_attempts=2,
                    )
                if rec_result.get("recovered") and isinstance(rec_result.get("candidate"), dict):
                    raw_cand = dict(rec_result["candidate"])
                    norm_cand = _normalize_user_recommendation_track(raw_cand, 0)
                    cand_vid = _extract_youtube_video_id(raw_cand)
                    if cand_vid and not norm_cand.get("video_id"):
                        norm_cand["video_id"] = cand_vid
                    return {
                        "ok": True,
                        "track_id": tid,
                        "playable": True,
                        "recovered": True,
                        "replacement_candidate": norm_cand,
                        "playability_status": str(rec_result.get("playability_status") or "playable"),
                        "error_code": payload.error_code,
                        "failure_reason": str(rec_result.get("failure_reason") or classified_reason),
                        "error_reason": None,
                        "attempts": int(rec_result.get("attempts") or 1),
                        "message": "Found a verified matching stream for this track.",
                        "external_url": rec_result.get("fallback_external_url") or fallback_url,
                    }
                eff_status = (
                    status_val
                    if payload.error_code in (2, 5, 100, 101, 150)
                    else str(rec_result.get("playability_status") or status_val)
                )
                return {
                    "ok": True,
                    "track_id": tid,
                    "playable": False,
                    "recovered": False,
                    "replacement_candidate": None,
                    "playability_status": eff_status,
                    "error_code": payload.error_code,
                    "failure_reason": str(rec_result.get("failure_reason") or classified_reason),
                    "error_reason": str(rec_result.get("failure_reason") or classified_reason),
                    "attempts": int(rec_result.get("attempts") or 0),
                    "message": message,
                    "external_url": rec_result.get("fallback_external_url") or fallback_url,
                }
            except Exception:
                return {
                    "ok": True,
                    "track_id": tid,
                    "playable": False,
                    "recovered": False,
                    "replacement_candidate": None,
                    "playability_status": "provider_error",
                    "error_code": payload.error_code,
                    "failure_reason": "recovery_service_error",
                    "error_reason": "recovery_service_error",
                    "message": "Playback recovery could not reach the music provider. Try again or open on YouTube Music.",
                    "external_url": fallback_url,
                }
            finally:
                with _playback_recovery_lock:
                    _playback_recovery_in_flight.discard(inflight_key)
        raise HTTPException(status_code=404, detail="Track not found in verified playback catalog.")

    existing_rec = playback_service.get_record(tid) or {}
    if yt_meta is not None and not yt_meta.get("recoverable", False):
        return {
            "ok": True,
            "track_id": tid,
            "playable": False,
            "recovered": False,
            "replacement_candidate": None,
            "playability_status": yt_meta["playability_status"],
            "error_code": payload.error_code,
            "failure_reason": yt_meta["failure_reason"],
            "error_reason": yt_meta["failure_reason"],
            "message": yt_meta["message"],
            "external_url": _build_safe_ytmusic_url(
                track_id=tid,
                title=payload.title or str(existing_rec.get("title") or ""),
                artist=payload.artist or str(existing_rec.get("artist") or ""),
                video_id=payload.video_id or _extract_youtube_video_id(existing_rec),
            ),
        }

    custom_state_requested = (
        payload.new_availability_state is not None
        and str(payload.new_availability_state).strip() != "verified_playable"
    )
    is_global_mutation = (payload.new_playback_url is not None) or custom_state_requested

    if is_global_mutation:
        expected_admin = (os.getenv("SONICDNA_ADMIN_TOKEN") or "").strip()
        if not expected_admin:
            raise HTTPException(
                status_code=403,
                detail="Admin privileges required to update catalog playback URL or state.",
            )
        token = _extract_session_token(payload.session_token, request)
        provided_admin = (request.headers.get("x-admin-token") or "").strip()
        if not provided_admin:
            auth_header = request.headers.get("authorization") or ""
            if auth_header.lower().startswith("bearer "):
                cand = auth_header[7:].strip()
                if cand and cand != (token or ""):
                    provided_admin = cand
        if not provided_admin:
            raise HTTPException(
                status_code=403,
                detail="Admin privileges (X-Admin-Token) required to update catalog playback URL or state.",
            )
        _require_admin_token(request)

        try:
            resolution = playback_service.recover_track(
                tid,
                new_playback_url=payload.new_playback_url,
                new_availability_state=payload.new_availability_state,
                user_id=None,
            )
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        updated_rec = playback_service.get_record(tid) or existing_rec
        out = _enrich_resolution_response(resolution, updated_rec)
        out["ok"] = True
        out["recovered"] = bool(out.get("playable"))
        out["replacement_candidate"] = None
        out["playability_status"] = _resolve_playability_status(
            {**updated_rec, "availability_state": out.get("availability_state")},
            is_verified_real=bool(out.get("playable")),
        )
        out["failure_reason"] = None if out["recovered"] else (out.get("error_reason") or "recovery_unavailable")
        return out

    token = _extract_session_token(payload.session_token, request)
    if _is_valid_admin_request(request, session_token=token) and payload.new_availability_state in (None, "verified_playable"):
        playback_service.recover_track(
            tid,
            new_availability_state=payload.new_availability_state,
            user_id=None,
        )
    resolution = playback_service.recover_track(tid, user_id=user_id)
    updated_rec = playback_service.get_record(tid) or existing_rec
    out = _enrich_resolution_response(resolution, updated_rec)
    out["ok"] = True
    out["recovered"] = bool(out.get("playable"))
    out["replacement_candidate"] = None
    out["playability_status"] = _resolve_playability_status(
        {**updated_rec, "availability_state": out.get("availability_state")},
        is_verified_real=bool(out.get("playable")),
    )
    out["failure_reason"] = None if out["recovered"] else (out.get("error_reason") or "recovery_unavailable")
    return out


@app.get("/assessment/audio-catalog")
def get_assessment_audio_catalog(
    request: Request,
    session_token: Optional[str] = None,
    audio_source: str = "synthetic_controlled",
):
    """Return the assessment audio catalog metadata for the requested audio_source."""
    _require_authenticated_user(session_token, request)
    if audio_source == "real_music":
        real_path = DATA_DIR / "real_assessment_catalog.json"
        if not real_path.exists():
            raise HTTPException(status_code=404, detail="Real assessment audio catalog not built.")
        catalog = json.loads(real_path.read_text(encoding="utf-8"))
        clips = catalog.get("clips", [])
        return {
            **catalog,
            "audio_source": "real_music",
            "clips": clips,
            "count": len(clips),
            "schema_version": catalog.get("schema_version", "1.0.0"),
        }

    catalog = load_audio_catalog()
    clips = catalog.get("clips", [])
    return {
        **catalog,
        "audio_source": "synthetic_controlled",
        "clips": clips,
        "count": len(clips),
        "schema_version": catalog.get("schema_version", "1.0.0"),
    }


@app.post("/assessment/start")
def assessment_start(payload: AssessmentStartPayload, request: Request):
    """Start a new adaptive pairwise assessment session."""
    user_id = _require_authenticated_user(
        payload.session_token,
        request,
        expected_user_id=(payload.user_id or None),
    )
    requested_source = (
        "real_music"
        if payload.audio_source is None
        else str(payload.audio_source).strip()
    )
    if requested_source not in ("real_music", "synthetic_controlled"):
        raise HTTPException(
            status_code=400,
            detail="audio_source must be 'real_music' or 'synthetic_controlled'.",
        )
    effective_source = requested_source
    if effective_source == "real_music" and not (DATA_DIR / "real_assessment_catalog.json").exists():
        effective_source = "synthetic_controlled"

    min_c = max(1, min(int(payload.min_comparisons or 8), 30))
    max_c = max(min_c, min(int(payload.max_comparisons or 30), 60))
    assessment_id = str(uuid.uuid4())
    config = AssessmentConfig(min_comparisons=min_c, max_comparisons=max_c)
    state = create_assessment_state(
        session_id=assessment_id,
        config=config,
        audio_source=effective_source,
        seed_artists=payload.seed_artists,
        preferred_languages=payload.preferred_languages,
        preferred_regions=payload.preferred_regions,
        mood_focus=payload.mood_focus,
    )

    catalog = aa_load_assessment_catalog(audio_source=state.audio_source)
    pair_sel = select_next_pair(state, catalog)
    create_assessment_session(
        user_id=user_id,
        state_json=serialize_assessment_state(state),
        region=payload.region or "global_english",
        mode=payload.mode or "standard",
        assessment_id=assessment_id,
    )

    return {
        "assessment_id": assessment_id,
        "audio_source": state.audio_source,
        "next_step": "compare",
        "pair": _serialize_pair(pair_sel),
        "question": None,
        "progress": _build_assessment_progress(state),
        "dimensions": _serialize_dimensions(state),
        "contradictions": [c.model_dump(mode="json") for c in state.contradictions],
        "can_go_back": bool(state.history_stack),
        "personalized_insights": get_personalized_assessment_insights(state),
    }


@app.post("/assessment/compare")
def assessment_compare(payload: AssessmentComparePayload, request: Request):
    """Process a pairwise clip comparison response and advance the adaptive engine."""
    user_id = _require_authenticated_user(payload.session_token, request)
    session_row = _load_owned_assessment(payload.assessment_id, user_id)
    state = deserialize_assessment_state(session_row["state_json"])
    catalog = aa_load_assessment_catalog(audio_source=state.audio_source)

    try:
        result = process_comparison_response(
            state=state,
            clip_a=payload.clip_a_id,
            clip_b=payload.clip_b_id,
            response=payload.response,
            is_replay=payload.is_replay,
            response_time_ms=payload.response_time_ms,
            interaction_id=payload.interaction_id,
            catalog=catalog,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    is_replay_event = bool(result.get("is_replay"))
    log_assessment_event(
        assessment_id=payload.assessment_id,
        user_id=user_id,
        event_kind="replay" if is_replay_event else "pairwise_clip",
        item_id=f"{payload.clip_a_id}__vs__{payload.clip_b_id}",
        pair_a_id=payload.clip_a_id,
        pair_b_id=payload.clip_b_id,
        response_value=payload.response,
        is_replay=is_replay_event,
        payload=result,
    )

    stopping = evaluate_stopping(state)
    pair_out = None
    question_out = None
    if stopping.ready_to_stop:
        next_step = "ready_to_complete"
    else:
        next_q = select_next_question(state)
        has_high_contradiction = any(
            (not c.resolved) and c.severity >= 0.35
            for c in state.contradictions
        )
        contradiction_trigger = (
            next_q is not None
            and has_high_contradiction
            and next_q.category == "contradiction_probe"
        )
        periodic_trigger = (
            next_q is not None
            and bool(result.get("mutated"))
            and not bool(result.get("skipped"))
            and state.comparisons_completed > 0
            and state.comparisons_completed % 3 == 0
        )
        branch_trigger = (
            next_q is not None
            and bool(result.get("mutated"))
            and not bool(result.get("skipped"))
            and state.comparisons_completed >= 2
            and next_q.category in ("vocal_branch", "instrumental_branch", "context_probe")
            and len(state.question_history) < max(1, state.comparisons_completed // 2)
        )
        if contradiction_trigger or periodic_trigger or branch_trigger:
            next_step = "question"
            question_out = _serialize_question(next_q, state)
        else:
            next_step = "compare"
            pair_out = _serialize_pair(select_next_pair(state, catalog))

    save_assessment_session(
        payload.assessment_id,
        state_json=serialize_assessment_state(state),
        total_comparisons=state.comparisons_completed,
        total_questions=len(state.question_history),
        skipped_count=state.skipped_count,
    )

    return {
        "assessment_id": payload.assessment_id,
        "audio_source": state.audio_source,
        "next_step": next_step,
        "pair": pair_out,
        "question": question_out,
        "progress": _build_assessment_progress(state),
        "dimensions": _serialize_dimensions(state),
        "contradictions": [c.model_dump(mode="json") for c in state.contradictions],
        "can_go_back": bool(state.history_stack),
        "is_replay": is_replay_event,
    }


@app.post("/assessment/answer")
def assessment_answer(payload: AssessmentAnswerPayload, request: Request):
    """Process an adaptive follow-up question answer and select next step."""
    user_id = _require_authenticated_user(payload.session_token, request)
    session_row = _load_owned_assessment(payload.assessment_id, user_id)
    state = deserialize_assessment_state(session_row["state_json"])
    catalog = aa_load_assessment_catalog(audio_source=state.audio_source)

    try:
        result = process_question_answer(
            state=state,
            question_id=payload.question_id,
            option_id=payload.option_id,
            free_text=payload.free_text,
            is_replay=payload.is_replay,
            interaction_id=payload.interaction_id,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    is_replay_event = bool(result.get("is_replay"))
    log_assessment_event(
        assessment_id=payload.assessment_id,
        user_id=user_id,
        event_kind="replay" if is_replay_event else "adaptive_question",
        item_id=payload.question_id,
        response_value=str(payload.option_id or payload.free_text or ""),
        is_replay=is_replay_event,
        payload=result,
    )

    stopping = evaluate_stopping(state)
    pair_out = None
    question_out = None
    if stopping.ready_to_stop:
        next_step = "ready_to_complete"
    elif stopping.stop_reason == "continue_resolve_contradiction":
        next_q = select_next_question(state)
        if next_q is not None and next_q.category == "contradiction_probe":
            next_step = "question"
            question_out = _serialize_question(next_q, state)
        else:
            next_step = "compare"
            pair_out = _serialize_pair(select_next_pair(state, catalog))
    else:
        next_step = "compare"
        pair_out = _serialize_pair(select_next_pair(state, catalog))

    save_assessment_session(
        payload.assessment_id,
        state_json=serialize_assessment_state(state),
        total_comparisons=state.comparisons_completed,
        total_questions=len(state.question_history),
        skipped_count=state.skipped_count,
    )

    return {
        "assessment_id": payload.assessment_id,
        "audio_source": state.audio_source,
        "next_step": next_step,
        "pair": pair_out,
        "question": question_out,
        "progress": _build_assessment_progress(state),
        "dimensions": _serialize_dimensions(state),
        "contradictions": [c.model_dump(mode="json") for c in state.contradictions],
        "can_go_back": bool(state.history_stack),
        "is_replay": is_replay_event,
    }


@app.post("/assessment/back")
def assessment_back(payload: AssessmentBackPayload, request: Request):
    """Undo the most recent comparison or question and restore the prior prompt & answer."""
    user_id = _require_authenticated_user(payload.session_token, request)
    session_row = _load_owned_assessment(payload.assessment_id, user_id)
    state = deserialize_assessment_state(session_row["state_json"])
    catalog = aa_load_assessment_catalog(audio_source=state.audio_source)

    back_result = step_back(state, preserve_answer=True)
    preserved = back_result.get("preserved_answer")

    item_id = "none"
    resp_val = ""
    if isinstance(preserved, dict):
        if preserved.get("type") == "question":
            item_id = str(preserved.get("question_id") or "question")
            resp_val = str(preserved.get("option_id") or preserved.get("free_text") or "")
        elif preserved.get("type") == "comparison":
            item_id = f"{preserved.get('clip_a_id', '')}__vs__{preserved.get('clip_b_id', '')}"
            resp_val = str(preserved.get("response") or "")

    log_assessment_event(
        assessment_id=payload.assessment_id,
        user_id=user_id,
        event_kind="step_back",
        item_id=item_id,
        pair_a_id=preserved.get("clip_a_id") if isinstance(preserved, dict) else None,
        pair_b_id=preserved.get("clip_b_id") if isinstance(preserved, dict) else None,
        response_value=resp_val,
        is_replay=False,
        payload=back_result,
    )

    pair_out = None
    question_out = None
    next_step = "compare"

    if back_result.get("restored") and isinstance(preserved, dict):
        if preserved.get("type") == "question":
            qid = preserved.get("question_id")
            q_obj = next((q for q in VALIDATED_QUESTION_BANK if q.question_id == qid), None)
            if q_obj is not None:
                next_step = "question"
                question_out = _serialize_question(q_obj, state)
        elif preserved.get("type") == "comparison":
            clip_a = _resolve_clip_from_catalog(str(preserved.get("clip_a_id") or ""), catalog)
            clip_b = _resolve_clip_from_catalog(str(preserved.get("clip_b_id") or ""), catalog)
            if clip_a is not None and clip_b is not None:
                _, target_dims = score_pair(state, clip_a, clip_b)
                labels = [DIMENSION_METADATA[d]["label"] for d in target_dims]
                pair_out = _serialize_pair(
                    PairSelection(
                        clip_a=clip_a,
                        clip_b=clip_b,
                        selection_reason=(
                            f"Restored comparison focusing on {', '.join(labels)}."
                        ),
                        target_dimensions=target_dims,
                    )
                )

    if next_step == "compare" and pair_out is None:
        pair_out = _serialize_pair(select_next_pair(state, catalog))

    save_assessment_session(
        payload.assessment_id,
        state_json=serialize_assessment_state(state),
        total_comparisons=state.comparisons_completed,
        total_questions=len(state.question_history),
        skipped_count=state.skipped_count,
    )

    preserved_response = None
    if isinstance(preserved, dict):
        preserved_response = (
            preserved.get("response")
            or preserved.get("option_id")
            or preserved.get("free_text")
        )

    return {
        "assessment_id": payload.assessment_id,
        "audio_source": state.audio_source,
        "restored": bool(back_result.get("restored")),
        "next_step": next_step,
        "pair": pair_out,
        "question": question_out,
        "progress": _build_assessment_progress(state),
        "dimensions": _serialize_dimensions(state),
        "contradictions": [c.model_dump(mode="json") for c in state.contradictions],
        "can_go_back": bool(state.history_stack),
        "preserved_answer": preserved,
        "preserved_response": preserved_response,
    }


@app.get("/assessment/state/{assessment_id}")
def assessment_get_state(
    assessment_id: str,
    request: Request,
    session_token: Optional[str] = None,
):
    """Return current assessment state, audio_source, progress, and next prompt."""
    user_id = _require_authenticated_user(session_token, request)
    session_row = _load_owned_assessment(assessment_id, user_id, allow_completed=True)
    state = deserialize_assessment_state(session_row["state_json"])
    status_val = session_row.get("status", "in_progress")
    pair_out = None
    question_out = None

    if status_val == "completed":
        next_step = "complete"
    else:
        stopping = evaluate_stopping(state)
        if stopping.ready_to_stop:
            next_step = "ready_to_complete"
        else:
            next_q = select_next_question(state)
            has_high_contradiction = any(
                (not c.resolved) and c.severity >= 0.35
                for c in state.contradictions
            )
            last_action_type = (
                state.history_stack[-1].get("action_record", {}).get("type")
                if state.history_stack
                else None
            )
            contradiction_trigger = (
                next_q is not None
                and (has_high_contradiction or stopping.stop_reason == "continue_resolve_contradiction")
                and next_q.category == "contradiction_probe"
            )
            periodic_trigger = (
                next_q is not None
                and last_action_type == "comparison"
                and state.comparisons_completed > 0
                and state.comparisons_completed % 3 == 0
            )
            branch_trigger = (
                next_q is not None
                and last_action_type == "comparison"
                and state.comparisons_completed >= 2
                and next_q.category in ("vocal_branch", "instrumental_branch", "context_probe")
                and len(state.question_history) < max(1, state.comparisons_completed // 2)
            )
            if contradiction_trigger or periodic_trigger or branch_trigger:
                next_step = "question"
                question_out = _serialize_question(next_q, state)
            else:
                next_step = "compare"
                catalog = aa_load_assessment_catalog(audio_source=state.audio_source)
                pair_out = _serialize_pair(select_next_pair(state, catalog))

    return {
        "assessment_id": assessment_id,
        "status": status_val,
        "audio_source": state.audio_source,
        "next_step": next_step,
        "pair": pair_out,
        "question": question_out,
        "progress": _build_assessment_progress(state),
        "dimensions": _serialize_dimensions(state),
        "contradictions": [c.model_dump(mode="json") for c in state.contradictions],
        "can_go_back": bool(state.history_stack),
        "personalized_insights": get_personalized_assessment_insights(state),
    }


@app.post("/assessment/complete")
def assessment_complete(payload: AssessmentCompletePayload, request: Request):
    """Finalize an adaptive assessment into an immutable ProfileVersion, GenomeSnapshot, and Gemini explanation."""
    user_id = _require_authenticated_user(payload.session_token, request)
    session_row = _load_owned_assessment(payload.assessment_id, user_id, allow_completed=True)
    state = deserialize_assessment_state(session_row["state_json"])
    if payload.force_complete:
        state.user_finished = True

    stopping = evaluate_stopping(state, user_finished=bool(payload.force_complete))
    region = payload.region or session_row.get("region") or "global_english"
    profile_v2 = build_assessment_profile(state)
    dna_explanation = _generate_dna_explanation(profile_v2, region)

    saved_version = save_profile_version(
        user_id=user_id,
        profile=profile_v2,
        source="adaptive_assessment",
        region=region,
        assessment_id=payload.assessment_id,
    )
    _sync_legacy_snapshot_from_v2(user_id, profile_v2, region)

    save_assessment_session(
        payload.assessment_id,
        state_json=serialize_assessment_state(state),
        status="completed",
        total_comparisons=state.comparisons_completed,
        total_questions=len(state.question_history),
        skipped_count=state.skipped_count,
    )

    out = _build_unified_profile_response(
        profile_v2,
        profile_version_id=saved_version["id"],
        version_number=saved_version["version_number"],
        region=region,
        assessment_id=payload.assessment_id,
        source="adaptive_assessment",
        dna_explanation=dna_explanation,
        stopping=stopping,
    )
    out["audio_source"] = state.audio_source
    out["personalized_insights"] = get_personalized_assessment_insights(state)
    return out


@app.get("/profile/versions")
def profile_versions_list(request: Request, session_token: Optional[str] = None, limit: int = 50):
    """List immutable SonicDNA v2 profile versions and the active profile for the authenticated user."""
    user_id = _require_authenticated_user(session_token, request)
    versions = get_profile_versions(user_id, limit=max(1, min(int(limit or 50), 200)))
    active = get_active_profile_version(user_id)
    return {
        "versions": versions,
        "active_profile": active,
        "count": len(versions),
    }


@app.post("/profile/correct")
def profile_correct(payload: ProfileCorrectPayload, request: Request):
    """Apply an explicit user correction to a 16D dimension and create a new ProfileVersion."""
    user_id = _require_authenticated_user(payload.session_token, request)
    active = get_active_profile_version(user_id)
    if not active:
        raise HTTPException(status_code=404, detail="No active SonicDNA profile version found.")

    profile_v2 = SonicDNAProfileV2.model_validate(active["profile"])
    try:
        updated_profile = apply_user_correction(
            profile_v2,
            dimension=payload.dimension,
            corrected_value=payload.corrected_value,
            reason=payload.reason,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    region = active.get("region") or "global_english"
    saved_version = save_profile_version(
        user_id=user_id,
        profile=updated_profile,
        source="user_correction",
        region=region,
        assessment_id=active.get("assessment_id"),
    )
    _sync_legacy_snapshot_from_v2(user_id, updated_profile, region)

    response = _build_unified_profile_response(
        updated_profile,
        profile_version_id=saved_version["id"],
        version_number=saved_version["version_number"],
        region=region,
        assessment_id=active.get("assessment_id"),
        source="user_correction",
    )
    response["corrected_dimension"] = payload.dimension
    return response


@app.post("/profile/reset")
def profile_reset(payload: ProfileResetPayload, request: Request):
    """Reset the user's SonicDNA v2 profile to a clean prior baseline and record a new ProfileVersion."""
    user_id = _require_authenticated_user(payload.session_token, request)
    active = get_active_profile_version(user_id)
    region = (payload.region or "").strip() or (active.get("region") if active else None) or "global_english"
    existing_model = SonicDNAProfileV2.model_validate(active["profile"]) if active else None
    fresh_profile = reset_profile_version(existing_model)

    saved_version = save_profile_version(
        user_id=user_id,
        profile=fresh_profile,
        source="reset",
        region=region,
    )
    _sync_legacy_snapshot_from_v2(user_id, fresh_profile, region)

    response = _build_unified_profile_response(
        fresh_profile,
        profile_version_id=saved_version["id"],
        version_number=saved_version["version_number"],
        region=region,
        assessment_id=None,
        source="reset",
    )
    response["reset"] = True
    return response


@app.get("/profile/{user_id}")
def get_profile(user_id: str):
    """Get dataset profile for a user (if using pre-computed genomes)."""
    raise HTTPException(status_code=410, detail="Raw profile lookup is disabled.")


@app.post("/feedback/signal")
def feedback_signal(payload: FeedbackSignalPayload, request: Request):
    """Record explicit/implicit track feedback while isolating skips/replays from preference weights."""
    user_id = _require_authenticated_user(payload.session_token, request)
    if payload.signal_kind not in EXPLICIT_FEEDBACK_SIGNALS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid signal_kind '{payload.signal_kind}'. Expected one of {EXPLICIT_FEEDBACK_SIGNALS}",
        )

    is_explicit = payload.signal_kind not in ("skip", "replay")
    event = record_preference_feedback(
        user_id=user_id,
        track_id=payload.track_id,
        track_name=payload.track_name,
        artist_name=payload.artist_name,
        signal_kind=payload.signal_kind,
        is_explicit=is_explicit,
        context_tag=payload.context_tag,
        track_features=payload.track_features,
    )

    active = get_active_profile_version(user_id)
    saved_version = None
    updated_profile = None
    if active is not None:
        profile_v2 = SonicDNAProfileV2.model_validate(active["profile"])
        updated_profile = apply_explicit_feedback_signal(
            profile_v2,
            signal_kind=payload.signal_kind,
            track_features=payload.track_features or {},
            context_tag=payload.context_tag,
        )
        if is_explicit:
            region = active.get("region") or "global_english"
            saved_version = save_profile_version(
                user_id=user_id,
                profile=updated_profile,
                source="feedback_update",
                region=region,
                assessment_id=active.get("assessment_id"),
            )
            _sync_legacy_snapshot_from_v2(user_id, updated_profile, region)

    summary = get_user_feedback_summary(user_id)
    implicit_counts = {
        "skip": summary["counts_by_signal"].get("skip", 0),
        "replay": summary["counts_by_signal"].get("replay", 0),
    }
    profile_updated = bool(is_explicit and saved_version is not None)
    effective_version = saved_version if saved_version is not None else active
    response_payload = {
        "ok": True,
        "recorded": True,
        "event": event,
        "signal_kind": payload.signal_kind,
        "is_explicit": is_explicit,
        "profile_updated": profile_updated,
        "profile_version_id": effective_version["id"] if effective_version else None,
        "version_number": effective_version["version_number"] if effective_version else None,
        "implicit_counts": implicit_counts,
        "feedback_summary": summary,
    }
    if updated_profile is not None:
        response_payload["profile_v2"] = (
            updated_profile.model_dump(mode="json")
            if hasattr(updated_profile, "model_dump")
            else updated_profile
        )
        response_payload["profile_version"] = effective_version
    return response_payload


# ════════════════════════════════════════════
# M11.2 EXTERNAL MUSIC PROVIDERS ENDPOINTS
# ════════════════════════════════════════════

def _get_music_provider_registry():
    if music_providers is None:
        return None
    for attr in ("get_default_registry", "get_provider_registry"):
        getter = getattr(music_providers, attr, None)
        if callable(getter):
            return getter()
    cls = getattr(music_providers, "ProviderRegistry", None)
    if callable(cls):
        return cls()
    return None


def _coerce_provider_item(item: Any) -> Optional[Dict[str, Any]]:
    if item is None:
        return None
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "model_dump") and callable(item.model_dump):
        return dict(item.model_dump())
    if hasattr(item, "to_dict") and callable(item.to_dict):
        return dict(item.to_dict())
    if hasattr(item, "__dict__"):
        return dict(vars(item))
    return None


def _deduplicate_provider_tracks(raw_items: Sequence[Any], limit: int = 12) -> List[Dict[str, Any]]:
    seen_ids: set[str] = set()
    seen_names: set[tuple[str, str]] = set()
    out: List[Dict[str, Any]] = []
    for item in raw_items or ():
        rec = _coerce_provider_item(item)
        if not rec:
            continue
        blob = " ".join(
            str(rec.get(k) or "")
            for k in ("provider", "source_id", "track_id", "external_url", "embed_url", "playback_url")
        ).lower()
        if "spotify" in blob:
            continue
        tid = str(rec.get("track_id") or rec.get("id") or rec.get("video_id") or "").strip().lower()
        tname = str(rec.get("track_name") or rec.get("title") or rec.get("name") or "").strip()
        aname = str(rec.get("artist_name") or rec.get("artist") or "").strip()
        if not tname:
            continue
        name_key = (aname.lower(), tname.lower())
        if (tid and tid in seen_ids) or name_key in seen_names:
            continue
        if tid:
            seen_ids.add(tid)
        seen_names.add(name_key)
        out.append(rec)
        if len(out) >= limit:
            break
    return out


def _sanitize_provider_health(obj: Any) -> Any:
    """Recursively redact any secret-bearing keys from provider health payloads."""
    secret_markers = ("secret", "token", "api_key", "client_id", "password", "credential", "authorization")
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if any(m in kl for m in secret_markers):
                continue
            cleaned[k] = _sanitize_provider_health(v)
        return cleaned
    if isinstance(obj, list):
        return [_sanitize_provider_health(x) for x in obj]
    return obj


def _get_music_provider_router():
    if music_providers is None:
        return None
    getter = getattr(music_providers, "get_default_router", None)
    if callable(getter):
        return getter()
    return None


@app.get("/providers/health")
def get_provider_health():
    """Return per-provider health and circuit-breaker state without exposing secrets."""
    with _latency_span("providers_api", "health"):
        try:
            router = _get_music_provider_router()
            if router is not None:
                for method_name in ("get_health", "health_status", "get_health_status"):
                    fn = getattr(router, method_name, None)
                    if callable(fn):
                        raw = fn()
                        sanitized = _sanitize_provider_health(raw)
                        if isinstance(sanitized, dict):
                            providers_data = sanitized.get("providers", sanitized)
                            return {
                                "available": True,
                                "degraded": bool(sanitized.get("degraded", False)),
                                "providers": providers_data,
                            }
                        return {"available": True, "degraded": False, "providers": sanitized}
                tracker = getattr(router, "health_tracker", None) or getattr(router, "tracker", None)
                if tracker is not None:
                    for t_method in ("health_snapshot", "get_all_status", "get_status", "snapshot", "to_dict"):
                        tfn = getattr(tracker, t_method, None)
                        if callable(tfn):
                            sanitized = _sanitize_provider_health(tfn())
                            degraded = any(
                                isinstance(v, dict) and v.get("circuit_state") == "open"
                                for v in (sanitized.values() if isinstance(sanitized, dict) else [])
                            )
                            return {"available": True, "degraded": degraded, "providers": sanitized}

            registry = _get_music_provider_registry()
            if registry is not None and hasattr(registry, "list_capabilities"):
                caps = _sanitize_provider_health(registry.list_capabilities())
                prov_list = caps.get("providers", caps) if isinstance(caps, dict) else list(caps or [])
                providers_map: Dict[str, Any] = {}
                if isinstance(prov_list, list):
                    for raw_p in prov_list:
                        p = raw_p if isinstance(raw_p, dict) else _coerce_provider_item(raw_p)
                        if isinstance(p, dict):
                            pid = str(p.get("provider_id") or p.get("id") or "unknown")
                            configured = bool(p.get("configured", p.get("available", True)))
                            providers_map[pid] = {
                                "provider_id": pid,
                                "configured": configured,
                                "healthy": configured,
                                "circuit_state": "closed" if configured else "unconfigured",
                            }
                elif isinstance(prov_list, dict):
                    providers_map = prov_list
                return {
                    "available": True,
                    "degraded": False,
                    "providers": providers_map,
                }

            return {
                "available": False,
                "degraded": True,
                "providers": {},
                "reason": "music_providers_unavailable",
            }
        except Exception:
            return {
                "available": False,
                "degraded": True,
                "providers": {},
                "reason": "provider_health_unavailable",
            }


@app.get("/providers/capabilities")
def get_provider_capabilities():
    """Return provider capabilities from ProviderRegistry with graceful degradation."""
    with _latency_span("providers_api", "capabilities"):
        try:
            registry = _get_music_provider_registry()
            if registry is None or not hasattr(registry, "list_capabilities"):
                return {
                    "providers": [],
                    "available": False,
                    "degraded": True,
                    "reason": "music_providers_unavailable",
                }
            caps = registry.list_capabilities()
            if isinstance(caps, dict):
                return {"available": True, "degraded": False, **caps}
            return {"providers": list(caps or []), "available": True, "degraded": False}
        except Exception:
            return {
                "providers": [],
                "available": False,
                "degraded": True,
                "reason": "provider_capabilities_unavailable",
            }


_RECOMMENDATION_FEEDBACK_SIGNALS = frozenset({
    "like",
    "dislike",
    "skip",
    "replay",
    "completed_listen",
    "playlist_add",
    "manual_search",
    "vocal_preference",
})

_LOCAL_AUDIO_PREFIXES = ("/real-audio/", "/real-assessment-audio/", "/assessment-audio/")
_YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,32}$")


def _is_ssrf_unsafe_host(hostname: Optional[str]) -> bool:
    if not hostname:
        return True
    host = hostname.strip().lower().rstrip(".")
    if host in {"localhost", "0.0.0.0", "127.0.0.1", "::1"} or host.endswith((".local", ".internal", ".localhost")):
        return True
    import ipaddress
    try:
        ip = ipaddress.ip_address(host)
        return bool(ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified)
    except ValueError:
        return False


def _validate_playback_url(raw_url: Any, *, embed_only: bool = False) -> Optional[str]:
    """Validate playback/embed/external URLs against SSRF and enforce youtube-nocookie.com pinning."""
    if not raw_url or not isinstance(raw_url, str):
        return None
    trimmed = raw_url.strip()
    if not trimmed or trimmed.startswith("//") or ".." in trimmed:
        return None
    if re.match(r"^(javascript|data|vbscript|file|ftp):", trimmed, re.IGNORECASE):
        return None

    if not embed_only and any(trimmed.startswith(pfx) for pfx in _LOCAL_AUDIO_PREFIXES):
        return trimmed

    parsed = urlparse(trimmed)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        return None
    if _is_ssrf_unsafe_host(parsed.hostname):
        return None

    host = (parsed.hostname or "").lower()
    if embed_only:
        if host not in {"www.youtube-nocookie.com", "youtube-nocookie.com", "www.youtube.com", "youtube.com"}:
            return None
        match = re.match(r"^/embed/([A-Za-z0-9_-]{6,32})$", parsed.path or "")
        if not match:
            return None
        vid = match.group(1)
        query_part = f"?{parsed.query}" if parsed.query else ""
        return f"https://www.youtube-nocookie.com/embed/{vid}{query_part}"

    return trimmed


class PlaybackSelectPayload(BaseModel):
    track: Optional[Dict[str, Any]] = None
    track_id: Optional[str] = None
    preferred_mode: Optional[str] = None
    allow_embed: bool = True
    allow_external_handoff: bool = True


class RecommendationFeedbackPayload(BaseModel):
    session_token: Optional[str] = None
    user_id: Optional[str] = None
    track_id: Optional[str] = None
    track_name: Optional[str] = None
    artist_name: Optional[str] = None
    signal_type: Optional[str] = None
    signal_kind: Optional[str] = None
    value: Optional[Any] = None
    context_tag: Optional[str] = None
    track_features: Optional[Dict[str, Any]] = None


def _filter_provider_tracks(
    tracks: List[Dict[str, Any]],
    vocal_filter: Optional[str] = None,
    version_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    vf = str(vocal_filter or "").strip().lower()
    vef = str(version_filter or "").strip().lower()
    out: List[Dict[str, Any]] = []
    for t in tracks:
        if vf:
            tv = str(t.get("vocal_status") or t.get("vocal_class") or t.get("vocal_classification") or "").strip().lower()
            if tv != vf:
                continue
        if vef:
            tver = str(t.get("track_version") or t.get("version_type") or t.get("version") or "original").strip().lower()
            if tver != vef:
                continue
        out.append(t)
    return out


@app.get("/providers/search")
def search_music_providers(
    q: str = Query(..., min_length=1),
    provider: str = Query(default="all"),
    limit: int = Query(default=12, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=500),
    verify_embed: bool = Query(default=False),
    adaptive: bool = Query(default=True),
    vocal_filter: Optional[str] = Query(default=None),
    version_filter: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    region: Optional[str] = Query(default=None),
    allow_multilingual: bool = Query(default=True),
    allow_instrumental: bool = Query(default=True),
):
    """Search external music providers via router or registry with optional vocal/version/language filtering."""
    clean_q = str(q or "").strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="q must be non-empty.")

    effective_language = (str(language).strip().lower() if language else None) or _region_to_language(region)
    effective_vocal_filter = vocal_filter
    if effective_vocal_filter is None and not allow_instrumental:
        effective_vocal_filter = "vocal"

    with _latency_span("providers_api", "search"):
        try:
            router = _get_music_provider_router()
            pids = None if provider == "all" else [provider]
            raw_res = None
            router_handled_offset = False

            has_post_filter = bool(str(effective_vocal_filter or "").strip() or str(version_filter or "").strip())
            registry_limit = max(50, limit + offset) if has_post_filter else (limit + offset)

            if router is not None and callable(getattr(router, "search", None)):
                try:
                    raw_res = router.search(
                        clean_q,
                        provider=provider,
                        provider_ids=pids,
                        limit=limit,
                        offset=offset,
                        verify_embed=verify_embed,
                        adaptive=adaptive,
                        vocal_filter=effective_vocal_filter,
                        version_filter=version_filter,
                        language=effective_language,
                        allow_multilingual=allow_multilingual,
                        allow_instrumental=allow_instrumental,
                    )
                    router_handled_offset = True
                except TypeError:
                    try:
                        raw_res = router.search(
                            clean_q,
                            provider=provider,
                            provider_ids=pids,
                            limit=limit,
                            offset=offset,
                            verify_embed=verify_embed,
                            adaptive=adaptive,
                            vocal_filter=effective_vocal_filter,
                            version_filter=version_filter,
                        )
                        router_handled_offset = True
                    except TypeError:
                        try:
                            raw_res = router.search(
                                clean_q,
                                provider_ids=pids,
                                limit=registry_limit,
                                verify_embed=verify_embed,
                            )
                        except TypeError:
                            raw_res = router.search(clean_q, limit=registry_limit)
            else:
                registry = _get_music_provider_registry()
                if registry is None:
                    return {
                        "query": clean_q,
                        "provider": provider,
                        "offset": offset,
                        "adaptive": adaptive,
                        "vocal_filter": effective_vocal_filter,
                        "version_filter": version_filter,
                        "language": effective_language,
                        "allow_multilingual": allow_multilingual,
                        "allow_instrumental": allow_instrumental,
                        "count": 0,
                        "tracks": [],
                        "available": False,
                        "degraded": True,
                    }
                if hasattr(registry, "search_all") and callable(registry.search_all):
                    raw_res = registry.search_all(clean_q, provider_ids=pids, limit=registry_limit, verify_embed=verify_embed)
                elif hasattr(registry, "search") and callable(registry.search):
                    try:
                        raw_res = registry.search(clean_q, provider=provider, limit=registry_limit, verify_embed=verify_embed)
                    except TypeError:
                        raw_res = registry.search(clean_q, provider=provider, limit=registry_limit)
                else:
                    return {
                        "query": clean_q,
                        "provider": provider,
                        "offset": offset,
                        "adaptive": adaptive,
                        "vocal_filter": effective_vocal_filter,
                        "version_filter": version_filter,
                        "language": effective_language,
                        "allow_multilingual": allow_multilingual,
                        "allow_instrumental": allow_instrumental,
                        "count": 0,
                        "tracks": [],
                        "available": False,
                        "degraded": True,
                    }

            raw_list = (
                raw_res.get("tracks") or raw_res.get("results") or []
                if isinstance(raw_res, dict)
                else list(raw_res or [])
            )
            dedup_cap = max(50, len(raw_list)) if has_post_filter else (limit if router_handled_offset else (limit + offset))
            tracks = _deduplicate_provider_tracks(raw_list, limit=max(dedup_cap, limit))
            tracks = _filter_provider_tracks(tracks, vocal_filter=effective_vocal_filter, version_filter=version_filter)
            if not router_handled_offset and offset > 0:
                tracks = tracks[offset : offset + limit]
            else:
                tracks = tracks[:limit]

            return {
                "query": clean_q,
                "provider": provider,
                "offset": offset,
                "adaptive": adaptive,
                "vocal_filter": effective_vocal_filter,
                "version_filter": version_filter,
                "language": effective_language,
                "allow_multilingual": allow_multilingual,
                "allow_instrumental": allow_instrumental,
                "count": len(tracks),
                "tracks": tracks,
                "available": True,
                "degraded": False,
            }
        except Exception:
            return {
                "query": clean_q,
                "provider": provider,
                "offset": offset,
                "adaptive": adaptive,
                "vocal_filter": effective_vocal_filter,
                "version_filter": version_filter,
                "language": effective_language,
                "allow_multilingual": allow_multilingual,
                "allow_instrumental": allow_instrumental,
                "count": 0,
                "tracks": [],
                "available": False,
                "degraded": True,
            }


@app.post("/providers/playback/select")
def select_provider_playback(payload: PlaybackSelectPayload):
    """Select playback route safely with youtube-nocookie.com pinning and SSRF URL validation."""
    with _latency_span("providers_api", "playback_select"):
        track_dict: Dict[str, Any] = dict(payload.track or {})
        if not track_dict and payload.track_id:
            rec = playback_service.get_record(str(payload.track_id).strip())
            if rec:
                track_dict = dict(rec)
        if not track_dict:
            raise HTTPException(status_code=400, detail="track or valid track_id is required.")

        # Reject overtly unsafe URLs supplied directly in track payload
        for url_key in ("playback_url", "preview_url", "audio_url"):
            raw_val = track_dict.get(url_key)
            if raw_val and _validate_playback_url(raw_val, embed_only=False) is None:
                raise HTTPException(status_code=400, detail=f"Invalid or unsafe {url_key}.")
        if track_dict.get("embed_url") and _validate_playback_url(track_dict.get("embed_url"), embed_only=True) is None:
            raise HTTPException(status_code=400, detail="Invalid or unsafe embed_url; must pin youtube-nocookie.com.")
        for ext_key in ("external_url", "source_url"):
            raw_ext = track_dict.get(ext_key)
            if raw_ext and _validate_playback_url(raw_ext, embed_only=False) is None:
                raise HTTPException(status_code=400, detail=f"Invalid or unsafe {ext_key}.")

        ps_mod = sys.modules.get("playback_service")
        selector = getattr(playback_service, "select_playback_route", None) or (
            getattr(ps_mod, "select_playback_route", None) if ps_mod is not None else None
        )

        selected: Optional[Dict[str, Any]] = None
        if callable(selector):
            try:
                res = selector(
                    track_dict,
                    preferred_mode=payload.preferred_mode,
                    allow_embed=payload.allow_embed,
                    allow_external_handoff=payload.allow_external_handoff,
                )
            except TypeError:
                res = selector(track_dict)
            if isinstance(res, dict):
                selected = dict(res)
            elif hasattr(res, "model_dump") and callable(res.model_dump):
                selected = dict(res.model_dump())
            elif hasattr(res, "__dict__"):
                selected = dict(vars(res))

        if selected is None:
            raw_audio = track_dict.get("playback_url") or track_dict.get("preview_url") or track_dict.get("audio_url")
            valid_audio = _validate_playback_url(raw_audio, embed_only=False)
            raw_embed = track_dict.get("embed_url")
            vid = str(track_dict.get("video_id") or track_dict.get("youtube_video_id") or "").strip()
            if not raw_embed and _YOUTUBE_VIDEO_ID_RE.match(vid):
                raw_embed = f"https://www.youtube-nocookie.com/embed/{vid}"
            valid_embed = _validate_playback_url(raw_embed, embed_only=True) if payload.allow_embed else None
            valid_ext = _validate_playback_url(
                track_dict.get("external_url") or track_dict.get("source_url"),
                embed_only=False,
            ) if payload.allow_external_handoff else None

            if valid_audio and payload.preferred_mode not in ("youtube_embed", "external_handoff"):
                is_local = any(valid_audio.startswith(p) for p in _LOCAL_AUDIO_PREFIXES)
                route = "local_audio" if is_local else (
                    "jamendo_stream" if "jamendo" in str(track_dict.get("provider") or track_dict.get("source_id") or "").lower() else "direct_audio"
                )
                selected = {
                    "playable": True,
                    "playback_mode": "direct_audio",
                    "route": route,
                    "playback_url": valid_audio,
                    "availability_state": "verified_playable",
                }
            elif valid_embed and payload.allow_embed:
                selected = {
                    "playable": True,
                    "playback_mode": "youtube_embed",
                    "route": "youtube_embed",
                    "embed_url": valid_embed,
                    "external_url": valid_ext,
                    "availability_state": "verified_playable",
                }
            elif valid_ext and payload.allow_external_handoff:
                selected = {
                    "playable": False,
                    "playback_mode": "external_handoff",
                    "route": "external_handoff",
                    "external_url": valid_ext,
                    "availability_state": "external_handoff",
                }
            else:
                selected = {
                    "playable": False,
                    "playback_mode": "unavailable",
                    "route": "unavailable",
                    "availability_state": "unavailable",
                }

        # Re-validate any returned URLs before sending to client
        if selected.get("playback_url"):
            v_pb = _validate_playback_url(selected.get("playback_url"), embed_only=False)
            if v_pb is None:
                selected["playback_url"] = None
                selected["playable"] = False
            else:
                selected["playback_url"] = v_pb
        if selected.get("embed_url"):
            v_em = _validate_playback_url(selected.get("embed_url"), embed_only=True)
            if v_em is None:
                selected["embed_url"] = None
                selected["playable"] = False
            else:
                selected["embed_url"] = v_em
        if selected.get("external_url"):
            v_ex = _validate_playback_url(selected.get("external_url"), embed_only=False)
            selected["external_url"] = v_ex

        return {"ok": True, **selected}


@app.post("/recommendations/feedback")
def record_recommendation_feedback(payload: RecommendationFeedbackPayload, request: Request):
    """Authenticated endpoint recording multi-signal user feedback with strict ownership checks."""
    auth_user_id = _require_authenticated_user(payload.session_token, request)
    if payload.user_id is not None and str(payload.user_id) != str(auth_user_id):
        raise HTTPException(status_code=403, detail="Forbidden: cannot record feedback for another user.")

    sig = str(payload.signal_type or payload.signal_kind or "").strip().lower()
    if sig not in _RECOMMENDATION_FEEDBACK_SIGNALS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid feedback signal '{sig}'. Expected one of {sorted(_RECOMMENDATION_FEEDBACK_SIGNALS)}.",
        )

    rec_mod = sys.modules.get("recommendations")
    if rec_mod is None:
        try:
            import recommendations as rec_mod  # type: ignore
        except Exception:
            rec_mod = None

    rec_fn = getattr(rec_mod, "record_user_feedback_signal", None) if rec_mod is not None else None
    result: Any = None
    if callable(rec_fn):
        try:
            result = rec_fn(
                user_id=auth_user_id,
                signal_kind=sig,
                track_id=payload.track_id,
                track_name=payload.track_name,
                artist_name=payload.artist_name,
                vocal_preference=(
                    str(payload.value)
                    if sig == "vocal_preference" and payload.value is not None
                    else None
                ),
                context_tag=payload.context_tag,
                track_features=payload.track_features,
            )
        except TypeError:
            result = rec_fn(
                user_id=auth_user_id,
                track_id=payload.track_id,
                signal_type=sig,
                value=payload.value,
                context_tag=payload.context_tag,
                track_features=payload.track_features,
            )
    else:
        is_explicit = sig not in ("skip", "replay")
        result = record_preference_feedback(
            user_id=auth_user_id,
            track_id=str(payload.track_id or "unknown"),
            track_name=str(payload.track_name or "Unknown Track"),
            artist_name=str(payload.artist_name or "Unknown Artist"),
            signal_kind=sig if sig in EXPLICIT_FEEDBACK_SIGNALS else "like",
            is_explicit=is_explicit,
            context_tag=payload.context_tag,
            track_features=payload.track_features,
        )

    taste_updated = False
    try:
        te_mod = sys.modules.get("taste_evolution")
        if te_mod is None:
            import taste_evolution as te_mod  # type: ignore
        update_fn = getattr(te_mod, "update_evolving_taste_profile", None) if te_mod is not None else None
        if callable(update_fn):
            _call_with_supported_kwargs(
                update_fn,
                user_id=auth_user_id,
                signal_kind=sig,
                signal_type=sig,
                track_id=payload.track_id,
                track_name=payload.track_name,
                artist_name=payload.artist_name,
                value=payload.value,
                context_tag=payload.context_tag,
                track_features=payload.track_features,
            )
            taste_updated = True
    except Exception:
        taste_updated = False

    return {
        "ok": True,
        "recorded": True,
        "user_id": auth_user_id,
        "signal_type": sig,
        "track_id": payload.track_id,
        "taste_profile_updated": taste_updated,
        "result": result,
    }


@app.get("/providers/charts")
def get_provider_charts(country: str = Query(default="ZZ", min_length=2, max_length=4)):
    """Return YTMusic charts with safe fallback."""
    clean_country = str(country or "ZZ").strip().upper()
    with _latency_span("providers_api", "charts"):
        try:
            registry = _get_music_provider_registry()
            yt_prov = registry.get_provider("ytmusic_discovery") if (registry is not None and hasattr(registry, "get_provider")) else None
            fn = getattr(yt_prov, "get_charts", None) if yt_prov is not None else None
            if fn is None and registry is not None:
                fn = getattr(registry, "get_charts", None)
            if fn is None and music_providers is not None:
                fn = getattr(music_providers, "get_ytmusic_charts", None)
            if not callable(fn):
                return {"country": clean_country, "charts": [], "tracks": [], "available": False, "degraded": True}
            res = fn(country=clean_country)
            if isinstance(res, dict):
                return {"country": clean_country, "available": True, "degraded": False, **res}
            return {"country": clean_country, "tracks": list(res or []), "available": True, "degraded": False}
        except Exception:
            return {"country": clean_country, "charts": [], "tracks": [], "available": False, "degraded": True}


@app.get("/providers/moods")
def get_provider_moods():
    """Return YTMusic mood/genre categories with safe fallback."""
    with _latency_span("providers_api", "moods"):
        try:
            registry = _get_music_provider_registry()
            yt_prov = registry.get_provider("ytmusic_discovery") if (registry is not None and hasattr(registry, "get_provider")) else None
            fn = getattr(yt_prov, "get_mood_categories", None) if yt_prov is not None else None
            if fn is None and registry is not None:
                fn = getattr(registry, "get_moods", None)
            if fn is None and music_providers is not None:
                fn = getattr(music_providers, "get_ytmusic_moods", None)
            if not callable(fn):
                return {"categories": [], "moods": [], "available": False, "degraded": True}
            res = fn()
            if isinstance(res, dict):
                return {"available": True, "degraded": False, **res}
            return {"categories": list(res or []), "available": True, "degraded": False}
        except Exception:
            return {"categories": [], "moods": [], "available": False, "degraded": True}


@app.get("/providers/ytmusic/similar/{video_id}")
def get_ytmusic_similar_tracks(video_id: str, limit: int = Query(default=10, ge=1, le=50)):
    """Return related YTMusic tracks for `video_id` with safe fallback."""
    clean_id = str(video_id or "").strip()
    with _latency_span("providers_api", "ytmusic_similar"):
        try:
            registry = _get_music_provider_registry()
            yt_prov = registry.get_provider("ytmusic_discovery") if (registry is not None and hasattr(registry, "get_provider")) else None
            fn = getattr(yt_prov, "get_similar_tracks", None) if yt_prov is not None else None
            if fn is None and registry is not None:
                fn = getattr(registry, "get_similar", None)
            if fn is None and music_providers is not None:
                fn = getattr(music_providers, "get_ytmusic_similar", None)
            if not callable(fn):
                return {"video_id": clean_id, "tracks": [], "count": 0, "available": False, "degraded": True}
            res = fn(clean_id, limit=limit)
            raw_list = (
                res.get("tracks") or res.get("results") or []
                if isinstance(res, dict)
                else list(res or [])
            )
            tracks = _deduplicate_provider_tracks(raw_list, limit=limit)
            return {
                "video_id": clean_id,
                "tracks": tracks,
                "count": len(tracks),
                "available": True,
                "degraded": False,
            }
        except Exception:
            return {"video_id": clean_id, "tracks": [], "count": 0, "available": False, "degraded": True}


@app.get("/providers/ytmusic/artist/{browse_id}")
def get_ytmusic_artist_info(browse_id: str):
    """Return YTMusic artist metadata & discography for `browse_id` with safe fallback."""
    clean_id = str(browse_id or "").strip()
    with _latency_span("providers_api", "ytmusic_artist"):
        try:
            registry = _get_music_provider_registry()
            yt_prov = registry.get_provider("ytmusic_discovery") if (registry is not None and hasattr(registry, "get_provider")) else None
            fn = getattr(yt_prov, "get_artist", None) if yt_prov is not None else None
            if fn is None and registry is not None:
                fn = getattr(registry, "get_artist", None)
            if fn is None and music_providers is not None:
                fn = getattr(music_providers, "get_ytmusic_artist", None)
            if not callable(fn):
                return {
                    "browse_id": clean_id,
                    "artist": None,
                    "tracks": [],
                    "albums": [],
                    "available": False,
                    "degraded": True,
                }
            res = fn(clean_id)
            if isinstance(res, dict):
                return {"browse_id": clean_id, "available": True, "degraded": False, **res}
            return {
                "browse_id": clean_id,
                "artist": res,
                "available": True,
                "degraded": False,
            }
        except Exception:
            return {
                "browse_id": clean_id,
                "artist": None,
                "tracks": [],
                "albums": [],
                "available": False,
                "degraded": True,
            }


_VALID_DISCOVERY_FEED_MODES = frozenset(
    {"for_you", "trending", "classics", "similar", "instrumentals", "independent"}
)


def _resolve_optional_user_id(session_token: Optional[str], request: Request) -> Optional[str]:
    """Best-effort optional user_id resolution without failing unauthenticated discovery."""
    try:
        uid = _require_authenticated_user(session_token, request)
        return str(uid) if uid else None
    except Exception:
        return None


def _get_recommendations_module():
    rec_mod = sys.modules.get("recommendations")
    if rec_mod is None:
        try:
            import recommendations as rec_mod  # type: ignore
        except Exception:
            rec_mod = None
    return rec_mod


@app.get("/music/trending")
def get_music_trending(
    region: str = Query(default="IN", min_length=2, max_length=4),
    limit: int = Query(default=20, ge=1, le=50),
    session_token: Optional[str] = None,
):
    """Return trending tracks for `region` via music_providers with safe charts fallback."""
    clean_region = str(region or "IN").strip().upper()
    with _latency_span("music_discovery", "trending"):
        try:
            fn = getattr(music_providers, "get_trending_tracks", None) if music_providers is not None else None
            if not callable(fn):
                router = _get_music_provider_router()
                fn = getattr(router, "get_trending_tracks", None) if router is not None else None
            if callable(fn):
                res = fn(region=clean_region, limit=limit)
                raw_list = (
                    res.get("tracks") or res.get("results") or []
                    if isinstance(res, dict)
                    else list(res or [])
                )
                tracks = _deduplicate_provider_tracks(raw_list, limit=limit)
                extra = {
                    k: v
                    for k, v in (res.items() if isinstance(res, dict) else ())
                    if k not in ("tracks", "results", "region", "count", "available", "degraded")
                }
                return {
                    "region": clean_region,
                    "tracks": tracks,
                    "count": len(tracks),
                    "available": True,
                    "degraded": False,
                    **extra,
                }
        except Exception:
            pass

        # Safe fallback to /providers/charts
        try:
            charts = get_provider_charts(country=clean_region)
            if isinstance(charts, dict):
                raw_charts = charts.get("tracks") or charts.get("charts") or []
                tracks = _deduplicate_provider_tracks(raw_charts, limit=limit)
                avail = bool(charts.get("available"))
                return {
                    "region": clean_region,
                    "tracks": tracks,
                    "count": len(tracks),
                    "available": avail,
                    "degraded": bool(charts.get("degraded", not avail)),
                }
        except Exception:
            pass

        return {
            "region": clean_region,
            "tracks": [],
            "count": 0,
            "available": False,
            "degraded": True,
        }


@app.get("/music/classics")
def get_music_classics(
    language: Optional[str] = None,
    genre: Optional[str] = None,
    artist: Optional[str] = None,
    era: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=50),
    session_token: Optional[str] = None,
):
    """Return classic tracks filtered by language, genre, artist, or era with safe fallback."""
    filters = {
        "language": language.strip() if isinstance(language, str) and language.strip() else None,
        "genre": genre.strip() if isinstance(genre, str) and genre.strip() else None,
        "artist": artist.strip() if isinstance(artist, str) and artist.strip() else None,
        "era": era.strip() if isinstance(era, str) and era.strip() else None,
    }
    with _latency_span("music_discovery", "classics"):
        try:
            rec_mod = _get_recommendations_module()
            fn = getattr(rec_mod, "discover_classic_tracks", None) if rec_mod is not None else None
            if callable(fn):
                res = fn(
                    language=filters["language"],
                    genre=filters["genre"],
                    artist=filters["artist"],
                    era=filters["era"],
                    limit=limit,
                )
                raw_list = (
                    res.get("tracks") or res.get("results") or []
                    if isinstance(res, dict)
                    else list(res or [])
                )
                tracks = _deduplicate_provider_tracks(raw_list, limit=limit)
                extra = {
                    k: v
                    for k, v in (res.items() if isinstance(res, dict) else ())
                    if k not in ("tracks", "results", "count", "filters", "available", "degraded")
                }
                return {
                    "tracks": tracks,
                    "count": len(tracks),
                    "filters": filters,
                    "available": True,
                    "degraded": False,
                    **extra,
                }
        except Exception:
            pass

        return {
            "tracks": [],
            "count": 0,
            "filters": filters,
            "available": False,
            "degraded": True,
        }


def _extract_user_personalization_context(user_id: Optional[str]) -> Dict[str, Any]:
    """Safely extract active SonicDNA 16D dimensions, preferred_languages, and seed_artists for a user."""
    ctx: Dict[str, Any] = {
        "profile_16d": None,
        "preferred_languages": [],
        "seed_artists": [],
    }
    if not user_id:
        return ctx
    try:
        active_pv = get_active_profile_version(user_id)
        if isinstance(active_pv, dict):
            prof = active_pv.get("profile") or {}
            raw_dims = prof.get("dimensions") or {}
            if isinstance(raw_dims, dict) and raw_dims:
                parsed_dims: Dict[str, float] = {}
                for k, v in raw_dims.items():
                    if isinstance(v, dict) and "value" in v:
                        parsed_dims[k] = float(v["value"])
                    elif isinstance(v, (int, float)):
                        parsed_dims[k] = float(v)
                if parsed_dims:
                    ctx["profile_16d"] = parsed_dims
            assessment_id = active_pv.get("assessment_id")
            if assessment_id:
                session_row = get_assessment_session(assessment_id)
                if session_row and session_row.get("state_json"):
                    st = deserialize_assessment_state(session_row["state_json"])
                    ctx["preferred_languages"] = list(getattr(st, "preferred_languages", []) or [])
                    ctx["seed_artists"] = list(getattr(st, "seed_artists", []) or [])
    except Exception:
        pass
    return ctx


@app.get("/music/feed")
def get_music_feed(
    request: Request,
    mode: str = Query(default="for_you"),
    region: str = Query(default="IN", min_length=2, max_length=4),
    limit: int = Query(default=12, ge=1, le=50),
    session_token: Optional[str] = None,
):
    """Return unified discovery feed for the requested mode with safe fallback."""
    clean_mode = str(mode or "for_you").strip().lower()
    if clean_mode not in _VALID_DISCOVERY_FEED_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid feed mode '{mode}'. Must be one of: {', '.join(sorted(_VALID_DISCOVERY_FEED_MODES))}",
        )
    clean_region = str(region or "IN").strip().upper()
    user_id = _resolve_optional_user_id(session_token, request)
    user_ctx = _extract_user_personalization_context(user_id)

    with _latency_span("music_discovery", f"feed_{clean_mode}"):
        try:
            rec_mod = _get_recommendations_module()
            fn = getattr(rec_mod, "generate_discovery_feed", None) if rec_mod is not None else None
            if callable(fn):
                candidate_kwargs: Dict[str, Any] = {
                    "mode": clean_mode,
                    "region": clean_region,
                    "limit": limit,
                    "user_id": user_id,
                }
                if user_ctx["profile_16d"]:
                    candidate_kwargs["profile_dims"] = user_ctx["profile_16d"]
                if user_ctx["preferred_languages"]:
                    candidate_kwargs["language"] = user_ctx["preferred_languages"][0]
                if user_ctx["seed_artists"]:
                    candidate_kwargs["seed_artists"] = user_ctx["seed_artists"]

                try:
                    sig = inspect.signature(fn)
                    accepts_var_kw = any(
                        p.kind == inspect.Parameter.VAR_KEYWORD
                        for p in sig.parameters.values()
                    )
                    call_kwargs = (
                        candidate_kwargs
                        if accepts_var_kw
                        else {k: v for k, v in candidate_kwargs.items() if k in sig.parameters}
                    )
                    res = fn(**call_kwargs)
                except TypeError:
                    try:
                        res = fn(mode=clean_mode, region=clean_region, limit=limit, user_id=user_id)
                    except TypeError:
                        res = fn(mode=clean_mode, region=clean_region, limit=limit)
                raw_list = (
                    res.get("tracks") or res.get("results") or []
                    if isinstance(res, dict)
                    else list(res or [])
                )
                tracks = _deduplicate_provider_tracks(raw_list, limit=limit)
                extra = {
                    k: v
                    for k, v in (res.items() if isinstance(res, dict) else ())
                    if k not in ("mode", "region", "tracks", "results", "count", "available", "degraded")
                }
                return {
                    "mode": clean_mode,
                    "region": clean_region,
                    "tracks": tracks,
                    "count": len(tracks),
                    "available": True,
                    "degraded": False,
                    **extra,
                }
        except Exception:
            pass

        if clean_mode == "trending":
            trending_res = get_music_trending(region=clean_region, limit=limit, session_token=session_token)
            return {
                "mode": clean_mode,
                "region": clean_region,
                "tracks": trending_res.get("tracks", []),
                "count": trending_res.get("count", 0),
                "available": bool(trending_res.get("available")),
                "degraded": bool(trending_res.get("degraded", True)),
            }
        if clean_mode == "classics":
            classics_res = get_music_classics(limit=limit, session_token=session_token)
            return {
                "mode": clean_mode,
                "region": clean_region,
                "tracks": classics_res.get("tracks", []),
                "count": classics_res.get("count", 0),
                "available": bool(classics_res.get("available")),
                "degraded": bool(classics_res.get("degraded", True)),
            }

        return {
            "mode": clean_mode,
            "region": clean_region,
            "tracks": [],
            "count": 0,
            "available": False,
            "degraded": True,
        }


# ════════════════════════════════════════════
# M11.6 UNIFIED MUSIC INTELLIGENCE APIS
# ════════════════════════════════════════════

_YOUTUBE_DISALLOWED_HOSTS = (
    "youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "music.youtube.com",
    "googlevideo.com",
)


class IntelligenceRecommendPayload(BaseModel):
    mode: str = Field(default="for_you", min_length=1, max_length=64)
    region: str = Field(default="IN", min_length=2, max_length=32)
    language: Optional[str] = Field(default=None, max_length=64)
    allow_multilingual: bool = True
    allow_instrumental: bool = True
    query: Optional[str] = Field(default=None, max_length=500)
    exploration_ratio: float = Field(default=0.35, ge=0.0, le=1.0, allow_inf_nan=False)
    exclude_track_ids: Optional[List[str]] = Field(default=None, max_length=200)
    seed_track_id: Optional[str] = Field(default=None, max_length=200)
    limit: int = Field(default=12, ge=1, le=50)
    session_token: Optional[str] = Field(default=None, max_length=512)

    @field_validator("exploration_ratio")
    @classmethod
    def _validate_exploration_ratio(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("exploration_ratio must be a finite number between 0.0 and 1.0")
        return float(v)

    @field_validator("exclude_track_ids")
    @classmethod
    def _validate_exclude_track_ids(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        cleaned: List[str] = []
        for item in v:
            s = str(item or "").strip()
            if len(s) > 200:
                raise ValueError("exclude_track_ids entries must be at most 200 characters")
            if s:
                cleaned.append(s)
        return cleaned


class IntelligenceAudioAnalyzePayload(BaseModel):
    track_path: Optional[str] = Field(default=None, max_length=1024)
    file_path: Optional[str] = Field(default=None, max_length=1024)
    audio_url: Optional[str] = Field(default=None, max_length=2048)
    url: Optional[str] = Field(default=None, max_length=2048)
    track_id: Optional[str] = Field(default=None, max_length=256)
    license_id: Optional[str] = Field(default=None, max_length=128)
    source_id: Optional[str] = Field(default=None, max_length=128)
    session_token: Optional[str] = Field(default=None, max_length=512)


def _call_with_supported_kwargs(fn: Any, *args: Any, **kwargs: Any) -> Any:
    """Invoke `fn` passing positional args and only the kwargs it accepts, with minimal fallback."""
    filtered = {k: v for k, v in kwargs.items() if v is not None}
    try:
        sig = inspect.signature(fn)
        accepts_var_kw = any(
            p.kind == inspect.Parameter.VAR_KEYWORD
            for p in sig.parameters.values()
        )
        call_kw = filtered if accepts_var_kw else {k: v for k, v in filtered.items() if k in sig.parameters}
        return fn(*args, **call_kw)
    except TypeError:
        return fn(*args)


def _filter_excluded_tracks(tracks: List[Dict[str, Any]], exclude_ids: Sequence[str], limit: int) -> List[Dict[str, Any]]:
    if not exclude_ids:
        return tracks[:limit]
    excl = {str(x).strip() for x in exclude_ids if str(x).strip()}
    if not excl:
        return tracks[:limit]
    out: List[Dict[str, Any]] = []
    for t in tracks:
        tid = str(t.get("track_id") or t.get("id") or "").strip()
        if tid and tid in excl:
            continue
        out.append(t)
        if len(out) >= limit:
            break
    return out


_SPOTIFY_DISALLOWED_HOSTS = (
    "spotify.com",
    "open.spotify.com",
    "api.spotify.com",
    "scdn.co",
    "p.scdn.co",
)


def _is_youtube_or_unsafe_url(target: str) -> Optional[str]:
    """Return a rejection reason if `target` is a YouTube/Spotify URL, unsafe scheme, or SSRF target."""
    raw = str(target or "").strip()
    if not raw:
        return "Audio target path or URL is required."
    if raw.lower().startswith("spotify:"):
        return "Spotify URIs are never extracted or analyzed for raw audio."
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    if "://" in raw or scheme in ("data", "javascript", "vbscript", "file", "ftp", "gopher", "smb"):
        if scheme not in ("http", "https"):
            return "Only local audio files or verified http(s) URLs are permitted."
    if scheme not in ("http", "https"):
        return None
    host = (parsed.hostname or "").lower().strip(".")
    if not host:
        return "Invalid URL host."
    if any(host == h or host.endswith(f".{h}") for h in _YOUTUBE_DISALLOWED_HOSTS):
        return "YouTube URLs are never extracted or analyzed for raw audio."
    if any(host == h or host.endswith(f".{h}") for h in _SPOTIFY_DISALLOWED_HOSTS):
        return "Spotify URLs are never extracted or analyzed for raw audio."
    if (
        host in ("localhost", "localhost.localdomain", "metadata.google.internal")
        or host.endswith((".local", ".internal", ".localhost"))
        or host.isdigit()
        or any(
            part.startswith("0x") or (len(part) > 1 and part.startswith("0") and part.isdigit())
            for part in host.split(".")
        )
    ):
        return "Private or loopback URLs are not permitted."
    try:
        ip_obj = ipaddress.ip_address(host)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        ):
            return "Private or loopback URLs are not permitted."
    except ValueError:
        pass
    return None


@app.post("/intelligence/recommend")
def post_intelligence_recommend(payload: IntelligenceRecommendPayload, request: Request):
    """Unified Music Intelligence recommendation endpoint with safe fallback to discovery feed."""
    clean_mode = str(payload.mode or "for_you").strip().lower()
    if clean_mode not in _VALID_DISCOVERY_FEED_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid feed mode '{payload.mode}'. Must be one of: {', '.join(sorted(_VALID_DISCOVERY_FEED_MODES))}",
        )
    clean_region = str(payload.region or "IN").strip().upper() or "IN"
    exploration_ratio = max(0.0, min(1.0, float(payload.exploration_ratio)))
    exclude_ids = [str(x).strip() for x in (payload.exclude_track_ids or []) if str(x).strip()]
    user_id = _resolve_optional_user_id(payload.session_token, request)
    user_ctx = _extract_user_personalization_context(user_id)
    language = (
        (str(payload.language).strip().lower() if payload.language else None)
        or _region_to_language(payload.region)
        or (user_ctx["preferred_languages"][0] if user_ctx.get("preferred_languages") else None)
    )
    allow_multilingual = bool(payload.allow_multilingual)
    allow_instrumental = bool(payload.allow_instrumental)

    with _latency_span("music_intelligence", f"recommend_{clean_mode}"):
        rec_mod = _get_recommendations_module()
        engine = None
        engine_name = "discovery_feed_fallback"
        if rec_mod is not None:
            get_engine_fn = getattr(rec_mod, "get_unified_intelligence_engine", None)
            if callable(get_engine_fn):
                try:
                    engine = _call_with_supported_kwargs(get_engine_fn, user_id=user_id)
                except Exception:
                    engine = None
            if engine is None:
                engine_cls = getattr(rec_mod, "UnifiedMusicIntelligenceEngine", None)
                if engine_cls is not None:
                    try:
                        engine = engine_cls()
                    except Exception:
                        engine = None

        if engine is not None and callable(getattr(engine, "recommend", None)):
            try:
                res = _call_with_supported_kwargs(
                    engine.recommend,
                    mode=clean_mode,
                    region=clean_region,
                    query=payload.query,
                    exploration_ratio=exploration_ratio,
                    exclude_track_ids=exclude_ids,
                    seed_track_id=payload.seed_track_id,
                    limit=payload.limit,
                    user_id=user_id,
                    profile_dims=user_ctx.get("profile_16d"),
                    language=language,
                    allow_multilingual=allow_multilingual,
                    allow_instrumental=allow_instrumental,
                    seed_artists=user_ctx.get("seed_artists"),
                )
                raw_list = (
                    res.get("tracks") or res.get("results") or []
                    if isinstance(res, dict)
                    else list(res or [])
                )
                deduped = _deduplicate_provider_tracks(raw_list, limit=payload.limit + len(exclude_ids))
                tracks = _filter_excluded_tracks(deduped, exclude_ids, payload.limit)
                extra = {
                    k: v
                    for k, v in (res.items() if isinstance(res, dict) else ())
                    if k not in ("mode", "region", "tracks", "results", "count", "available", "degraded", "engine", "language", "allow_multilingual", "allow_instrumental")
                }
                return {
                    "ok": True,
                    "mode": clean_mode,
                    "region": clean_region,
                    "language": language,
                    "allow_multilingual": allow_multilingual,
                    "allow_instrumental": allow_instrumental,
                    "query": payload.query,
                    "exploration_ratio": exploration_ratio,
                    "tracks": tracks,
                    "count": len(tracks),
                    "engine": (res.get("engine") if isinstance(res, dict) and res.get("engine") else "unified_music_intelligence"),
                    "available": bool(tracks),
                    "degraded": False,
                    **extra,
                }
            except Exception:
                pass

        # Safe fallback to generate_discovery_feed / get_music_feed
        fn = getattr(rec_mod, "generate_discovery_feed", None) if rec_mod is not None else None
        if callable(fn):
            try:
                res = _call_with_supported_kwargs(
                    fn,
                    mode=clean_mode,
                    region=clean_region,
                    limit=payload.limit + len(exclude_ids),
                    user_id=user_id,
                    profile_dims=user_ctx.get("profile_16d"),
                    language=language,
                    allow_multilingual=allow_multilingual,
                    allow_instrumental=allow_instrumental,
                    seed_artists=user_ctx.get("seed_artists"),
                    query=payload.query,
                    exploration_ratio=exploration_ratio,
                    exclude_track_ids=exclude_ids,
                    seed_track_id=payload.seed_track_id,
                )
                raw_list = (
                    res.get("tracks") or res.get("results") or []
                    if isinstance(res, dict)
                    else list(res or [])
                )
                deduped = _deduplicate_provider_tracks(raw_list, limit=payload.limit + len(exclude_ids))
                tracks = _filter_excluded_tracks(deduped, exclude_ids, payload.limit)
                return {
                    "ok": True,
                    "mode": clean_mode,
                    "region": clean_region,
                    "language": language,
                    "allow_multilingual": allow_multilingual,
                    "allow_instrumental": allow_instrumental,
                    "query": payload.query,
                    "exploration_ratio": exploration_ratio,
                    "tracks": tracks,
                    "count": len(tracks),
                    "engine": engine_name,
                    "available": bool(tracks),
                    "degraded": not bool(tracks),
                }
            except Exception:
                pass

        feed_res = get_music_feed(
            request=request,
            mode=clean_mode,
            region=clean_region,
            limit=payload.limit,
            session_token=payload.session_token,
        )
        tracks = _filter_excluded_tracks(list(feed_res.get("tracks") or []), exclude_ids, payload.limit)
        return {
            "ok": True,
            "mode": clean_mode,
            "region": clean_region,
            "language": language,
            "allow_multilingual": allow_multilingual,
            "allow_instrumental": allow_instrumental,
            "query": payload.query,
            "exploration_ratio": exploration_ratio,
            "tracks": tracks,
            "count": len(tracks),
            "engine": engine_name,
            "available": bool(tracks),
            "degraded": bool(feed_res.get("degraded", not tracks)),
        }


@app.get("/intelligence/profile")
def get_intelligence_profile(
    request: Request,
    session_token: Optional[str] = None,
):
    """Return authenticated user's evolving taste profile with GenomeSnapshot fallback."""
    user_id = _require_authenticated_user(session_token, request)

    try:
        te_mod = sys.modules.get("taste_evolution")
        if te_mod is None:
            import taste_evolution as te_mod  # type: ignore
        get_fn = getattr(te_mod, "get_evolving_taste_profile", None) if te_mod is not None else None
        if callable(get_fn):
            prof = _call_with_supported_kwargs(get_fn, user_id=user_id)
            if isinstance(prof, dict) and prof:
                return {
                    "ok": True,
                    "source": "evolving_taste_profile",
                    **prof,
                    "user_id": user_id,
                }
    except Exception:
        pass

    user_ctx = _extract_user_personalization_context(user_id)
    with SessionLocal() as db_session:
        snap = (
            db_session.query(GenomeSnapshot)
            .filter(GenomeSnapshot.user_id == user_id)
            .order_by(GenomeSnapshot.taken_at.desc())
            .first()
        )
        if snap is not None:
            archetype_id = snap.archetype_id if snap.archetype_id in ARCHETYPES else 2
            genome_dict = snap.genome_json if isinstance(snap.genome_json, dict) else {}
            return {
                "ok": True,
                "user_id": user_id,
                "source": "genome_snapshot",
                "archetype_id": archetype_id,
                "archetype": ARCHETYPES[archetype_id]["name"],
                "region": snap.region or "global_english",
                "dimensions_16d": user_ctx.get("profile_16d") or genome_dict,
                "preferred_languages": user_ctx.get("preferred_languages", []),
                "seed_artists": user_ctx.get("seed_artists", []),
                "updated_at": snap.taken_at.isoformat() if snap.taken_at else None,
            }

    return {
        "ok": True,
        "user_id": user_id,
        "source": "default",
        "dimensions_16d": user_ctx.get("profile_16d") or {},
        "preferred_languages": user_ctx.get("preferred_languages", []),
        "seed_artists": user_ctx.get("seed_artists", []),
        "updated_at": None,
    }


@app.post("/intelligence/audio/analyze")
def post_intelligence_audio_analyze(payload: IntelligenceAudioAnalyzePayload, request: Request):
    """Analyze a legitimate local or verified CC-licensed audio track; reject YouTube/external URLs."""
    _require_authenticated_user(payload.session_token, request)
    target = str(
        payload.track_path or payload.file_path or payload.audio_url or payload.url or ""
    ).strip()
    if not target:
        raise HTTPException(status_code=400, detail="track_path or audio_url is required.")

    rejection = _is_youtube_or_unsafe_url(target)
    if rejection:
        raise HTTPException(status_code=400, detail=rejection)

    parsed = urlparse(target)
    is_http = (parsed.scheme or "").lower() in ("http", "https")

    try:
        import audio_feature_extractor as afe_mod  # type: ignore
    except Exception:
        afe_mod = None

    analyze_fn = getattr(afe_mod, "analyze_legitimate_audio_track", None) if afe_mod is not None else None

    if is_http:
        # Only allow verified CC-licensed Jamendo stream URLs validated by audio_feature_extractor;
        # never trust client-supplied license_id alone or fetch arbitrary external URLs (zero SSRF).
        validate_url_fn = getattr(afe_mod, "_validate_jamendo_cc_url", None) if afe_mod is not None else None
        if not callable(analyze_fn) or not callable(validate_url_fn):
            raise HTTPException(
                status_code=400,
                detail="Unverified external URLs are rejected; provide a local audio file or verified CC-licensed track.",
            )
        url_ok, url_reason = validate_url_fn(target)
        if not url_ok:
            raise HTTPException(
                status_code=400,
                detail=f"Rejected external audio URL: {url_reason}",
            )
        try:
            try:
                res = analyze_fn(
                    {
                        "audio_url": target,
                        "track_id": payload.track_id,
                        "license_id": payload.license_id,
                        "source_id": payload.source_id,
                    },
                    allow_remote_cc=True,
                )
            except TypeError:
                res = _call_with_supported_kwargs(
                    analyze_fn,
                    track_path=target,
                    audio_url=target,
                    track_id=payload.track_id,
                    license_id=payload.license_id,
                    source_id=payload.source_id,
                )
            if isinstance(res, dict) and res.get("verified_audio_analysis") is False:
                raise HTTPException(status_code=400, detail=res.get("reason") or "Audio analysis not permitted for this source.")
            return {"ok": True, "verified_audio_analysis": True, **(res if isinstance(res, dict) else {"result": res})}
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception:
            raise HTTPException(status_code=400, detail="Could not analyze audio URL.")

    # Local file resolution: enforce allowed_roots BEFORE any filesystem existence check (no oracle).
    real_audio_root = (BASE_DIR.parent / "frontend" / "real-audio").resolve()
    allowed_roots = (
        (BASE_DIR / "data").resolve(),
        real_audio_root,
    )
    if target.startswith("/real-audio/"):
        resolved = (BASE_DIR.parent / "frontend" / target.lstrip("/")).resolve()
        if not resolved.is_relative_to(real_audio_root):
            raise HTTPException(status_code=400, detail="Invalid local audio path.")
    else:
        resolved = Path(target).resolve()

    if not any(resolved.is_relative_to(root) for root in allowed_roots):
        raise HTTPException(status_code=400, detail="Audio path is outside permitted local audio directories.")

    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=400, detail="Local audio file not found.")

    if callable(analyze_fn):
        try:
            try:
                res = analyze_fn(str(resolved))
            except TypeError:
                res = _call_with_supported_kwargs(
                    analyze_fn,
                    track_path=str(resolved),
                    file_path=str(resolved),
                    track_id=payload.track_id,
                    license_id=payload.license_id,
                    source_id=payload.source_id,
                )
            if isinstance(res, dict) and res.get("verified_audio_analysis") is False:
                raise HTTPException(status_code=400, detail=res.get("reason") or "Audio analysis not permitted.")
            return {"ok": True, "verified_audio_analysis": True, **(res if isinstance(res, dict) else {"result": res})}
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception:
            raise HTTPException(status_code=400, detail="Could not analyze audio file.")

    allowed_roots = (
        (BASE_DIR / "data").resolve(),
        real_audio_root,
    )
    if not any(resolved.is_relative_to(root) for root in allowed_roots):
        raise HTTPException(status_code=400, detail="Audio path is outside permitted local audio directories.")

    extract_fn = getattr(afe_mod, "extract_audio_features", None) if afe_mod is not None else None
    if not callable(extract_fn):
        raise HTTPException(status_code=503, detail="Audio feature extractor is unavailable.")

    try:
        features = extract_fn(resolved)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not analyze audio file.")

    return {
        "ok": True,
        "verified_audio_analysis": True,
        "source": "local_audio_dsp",
        "track_id": payload.track_id,
        **features,
    }


# ════════════════════════════════════════════
# MAIN ENTRY POINT
# ════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    
    
    print("\n" + "="*50)
    print("🎵 MUSIC TASTE GENOME API v3.0")
    print("="*50)
    print("Features:")
    print("  ✅ Quiz Analysis (Multiple Paths)")
    print("  ✅ Adaptive Questions")
    print("  ✅ Audio Clip Ratings")
    print("  ✅ User Compatibility")
    print("  ✅ Viral Share Links")
    print("  ✅ City Leaderboards")
    print("  ✅ Email Notifications")
    print("  ✅ Spotify Integration")
    print("="*50 + "\n")
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8010")),
        reload=not _is_production_environment(),
        log_level="info"
    )
