import json
from typing import Dict, Optional

from utils.llm import generate_content, generate_validated_content
from utils.logger import get_logger
from schemas.ai_outputs import ReminderResponse

logger = get_logger(__name__)

REMINDER_PROMPT = """
You are a helpful assistant for a small business owner.
Input:
{
  "business_name": "string",
  "customer_name": "string",
  "invoice_number": "string",
  "due_date": "YYYY-MM-DD",
  "amount_due": float,
  "days_overdue": int,
  "preferred_tone": "friendly" | "firm" | "urgent",
  "preferred_language": "English" | "Hinglish" | "Hindi"
}

Output: STRICT JSON schema:
{
  "message": "string"
}
Return ONLY JSON.
"""


def _fallback_template(context: Dict) -> Dict:
    """Local template when LLM is unavailable / fails."""
    customer = context.get("customer_name", "Customer")
    business = context.get("business_name", "your business")
    invoice = context.get("invoice_number", "the invoice")
    amount = context.get("amount_due", 0)
    due_date = context.get("due_date", "")
    days_overdue = context.get("days_overdue")

    extra = ""
    if days_overdue is not None and days_overdue > 0:
        extra = f" It is overdue by {days_overdue} days."

    msg = (
        f"Hi {customer}, this is a gentle reminder from {business} "
        f"for the pending payment of ₹{amount} for invoice {invoice}"
    )
    if due_date:
        msg += f" (due on {due_date})."
    else:
        msg += "."
    msg += extra + " Please ignore this message if you have already paid. Thank you!"

    return ReminderResponse(message=msg, ai_status="fallback").model_dump(mode="json")


def generate_payment_reminder(context: Dict, cache_ttl: Optional[int] = None) -> Dict:
    """Generates a validated payment reminder message via LLM, falling back to template."""
    content = json.dumps(context, indent=2, default=str)

    result = generate_validated_content(
        REMINDER_PROMPT,
        content,
        ReminderResponse,
        task_type="simple",
        cache_ttl=cache_ttl,
        cache_ns="reminder",
        generator_fn=generate_content,
    )

    if not result or not result.get("message") or "error" in result:
        logger.warning("LLM reminder generation failed; using fallback template.")
        return _fallback_template(context)

    return result
