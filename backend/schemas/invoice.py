import re
from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator

try:
    from config import settings
except ImportError:
    from ..config import settings

_GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def parse_indian_or_iso_date(value: Any) -> Optional[date]:
    """Parse ISO or Indian date strings (DD/MM/YYYY, DD-MM-YYYY) into date."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s or s.lower() in ("null", "none", "n/a", "-"):
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError as exc:
        raise ValueError(f"Invalid date format: '{s}'") from exc


def _coerce_non_negative_float(value: Any, field_name: str, allow_none: bool = True) -> Optional[float]:
    if value is None or (isinstance(value, str) and value.strip().lower() in ("", "null", "none")):
        return None if allow_none else 0.0
    if isinstance(value, str):
        cleaned = value.replace("₹", "").replace("INR", "").replace("Rs.", "").replace("Rs", "").replace(",", "").strip()
        try:
            num = float(cleaned)
        except ValueError as exc:
            raise ValueError(f"Invalid monetary value for {field_name}: '{value}'") from exc
    else:
        try:
            num = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid monetary value for {field_name}: '{value}'") from exc
    if num < 0:
        raise ValueError(f"{field_name} cannot be negative: {num}")
    return round(num, 2)


class InvoiceLineItemSchema(BaseModel):
    description: str = Field(default="Item")
    quantity: Optional[float] = Field(default=1.0, ge=0)
    unit_price: Optional[float] = Field(default=None, ge=0)
    tax_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    tax_amount: Optional[float] = Field(default=None, ge=0)
    total_amount: Optional[float] = Field(default=None, ge=0)

    @model_validator(mode="before")
    @classmethod
    def _normalize_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        if "description" not in out or not out.get("description"):
            out["description"] = out.get("name") or out.get("item") or "Item"
        if "unit_price" not in out and "price" in out:
            out["unit_price"] = out.get("price")
        if "total_amount" not in out and "amount" in out:
            out["total_amount"] = out.get("amount")
        for f in ("quantity", "unit_price", "tax_percentage", "tax_amount", "total_amount"):
            if f in out and out[f] is not None:
                out[f] = _coerce_non_negative_float(out[f], f, allow_none=True)
        return out


class ExtractedInvoiceData(BaseModel):
    document_type: Optional[str] = "tax_invoice"
    direction: Literal["inflow", "outflow"] = "outflow"
    direction_reason: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[date] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    seller_name: Optional[str] = None
    seller_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    counterparty_name: Optional[str] = None
    counterparty_type: Optional[Literal["supplier", "customer", "unknown"]] = "unknown"
    currency: str = "INR"
    subtotal: Optional[float] = Field(default=None, ge=0)
    tax_amount: Optional[float] = Field(default=None, ge=0)
    cgst: Optional[float] = Field(default=None, ge=0)
    sgst: Optional[float] = Field(default=None, ge=0)
    igst: Optional[float] = Field(default=None, ge=0)
    discount: Optional[float] = Field(default=None, ge=0)
    total_amount: float = Field(ge=0)
    payment_status: Literal["paid", "unpaid", "partial", "overdue", "unknown"] = "unknown"
    line_items: List[InvoiceLineItemSchema] = Field(default_factory=list)
    notes: Optional[str] = None
    confidence: Optional[Dict[str, str]] = None
    validation_warnings: List[str] = Field(default_factory=list)
    ai_status: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_inputs(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        if "seller_name" not in out and out.get("seller"):
            out["seller_name"] = out.get("seller")
        if "buyer_name" not in out and out.get("buyer"):
            out["buyer_name"] = out.get("buyer")
        if "line_items" not in out and isinstance(out.get("items"), list):
            out["line_items"] = out.get("items")
        if out.get("line_items") is None:
            out["line_items"] = []
        if not out.get("currency"):
            out["currency"] = "INR"
        if not out.get("direction") or out.get("direction") not in ("inflow", "outflow"):
            out["direction"] = "outflow"
        if not out.get("payment_status") or out.get("payment_status") not in (
            "paid", "unpaid", "partial", "overdue", "unknown"
        ):
            out["payment_status"] = "unknown"
        if not out.get("counterparty_type") or out.get("counterparty_type") not in (
            "supplier", "customer", "unknown"
        ):
            out["counterparty_type"] = "unknown"
        if not out.get("counterparty_name"):
            if out["direction"] == "outflow" and out.get("seller_name"):
                out["counterparty_name"] = out["seller_name"]
                if out["counterparty_type"] == "unknown":
                    out["counterparty_type"] = "supplier"
            elif out["direction"] == "inflow" and out.get("buyer_name"):
                out["counterparty_name"] = out["buyer_name"]
                if out["counterparty_type"] == "unknown":
                    out["counterparty_type"] = "customer"

        # Date syncing
        if out.get("invoice_date") and not out.get("issue_date"):
            out["issue_date"] = out["invoice_date"]
        elif out.get("issue_date") and not out.get("invoice_date"):
            out["invoice_date"] = out["issue_date"]

        # Coerce monetary strings safely
        for f in ("subtotal", "tax_amount", "cgst", "sgst", "igst", "discount"):
            if f in out:
                out[f] = _coerce_non_negative_float(out[f], f, allow_none=True)
        if "total_amount" in out:
            coerced_total = _coerce_non_negative_float(out.get("total_amount"), "total_amount", allow_none=True)
            if coerced_total is None:
                raise ValueError("total_amount is required and must be a non-negative number.")
            out["total_amount"] = coerced_total

        return out

    @field_validator("invoice_date", "issue_date", "due_date", mode="before")
    @classmethod
    def _validate_dates(cls, v: Any) -> Optional[date]:
        return parse_indian_or_iso_date(v)

    @field_validator("invoice_number")
    @classmethod
    def _clean_invoice_number(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        return s or None

    @model_validator(mode="after")
    def _validate_business_rules(self) -> "ExtractedInvoiceData":
        warnings = list(self.validation_warnings or [])

        # GSTIN format validation (do not fabricate; drop malformed OCR noise with a warning)
        for field_name in ("seller_gstin", "buyer_gstin"):
            val = getattr(self, field_name)
            if val:
                cleaned = val.strip().upper().replace(" ", "")
                if _GSTIN_RE.match(cleaned):
                    setattr(self, field_name, cleaned)
                else:
                    warnings.append(f"{field_name} '{val}' did not match valid 15-char GSTIN format and was cleared.")
                    setattr(self, field_name, None)

        # Financial consistency check within configurable tolerance (do not alter extracted numbers)
        if self.subtotal is not None and self.total_amount > 0:
            tax_parts = [x for x in (self.cgst, self.sgst, self.igst) if x is not None]
            effective_tax = self.tax_amount if self.tax_amount is not None else (sum(tax_parts) if tax_parts else 0.0)
            discount = self.discount or 0.0
            expected = round(self.subtotal + effective_tax - discount, 2)
            diff = abs(expected - self.total_amount)
            tolerance = getattr(settings, "INVOICE_TOTAL_TOLERANCE", 2.0)
            if diff > tolerance:
                warnings.append(
                    f"Financial total discrepancy of {diff:.2f} {self.currency}: "
                    f"subtotal ({self.subtotal:.2f}) + tax ({effective_tax:.2f}) - discount ({discount:.2f}) "
                    f"= {expected:.2f}, extracted total = {self.total_amount:.2f}."
                )

        # Date sanity check
        if self.issue_date and self.due_date and self.due_date < self.issue_date:
            warnings.append("due_date is earlier than issue_date.")

        self.validation_warnings = warnings
        return self


# Alias for LLM agent structured outputs
InvoiceParsingResponse = ExtractedInvoiceData


class InvoiceCreate(BaseModel):
    direction: Literal["inflow", "outflow"] = "outflow"
    counterparty_name: Optional[str] = None
    counterparty_type: Optional[Literal["supplier", "customer", "unknown"]] = "unknown"
    seller_name: Optional[str] = None
    seller_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    invoice_number: Optional[str] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    currency: str = "INR"
    subtotal: float = Field(default=0.0, ge=0)
    tax_amount: float = Field(default=0.0, ge=0)
    cgst: Optional[float] = Field(default=None, ge=0)
    sgst: Optional[float] = Field(default=None, ge=0)
    igst: Optional[float] = Field(default=None, ge=0)
    discount: Optional[float] = Field(default=None, ge=0)
    total_amount: float = Field(ge=0)
    payment_status: Literal["paid", "unpaid", "partial", "overdue", "unknown"] = "unknown"
    line_items: List[InvoiceLineItemSchema] = Field(default_factory=list)
    notes: Optional[str] = None


class InvoiceResponse(BaseModel):
    id: int
    business_id: int
    direction: str
    counterparty_name: Optional[str] = None
    counterparty_type: Optional[str] = None
    seller_name: Optional[str] = None
    seller_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    invoice_number: Optional[str] = None
    issue_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    currency: str = "INR"
    subtotal: float = 0.0
    tax_amount: float = 0.0
    cgst: Optional[float] = None
    sgst: Optional[float] = None
    igst: Optional[float] = None
    discount: Optional[float] = None
    total_amount: float = 0.0
    paid_amount: float = 0.0
    payment_status: str = "unknown"
    line_items: Optional[List[dict]] = None
    notes: Optional[str] = None
    source: str = "upload"
    source_file_path: Optional[str] = None
    parsed_by: Optional[str] = None
    status: str = "pending_review"
    confidence: Optional[dict] = None
    validation_warnings: Optional[List[str]] = None
    contact_id: Optional[int] = None
    created_at: datetime
    confirmed_at: Optional[datetime] = None


class InvoiceOCRResponse(BaseModel):
    request_id: str
    status: str
    validation_status: Literal["valid", "valid_with_warnings", "duplicate", "failed"]
    invoice_id: Optional[int] = None
    duplicate_detected: bool = False
    ocr_text_length: int = 0
    extracted_invoice: Optional[ExtractedInvoiceData] = None
    invoice: Optional[InvoiceResponse] = None
    validation_warnings: List[str] = Field(default_factory=list)
    confidence: Optional[Dict[str, str]] = None
    error: Optional[str] = None


class InvoicePaymentRecordRequest(BaseModel):
    amount: float = Field(gt=0)
    method: str = "bank"
    payment_date: Optional[date] = None
    notes: Optional[str] = None
