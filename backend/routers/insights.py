from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from db import get_session
from schemas.insights import InsightGenerateRequest, InsightGenerateResponse
from agents.insight_agent import generate_insights
from services.pitchdeck_service import compute_business_metrics
from services.insight_engine import build_insights, llm_enrichment
from utils.auth import get_current_business_id, enforce_business_access

router = APIRouter()

@router.post("/generate", response_model=InsightGenerateResponse)
def generate_insights_endpoint(payload: InsightGenerateRequest,
                               current_business_id: int = Depends(get_current_business_id)):
    """Explicit regeneration on caller-supplied metrics (advanced use)."""
    result = generate_insights(payload.metrics)
    return {"insights": result.get("insights", [])}

@router.get("/{business_id}")
def get_business_insights(business_id: int, db: Session = Depends(get_session),
                          current_business_id: int = Depends(get_current_business_id)):
    """Daily notes for the owner.

    Computed instantly from real data by the rules engine. One optional,
    cached AI observation may be appended — the endpoint never waits long
    and never fails because of an AI provider.
    """
    enforce_business_access(business_id, current_business_id)
    try:
        metrics = compute_business_metrics(db, business_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Business not found")

    insights = build_insights(db, business_id, metrics)

    try:
        extras = llm_enrichment(metrics, max_items=1)
    except Exception:
        extras = []
    existing_titles = {i["title"] for i in insights}
    insights += [e for e in extras if e.get("title") not in existing_titles]

    return {"insights": insights}
