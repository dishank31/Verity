import json
from typing import Dict
from utils.llm import generate_content, generate_validated_content
from schemas.ai_outputs import FinancialReportResponse

REPORT_GENERATION_PROMPT = """
You are a credit analyst preparing a report for a lender.
Input: Consolidated financial metrics (P&L, Balance Sheet items, Ratios).
Output: STRICT JSON:
{
  "executive_summary": "string",
  "credit_score_rationale": "string",
  "sections": [
    {"title": "string", "content": "string"}
  ]
}
Assess creditworthiness. Highlight strengths and weaknesses using only provided metrics.
Return ONLY JSON.
"""


def generate_financial_report(metrics: Dict) -> Dict:
    """Generates a Pydantic-validated financial health report."""
    content = json.dumps(metrics, indent=2, default=str)
    return generate_validated_content(
        REPORT_GENERATION_PROMPT,
        content,
        FinancialReportResponse,
        task_type="heavy_text",
        generator_fn=generate_content,
    )
