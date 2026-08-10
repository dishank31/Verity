from typing import Optional, List
from datetime import datetime
from sqlmodel import SQLModel, Field, Relationship


class Business(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    # Public, non-sequential login identifier (e.g. VRT-MUM-7F4K92). Never expose internal `id`.
    business_uid: Optional[str] = Field(default=None, unique=True, index=True)
    name: str
    owner_name: Optional[str] = None
    business_type: Optional[str] = None
    industry: Optional[str] = None
    # Location
    city: Optional[str] = None
    area: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    address: Optional[str] = None
    location: Optional[str] = None  # legacy free-text field, kept for backward compatibility
    # Registration identifiers
    gstin: Optional[str] = None
    udyam_number: Optional[str] = None
    # Contact
    phone: Optional[str] = None
    email: Optional[str] = None
    # Verification
    verification_status: str = Field(default="UNVERIFIED")  # UNVERIFIED | PENDING | VERIFIED | REJECTED
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    users: List["User"] = Relationship(back_populates="business")
