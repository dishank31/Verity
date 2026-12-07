from typing import Any, Dict, Optional
from utils.llm import generate_content, generate_validated_content
from schemas.ai_outputs import TransactionParsingResponse, InvoiceParsingResponse

TRANSACTION_PARSER_PROMPT = """
You are an expert financial data parser for Indian MSMEs.
Input: raw text message (UPI, WhatsApp, POS slip text, SMS, free-text in English, Hinglish, or Hindi).
Output: STRICT JSON schema:
{
  "direction": "inflow" | "outflow",
  "amount": float,
  "currency": "INR",
  "method": "upi" | "pos" | "cash" | "bank" | "other",
  "counterparty_name": "string" | null,
  "category": "sales" | "inventory" | "rent" | "salary" | "other",
  "invoice": {
    "has_invoice": boolean,
    "invoice_number": "string" | null,
    "due_date": "YYYY-MM-DD" | null
  },
  "notes": "string" | null
}
Extract amount, direction, payment method. Identify customer/supplier name. Detect invoice reference & due date if present. Map to business meaningful category. Do not fabricate missing amounts.
Return ONLY JSON.
"""

INVOICE_PARSER_PROMPT = """
You are an expert Indian invoice & GST OCR parser.
Input: OCR text from an invoice, bill, or receipt (may have minor OCR artifacts).
Output: STRICT JSON schema:
{
  "document_type": "tax_invoice" | "receipt" | "cash_memo" | "payment_receipt" | "unknown",
  "direction": "inflow" | "outflow",
  "direction_reason": "string" | null,
  "invoice_number": "string" | null,
  "invoice_date": "YYYY-MM-DD" | null,
  "due_date": "YYYY-MM-DD" | null,
  "seller_name": "string" | null,
  "seller_gstin": "15-char GSTIN or null",
  "buyer_name": "string" | null,
  "buyer_gstin": "15-char GSTIN or null",
  "counterparty_name": "string" | null,
  "counterparty_type": "supplier" | "customer" | "unknown",
  "currency": "INR",
  "subtotal": float | null,
  "tax_amount": float | null,
  "cgst": float | null,
  "sgst": float | null,
  "igst": float | null,
  "discount": float | null,
  "total_amount": float,
  "payment_status": "paid" | "unpaid" | "partial" | "unknown",
  "line_items": [
    {
      "description": "string",
      "quantity": float | null,
      "unit_price": float | null,
      "tax_percentage": float | null,
      "tax_amount": float | null,
      "total_amount": float | null
    }
  ],
  "notes": "string" | null
}
CRITICAL RULES:
- Preserve original extracted values. NEVER fabricate missing GSTINs, tax amounts, dates, or invoice numbers.
- Use null for any field that cannot be reliably extracted.
- Only set payment_status to "paid" if there is explicit payment evidence (e.g., "PAID", "Payment Received", receipt confirmation). Otherwise use "unpaid" or "unknown".
- Convert Indian dates like DD/MM/YYYY or DD-MM-YYYY to YYYY-MM-DD.
Return ONLY JSON.
"""


def parse_transaction_with_ai(raw_text: str, cache_ttl: Optional[int] = None) -> Dict[str, Any]:
    """
    Parses raw text into a structured, Pydantic-validated transaction using LLM.
    """
    result = generate_validated_content(
        TRANSACTION_PARSER_PROMPT,
        raw_text,
        TransactionParsingResponse,
        task_type="parsing",
        cache_ttl=cache_ttl,
        generator_fn=generate_content,
    )

    if not result or "error" in result:
        return {
            "direction": "inflow",
            "amount": 0.0,
            "currency": "INR",
            "method": "other",
            "counterparty_name": "Unknown",
            "category": "other",
            "invoice": {"has_invoice": False, "invoice_number": None, "due_date": None},
            "notes": "AI parsing unavailable",
            "parsing_error": (result or {}).get("error", "Unknown error"),
            "ai_status": (result or {}).get("ai_status", "unavailable"),
        }
    return result


def parse_invoice_with_ai(
    ocr_text: str,
    cache_ttl: Optional[int] = None,
    business_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Parses OCR text into structured, Pydantic-validated invoice data using LLM.
    """
    if not ocr_text or not ocr_text.strip():
        return {"error": "Empty OCR text provided.", "ai_status": "failed"}

    context = ocr_text
    if business_name:
        context = f"USER_BUSINESS_NAME: {business_name}\n\nOCR_TEXT:\n{ocr_text}"

    result = generate_validated_content(
        INVOICE_PARSER_PROMPT,
        context,
        InvoiceParsingResponse,
        task_type="parsing",
        cache_ttl=cache_ttl,
        cache_ns="invoice_parse",
        generator_fn=generate_content,
    )
    if not result or "error" in result:
        return {
            "error": (result or {}).get("error", "Failed to parse invoice"),
            "validation_errors": (result or {}).get("validation_errors", []),
            "ai_status": (result or {}).get("ai_status", "failed"),
        }
    return result
