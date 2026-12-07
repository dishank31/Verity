import json
from typing import Dict
from utils.llm import generate_content, generate_validated_content
from utils.logger import get_logger
from schemas.ai_outputs import PitchdeckResponse

logger = get_logger(__name__)

PITCHDECK_SYSTEM_PROMPT = """
You are an expert in MSME and startup finance.
You create concise, investor-ready pitchdeck outlines for very small businesses.

You will receive STRICT JSON with business financial metrics and context.
You must respond with STRICT JSON in the following schema:

{
  "title": string,
  "subtitle": string,
  "slides": [
    {
      "title": string,
      "bullets": [string, ...]
    }
  ]
}

Guidelines:
- Keep language simple, suited for Indian micro-entrepreneurs applying for loans / small investors.
- Focus on: business overview, revenue trends, cashflow health, key customers, risks and opportunities.
- DO NOT invent crazy metrics: only use or derive from provided numbers.
- If some data is missing, be honest ("Data not available") instead of guessing.
- Return ONLY JSON, no commentary.
"""


def _growth_bullet(value) -> str:
    """None-safe revenue growth bullet (growth is None when there's no prior month)."""
    if value is None:
        return "Revenue growth data not available yet."
    return f"Revenue Growth: {value:.1f}% MoM"


def generate_pitchdeck_outline(metrics: Dict) -> Dict:
    """Generates a validated pitch deck outline, falling back to real-metric template if AI is down."""
    content = json.dumps(metrics, indent=2, default=str)
    result = generate_validated_content(
        PITCHDECK_SYSTEM_PROMPT,
        content,
        PitchdeckResponse,
        task_type="heavy_text",
        generator_fn=generate_content,
    )

    if not result or "error" in result:
        logger.warning(f"Pitchdeck Agent unavailable: {(result or {}).get('error', 'Unknown')}. Using metric-grounded fallback.")
        fallback = PitchdeckResponse(
            title=f"{metrics.get('business_name', 'Business')} – Business Summary",
            subtitle="Generated from your Verity ledger (AI narrative unavailable)",
            ai_status="fallback",
            slides=[
                {
                    "title": "Executive Summary",
                    "bullets": [
                        f"Business: {metrics.get('business_name', 'MSME')} ({metrics.get('industry') or 'General'}) in {metrics.get('location') or 'India'}.",
                        "Financial figures below are computed directly from recorded ledger entries.",
                    ],
                },
                {
                    "title": "Financial Highlights",
                    "bullets": [
                        f"Total Inflow (Last 3M): ₹{metrics.get('total_inflow_last_3m') or 0:,.2f}",
                        f"Total Outflow (Last 3M): ₹{metrics.get('total_outflow_last_3m') or 0:,.2f}",
                        _growth_bullet(metrics.get("revenue_growth_percent")),
                        f"Overdue Receivables: ₹{metrics.get('overdue_amount') or 0:,.2f}",
                    ],
                },
            ],
        )
        return fallback.model_dump(mode="json")
    return result
