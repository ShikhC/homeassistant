"""Password hashing, signed session cookies, and FastAPI role-based access control."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Callable

from fastapi import Cookie, Depends, HTTPException, Request, status

COOKIE_NAME = "farm_session"
SESSION_TTL_S = 14 * 24 * 3600  # 14 days for phone PWA convenience
PBKDF2_ITERS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERS)
    return f"pbkdf2_sha256${PBKDF2_ITERS}${salt}${base64.urlsafe_b64encode(dk).decode('ascii')}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iters_s, salt, digest_b64 = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iters_s))
        expected = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


def create_session_token(user_id: int, secret_key: str, ttl_s: int = SESSION_TTL_S) -> str:
    payload = {"uid": user_id, "exp": int(time.time()) + ttl_s}
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def decode_session_token(token: str, secret_key: str) -> int | None:
    try:
        raw, sig = token.split(".", 1)
        expected = hmac.new(secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return int(payload["uid"])
    except Exception:
        return None


def get_current_user(
    request: Request,
    farm_session: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> dict[str, Any]:
    token: str | None = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    if not token:
        token = farm_session
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not logged in")

    secret = request.app.state.settings.secret_key
    uid = decode_session_token(token, secret)
    if uid is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or invalid")

    user = request.app.state.db.get_user_by_id(uid)
    if not user or not user["active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account disabled")
    user.pop("password_hash", None)
    return user


def require_roles(*allowed_roles: str) -> Callable[..., dict[str, Any]]:
    allowed = set(allowed_roles)

    def _dep(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user["role"] not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user['role']}' is not permitted for this action",
            )
        return user

    return _dep


def ensure_zones_allowed(user: dict[str, Any], zones: list[int]) -> list[int]:
    allowed = set(user["allowed_zones"])
    bad = [z for z in zones if z not in allowed]
    if bad:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Not permitted to access zone(s): {bad}",
        )
    return zones
