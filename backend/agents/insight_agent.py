import json
from typing import Dict

from utils.llm import generate_content, generate_validated_content
from utils.logger import get_logger
from schemas.ai_outputs import InsightResponse

logger = get_logger(__name__)

INSIGHT_SUMMARIZATION_PROMPT = """
You are a financial advisor for a small business owner.
Input: Daily/Weekly financial metrics.
Output: STRICT JSON:
{
  "insights": [
    {
      "type": "cashflow" | "expense" | "revenue" | "risk",
      "severity": "high" | "medium" | "low",
      "title": "string",
      "description": "string",
      "call_to_action": "string"
    }
  ]
}
Summarize key trends and anomalies. Be concise.
CRITICAL RULES:
- Use ONLY numbers that appear in the input metrics. Never calculate, estimate, or invent figures.
- If the metrics don't support an insight, omit it. Quality over quantity; 1-3 insights is plenty.
- Write in plain, warm language for a shop owner. No accounting jargon.
Return ONLY JSON.
"""


def generate_insights(metrics: Dict) -> Dict:
    """Generates validated insights based on pre-computed metrics."""
    content = json.dumps(metrics, indent=2, default=str)
    result = generate_validated_content(
        INSIGHT_SUMMARIZATION_PROMPT,
        content,
        InsightResponse,
        task_type="parsing",
        generator_fn=generate_content,
    )
    if not result or "error" in result:
        logger.warning(f"Insight Agent unavailable: {(result or {}).get('error', 'Unknown')}. Returning empty.")
        return {"insights": [], "ai_status": (result or {}).get("ai_status", "unavailable")}
    return result
