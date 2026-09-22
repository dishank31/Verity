from typing import List
from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from db import get_session
from models.business import Business
from utils.auth import get_current_business_id

router = APIRouter()

@router.post("/create", response_model=Business)
def create_business(business: Business, session: Session = Depends(get_session),
                    current_business_id: int = Depends(get_current_business_id)):
    # Business creation belongs to /auth/register; this endpoint is kept for
    # authenticated internal use only.
    session.add(business)
    session.commit()
    session.refresh(business)
    return business

@router.get("/list", response_model=List[Business])
def list_businesses(session: Session = Depends(get_session),
                    current_business_id: int = Depends(get_current_business_id)):
    # Tenant isolation: a user may only ever see their own business.
    businesses = session.exec(
        select(Business).where(Business.id == current_business_id)
    ).all()
    return businesses
