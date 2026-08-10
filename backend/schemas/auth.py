from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional

try:
    from utils.security import validate_password_strength
except ImportError:
    from ..utils.security import validate_password_strength


# ---------- Registration ----------

class RegisterRequest(BaseModel):
    # Business
    business_name: str
    owner_name: str
    business_type: Optional[str] = None
    industry: Optional[str] = None
    # Location
    city: Optional[str] = None
    area: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    address: Optional[str] = None
    # Registration identifiers (optional / conditional)
    gstin: Optional[str] = None
    udyam_number: Optional[str] = None
    # Account
    email: EmailStr
    phone: Optional[str] = None
    password: str
    confirm_password: str

    @field_validator("password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        ok, msg = validate_password_strength(v)
        if not ok:
            raise ValueError(msg)
        return v

    @field_validator("confirm_password")
    @classmethod
    def _passwords_match(cls, v: str, info):
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v


# ---------- Login ----------

class LoginRequest(BaseModel):
    business_id: str  # the public BusinessID, e.g. VRT-MUM-7F4K92
    password: str


# ---------- Responses ----------

class BusinessPublic(BaseModel):
    business_uid: str
    name: str
    owner_name: Optional[str] = None
    business_type: Optional[str] = None
    industry: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    verification_status: str


class UserPublic(BaseModel):
    email: EmailStr
    phone: Optional[str] = None
    is_verified: bool


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic
    business: BusinessPublic


class RegisterResponse(BaseModel):
    business_uid: str
    message: str
    user: UserPublic
    business: BusinessPublic


class MeResponse(BaseModel):
    user: UserPublic
    business: BusinessPublic


class MessageResponse(BaseModel):
    message: str


# ---------- Google OAuth ----------

class GoogleAuthRequest(BaseModel):
    credential: str  # the ID token from Google Identity Services
    # If the user is new and claims an existing BusinessID to link:
    existing_business_id: Optional[str] = None
