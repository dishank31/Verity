from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import os
import re
import uuid

from sqlmodel import Session, select

from db import get_session
from config import settings
from agents.vision_agent import parse_receipt_image
from agents.parser_agent import parse_invoice_with_ai
from models.transaction import Transaction
from models.business import Business
from models.invoice import Invoice
from models.raw_event import RawEvent
from schemas.invoice import InvoicePaymentRecordRequest
from services.invoice_services import (
    confirm_pending_invoice,
    match_or_create_contact,
    persist_extracted_invoice,
    record_invoice_payment,
    recompute_invoice_status,
)
from schemas.invoice import ExtractedInvoiceData
from utils.auth import get_current_business_id
from utils.llm_validation import LLMValidationError, parse_and_validate_llm_output
from utils.ocr import UploadValidationError, extract_text_from_pdf, validate_uploaded_file

router = APIRouter()

UPLOAD_DIR = os.path.join(settings.BASE_DIR, "uploads")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def save_upload(business_id: int, filename: str, content: bytes) -> str:
    """Persist the uploaded file safely; return a relative path under uploads/."""
    biz_dir = os.path.join(UPLOAD_DIR, str(business_id))
    os.makedirs(biz_dir, exist_ok=True)
    base_name = os.path.basename(filename or "upload")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
    unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
    with open(os.path.join(biz_dir, unique_name), "wb") as f:
        f.write(content)
    return os.path.join(str(business_id), unique_name)


def parse_date(value) -> Optional[datetime]:
    """Tolerant date parsing — supports ISO and Indian DD/MM/YYYY formats."""
    if not value or value in ("null", "None"):
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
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
                   name: Optional[str], ctype: Optional[str]):
    return match_or_create_contact(session, business_id, name, ctype)


def _get_owned_invoice(session: Session, invoice_id: int,
                       current_business_id: int) -> Invoice:
    """Fetch an invoice and enforce that it belongs to the caller's business."""
    invoice = session.get(Invoice, invoice_id)
    if not invoice or invoice.business_id != current_business_id:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class InvoiceUpdate(BaseModel):
    direction: Optional[str] = None
    counterparty_name: Optional[str] = None
    counterparty_type: Optional[str] = None
    seller_name: Optional[str] = None
    seller_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    invoice_number: Optional[str] = None
    issue_date: Optional[str] = None
    due_date: Optional[str] = None
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    cgst: Optional[float] = None
    sgst: Optional[float] = None
    igst: Optional[float] = None
    discount: Optional[float] = None
    total_amount: Optional[float] = None
    payment_status: Optional[str] = None
    line_items: Optional[List[dict]] = None
    notes: Optional[str] = None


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
    content_type = (file.content_type or "").split(";")[0].strip().lower()

    raw = await file.read()
    if len(raw) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large.")
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    session.add(RawEvent(business_id=current_business_id, source="document_upload",
                         raw_text=f"filename={file.filename}; size={len(raw)}", status="received"))
    session.commit()

    if content_type == "application/pdf" or (file.filename or "").lower().endswith(".pdf"):
        try:
            pdf_res = extract_text_from_pdf(raw)
            if len(pdf_res.text.strip()) < 20:
                raise HTTPException(
                    status_code=422,
                    detail="This looks like a SCANNED PDF (no text layer). "
                           "Please upload a photo of the bill instead."
                )
            parsed = parse_invoice_with_ai(pdf_res.text, cache_ttl=600)
            return {"status": "success", "parsed_data": parsed}
        except UploadValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")

    elif content_type in ["text/csv", "text/plain"] or (file.filename or "").lower().endswith((".csv", ".txt")):
        text = raw.decode("utf-8", errors="replace")
        parsed = parse_invoice_with_ai(text, cache_ttl=600)
        return {"status": "success", "parsed_data": parsed}

    raise HTTPException(status_code=415, detail=f"Unsupported document type: {content_type}")


# ---------------------------------------------------------------------------
# Image upload -> parse -> save as PENDING (needs user review)
# ---------------------------------------------------------------------------

