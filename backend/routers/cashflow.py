from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from db import get_session
from services.pitchdeck_service import compute_business_metrics
from utils.auth import get_current_business_id, enforce_business_access

router = APIRouter()

@router.get("/summary/{business_id}")
def get_cashflow_summary(business_id: int, db: Session = Depends(get_session),
                         current_business_id: int = Depends(get_current_business_id)):
    enforce_business_access(business_id, current_business_id)
    try:
        metrics = compute_business_metrics(db, business_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Business not found")
    
    # Extract summary data
    total_inflow = metrics.get("total_inflow_last_3m", 0)
    total_outflow = metrics.get("total_outflow_last_3m", 0)
    net_balance = total_inflow - total_outflow

    return {
        "total_inflow": total_inflow,
        "total_outflow": total_outflow,
        "net_balance": net_balance
    }
