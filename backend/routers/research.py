from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from db import get_session
from schemas.research import ResearchResponse, CustomResearchRequest
from services.research_service import execute_research, execute_custom_research
from utils.auth import get_current_business_id, enforce_business_access

router = APIRouter()


@router.get("/{business_id}", response_model=ResearchResponse)
def get_business_research(business_id: int, db: Session = Depends(get_session),
                          current_business_id: int = Depends(get_current_business_id)):
    """
    Run market research for a business by its ID.
    """
    enforce_business_access(business_id, current_business_id)
    try:
        result = execute_research(db, business_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Business not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Research failed: {str(e)}")

    return result


@router.post("/custom", response_model=ResearchResponse)
def run_custom_research(payload: CustomResearchRequest,
                        current_business_id: int = Depends(get_current_business_id)):
    """
    Run market research with custom parameters.
    """
    try:
        result = execute_custom_research(
            business_name=payload.business_name,
            industry=payload.industry,
            location=payload.location,
            custom_queries=payload.custom_queries,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Research failed: {str(e)}")

    return result
