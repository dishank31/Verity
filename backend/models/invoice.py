from datetime import datetime
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, JSON

class Invoice(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    business_id: int = Field(foreign_key="business.id", index=True)

    # --- Core parsed fields ---
    direction: str = "outflow"              # "inflow" | "outflow"
    counterparty_name: Optional[str] = None # who we bought from / sold to
    counterparty_type: Optional[str] = None # "supplier" | "customer" | "unknown"
    invoice_number: Optional[str] = None
    issue_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    subtotal: float = 0.0
    tax_amount: float = 0.0                 # GST total
    total_amount: float = 0.0
    payment_status: str = "unknown"         # paid | unpaid | partial | unknown
    line_items: Optional[List[dict]] = Field(default=None, sa_column=Column(JSON))  # JSONB in Postgres

    # --- Provenance (for audit + re-parsing) ---
    raw_text: Optional[str] = None          # OCR text
    source: str = "upload"                  # upload | whatsapp | sms
    source_file_path: Optional[str] = None  # saved image/PDF path → show in review UI
    parsed_by: Optional[str] = None         # "groq" | "gemini-vision" | ...

    # --- Review workflow ---
    status: str = "pending_review"          # pending_review | confirmed | rejected
    confidence: Optional[dict] = Field(default=None, sa_column=Column(JSON))  # per-field confidence
    contact_id: Optional[int] = Field(default=None, foreign_key="contact.id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    confirmed_at: Optional[datetime] = None