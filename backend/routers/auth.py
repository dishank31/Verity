from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlmodel import Session, select
from slowapi import Limiter
from slowapi.util import get_remote_address

try:
    from config import settings as _settings
except ImportError:
    from ..config import settings as _settings

limiter = Limiter(key_func=get_remote_address, enabled=_settings.RATE_LIMIT_ENABLED)

try:
    from config import settings
    from db import get_session
    from models.business import Business
    from models.user import User
    from schemas.auth import (
        RegisterRequest, LoginRequest, AuthResponse, RegisterResponse,
        MeResponse, MessageResponse, BusinessPublic, UserPublic,
    )
    from utils.security import hash_password, verify_password
    from utils.business_id import business_uid_base, format_uid
    from utils.auth import get_current_user
    from services.token_service import create_access_token
    from services.refresh_service import (
        create_session, rotate_refresh_token,
        revoke_all_user_sessions, _hash_token,
    )
    from models.auth_session import AuthSession, UserIdentity
    from services.google_oauth import verify_google_id_token, is_configured as google_configured
    from schemas.auth import GoogleAuthRequest
except ImportError:
    from ..config import settings
    from ..db import get_session
    from ..models.business import Business
    from ..models.user import User
    from ..schemas.auth import (
        RegisterRequest, LoginRequest, AuthResponse, RegisterResponse,
        MeResponse, MessageResponse, BusinessPublic, UserPublic,
    )
    from ..utils.security import hash_password, verify_password
    from ..utils.business_id import business_uid_base, format_uid
    from ..utils.auth import get_current_user
    from ..services.token_service import create_access_token
    from ..services.refresh_service import (
        create_session, rotate_refresh_token,
        revoke_all_user_sessions, _hash_token,
    )
    from ..models.auth_session import AuthSession, UserIdentity
    from ..services.google_oauth import verify_google_id_token, is_configured as google_configured
    from ..schemas.auth import GoogleAuthRequest

router = APIRouter(prefix="/auth", tags=["auth"])

GENERIC_LOGIN_ERROR = "Invalid Business ID or password."


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=settings.REFRESH_COOKIE_NAME, path="/")


def _business_public(b: Business) -> BusinessPublic:
    return BusinessPublic(
        id=b.id,
        business_uid=b.business_uid or "",
        name=b.name,
        owner_name=b.owner_name,
        business_type=b.business_type,
        industry=b.industry,
        city=b.city,
        state=b.state,
        verification_status=b.verification_status,
    )


def _user_public(u: User) -> UserPublic:
    return UserPublic(email=u.email, phone=u.phone, is_verified=u.is_verified)


