from typing import Any, Dict, List
from utils.llm import generate_content, generate_validated_content
from schemas.ai_outputs import CSVMappingResponse

CSV_MAPPING_PROMPT = """
You are an expert data analyst.
Input: List of CSV headers and sample rows.
Output: STRICT JSON mapping to internal schema:
{
  "date_column": "string" | null,
  "amount_column": "string" | null,
  "description_column": "string" | null,
  "category_column": "string" | null,
  "direction_column": "string" | null
}
Identify the best matching columns from the exact header names provided.
Return ONLY JSON.
"""


def map_csv_columns_with_ai(headers: List[str], sample_rows: List[Dict]) -> Dict[str, Any]:
    content = f"HEADERS: {headers}\nSAMPLE_ROWS: {sample_rows}"
    return generate_validated_content(
        CSV_MAPPING_PROMPT,
        content,
        CSVMappingResponse,
        task_type="parsing",
        generator_fn=generate_content,
    )
