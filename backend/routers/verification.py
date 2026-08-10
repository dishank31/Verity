from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

try:
    from db import get_session
    from models.business import Business
    from utils.auth import get_current_business_id
    from services.verification import get_provider, VerificationStatus
except ImportError:
    from ..db import get_session
    from ..models.business import Business
    from ..utils.auth import get_current_business_id
    from ..services.verification import get_provider, VerificationStatus

router = APIRouter()


@router.post("/request")
def request_verification(
    provider: str = "manual",
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Request verification for the authenticated business.

    Uses the configured provider. Providers that lack an official API never
    mark a business VERIFIED — at best PENDING.
    """
    business = db.get(Business, current_business_id)
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found.")

    prov = get_provider(provider)
    result = prov.verify(
        gstin=business.gstin,
        udyam_number=business.udyam_number,
        business_name=business.name,
    )

    business.verification_status = result.status.value
    db.add(business)
    db.commit()

    return {
        "status": result.status.value,
        "message": result.message,
        "provider": provider,
    }
