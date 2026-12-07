# backend/agents/vision_agent.py
from typing import Dict, Any

from utils.llm import generate_content, generate_validated_content, generate_content_with_image
from utils.ocr import extract_text_from_image
from utils.logger import get_logger
from schemas.invoice import InvoiceParsingResponse

logger = get_logger(__name__)

# NOTE: Keep the DOUBLE curly braces {{ }} exactly as they are!
# The prompt is rendered with .format(), so single { } are reserved
# for {business_name}. The {{ }} escape into literal JSON braces.
INVOICE_PARSE_PROMPT = """
You are an expert Indian accounting assistant parsing a bill, invoice, or receipt.

The user's business is: "{business_name}".

Determine the direction of money:
- If "{business_name}" is the SELLER/issuer of this document -> "inflow" (sales, money coming in).
- If "{business_name}" is the BUYER/receiver -> "outflow" (purchase, money going out).
- For payment receipts: "received" -> inflow, "paid" -> outflow.
- If uncertain, choose the most likely and explain in direction_reason.

Return ONLY strict JSON:
{{
  "document_type": "tax_invoice | receipt | cash_memo | payment_receipt | unknown",
  "direction": "inflow | outflow",
  "direction_reason": "short explanation",
  "counterparty_name": "the OTHER organization/person (not {business_name})",
  "counterparty_type": "supplier | customer | unknown",
  "seller_name": "string or null",
  "seller_gstin": "15-char GSTIN or null",
  "buyer_name": "string or null",
  "buyer_gstin": "15-char GSTIN or null",
  "invoice_number": "string or null",
  "issue_date": "YYYY-MM-DD or null",
  "due_date": "YYYY-MM-DD or null",
  "currency": "INR",
  "subtotal": float or null,
  "tax_amount": float or null,
  "cgst": float or null,
  "sgst": float or null,
  "igst": float or null,
  "discount": float or null,
  "total_amount": float,
  "payment_status": "paid | unpaid | partial | unknown",
  "line_items": [{{
    "description": "string",
    "quantity": number,
    "unit_price": float or null,
    "tax_percentage": float or null,
    "tax_amount": float or null,
    "total_amount": float or null
  }}],
  "notes": "string or null",
  "confidence": {{
    "counterparty_name": "high | medium | low",
    "total_amount": "high | medium | low",
    "issue_date": "high | medium | low",
    "direction": "high | medium | low"
  }}
}}
Never fabricate missing GSTINs, tax amounts, or payment statuses. Only mark payment_status="paid" if explicit payment proof is present. No markdown.
"""


def parse_receipt_image(
    image_bytes: bytes,
    mime_type: str,
    business_name: str = "Unknown Business",
    cache_ttl: int = None,
) -> Dict[str, Any]:
    """
    Parses a receipt/bill image using local OCR -> validated text LLM, with Gemini Vision fallback.
    """
    prompt = INVOICE_PARSE_PROMPT.format(business_name=business_name)

    # --- Step 1: local OCR ---
    raw_text = extract_text_from_image(image_bytes)

    if raw_text and len(raw_text.strip()) > 20:
        logger.info(f"Local OCR extracted {len(raw_text)} chars -> routing to validated text LLM")
        result = generate_validated_content(
            prompt=prompt,
            context=raw_text,
            response_model=InvoiceParsingResponse,
            task_type="parsing",
            cache_ttl=cache_ttl,
            cache_ns="receipt_parse",
            generator_fn=generate_content,
        )
        if result and "error" not in result:
            result["_raw_text"] = raw_text
            result["_parsed_by"] = "ocr+text-llm"
            return result

    # --- Step 2: Gemini Vision fallback ---
    logger.warning("Local OCR returned little/no text or text LLM failed -> falling back to Gemini Vision")
    vision_res = generate_content_with_image(
        prompt=prompt,
        image_bytes=image_bytes,
        mime_type=mime_type,
        cache_ttl=cache_ttl,
        response_model=InvoiceParsingResponse,
    )
    if isinstance(vision_res, dict) and "error" not in vision_res:
        vision_res["_raw_text"] = raw_text
        vision_res["_parsed_by"] = "gemini-vision"
    return vision_res
