from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TransactionParseRequest(BaseModel):
    business_id: Optional[int] = None
    raw_text: str = Field(min_length=1)


class TransactionParseResponse(BaseModel):
    parsed_transaction: Dict[str, Any]


class InvoiceParseRequest(BaseModel):
    ocr_text: str = Field(min_length=1)


class InvoiceParseResponse(BaseModel):
    parsed_invoice: Dict[str, Any]
    invoice_id: Optional[int] = None
    validation_status: Optional[str] = None
    validation_warnings: List[str] = Field(default_factory=list)


class CSVParseRequest(BaseModel):
    headers: List[str]
    rows: List[Dict[str, Any]]


class CSVRowError(BaseModel):
    row_index: int
    error: str
    raw_row: Dict[str, Any]


class CSVParseResponse(BaseModel):
    total_rows: int = 0
    valid_count: int = 0
    imported_count: int = 0
    failed_count: int = 0
    duplicate_count: int = 0
    errors: List[CSVRowError] = Field(default_factory=list)
    parsed_transactions: List[Dict[str, Any]] = Field(default_factory=list)
