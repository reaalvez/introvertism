"""PBKDF2-HMAC-SHA256 password verification and signed HMAC-SHA256 Bearer tokens (PRD FR-AUTH-2)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError
from app.core.security import Role


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored `pbkdf2_sha256$<iters>$<salt>$<digest>` hash."""
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = _b64url_decode(parts[2])
        expected_digest = _b64url_decode(parts[3])
    except Exception:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected_digest)


def create_access_token(
    *,
    user_id: int,
    email: str,
    role: Role,
    department_ids: list[int],
    settings: Settings | None = None,
) -> tuple[str, int]:
    """Mint a signed HS256 JWT access token and return `(token, expires_in_seconds)`."""
    cfg = settings or get_settings()
    now = int(time.time())
    expires_in = cfg.auth_access_token_expire_minutes * 60
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role.value,
        "dept_ids": department_ids,
        "iat": now,
        "exp": now + expires_in,
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(cfg.auth_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"
    return token, expires_in


def decode_access_token(token: str, *, settings: Settings | None = None) -> dict[str, Any]:
    """Verify HS256 JWT signature and expiry, returning the decoded claims dict."""
    cfg = settings or get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise UnauthorizedError("Malformed bearer token.")

    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(cfg.auth_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        provided_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise UnauthorizedError("Invalid token signature encoding.") from exc

    if not hmac.compare_digest(expected_sig, provided_sig):
        raise UnauthorizedError("Invalid access token signature.")

    try:
        claims: dict[str, Any] = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise UnauthorizedError("Invalid token payload.") from exc

    exp = claims.get("exp")
    if not isinstance(exp, int) or exp < int(time.time()):
        raise UnauthorizedError("Access token has expired.")

    return claims
