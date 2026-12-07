from datetime import datetime
from typing import Optional, List
from sqlmodel import SQLModel, Field
from sqlalchemy import Column, JSON


class Invoice(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    business_id: int = Field(foreign_key="business.id", index=True)

    # --- Core parsed fields ---
    direction: str = "outflow"              # "inflow" | "outflow"
    counterparty_name: Optional[str] = None # who we bought from / sold to
    counterparty_type: Optional[str] = None # "supplier" | "customer" | "unknown"
    seller_name: Optional[str] = None
    seller_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    invoice_number: Optional[str] = Field(default=None, index=True)
    issue_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    currency: str = Field(default="INR")
    subtotal: float = 0.0
    tax_amount: float = 0.0                 # GST total
    cgst: Optional[float] = None
    sgst: Optional[float] = None
    igst: Optional[float] = None
    discount: Optional[float] = None
    total_amount: float = 0.0
    paid_amount: float = Field(default=0.0)
    payment_status: str = "unknown"         # paid | unpaid | partial | overdue | unknown
    line_items: Optional[List[dict]] = Field(default=None, sa_column=Column(JSON))  # JSONB in Postgres
    notes: Optional[str] = None

    # --- Provenance (for audit + re-parsing) ---
    raw_text: Optional[str] = None          # OCR text
    source: str = "upload"                  # upload | whatsapp | sms | ocr
    source_file_path: Optional[str] = None  # saved image/PDF path -> show in review UI
    parsed_by: Optional[str] = None         # "groq" | "gemini-vision" | ...
    idempotency_key: Optional[str] = Field(default=None, index=True)

    # --- Review workflow ---
    status: str = "pending_review"          # pending_review | confirmed | rejected
    confidence: Optional[dict] = Field(default=None, sa_column=Column(JSON))  # per-field confidence
    validation_warnings: Optional[List[str]] = Field(default=None, sa_column=Column(JSON))
    contact_id: Optional[int] = Field(default=None, foreign_key="contact.id", index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    confirmed_at: Optional[datetime] = None