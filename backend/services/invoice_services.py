import hashlib
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import func
from sqlmodel import Session, select

from agents.parser_agent import parse_invoice_with_ai
from agents.vision_agent import parse_receipt_image
from models.business import Business
from models.contact import Contact
from models.invoice import Invoice
from models.raw_event import RawEvent
from models.transaction import Transaction
from schemas.invoice import ExtractedInvoiceData, InvoiceResponse
from utils.llm_validation import LLMValidationError, parse_and_validate_llm_output
from utils.logger import get_logger
from utils.ocr import (
    CorruptedFileError,
    extract_invoice_text,
)

logger = get_logger(__name__)


def _to_datetime(value: Optional[date | datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime(value.year, value.month, value.day)


def recompute_invoice_status(invoice: Invoice) -> None:
    """Derive payment_status from payment amounts and due_date without destructive overwrites.

    Workflow status (`pending_review` -> `confirmed` | `rejected`) stays distinct from
    ledger payment_status (`unpaid` | `partial` | `overdue` | `paid` | `unknown`).
    """
    if invoice.status in ("pending_review", "rejected"):
        return

    paid_amt = float(getattr(invoice, "paid_amount", 0.0) or 0.0)
    total_amt = float(invoice.total_amount or 0.0)

    if total_amt > 0 and paid_amt >= total_amt:
        invoice.payment_status = "paid"
        return
    if 0 < paid_amt < total_amt:
        invoice.payment_status = "partial"
        return

    if invoice.payment_status == "paid":
        return

    if invoice.due_date is not None:
        due = invoice.due_date if invoice.due_date.tzinfo else invoice.due_date.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if now > due and invoice.payment_status in ("unpaid", "pending", "unknown", ""):
            invoice.payment_status = "overdue"
        elif invoice.payment_status == "overdue":
            invoice.payment_status = "unpaid"


def match_or_create_contact(
    session: Session,
    business_id: int,
    name: Optional[str],
    ctype: Optional[str] = None,
    phone: Optional[str] = None,
) -> Optional[Contact]:
    """Match an existing contact (case-insensitive) or create one when sufficient info exists."""
    if not name or not str(name).strip():
        return None
    cleaned = str(name).strip()
    if cleaned.lower() in ("unknown", "none", "null", "n/a", "-"):
        return None

    existing = session.exec(
        select(Contact).where(
            Contact.business_id == business_id,
            func.lower(Contact.name) == cleaned.lower(),
        )
    ).first()
    if existing is not None:
        return existing

    contact_type = ctype if ctype in ("customer", "supplier") else "customer"
    contact = Contact(
        business_id=business_id,
        name=cleaned,
        type=contact_type,
        phone=phone,
    )
    session.add(contact)
    session.flush()
    return contact


def compute_invoice_idempotency_key(
    business_id: int,
    invoice_number: Optional[str],
    direction: str = "outflow",
    content_bytes: Optional[bytes] = None,
) -> Optional[str]:
    """Compute a stable duplicate-detection key scoped to the business.

    Uses (business_id, direction, invoice_number) when an invoice number is present,
    or falls back to the SHA-256 of the uploaded bytes so identical repeated uploads
    are caught without blocking distinct legitimate invoices of the same amount.
    """
    if invoice_number and invoice_number.strip():
        norm = f"{business_id}|{direction}|{invoice_number.strip().lower()}"
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()
    if content_bytes:
        file_hash = hashlib.sha256(content_bytes).hexdigest()
        return hashlib.sha256(f"{business_id}|file|{file_hash}".encode("utf-8")).hexdigest()
    return None


def find_duplicate_invoice(
    session: Session,
    business_id: int,
    invoice_number: Optional[str],
    direction: str,
    idempotency_key: Optional[str],
) -> Optional[Invoice]:
    """Return an existing active (non-rejected) invoice matching key or invoice number."""
    if idempotency_key:
        by_key = session.exec(
            select(Invoice).where(
                Invoice.business_id == business_id,
                Invoice.idempotency_key == idempotency_key,
                Invoice.status != "rejected",
            )
        ).first()
        if by_key is not None:
            return by_key

    if invoice_number and invoice_number.strip():
        by_num = session.exec(
            select(Invoice).where(
                Invoice.business_id == business_id,
                func.lower(Invoice.invoice_number) == invoice_number.strip().lower(),
                Invoice.direction == direction,
                Invoice.status != "rejected",
            )
        ).first()
        if by_num is not None:
            return by_num

    return None


def _ensure_payment_transaction_for_invoice(
    session: Session,
    invoice: Invoice,
    amount: Optional[float] = None,
    method: str = "other",
    tx_date: Optional[datetime] = None,
) -> Optional[Transaction]:
    """Create a linked Transaction only when payment evidence exists and no duplicate exists."""
    existing_tx = session.exec(
        select(Transaction).where(
            Transaction.business_id == invoice.business_id,
            Transaction.invoice_id == invoice.id,
        )
    ).first()
    if existing_tx is not None:
        return existing_tx

    tx_amount = float(amount if amount is not None else invoice.total_amount or 0.0)
    if tx_amount <= 0:
        return None

    tx = Transaction(
        business_id=invoice.business_id,
        invoice_id=invoice.id,
        direction=invoice.direction,
        amount=tx_amount,
        method=method,
        category="sales" if invoice.direction == "inflow" else "inventory",
        date=tx_date or invoice.issue_date or datetime.utcnow(),
        raw_text=f"Invoice {invoice.invoice_number or invoice.id} - {invoice.counterparty_name or ''}".strip(),
        source="invoice",
    )
    session.add(tx)
    return tx


def persist_extracted_invoice(
    session: Session,
    business_id: int,
    extracted: ExtractedInvoiceData,
    *,
    raw_text: Optional[str] = None,
    source: str = "ocr",
    source_file_path: Optional[str] = None,
    parsed_by: Optional[str] = None,
    workflow_status: str = "confirmed",
    content_bytes: Optional[bytes] = None,
) -> tuple[Invoice, bool]:
    """Persist a validated ExtractedInvoiceData into PostgreSQL with idempotency.

    Returns (invoice, duplicate_detected).
    Never fabricates a Transaction for unpaid/due invoices.
    """
    idem_key = compute_invoice_idempotency_key(
        business_id,
        extracted.invoice_number,
        extracted.direction,
        content_bytes=content_bytes,
    )
    duplicate = find_duplicate_invoice(
        session,
        business_id,
        extracted.invoice_number,
        extracted.direction,
        idem_key,
    )
    if duplicate is not None:
        return duplicate, True

    ctype = extracted.counterparty_type
    if ctype not in ("supplier", "customer"):
        ctype = "customer" if extracted.direction == "inflow" else "supplier"

    counterparty_name = extracted.counterparty_name
    if not counterparty_name:
        counterparty_name = extracted.buyer_name if extracted.direction == "inflow" else extracted.seller_name

    contact = match_or_create_contact(session, business_id, counterparty_name, ctype)

    subtotal_val = float(extracted.subtotal) if extracted.subtotal is not None else 0.0
    if extracted.tax_amount is not None:
        tax_val = float(extracted.tax_amount)
    else:
        parts = [x for x in (extracted.cgst, extracted.sgst, extracted.igst) if x is not None]
        tax_val = float(sum(parts)) if parts else 0.0

    # Payment evidence: only mark paid_amount if explicitly paid
    paid_amount = float(extracted.total_amount) if extracted.payment_status == "paid" else 0.0

    invoice = Invoice(
        business_id=business_id,
        direction=extracted.direction,
        counterparty_name=counterparty_name,
        counterparty_type=ctype,
        seller_name=extracted.seller_name,
        seller_gstin=extracted.seller_gstin,
        buyer_name=extracted.buyer_name,
        buyer_gstin=extracted.buyer_gstin,
        invoice_number=extracted.invoice_number,
        issue_date=_to_datetime(extracted.issue_date),
        due_date=_to_datetime(extracted.due_date),
        currency=extracted.currency or "INR",
        subtotal=subtotal_val,
        tax_amount=tax_val,
        cgst=extracted.cgst,
        sgst=extracted.sgst,
        igst=extracted.igst,
        discount=extracted.discount,
        total_amount=float(extracted.total_amount),
        paid_amount=paid_amount,
        payment_status=extracted.payment_status,
        line_items=[item.model_dump(mode="json") for item in extracted.line_items],
        notes=extracted.notes,
        raw_text=raw_text[:20000] if raw_text else None,
        source=source,
        source_file_path=source_file_path,
        parsed_by=parsed_by,
        idempotency_key=idem_key,
        status=workflow_status,
        confidence=extracted.confidence,
        validation_warnings=extracted.validation_warnings,
        contact_id=contact.id if contact else None,
        confirmed_at=datetime.utcnow() if workflow_status == "confirmed" else None,
    )
    recompute_invoice_status(invoice)
    session.add(invoice)
    session.flush()

    # Only record a ledger Transaction when there is genuine payment evidence
    if workflow_status == "confirmed" and invoice.payment_status == "paid":
        _ensure_payment_transaction_for_invoice(session, invoice)

    session.commit()
    session.refresh(invoice)
    return invoice, False


def ingest_invoice_document(
    session: Session,
    business_id: int,
    file_bytes: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    *,
    workflow_status: str = "confirmed",
    source_file_path: Optional[str] = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Full end-to-end invoice ingestion: validate -> OCR -> AI parse -> validate -> persist."""
    req_id = request_id or uuid.uuid4().hex
    business = session.get(Business, business_id)
    if not business:
        raise ValueError("Business not found")

    ocr_result = extract_invoice_text(
        file_bytes, filename=filename, content_type=content_type, allow_pdf=True
    )

    raw_event = RawEvent(
        business_id=business_id,
        source="ocr_upload",
        raw_text=(ocr_result.text or f"[binary:{filename or 'upload'}]")[:20000],
        status="received",
    )
    session.add(raw_event)
    session.commit()
    session.refresh(raw_event)

    parsed_dict: Dict[str, Any]
    parsed_by = ocr_result.engine

    if not ocr_result.is_empty:
        parsed_dict = parse_invoice_with_ai(
            ocr_result.text,
            business_name=business.name,
        )
        parsed_by = f"{ocr_result.engine}+llm"
    else:
        # Image with empty local OCR -> try Vision fallback if JPEG/PNG/WEBP
        if content_type and content_type.startswith("image/"):
            parsed_dict = parse_receipt_image(
                file_bytes,
                mime_type=content_type,
                business_name=business.name,
            )
            parsed_by = parsed_dict.get("_parsed_by", "gemini-vision") if isinstance(parsed_dict, dict) else "vision"
        else:
            raw_event.status = "failed"
            raw_event.error_message = "No readable text extracted from invoice."
            session.add(raw_event)
            session.commit()
            raise CorruptedFileError("Could not extract readable text from the uploaded document.")

    if not isinstance(parsed_dict, dict) or "error" in parsed_dict:
        err = (parsed_dict or {}).get("error", "Failed to parse invoice.")
        raw_event.status = "failed"
        raw_event.error_message = str(err)[:500]
        session.add(raw_event)
        session.commit()
        return {
            "request_id": req_id,
            "status": "failed",
            "validation_status": "failed",
            "invoice_id": None,
            "duplicate_detected": False,
            "ocr_text_length": len(ocr_result.text),
            "extracted_invoice": None,
            "invoice": None,
            "validation_warnings": ocr_result.warnings,
            "confidence": None,
            "error": str(err),
        }

    try:
        extracted = parse_and_validate_llm_output(parsed_dict, ExtractedInvoiceData)
    except LLMValidationError as exc:
        raw_event.status = "failed"
        raw_event.error_message = exc.message[:500]
        session.add(raw_event)
        session.commit()
        return {
            "request_id": req_id,
            "status": "failed",
            "validation_status": "failed",
            "invoice_id": None,
            "duplicate_detected": False,
            "ocr_text_length": len(ocr_result.text),
            "extracted_invoice": None,
            "invoice": None,
            "validation_warnings": ocr_result.warnings + [exc.message],
            "confidence": None,
            "error": exc.message,
        }

    all_warnings = list(ocr_result.warnings) + list(extracted.validation_warnings)
    extracted.validation_warnings = all_warnings

    invoice, is_duplicate = persist_extracted_invoice(
        session,
        business_id,
        extracted,
        raw_text=ocr_result.text or parsed_dict.get("_raw_text"),
        source="ocr",
        source_file_path=source_file_path,
        parsed_by=parsed_by,
        workflow_status=workflow_status,
        content_bytes=file_bytes,
    )

    raw_event.status = "parsed"
    session.add(raw_event)
    session.commit()

    if is_duplicate:
        validation_status = "duplicate"
    elif all_warnings:
        validation_status = "valid_with_warnings"
    else:
        validation_status = "valid"

    return {
        "request_id": req_id,
        "status": "duplicate" if is_duplicate else invoice.status,
        "validation_status": validation_status,
        "invoice_id": invoice.id,
        "duplicate_detected": is_duplicate,
        "ocr_text_length": len(ocr_result.text),
        "extracted_invoice": extracted.model_dump(mode="json"),
        "invoice": InvoiceResponse.model_validate(invoice, from_attributes=True).model_dump(mode="json"),
        "validation_warnings": all_warnings,
        "confidence": extracted.confidence,
        "error": None,
    }


def confirm_pending_invoice(
    session: Session,
    invoice: Invoice,
    *,
    record_payment: bool = False,
) -> Dict[str, Any]:
    """Confirm a pending_review invoice, link contact, and optionally record payment."""
    if invoice.status == "confirmed":
        return {"status": "already_confirmed", "invoice_id": invoice.id}

    invoice.status = "confirmed"
    invoice.confirmed_at = datetime.utcnow()

    contact = match_or_create_contact(
        session,
        invoice.business_id,
        invoice.counterparty_name,
        invoice.counterparty_type,
    )
    if contact:
        invoice.contact_id = contact.id

    if record_payment and invoice.total_amount > 0:
        invoice.paid_amount = invoice.total_amount
        invoice.payment_status = "paid"

    recompute_invoice_status(invoice)
    session.add(invoice)
    session.flush()

    tx = None
    if invoice.payment_status == "paid":
        tx = _ensure_payment_transaction_for_invoice(session, invoice)

    session.commit()
    session.refresh(invoice)
    return {
        "status": "confirmed",
        "invoice_id": invoice.id,
        "payment_status": invoice.payment_status,
        "contact_created_or_linked": bool(contact),
        "transaction_id": tx.id if tx else None,
    }


def record_invoice_payment(
    session: Session,
    invoice: Invoice,
    amount: float,
    *,
    method: str = "bank",
    payment_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Record an actual cash/bank payment against an invoice and create a linked Transaction."""
    if amount <= 0:
        raise ValueError("Payment amount must be positive.")

    new_paid = round(float(invoice.paid_amount or 0.0) + float(amount), 2)
    invoice.paid_amount = new_paid
    recompute_invoice_status(invoice)
    session.add(invoice)

    tx = Transaction(
        business_id=invoice.business_id,
        invoice_id=invoice.id,
        direction=invoice.direction,
        amount=round(float(amount), 2),
        method=method,
        category="sales" if invoice.direction == "inflow" else "inventory",
        date=_to_datetime(payment_date) or datetime.utcnow(),
        raw_text=f"Payment for Invoice {invoice.invoice_number or invoice.id}",
        source="invoice_payment",
    )
    session.add(tx)
    session.commit()
    session.refresh(invoice)
    session.refresh(tx)
    return {
        "invoice_id": invoice.id,
        "paid_amount": invoice.paid_amount,
        "payment_status": invoice.payment_status,
        "transaction_id": tx.id,
    }
