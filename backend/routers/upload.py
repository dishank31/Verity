from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import io
import os
import re
import uuid

import pypdf
from sqlalchemy import func
from sqlmodel import Session, select

from db import get_session
from config import settings
from agents.vision_agent import parse_receipt_image
from agents.parser_agent import parse_invoice_with_ai
from models.transaction import Transaction
from models.business import Business
from models.invoice import Invoice
from models.contact import Contact
from utils.auth import get_current_business_id

router = APIRouter()

UPLOAD_DIR = os.path.join(settings.BASE_DIR, "uploads")

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def save_upload(business_id: int, filename: str, content: bytes) -> str:
    """Persist the uploaded file; return a relative path under uploads/."""
    biz_dir = os.path.join(UPLOAD_DIR, str(business_id))
    os.makedirs(biz_dir, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename or "upload")
    unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
    with open(os.path.join(biz_dir, unique_name), "wb") as f:
        f.write(content)
    return os.path.join(str(business_id), unique_name)


def parse_date(value) -> Optional[datetime]:
    """Tolerant date parsing — LLMs sometimes return weird strings."""
    if not value or value in ("null", "None"):
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def to_float(value, default: float = 0.0) -> float:
    try:
        return float(value) if value is not None else default
    except (TypeError, ValueError):
        return default


def upsert_contact(session: Session, business_id: int,
                   name: Optional[str], ctype: Optional[str]) -> Optional[Contact]:
    """Find contact by name (case-insensitive) or create a new one."""
    if not name or not str(name).strip():
        return None
    name = str(name).strip()
    contact = session.exec(
        select(Contact).where(
            Contact.business_id == business_id,
            func.lower(Contact.name) == name.lower(),
        )
    ).first()
    if contact is None:
        contact = Contact(business_id=business_id, name=name)
        # Only set type if your Contact model has that column
        if hasattr(Contact, "type") and ctype in ("supplier", "customer"):
            contact.type = ctype
        session.add(contact)
        session.flush()
    return contact


def _get_owned_invoice(session: Session, invoice_id: int,
                       current_business_id: int) -> Invoice:
    """Fetch an invoice and enforce that it belongs to the caller's business."""
    invoice = session.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if invoice.business_id != current_business_id:
        # Do not leak existence of other businesses' invoices.
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class InvoiceUpdate(BaseModel):
    direction: Optional[str] = None
    counterparty_name: Optional[str] = None
    counterparty_type: Optional[str] = None
    invoice_number: Optional[str] = None
    issue_date: Optional[str] = None
    due_date: Optional[str] = None
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    payment_status: Optional[str] = None
    line_items: Optional[List[dict]] = None


class ReviewedTransaction(BaseModel):
    direction: str = "outflow"
    amount: float
    date: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = "other"


class ConfirmUploadRequest(BaseModel):
    transactions: List[ReviewedTransaction]


# ---------------------------------------------------------------------------
# Document upload (PDF / CSV / text)
# ---------------------------------------------------------------------------

@router.post("/document")
async def upload_document(file: UploadFile = File(...),
                          session: Session = Depends(get_session),
                          current_business_id: int = Depends(get_current_business_id)):
    content_type = file.content_type

    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 15 MB).")

    if content_type == "application/pdf":
        try:
            reader = pypdf.PdfReader(io.BytesIO(raw))
            extracted_text = "\n".join(page.extract_text() or "" for page in reader.pages)
            if len(extracted_text.strip()) < 20:
                raise HTTPException(
                    status_code=422,
                    detail="This looks like a SCANNED PDF (no text layer). "
                           "Please upload a photo of the bill instead."
                )
            parsed = parse_invoice_with_ai(extracted_text, cache_ttl=600)
            return {"status": "success", "parsed_data": parsed}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")

    elif content_type in ["text/csv", "text/plain"]:
        text = raw.decode("utf-8", errors="replace")
        parsed = parse_invoice_with_ai(text, cache_ttl=600)
        return {"status": "success", "parsed_data": parsed}

    raise HTTPException(status_code=400, detail=f"Unsupported document type: {content_type}")


# ---------------------------------------------------------------------------
# Image upload → parse → save as PENDING (needs user review)
# ---------------------------------------------------------------------------

