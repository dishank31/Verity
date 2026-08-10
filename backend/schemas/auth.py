import re

from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional

try:
    from utils.security import validate_password_strength
except ImportError:
    from ..utils.security import validate_password_strength

# Indian phone: optional +91/91/0 prefix, then 10 digits starting 6-9.
_PHONE_RE = re.compile(r"^(?:\+91|91|0)?[6-9]\d{9}$")
# Indian PIN code: 6 digits, first digit 1-9.
_PINCODE_RE = re.compile(r"^[1-9]\d{5}$")
# GSTIN: 2-digit state code + 10-char PAN + entity code + Z + checksum char.
_GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
# Udyam registration: UDYAM-XX-00-0000000 format.
_UDYAM_RE = re.compile(r"^UDYAM-[A-Z]{2}-\d{2}-\d{7}$")
# Person/business names: letters, spaces, and common punctuation only.
_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .&'-]{1,99}$")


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

    @field_validator("business_name", "owner_name")
    @classmethod
    def _valid_name(cls, v: str, info) -> str:
        v = v.strip()
        if not _NAME_RE.match(v):
            raise ValueError(
                "Must be 2-100 characters, letters/spaces only, and start with a letter."
            )
        return v

    @field_validator("phone")
    @classmethod
    def _valid_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        digits = re.sub(r"[\s\-()]", "", v)
        if not _PHONE_RE.match(digits):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        # Normalise to +91XXXXXXXXXX
        return "+91" + digits[-10:]

    @field_validator("pincode")
    @classmethod
    def _valid_pincode(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        v = v.strip()
        if not _PINCODE_RE.match(v):
            raise ValueError("Enter a valid 6-digit PIN code.")
        return v

    @field_validator("gstin")
    @classmethod
    def _valid_gstin(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        v = v.strip().upper()
        if not _GSTIN_RE.match(v):
            raise ValueError("Enter a valid 15-character GSTIN (e.g. 27ABCDE1234F1Z5).")
        return v

    @field_validator("udyam_number")
    @classmethod
    def _valid_udyam(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        v = v.strip().upper()
        if not _UDYAM_RE.match(v):
            raise ValueError("Enter a valid Udyam number (e.g. UDYAM-MH-01-0012345).")
        return v


# ---------- Login ----------

class LoginRequest(BaseModel):
    business_id: str  # the public BusinessID, e.g. VRT-MUM-7F4K92
    password: str


# ---------- Responses ----------

class BusinessPublic(BaseModel):
    id: int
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
