import json
from typing import Dict

from utils.llm import generate_content, generate_validated_content
from utils.logger import get_logger
from schemas.ai_outputs import ForecastExplanationResponse

logger = get_logger(__name__)

FORECAST_EXPLANATION_PROMPT = """
You are a financial analyst explaining a cashflow forecast to a small business owner.
Input: Forecasted cashflow data (next 30-90 days).
Output: STRICT JSON:
{
  "summary": "string",
  "key_drivers": ["string"],
  "recommendations": ["string"]
}
Explain why cashflow is trending up/down. Suggest actions. Use only numbers from input data.
Return ONLY JSON.
"""


def _fallback(forecast_data: Dict) -> Dict:
    """Deterministic explanation from the computed projection."""
    proj = forecast_data.get("projection") or {}
    trend = proj.get("trend", "steady")
    if not proj:
        validated = ForecastExplanationResponse(
            summary="There isn't enough recorded history yet for a reliable projection. Keep adding entries and a clear picture will build up quickly.",
            key_drivers=["Recorded inflows", "Recorded outflows"],
            recommendations=[
                "Photograph bills as you get them so nothing is missed.",
                "Send reminders early — polite nudges recover faster.",
            ],
            trend="steady",
            ai_status="fallback",
        )
        return validated.model_dump(mode="json")

    direction = {
        "improving": "has been improving",
        "declining": "has been slowing down",
    }.get(trend, "has been steady")

    summary = (
        f"Based on your last {proj.get('basis_months', 3)} months, next month you can "
        f"expect about ₹{proj.get('next_month_inflow', 0):,.0f} to come in and "
        f"₹{proj.get('next_month_outflow', 0):,.0f} to go out — money flow {direction}."
    )
    recs = [
        "Collect pending payments early in the month.",
        "Keep photographing every bill so the books stay complete.",
    ]
    if (proj.get("expected_net") or 0) < 0:
        recs.insert(0, "Expected spending exceeds expected income — look for one expense to trim.")
    else:
        recs.insert(0, "Set aside part of the expected surplus for slow weeks.")

    validated = ForecastExplanationResponse(
        summary=summary,
        key_drivers=["Recent sales", "Regular expenses"],
        recommendations=recs[:3],
        trend=trend,
        projection=proj,
        ai_status="fallback",
    )
    return validated.model_dump(mode="json")


def explain_forecast(forecast_data: Dict) -> Dict:
    """Explains a cashflow forecast using validated LLM output or deterministic fallback."""
    content = json.dumps(forecast_data, indent=2, default=str)
    result = generate_validated_content(
        FORECAST_EXPLANATION_PROMPT,
        content,
        ForecastExplanationResponse,
        task_type="heavy_text",
        generator_fn=generate_content,
    )
    if not result or "error" in result or "summary" not in result:
        logger.warning("Forecast LLM unavailable; using deterministic explanation.")
        return _fallback(forecast_data)
    # Never trust the model's arithmetic: keep our computed projection fields authoritative.
    result["projection"] = forecast_data.get("projection")
    if not result.get("trend") and isinstance(forecast_data.get("projection"), dict):
        result["trend"] = forecast_data["projection"].get("trend")
    return result
