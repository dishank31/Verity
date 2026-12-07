"""FastAPI authentication and tenant authorization dependencies."""
from fastapi import Depends, HTTPException, status

try:
    from models.user import User
    from utils.auth import (
        enforce_business_access,
        get_current_business_id,
        get_current_user,
    )
except ImportError:
    from ..models.user import User
    from ..utils.auth import (
        enforce_business_access,
        get_current_business_id,
        get_current_user,
    )


def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated active user or raise 403."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account.",
        )
    return current_user


def require_business_access(
    business_id: int,
    current_business_id: int = Depends(get_current_business_id),
) -> int:
    """Dependency enforcing that path/query `business_id` belongs to the caller."""
    enforce_business_access(business_id, current_business_id)
    return current_business_id


__all__ = [
    "get_current_user",
    "get_current_active_user",
    "get_current_business_id",
    "enforce_business_access",
    "require_business_access",
]
