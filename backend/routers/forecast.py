from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from db import get_session
from schemas.forecast import ForecastExplainRequest, ForecastExplainResponse
from agents.forecast_agent import explain_forecast
from services.pitchdeck_service import compute_business_metrics
from services import business_math
from services.ai_cache import make_key, cache_get, cache_put, single_flight, day_bucket
from utils.auth import get_current_business_id, enforce_business_access

router = APIRouter()

FORECAST_TTL_HOURS = 6


def _build_forecast_data(metrics: dict) -> dict:
    series = business_math.monthly_series(
        metrics.get("monthly_revenue", {}), metrics.get("monthly_outflow", {})
    )
    projection = business_math.project_next_month(series)
    return {
        "cashflow_summary": metrics.get("monthly_revenue", {}),
        "total_inflow": metrics.get("total_inflow_last_3m", 0),
        "growth": metrics.get("revenue_growth_percent", 0),
        "projection": projection,
        "note": "All figures are computed from the ledger. Use them as-is; never invent numbers.",
    }


@router.post("/explain", response_model=ForecastExplainResponse)
def explain_forecast_endpoint(payload: ForecastExplainRequest,
                              current_business_id: int = Depends(get_current_business_id)):
    result = explain_forecast(payload.forecast_data)
    return result

@router.get("/{business_id}")
def get_business_forecast(business_id: int, db: Session = Depends(get_session),
                          current_business_id: int = Depends(get_current_business_id)):
    """Projection + plain-language explanation.

    The numbers are computed deterministically; only the wording comes from
    an LLM, and that wording is cached for hours so refreshes cost nothing.
    """
    enforce_business_access(business_id, current_business_id)
    try:
        metrics = compute_business_metrics(db, business_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Business not found")

    forecast_data = _build_forecast_data(metrics)

    key = make_key("forecast", current_business_id, day_bucket(FORECAST_TTL_HOURS),
                   forecast_data["total_inflow"], forecast_data.get("projection"))
    cached = cache_get(None, key, allow_stale=True)
    if cached is not None:
        return cached

    def produce():
        result = explain_forecast(forecast_data)
        if isinstance(result, dict) and "error" not in result:
            cache_put(None, key, "forecast", result,
                      ttl_seconds=FORECAST_TTL_HOURS * 3600,
                      business_id=current_business_id)
        return result

    return single_flight(key, produce, wait_timeout=45)