def _generate_unique_uid(session: Session, business_name: Optional[str],
                         city: Optional[str]) -> str:
    """Generate a memorable, unique Business ID like VRT-SHARM-MUM-01.

    Derived from the business name + city so it is relatable to the owner;
    a numeric suffix guarantees uniqueness.
    """
    base = business_uid_base(business_name, city)
    for seq in range(1, 100):
        uid = format_uid(base, seq)
        existing = session.exec(
            select(Business).where(Business.business_uid == uid)
        ).first()
        if not existing:
            return uid
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique Business ID. Please try again.",
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def register(payload: RegisterRequest, response: Response, request: Request,
             session: Session = Depends(get_session)):
    normalized_email = payload.email.strip().lower()
    # Uniqueness checks
    existing_email = session.exec(select(User).where(User.email == normalized_email)).first()
    if existing_email:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="An account with this email already exists.")

    business_uid = _generate_unique_uid(session, payload.business_name, payload.city)

    business = Business(
        business_uid=business_uid,
        name=payload.business_name,
        owner_name=payload.owner_name,
        business_type=payload.business_type,
        industry=payload.industry,
        city=payload.city,
        area=payload.area,
        state=payload.state,
        pincode=payload.pincode,
        address=payload.address,
        gstin=payload.gstin,
        udyam_number=payload.udyam_number,
        phone=payload.phone,
        email=normalized_email,
        verification_status="UNVERIFIED",
        is_active=True,
    )
    session.add(business)
    session.flush()  # get business.id without committing

    user = User(
        business_id=business.id,
        name=payload.owner_name,
        email=normalized_email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        is_active=True,
        is_verified=False,
    )
    session.add(user)
    session.commit()  # single atomic commit: business + user together
    session.refresh(business)
    session.refresh(user)

    # Create session + tokens
    auth_session, raw_refresh = create_session(
        session, user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    access_token = create_access_token(user.id)
    _set_refresh_cookie(response, raw_refresh)

    return RegisterResponse(
        business_uid=business_uid,
        message="Registration successful. Save your Business ID — you'll use it to log in.",
        user=_user_public(user),
        business=_business_public(business),
    )


@router.post("/login", response_model=AuthResponse)
@limiter.limit("10/minute")
def login(payload: LoginRequest, response: Response, request: Request,
          session: Session = Depends(get_session)):
    # Normalise: uppercase, strip spaces, and remove any stray separators users may type.
    raw_uid = payload.business_id.strip().upper().replace(" ", "")
    business = session.exec(
        select(Business).where(Business.business_uid == raw_uid)
    ).first()
    if business is None or not business.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=GENERIC_LOGIN_ERROR)

    user = session.exec(
        select(User).where(User.business_id == business.id)
    ).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=GENERIC_LOGIN_ERROR)

    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=GENERIC_LOGIN_ERROR)

    user.last_login_at = datetime.now(timezone.utc)
    session.add(user)
    session.commit()

    auth_session, raw_refresh = create_session(
        session, user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    access_token = create_access_token(user.id)
    _set_refresh_cookie(response, raw_refresh)

    return AuthResponse(
        access_token=access_token,
        user=_user_public(user),
        business=_business_public(business),
    )


@router.post("/refresh", response_model=AuthResponse)
@limiter.limit("30/minute")
def refresh(response: Response, request: Request, session: Session = Depends(get_session)):
    raw_token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid or expired refresh token.")

    user, new_raw, error = rotate_refresh_token(
        session, raw_token,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    if error:
        _clear_refresh_cookie(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=error)

    business = session.get(Business, user.business_id)
    access_token = create_access_token(user.id)
    _set_refresh_cookie(response, new_raw)

    return AuthResponse(
        access_token=access_token,
        user=_user_public(user),
        business=_business_public(business),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response, request: Request, session: Session = Depends(get_session)):
    raw_token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if raw_token:
        token_hash = _hash_token(raw_token)
        record = session.exec(
            select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
        ).first()
        if record and record.revoked_at is None:
            record.revoked_at = datetime.now(timezone.utc)
            session.add(record)
            session.commit()
    _clear_refresh_cookie(response)
    return MessageResponse(message="Logged out successfully.")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(response: Response, current_user: User = Depends(get_current_user),
               session: Session = Depends(get_session)):
    revoke_all_user_sessions(session, current_user.id)
    _clear_refresh_cookie(response)
    return MessageResponse(message="Logged out from all devices.")


@router.get("/me", response_model=MeResponse)
def me(current_user: User = Depends(get_current_user),
       session: Session = Depends(get_session)):
    business = session.get(Business, current_user.business_id)
    return MeResponse(user=_user_public(current_user), business=_business_public(business))


@router.post("/google", response_model=AuthResponse)
@limiter.limit("10/minute")
def google_auth(payload: GoogleAuthRequest, response: Response, request: Request,
                session: Session = Depends(get_session)):
    """Authenticate via a Google ID token.

    - Existing identity (provider=google, sub) -> log straight in.
    - Otherwise, if the Google email matches an existing user -> link identity.
    - Otherwise -> 409: the client must complete onboarding (create a business)
      or supply an existing BusinessID to link. OAuth alone does NOT prove
      business ownership.
    """
    if not google_configured():
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED,
                            detail="Google sign-in is not configured.")

    claims, error = verify_google_id_token(payload.credential)
    if error or claims is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid Google credential.")

    subject = claims["sub"]
    email = claims.get("email")
    if isinstance(email, str):
        email = email.strip().lower()

    # 1) Existing linked identity
    identity = session.exec(
        select(UserIdentity).where(
            UserIdentity.provider == "google",
            UserIdentity.provider_subject == subject,
        )
    ).first()

    user: Optional[User] = None
    if identity:
        user = session.get(User, identity.user_id)
    elif email:
        # 2) Link by verified email to an existing account
        if claims.get("email_verified"):
            user = session.exec(select(User).where(User.email == email)).first()
            if user:
                session.add(UserIdentity(user_id=user.id, provider="google",
                                         provider_subject=subject))
                session.commit()

    if user is None:
        # 3) New user — must onboard or link an existing BusinessID.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No business is linked to this Google account. Complete registration or link an existing Business ID.",
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid Google credential.")

    business = session.get(Business, user.business_id)
    if business is None or not business.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid Google credential.")

    user.last_login_at = datetime.now(timezone.utc)
    session.add(user)
    session.commit()

    auth_session, raw_refresh = create_session(
        session, user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    access_token = create_access_token(user.id)
    _set_refresh_cookie(response, raw_refresh)

    return AuthResponse(
        access_token=access_token,
        user=_user_public(user),
        business=_business_public(business),
    )