@router.post("/image")
async def upload_image(file: UploadFile = File(...),
                       session: Session = Depends(get_session),
                       current_business_id: int = Depends(get_current_business_id)):
    image_bytes = await file.read()
    try:
        _, norm_mime = validate_uploaded_file(
            image_bytes,
            filename=file.filename,
            content_type=file.content_type,
            allow_pdf=False,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    business = session.get(Business, current_business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    raw_event = RawEvent(
        business_id=current_business_id,
        source="image_upload",
        raw_text=f"image={os.path.basename(file.filename or 'upload')}; bytes={len(image_bytes)}",
        status="received",
    )
    session.add(raw_event)
    session.commit()

    # 1. Persist file so the review UI can show the original bill
    file_path = save_upload(current_business_id, file.filename or "upload", image_bytes)

    # 2. Parse with business context (OCR -> LLM router, fallback Gemini Vision).
    parsed = parse_receipt_image(
        image_bytes,
        mime_type=norm_mime,
        business_name=business.name,
        cache_ttl=600,
    )
    if isinstance(parsed, dict) and "error" in parsed:
        raw_event.status = "failed"
        raw_event.error_message = str(parsed["error"])[:500]
        session.add(raw_event)
        session.commit()
        raise HTTPException(status_code=422, detail=parsed["error"])

    try:
        extracted = parse_and_validate_llm_output(parsed, ExtractedInvoiceData)
    except LLMValidationError as exc:
        raw_event.status = "failed"
        raw_event.error_message = exc.message[:500]
        session.add(raw_event)
        session.commit()
        raise HTTPException(status_code=422, detail=exc.message) from exc

    invoice, duplicate_detected = persist_extracted_invoice(
        session,
        current_business_id,
        extracted,
        raw_text=parsed.get("_raw_text"),
        source="upload",
        source_file_path=file_path,
        parsed_by=parsed.get("_parsed_by"),
        workflow_status="pending_review",
        content_bytes=image_bytes,
    )
    if duplicate_detected and file_path:
        try:
            os.remove(os.path.join(UPLOAD_DIR, file_path))
        except OSError:
            pass
    raw_event.status = "parsed"
    session.add(raw_event)
    session.commit()

    return {
        "status": "duplicate" if duplicate_detected else "pending_review",
        "duplicate_detected": duplicate_detected,
        "invoice": invoice.model_dump(mode="json"),
    }


# ---------------------------------------------------------------------------
# Review workflow: list -> edit -> confirm/reject/payment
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

    recompute_invoice_status(invoice)
    session.add(invoice)
    session.commit()
    session.refresh(invoice)
    return {"status": "updated", "invoice": invoice.model_dump(mode="json")}


@router.post("/{invoice_id}/confirm")
def confirm_invoice(
    invoice_id: int,
    record_payment: bool = Query(default=False, description="Also record a ledger payment transaction."),
    session: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """User approves -> confirms invoice + builds contact book; creates Transaction only if paid."""
    invoice = _get_owned_invoice(session, invoice_id, current_business_id)
    result = confirm_pending_invoice(session, invoice, record_payment=record_payment)
    return result


@router.post("/{invoice_id}/payment")
def add_invoice_payment(
    invoice_id: int,
    payload: InvoicePaymentRecordRequest,
    session: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Record an actual partial or full payment against a confirmed invoice."""
    invoice = _get_owned_invoice(session, invoice_id, current_business_id)
    if invoice.status == "rejected":
        raise HTTPException(status_code=400, detail="Cannot record payment on a rejected invoice.")
    try:
        return record_invoice_payment(
            session,
            invoice,
            payload.amount,
            method=payload.method,
            payment_date=payload.payment_date,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{invoice_id}/reject")
def reject_invoice(invoice_id: int, session: Session = Depends(get_session),
                   current_business_id: int = Depends(get_current_business_id)):
    invoice = _get_owned_invoice(session, invoice_id, current_business_id)
    invoice.status = "rejected"
    session.add(invoice)
    session.commit()
    return {"status": "rejected"}


# ---------------------------------------------------------------------------
# Legacy bulk confirm (CSV / document review flow)
# ---------------------------------------------------------------------------

@router.post("/confirm")
async def confirm_upload(payload: ConfirmUploadRequest,
                         session: Session = Depends(get_session),
                         current_business_id: int = Depends(get_current_business_id)):
    try:
        saved_txs = []
        for tx_data in payload.transactions:
            if tx_data.amount <= 0:
                raise HTTPException(status_code=422, detail="Transaction amount must be positive.")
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
    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save data: {str(e)}")
