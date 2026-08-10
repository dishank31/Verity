"""Authentication dependencies for FastAPI.

`get_current_user` validates the Bearer access token and returns the
authenticated User. `get_current_business_id` provides tenant isolation:
every business-owned query must be scoped through this id, never through
a client-supplied business_id.
"""
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel import Session, select

try:
    from db import get_session
    from models.user import User
    from models.business import Business
    from services.token_service import decode_access_token, TOKEN_TYPE_ACCESS
except ImportError:
    from ..db import get_session
    from ..models.user import User
    from ..models.business import Business
    from ..services.token_service import decode_access_token, TOKEN_TYPE_ACCESS

# Use HTTPBearer so we control the error and don't auto-redirect.
_bearer_scheme = HTTPBearer(auto_error=False)

_credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    session: Session = Depends(get_session),
) -> User:
    """Validate the Bearer access token and return the authenticated user."""
    if credentials is None or not credentials.credentials:
        raise _credentials_exception

    token = credentials.credentials
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError:
        raise _credentials_exception

    # Enforce token type so refresh/other tokens can't be used as access tokens.
    if payload.get("type") != TOKEN_TYPE_ACCESS:
        raise _credentials_exception

    sub = payload.get("sub")
    if sub is None:
        raise _credentials_exception

    try:
        user_id = int(sub)
    except (TypeError, ValueError):
        raise _credentials_exception

    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise _credentials_exception

    return user


def get_current_business_id(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> int:
    """Return the authenticated user's business id for tenant isolation.

    Raises 403 if the user has no business or the business is inactive.
    """
    if current_user.business_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No business associated with this account.",
        )
    business = session.get(Business, current_user.business_id)
    if business is None or not business.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Business is inactive or not found.",
        )
    return current_user.business_id


def enforce_business_access(
    requested_business_id: int,
    current_business_id: int,
) -> None:
    """Raise 403 if the requested business_id is not the caller's own.

    Use this on any endpoint that takes a business_id path/body param so a
    user from Business A can never read or act on Business B's data.
    """
    if requested_business_id != current_business_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this business.",
        )
