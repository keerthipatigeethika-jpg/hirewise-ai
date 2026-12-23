"""Security helpers for password hashing and signed session tokens.

Uses Python's built-in `hashlib.scrypt` (strong, salted, memory-hard hashing)
and HMAC-SHA256 signed tokens so authentication has zero fragile native dependencies.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time

from app.core.config import get_settings


def hash_password(password: str) -> str:
    """Hash a plain-text password with a unique random salt using scrypt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
    )
    return f"scrypt${base64.b64encode(salt).decode()}${base64.b64encode(derived).decode()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a password against a stored scrypt hash in constant time."""
    try:
        scheme, salt_b64, hash_b64 = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64.encode())
        expected = base64.b64decode(hash_b64.encode())
    except (ValueError, TypeError):
        return False

    actual = hashlib.scrypt(
        plain_password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
    )
    return hmac.compare_digest(actual, expected)


def create_access_token(user_id: int, email: str, expires_in_seconds: int = 86400) -> str:
    """Create a signed expiring bearer token for a logged-in recruiter."""
    settings = get_settings()
    payload = {
        "sub": user_id,
        "email": email,
        "exp": int(time.time()) + expires_in_seconds,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        raw.encode("ascii"),
        hashlib.sha256,
    ).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{raw}.{sig_b64}"


def decode_access_token(token: str) -> dict | None:
    """Validate token signature and expiration; return payload or None if invalid."""
    settings = get_settings()
    try:
        raw, sig_b64 = token.split(".", 1)
    except ValueError:
        return None

    expected_sig = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        raw.encode("ascii"),
        hashlib.sha256,
    ).digest()
    expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
    if not hmac.compare_digest(sig_b64, expected_b64):
        return None

    try:
        padded = raw + "=" * (-len(raw) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return None

    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload
