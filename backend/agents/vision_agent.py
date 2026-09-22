# backend/agents/vision_agent.py

from typing import Dict, Any

from utils.llm import generate_content, generate_content_with_image
from utils.ocr import extract_text_from_image
from utils.logger import get_logger

logger = get_logger(__name__)

# NOTE: Keep the DOUBLE curly braces {{ }} exactly as they are!
# The prompt is rendered with .format(), so single { } are reserved
# for {business_name}. The {{ }} escape into literal JSON braces.
INVOICE_PARSE_PROMPT = """
You are an expert Indian accounting assistant parsing a bill, invoice, or receipt.

The user's business is: "{business_name}".

Determine the direction of money:
- If "{business_name}" is the SELLER/issuer of this document → "inflow" (sales, money coming in).
- If "{business_name}" is the BUYER/receiver → "outflow" (purchase, money going out).
- For payment receipts: "received" → inflow, "paid" → outflow.
- If uncertain, choose the most likely and explain in direction_reason.

Return ONLY strict JSON:
{{
  "document_type": "tax_invoice | receipt | cash_memo | payment_receipt | unknown",
  "direction": "inflow | outflow",
  "direction_reason": "short explanation",
  "counterparty_name": "the OTHER organization/person (not {business_name})",
  "counterparty_type": "supplier | customer | unknown",
  "invoice_number": "string or null",
  "issue_date": "YYYY-MM-DD or null",
  "due_date": "YYYY-MM-DD or null",
  "subtotal": float,
  "tax_amount": float,
  "total_amount": float,
  "payment_status": "paid | unpaid | partial | unknown",
  "line_items": [{{"description": "string", "quantity": number, "price": float}}],
  "confidence": {{
    "counterparty_name": "high | medium | low",
    "total_amount": "high | medium | low",
    "issue_date": "high | medium | low",
    "direction": "high | medium | low"
  }}
}}
Omit nothing — use null for missing fields. No markdown.
"""


def parse_receipt_image(
    image_bytes: bytes,
    mime_type: str,
    business_name: str = "Unknown Business",   # default keeps old tests passing
    cache_ttl: int = None,
) -> Dict[str, Any]:
    """
    Parses a receipt/bill image.

    Strategy (saves Gemini quota):
      1. Local OCR (EasyOCR) → extract raw text.
      2. If OCR got usable text → route through the multi-provider LLM router
         (Groq → OpenRouter → Gemini) to format JSON. Zero vision tokens.
      3. If OCR failed / text too short → fall back to Gemini Vision.
    """
    prompt = INVOICE_PARSE_PROMPT.format(business_name=business_name)

    # --- Step 1: local OCR ---
    raw_text = extract_text_from_image(image_bytes)

    if raw_text and len(raw_text.strip()) > 20:
        logger.info(f"Local OCR extracted {len(raw_text)} chars → routing to text LLM (Groq first)")
        return generate_content(
            prompt=prompt,
            context=raw_text,
            task_type="parsing",
            cache_ttl=cache_ttl,
            cache_ns="receipt_parse",
        )

    # --- Step 2: Gemini Vision fallback ---
    logger.warning("Local OCR returned little/no text → falling back to Gemini Vision")
    return generate_content_with_image(
        prompt=prompt,
        image_bytes=image_bytes,
        mime_type=mime_type,
        cache_ttl=cache_ttl,
    )