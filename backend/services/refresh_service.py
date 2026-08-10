"""Refresh token service.

Refresh tokens are cryptographically random opaque strings. Only their
SHA-256 hash is stored in the database. The actual token is delivered to
the client in an HttpOnly cookie.

Implements rotation with reuse detection:
- On refresh, the presented token's session is validated.
- The old session is revoked and a new session (with a new token) is created.
- If a revoked/expired token is presented again (reuse), the whole session
  family for that user is revoked.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from sqlmodel import Session, select

try:
    from config import settings
    from models.auth_session import AuthSession
    from models.user import User
except ImportError:
    from ..config import settings
    from ..models.auth_session import AuthSession
    from ..models.user import User


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalize a datetime to timezone-aware UTC (SQLite returns naive)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> str:
    """Return a new cryptographically random opaque refresh token."""
    return secrets.token_urlsafe(48)


def create_session(
    session: Session,
    user_id: int,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Tuple[AuthSession, str]:
    """Create a new auth session and return (session_record, raw_refresh_token)."""
    raw_token = generate_refresh_token()
    record = AuthSession(
        user_id=user_id,
        refresh_token_hash=_hash_token(raw_token),
        created_at=_now(),
        expires_at=_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        last_used_at=_now(),
        user_agent=user_agent,
        ip_address=ip_address,
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return record, raw_token


def _get_session_by_token(session: Session, raw_token: str) -> Optional[AuthSession]:
    token_hash = _hash_token(raw_token)
    return session.exec(
        select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
    ).first()


def revoke_session(session: Session, record: AuthSession, replaced_by: Optional[int] = None) -> None:
    record.revoked_at = _now()
    if replaced_by is not None:
        record.replaced_by = replaced_by
    session.add(record)
    session.commit()


def revoke_all_user_sessions(session: Session, user_id: int) -> int:
    """Revoke every active session for a user. Returns count revoked."""
    records = session.exec(
        select(AuthSession).where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),  # type: ignore
        )
    ).all()
    now = _now()
    count = 0
    for r in records:
        r.revoked_at = now
        session.add(r)
        count += 1
    session.commit()
    return count


def rotate_refresh_token(
    session: Session,
    raw_token: str,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Tuple[Optional[User], Optional[str], Optional[str]]:
    """Validate and rotate a refresh token.

    Returns (user, new_raw_refresh_token, error).
    On success error is None. On failure user/new token are None and error
    is a generic message safe to return to the client.
    """
    record = _get_session_by_token(session, raw_token)
    generic_error = "Invalid or expired refresh token."

    if record is None:
        return None, None, generic_error

    now = _now()

    # Reuse detection: token already revoked -> possible theft.
    if record.revoked_at is not None:
        # Revoke the entire session family for this user.
        revoke_all_user_sessions(session, record.user_id)
        return None, None, generic_error

    # Expired token.
    if _as_aware(record.expires_at) < now:
        revoke_session(session, record)
        return None, None, generic_error

    # Valid: rotate.
    user = session.get(User, record.user_id)
    if user is None or not user.is_active:
        revoke_session(session, record)
        return None, None, generic_error

    # Create the replacement session first so we can link replaced_by.
    new_record, new_raw_token = create_session(
        session, user_id=user.id, user_agent=user_agent, ip_address=ip_address
    )
    # Revoke the old session, pointing to its replacement.
    revoke_session(session, record, replaced_by=new_record.id)

    # Touch last_used_at on the new record.
    new_record.last_used_at = now
    session.add(new_record)
    session.commit()

    return user, new_raw_token, None