@router.post("/image")
async def upload_image(file: UploadFile = File(...),
                       session: Session = Depends(get_session),
                       current_business_id: int = Depends(get_current_business_id)):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    image_bytes = await file.read()
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 15 MB).")

    business = session.get(Business, current_business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    # 1. Persist file so the review UI can show the original bill
    file_path = save_upload(current_business_id, file.filename or "upload", image_bytes)

    # 2. Parse with business context (OCR → Groq, fallback Gemini Vision).
    # Short TTL: re-uploading/retesting the same photo doesn't re-spend quota.
    parsed = parse_receipt_image(image_bytes,
                                 mime_type=file.content_type or "image/jpeg",
                                 business_name=business.name,
                                 cache_ttl=600)
    if isinstance(parsed, dict) and "error" in parsed:
        raise HTTPException(status_code=500, detail=parsed["error"])

    # 3. Save as pending_review — NOT in the ledger yet
    invoice = Invoice(
        business_id=current_business_id,
        direction=parsed.get("direction", "outflow"),
        counterparty_name=parsed.get("counterparty_name"),
        counterparty_type=parsed.get("counterparty_type"),
        invoice_number=parsed.get("invoice_number"),
        issue_date=parse_date(parsed.get("issue_date")),
        due_date=parse_date(parsed.get("due_date")),
        subtotal=to_float(parsed.get("subtotal")),
        tax_amount=to_float(parsed.get("tax_amount")),
        total_amount=to_float(parsed.get("total_amount")),
        payment_status=parsed.get("payment_status", "unknown"),
        line_items=parsed.get("line_items"),
        confidence=parsed.get("confidence"),
        raw_text=parsed.get("_raw_text"),
        source_file_path=file_path,
        status="pending_review",
    )
    session.add(invoice)
    session.commit()
    session.refresh(invoice)
    return {"status": "pending_review", "invoice": invoice.model_dump(mode="json")}


# ---------------------------------------------------------------------------
# Review workflow: list → edit → confirm/reject
# ---------------------------------------------------------------------------

@router.get("/pending")
def list_pending(session: Session = Depends(get_session),
                 current_business_id: int = Depends(get_current_business_id)):
    invoices = session.exec(
        select(Invoice)
        .where(Invoice.business_id == current_business_id,
               Invoice.status == "pending_review")
        .order_by(Invoice.created_at.desc())  # type: ignore[attr-defined]
    ).all()
    return {"pending_count": len(invoices),
            "invoices": [inv.model_dump(mode="json") for inv in invoices]}


@router.get("/{invoice_id}/file")
def get_invoice_file(invoice_id: int, session: Session = Depends(get_session),
                     current_business_id: int = Depends(get_current_business_id)):
    """Serve the original bill image for the split-screen review UI."""
    invoice = _get_owned_invoice(session, invoice_id, current_business_id)
    if not invoice.source_file_path:
        raise HTTPException(status_code=404, detail="No file attached")
    # source_file_path is built by save_upload as "<business_id>/<name>" —
    # resolve it strictly inside UPLOAD_DIR to rule out path traversal.
    base = os.path.realpath(UPLOAD_DIR)
    full_path = os.path.realpath(os.path.join(base, invoice.source_file_path))
    if not full_path.startswith(base + os.sep):
        raise HTTPException(status_code=404, detail="File missing on disk")
    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="File missing on disk")
    return FileResponse(full_path)


@router.put("/{invoice_id}")
def update_invoice(invoice_id: int, fixes: InvoiceUpdate,
                   session: Session = Depends(get_session),
                   current_business_id: int = Depends(get_current_business_id)):
    """User corrects parsed fields in the review UI."""
    invoice = _get_owned_invoice(session, invoice_id, current_business_id)
    if invoice.status != "pending_review":
        raise HTTPException(status_code=400, detail="Only pending invoices can be edited")

    for field, value in fixes.model_dump(exclude_unset=True).items():
        if field in ("issue_date", "due_date"):
            setattr(invoice, field, parse_date(value))
        else:
            setattr(invoice, field, value)

    session.add(invoice)
    session.commit()
    session.refresh(invoice)
    return {"status": "updated", "invoice": invoice.model_dump(mode="json")}


@router.post("/{invoice_id}/confirm")
def confirm_invoice(invoice_id: int, session: Session = Depends(get_session),
                    current_business_id: int = Depends(get_current_business_id)):
    """User approves → enters the ledger + builds the contact book."""
    invoice = _get_owned_invoice(session, invoice_id, current_business_id)
    if invoice.status == "confirmed":
        return {"status": "already_confirmed"}

    invoice.status = "confirmed"
    invoice.confirmed_at = datetime.utcnow()

    contact = upsert_contact(session, invoice.business_id,
                             invoice.counterparty_name, invoice.counterparty_type)
    if contact:
        invoice.contact_id = contact.id

    session.add(Transaction(
        business_id=invoice.business_id,
        direction=invoice.direction,
        amount=invoice.total_amount,
        date=invoice.issue_date or datetime.utcnow(),
        raw_text=f"Invoice {invoice.invoice_number or ''} - {invoice.counterparty_name or ''}".strip(),
        source="invoice",
    ))
    session.commit()
    return {"status": "confirmed", "invoice_id": invoice.id,
            "contact_created_or_linked": bool(contact)}


@router.post("/{invoice_id}/reject")
def reject_invoice(invoice_id: int, session: Session = Depends(get_session),
                   current_business_id: int = Depends(get_current_business_id)):
    invoice = _get_owned_invoice(session, invoice_id, current_business_id)
    invoice.status = "rejected"
    session.add(invoice)
    session.commit()
    return {"status": "rejected"}


# ---------------------------------------------------------------------------
# Legacy bulk confirm (CSV flow)
# ---------------------------------------------------------------------------

@router.post("/confirm")
async def confirm_upload(payload: ConfirmUploadRequest,
                         session: Session = Depends(get_session),
                         current_business_id: int = Depends(get_current_business_id)):
    try:
        saved_txs = []
        for tx_data in payload.transactions:
            tx_date = parse_date(tx_data.date) or datetime.utcnow()
            tx = Transaction(
                business_id=current_business_id,
                direction=tx_data.direction,
                amount=tx_data.amount,
                date=tx_date,
                raw_text=tx_data.description,
                category=tx_data.category or "other",
                source="upload",
            )
            session.add(tx)
            saved_txs.append(tx)
        session.commit()
        return {"status": "success", "saved_count": len(saved_txs)}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save data: {str(e)}")
