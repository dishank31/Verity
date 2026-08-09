import json
from typing import Dict, Any
from utils.llm import generate_content_with_image

VISION_RECEIPT_PROMPT = """
You are an expert AI accounting assistant.
Your task is to parse a photograph or scan of a receipt/bill and extract the key information.

Extract the following fields and return ONLY a strict JSON object (no markdown, no extra text):
{
  "vendor_name": "string (name of the store/vendor)",
  "date": "string (YYYY-MM-DD)",
  "total_amount": "float (total amount paid)",
  "line_items": [
    {
      "description": "string",
      "quantity": "integer",
      "price": "float"
    }
  ]
}

If any field is completely unreadable or missing, omit it or set to null.
Do NOT wrap the output in ```json ... ``` blocks. Return raw JSON.
"""

def parse_receipt_image(image_bytes: bytes, mime_type: str) -> Dict[str, Any]:
    """
    Parses a receipt image using Gemini Vision.
    """
    result = generate_content_with_image(
        prompt=VISION_RECEIPT_PROMPT,
        image_bytes=image_bytes,
        mime_type=mime_type
    )
    return result
