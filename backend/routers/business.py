from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select

from db import get_session
from models.business import Business
from models.user import User
from utils.auth import enforce_business_access, get_current_business_id, get_current_user

router = APIRouter()


class BusinessUpdateRequest(BaseModel):
    name: Optional[str] = None
    owner_name: Optional[str] = None
    business_type: Optional[str] = None
    industry: Optional[str] = None
    city: Optional[str] = None
    area: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    address: Optional[str] = None


@router.post("/create", status_code=status.HTTP_403_FORBIDDEN)
def create_business(
    current_user: User = Depends(get_current_user),
):
    """Business creation is handled atomically during /auth/register."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="New businesses must be created via /auth/register.",
    )


@router.get("/list", response_model=List[Business])
def list_businesses(
    session: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Tenant isolation: return only the authenticated user's own business."""
    businesses = session.exec(
        select(Business).where(Business.id == current_business_id)
    ).all()
    return businesses


@router.get("/{business_id}", response_model=Business)
def get_business(
    business_id: int,
    session: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Fetch the authenticated user's own business."""
    enforce_business_access(business_id, current_business_id)
    business = session.get(Business, business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    return business


@router.patch("/{business_id}", response_model=Business)
def update_business(
    business_id: int,
    payload: BusinessUpdateRequest,
    session: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Update non-privileged profile fields for the authenticated business."""
    enforce_business_access(business_id, current_business_id)
    business = session.get(Business, business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(business, field, val)
    session.add(business)
    session.commit()
    session.refresh(business)
    return business
