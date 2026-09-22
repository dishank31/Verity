from datetime import timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from db import get_session
from services.pitchdeck_service import compute_business_metrics
from utils.auth import get_current_business_id, enforce_business_access

router = APIRouter()

@router.get("/summary/{business_id}")
def get_cashflow_summary(business_id: int, db: Session = Depends(get_session),
                         current_business_id: int = Depends(get_current_business_id)):
    """Everything the owner's daily briefing needs, in one call."""
    enforce_business_access(business_id, current_business_id)
    try:
        metrics = compute_business_metrics(db, business_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Business not found")

    total_inflow = metrics.get("total_inflow_last_3m", 0)
    total_outflow = metrics.get("total_outflow_last_3m", 0)

    # Monthly money-in / money-out series (oldest first) for the chart.
    monthly_revenue: dict = metrics.get("monthly_revenue", {})
    monthly_outflow: dict = metrics.get("monthly_outflow", {})
    months = sorted(set(monthly_revenue.keys()) | set(monthly_outflow.keys()))
    monthly = [
        {
            "month": m,
            "label": _month_label(m),
            "inflow": round(monthly_revenue.get(m, 0.0), 2),
            "outflow": round(monthly_outflow.get(m, 0.0), 2),
        }
        for m in months
    ]

    return {
        "total_inflow": total_inflow,
        "total_outflow": total_outflow,
        "net_balance": total_inflow - total_outflow,
        "monthly_in": monthly,
        "overdue_amount": metrics.get("overdue_amount", 0.0),
    }


def _month_label(key: str) -> str:
    """'2026-08' -> 'Aug' for compact chart axes."""
    try:
        year, month = key.split("-")
        names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                 "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        return names[int(month) - 1]
    except Exception:
        return key
