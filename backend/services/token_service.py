"""JWT access token service using PyJWT.

Access tokens are short-lived and contain only non-sensitive claims:
sub (user id), type, iat, exp, jti. No business data is embedded.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt

try:
    from config import settings
except ImportError:
    from ..config import settings

TOKEN_TYPE_ACCESS = "access"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(user_id: int, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed short-lived JWT access token for a user."""
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    now = _now()
    payload = {
        "sub": str(user_id),
        "type": TOKEN_TYPE_ACCESS,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate an access token.

    Raises jwt.PyJWTError subclasses on failure. Caller must also
    verify the `type` claim equals TOKEN_TYPE_ACCESS.
    """
    return jwt.decode(
        token,
        settings.JWT_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "type", "iat", "exp", "jti"]},
    )
