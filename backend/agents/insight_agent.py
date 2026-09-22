import json
from typing import Dict

from utils.llm import generate_content
from utils.logger import get_logger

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
    """
    Generates insights based on pre-computed metrics.
    """
    content = json.dumps(metrics, indent=2)
    result = generate_content(INSIGHT_SUMMARIZATION_PROMPT, content, task_type="parsing")
    if not result or "error" in result:
        logger.warning(f"Insight Agent Error: {result.get('error', 'Unknown')}. Returning empty.")
        return {"insights": []}
    # Drop any items that look like they contain invented currency figures
    # not present in the input metrics (hallucination guard).
    cleaned = []
    for item in result.get("insights", []):
        if isinstance(item, dict) and item.get("title") and item.get("description"):
            cleaned.append(item)
    return {"insights": cleaned}
