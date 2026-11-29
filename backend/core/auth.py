from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, jsonify, request
from psycopg import Error as PsycopgError

from core.repository import get_user_by_id

TOKEN_EXPIRY = timedelta(days=1)


def _secret_key() -> str:
    key = os.getenv("JWT_SECRET", "")
    if len(key.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET is not configured securely.")
    return key


def validate_jwt_config() -> None:
    _secret_key()


def generate_token(user_id: int | str, role: str) -> str:
    try:
        user_id = int(user_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("user_id must be a positive integer") from exc
    if user_id <= 0 or not isinstance(role, str) or not role.strip():
        raise ValueError("A valid user ID and role are required")
    now = datetime.now(timezone.utc)
    payload = {
        "exp": now + TOKEN_EXPIRY,
        "iat": now,
        "sub": str(user_id),
        "role": role.strip(),
    }
    return jwt.encode(payload, _secret_key(), algorithm="HS256")


def require_auth(f=None, *, roles: tuple[str, ...] | None = None):
    """Validate JWT and resolve the current active user from PostgreSQL."""
    def decorate(view):
        @wraps(view)
        def decorated(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            parts = header.split()
            if len(parts) != 2 or parts[0].lower() != "bearer":
                return jsonify({"error": {"code": "UNAUTHENTICATED", "message": "Authentication is required."}}), 401
            try:
                claims = jwt.decode(
                    parts[1], _secret_key(), algorithms=["HS256"],
                    options={"require": ["exp", "iat", "sub", "role"]},
                )
                subject = claims.get("sub")
                token_role = claims.get("role")
                if not isinstance(subject, str) or not re.fullmatch(r"[1-9][0-9]*", subject):
                    raise jwt.InvalidTokenError("Invalid subject")
                if token_role not in {"student", "teacher", "admin"}:
                    raise jwt.InvalidTokenError("Invalid role")
                user = get_user_by_id(subject)
            except jwt.ExpiredSignatureError:
                return jsonify({"error": {"code": "UNAUTHENTICATED", "message": "Authentication is required."}}), 401
            except jwt.InvalidTokenError:
                return jsonify({"error": {"code": "UNAUTHENTICATED", "message": "Authentication is required."}}), 401
            except RuntimeError:
                current_app.logger.exception("JWT verification is unavailable")
                return jsonify({"error": {"code": "SERVICE_UNAVAILABLE", "message": "Authentication is temporarily unavailable."}}), 503
            except PsycopgError:
                current_app.logger.exception("Could not verify authenticated account")
                return jsonify({"error": {"code": "SERVICE_UNAVAILABLE", "message": "Authentication is temporarily unavailable."}}), 503
            except Exception:
                current_app.logger.exception("Could not verify authenticated account")
                return jsonify({"error": {"code": "SERVICE_UNAVAILABLE", "message": "Authentication is temporarily unavailable."}}), 503

            if not user or not user["is_active"]:
                return jsonify({"error": {"code": "UNAUTHENTICATED", "message": "Authentication is required."}}), 401
            if roles and user["role"] not in roles:
                return jsonify({"error": {"code": "FORBIDDEN", "message": "This account cannot access this resource."}}), 403
            return view(user, *args, **kwargs)
        return decorated

    return decorate(f) if f is not None else decorate
