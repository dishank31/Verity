import json
from typing import List, Dict
from utils.llm import generate_content, generate_validated_content
from schemas.ai_outputs import RiskAnalysisResponse

RISK_DEMAND_PROMPT = """
You are a financial risk analyst for small businesses.
Input: Recent transactions & risk metrics.
Output: STRICT JSON:
{
  "late_payment_risk": [{"invoice_id": int | null, "risk_score": float, "reason": "string"}],
  "high_demand_signals": [{"product_category": "string", "trend": "up/down", "confidence": float}]
}
Analyze payment delays and sales spikes. risk_score and confidence must be between 0.0 and 1.0.
Return ONLY JSON.
"""


def analyze_risk_and_demand(recent_transactions: List[Dict], metrics: Dict) -> Dict:
    """Analyzes transactions and metrics to flag risks and demand signals."""
    content = json.dumps({
        "recent_transactions": recent_transactions,
        "metrics": metrics,
    }, indent=2, default=str)
    return generate_validated_content(
        RISK_DEMAND_PROMPT,
        content,
        RiskAnalysisResponse,
        task_type="parsing",
        generator_fn=generate_content,
    )
