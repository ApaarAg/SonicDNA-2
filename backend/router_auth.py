"""
router_auth.py
==============
Shared authentication and authorization helpers for SonicDNA secondary routers.

Uses late module lookup (`sys.modules`) to delegate to `main.resolve_session_token`
and `main._require_admin_token` without introducing circular imports.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
from typing import Any, Optional

from fastapi import HTTPException, Request, status


def _is_production_environment() -> bool:
    env = (
        os.getenv("SONICDNA_ENV")
        or os.getenv("APP_ENV")
        or os.getenv("ENV")
        or os.getenv("ENVIRONMENT")
        or os.getenv("NODE_ENV")
        or ""
    ).strip().lower()
    return env in {"prod", "production"}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _get_main_module() -> Optional[Any]:
    return sys.modules.get("main") or sys.modules.get("backend.main")


def _extract_session_token(
    request: Request,
    session_token: Optional[str] = None,
) -> Optional[str]:
    """Extract session token from explicit arg, Authorization header, X-Session-Token, or query param."""
    if session_token and session_token.strip():
        return session_token.strip()

    auth_header = (request.headers.get("authorization") or "").strip()
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token

    header_token = (request.headers.get("x-session-token") or "").strip()
    if header_token:
        return header_token

    query_token = (request.query_params.get("session_token") or "").strip()
    if query_token:
        return query_token

    return None


def _get_session_secret() -> str:
    main_mod = _get_main_module()
    if main_mod is not None:
        secret = (
            getattr(main_mod, "SESSION_TOKEN_SECRET", None)
            or getattr(main_mod, "SESSION_SECRET", None)
            or ""
        ).strip()
        if secret:
            return secret

    env_secret = (os.getenv("SESSION_TOKEN_SECRET") or "").strip()
    if env_secret:
        return env_secret

    if _is_production_environment():
        return ""
    return "sonicdna-local-session-secret"


def _lookup_user_record(user_id: str) -> tuple[bool, Optional[dict[str, Any]]]:
    """Return `(db_available, user_dict)`; fail closed on DB errors after import."""
    try:
        import app_database  # local import avoids circular dependency
    except ModuleNotFoundError:
        return False, None
    try:
        return True, app_database.get_user_by_id(user_id)
    except Exception:
        return True, None


def _verify_signed_token_fallback(token: str) -> Optional[str]:
    secret = _get_session_secret()
    if not secret:
        return None
    try:
        prefix, payload, sig = token.split(".", 2)
        if prefix != "sd1" or not payload or not sig:
            return None
        expected = hmac.new(
            secret.encode("utf-8"),
            payload.encode("ascii"),
            hashlib.sha256,
        ).digest()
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
            db_ok, user = _lookup_user_record(uid)
            if db_ok:
                if not user:
                    return None
                if int(user.get("token_version") or 1) != ver:
                    return None
                return str(user["id"])
            return uid

        # Legacy raw-UUID/seed token compatibility: enforce token_version == 1 when user exists
        db_ok, user = _lookup_user_record(decoded)
        if db_ok and user is not None:
            if int(user.get("token_version") or 1) != 1:
                return None
            return str(user["id"])
        return decoded
    except Exception:
        return None


def verify_session_token(token: Optional[str]) -> Optional[str]:
    """Verify a session token using main.resolve_session_token when loaded, else fallback."""
    if not token or not token.strip():
        return None
    cleaned = token.strip()
    main_mod = _get_main_module()
    resolver = getattr(main_mod, "resolve_session_token", None) if main_mod is not None else None
    if callable(resolver):
        return resolver(cleaned)
    return _verify_signed_token_fallback(cleaned)


def require_authenticated_user(
    request: Request,
    session_token: Optional[str] = None,
    expected_user_id: Optional[str] = None,
) -> str:
    """
    Verify the caller's session token and optionally enforce ownership (`expected_user_id`).

    Raises:
        401 Unauthorized when the token is missing, invalid, or expired.
        403 Forbidden when `expected_user_id` does not match the authenticated user.
    """
    token = _extract_session_token(request, session_token=session_token)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid session token.",
        )

    user_id = verify_session_token(token)

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        )

    if expected_user_id is not None and str(user_id).lower() != str(expected_user_id).lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: session user does not match requested user.",
        )

    return str(user_id)


def require_admin_request(request: Request) -> None:
    """
    Require a valid admin token via `X-Admin-Token` or `Authorization: Bearer`.

    Checks `SONICDNA_ADMIN_TOKEN` and `ADMIN_API_TOKEN` using constant-time comparison.
    Fails closed (403) when no admin token is configured, and returns 401 when missing/invalid.
    """
    expected = (
        os.getenv("SONICDNA_ADMIN_TOKEN")
        or os.getenv("ADMIN_API_TOKEN")
        or ""
    ).strip()

    if not expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access is disabled: admin token is not configured.",
        )

    main_mod = _get_main_module()
    main_admin_check = getattr(main_mod, "_require_admin_token", None) if main_mod is not None else None
    if callable(main_admin_check) and (os.getenv("SONICDNA_ADMIN_TOKEN") or "").strip():
        main_admin_check(request)
        return

    provided = (request.headers.get("x-admin-token") or "").strip()
    if not provided:
        auth_header = (request.headers.get("authorization") or "").strip()
        if auth_header.lower().startswith("bearer "):
            provided = auth_header[7:].strip()

    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin token.",
        )
