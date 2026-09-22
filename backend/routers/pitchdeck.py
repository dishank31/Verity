from fastapi import APIRouter, HTTPException, Depends
from sqlmodel import Session
from db import get_session
from schemas.pitchdeck import PitchdeckRequest, PitchdeckResponse, PitchdeckSlide
from agents.pitchdeck_agent import generate_pitchdeck_outline
from services.pitchdeck_service import create_pitchdeck
from utils.auth import get_current_business_id, enforce_business_access

router = APIRouter()

@router.post("/generate", response_model=PitchdeckResponse)
def generate_pitchdeck_endpoint(payload: PitchdeckRequest, db: Session = Depends(get_session),
                                current_business_id: int = Depends(get_current_business_id),
                                refresh: bool = False):
    if payload.metrics:
        # Metrics-driven generation; still tag it to the caller's own business.
        deck_data = generate_pitchdeck_outline({**payload.metrics,
                                                "business_id": current_business_id})
    elif payload.business_id:
        enforce_business_access(payload.business_id, current_business_id)
        deck_data = create_pitchdeck(db, payload.business_id, refresh=refresh)
    else:
        deck_data = create_pitchdeck(db, current_business_id, refresh=refresh)

    # shape into Pydantic model (tolerate slides missing a title)
    slides = [
        PitchdeckSlide(
            title=(s.get("title") or f"Slide {i + 1}") if isinstance(s, dict) else "Untitled slide",
            bullets=(s.get("bullets") or []) if isinstance(s, dict) else [],
        )
        for i, s in enumerate(deck_data.get("slides", []))
    ]
    response = PitchdeckResponse(
        title=deck_data.get("title") or "Business Pitchdeck",
        subtitle=deck_data.get("subtitle"),
        slides=slides,
    )
    return response
