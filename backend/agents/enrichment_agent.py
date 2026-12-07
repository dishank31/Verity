import json
from typing import Dict, Any
from utils.llm import generate_content, generate_validated_content
from schemas.ai_outputs import LedgerMatchResponse, TransactionCategoryResponse

LEDGER_MAPPING_PROMPT = """
You are an expert accounting assistant.
Input:
- Transaction: {description, amount, counterparty}
- DB Snapshot: List of existing contacts/invoices.
Output: STRICT JSON:
{
  "contact_match": {"contact_id": int | null, "match_type": "exact"|"fuzzy"|"new", "confidence": float},
  "invoice_match": {"invoice_id": int | null, "match_type": "exact"|"fuzzy"|"none"}
}
Match transaction to existing entities.
Return ONLY JSON.
"""

CATEGORISATION_PROMPT = """
You are an expert accountant.
Input: Transaction description & metadata.
Output: STRICT JSON:
{
  "category": "string",
  "sub_category": "string" | null,
  "tax_code": "string" | null
}
Categorize expense/income accurately.
Return ONLY JSON.
"""


def match_ledger_entry(transaction_data: Dict, db_snapshot: Dict) -> Dict[str, Any]:
    """
    Matches a parsed transaction to existing contacts and invoices.
    """
    content = json.dumps({
        "transaction": transaction_data,
        "snapshot": db_snapshot,
    }, indent=2, default=str)
    return generate_validated_content(
        LEDGER_MAPPING_PROMPT,
        content,
        LedgerMatchResponse,
        task_type="parsing",
        generator_fn=generate_content,
    )


def categorize_transaction(description: str, metadata: Dict) -> Dict[str, Any]:
    """
    Categorizes a transaction based on description.
    """
    content = json.dumps({
        "description": description,
        "metadata": metadata,
    }, indent=2, default=str)
    return generate_validated_content(
        CATEGORISATION_PROMPT,
        content,
        TransactionCategoryResponse,
        task_type="parsing",
        generator_fn=generate_content,
    )
