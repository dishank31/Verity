import hashlib
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlmodel import Session, select

from agents.csv_agent import map_csv_columns_with_ai
from agents.parser_agent import parse_invoice_with_ai, parse_transaction_with_ai
from db import get_session
from models.raw_event import RawEvent
from models.transaction import Transaction
from schemas.ingest import (
    CSVParseRequest,
    CSVParseResponse,
    CSVRowError,
    InvoiceParseRequest,
    TransactionParseRequest,
    TransactionParseResponse,
)
from schemas.invoice import ExtractedInvoiceData, InvoiceOCRResponse
from services.invoice_services import ingest_invoice_document, persist_extracted_invoice
from services.parser_services import parse_and_save_transaction
from utils.auth import enforce_business_access, get_current_business_id
from utils.llm_validation import LLMValidationError, parse_and_validate_llm_output
from utils.ocr import UploadValidationError

router = APIRouter()


def _parse_csv_date(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_csv_amount(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s:
        return None
    cleaned = s.replace("₹", "").replace("INR", "").replace("Rs.", "").replace("Rs", "").replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


@router.post("/transaction", response_model=TransactionParseResponse)
def ingest_transaction(
    payload: TransactionParseRequest,
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
    save: bool = Query(default=False, description="Persist the parsed transaction to the ledger."),
):
    if payload.business_id is not None:
        enforce_business_access(payload.business_id, current_business_id)

    raw_event = RawEvent(
        business_id=current_business_id,
        source="text",
        raw_text=payload.raw_text,
        status="received",
    )
    db.add(raw_event)
    db.commit()
    db.refresh(raw_event)

    preview_ttl = 600 if not save else None
    parsed = parse_transaction_with_ai(payload.raw_text, cache_ttl=preview_ttl)

    saved_id = None
    if save:
        if parsed.get("parsing_error") or parsed.get("error"):
            raw_event.status = "failed"
            raw_event.error_message = str(parsed.get("parsing_error") or parsed.get("error"))[:500]
            db.add(raw_event)
            db.commit()
            raise HTTPException(
                status_code=422,
                detail=f"Failed to parse transaction: {parsed.get('parsing_error') or parsed.get('error')}",
            )
        try:
            tx = parse_and_save_transaction(
                db,
                current_business_id,
                payload.raw_text,
                source="text",
                parsed=parsed,
                raw_event=raw_event,
            )
            saved_id = tx.id
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    else:
        if not parsed.get("parsing_error") and not parsed.get("error"):
            raw_event.status = "parsed"
            db.add(raw_event)
            db.commit()

    return {"parsed_transaction": {**parsed, "saved_transaction_id": saved_id}}


@router.post("/invoice/upload", response_model=InvoiceOCRResponse)
async def ingest_invoice_upload(
    file: UploadFile = File(...),
    workflow_status: str = Query(
        default="confirmed",
        pattern="^(confirmed|pending_review)$",
        description="Initial review workflow status for persisted invoice.",
    ),
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Upload an invoice image (JPG/PNG/WebP) or PDF for OCR, AI parsing, validation, and persistence."""
    request_id = uuid.uuid4().hex
    content = await file.read()
    try:
        result = ingest_invoice_document(
            db,
            current_business_id,
            content,
            file.filename,
            file.content_type,
            workflow_status=workflow_status,
            request_id=request_id,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if result.get("validation_status") == "failed" and result.get("error"):
        raise HTTPException(status_code=422, detail=result["error"])
    return result


@router.post("/invoice")
async def ingest_invoice(
    request: Request,
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
    save: bool = Query(default=False, description="Persist OCR-text invoice to the database (JSON mode)."),
):
    """Ingest an invoice via multipart file upload OR legacy JSON {ocr_text}."""
    ctype = (request.headers.get("content-type") or "").lower()

    # Multipart upload path
    if "multipart/form-data" in ctype:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(status_code=400, detail="Missing 'file' in multipart upload.")
        content = await upload.read()
        try:
            result = ingest_invoice_document(
                db,
                current_business_id,
                content,
                getattr(upload, "filename", "invoice"),
                getattr(upload, "content_type", None),
                workflow_status="confirmed",
            )
        except UploadValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if result.get("validation_status") == "failed" and result.get("error"):
            raise HTTPException(status_code=422, detail=result["error"])
        return result

    # Legacy JSON {ocr_text} path
    try:
        body = await request.json()
        payload = InvoiceParseRequest.model_validate(body)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid invoice payload: {exc}") from exc

    raw_event = RawEvent(
        business_id=current_business_id,
        source="ocr",
        raw_text=payload.ocr_text[:20000],
        status="received",
    )
    db.add(raw_event)
    db.commit()
    db.refresh(raw_event)

    parsed = parse_invoice_with_ai(payload.ocr_text)
    if "error" in parsed:
        raw_event.status = "failed"
        raw_event.error_message = str(parsed["error"])[:500]
        db.add(raw_event)
        db.commit()
        return {"parsed_invoice": parsed, "validation_status": "failed"}

    raw_event.status = "parsed"
    db.add(raw_event)
    db.commit()

    invoice_id = None
    validation_warnings: List[str] = []
    if save:
        try:
            extracted = parse_and_validate_llm_output(parsed, ExtractedInvoiceData)
            inv, _ = persist_extracted_invoice(
                db,
                current_business_id,
                extracted,
                raw_text=payload.ocr_text,
                source="ocr",
                parsed_by="text-llm",
                workflow_status="confirmed",
            )
            invoice_id = inv.id
            validation_warnings = extracted.validation_warnings
        except LLMValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.message) from exc

    return {
        "parsed_invoice": parsed,
        "invoice_id": invoice_id,
        "validation_status": "valid_with_warnings" if validation_warnings else "valid",
        "validation_warnings": validation_warnings,
    }


@router.post("/csv", response_model=CSVParseResponse)
def ingest_csv(
    payload: CSVParseRequest,
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
    save: bool = Query(default=False, description="Persist valid non-duplicate CSV rows to the ledger."),
):
    """Map CSV columns, validate rows, detect duplicates, and optionally persist valid transactions."""
    if not payload.headers:
        raise HTTPException(status_code=400, detail="CSV headers cannot be empty.")

    raw_event = RawEvent(
        business_id=current_business_id,
        source="csv",
        raw_text=f"headers={payload.headers}; rows={len(payload.rows)}",
        status="received",
    )
    db.add(raw_event)
    db.commit()

    mapping = map_csv_columns_with_ai(payload.headers, payload.rows[:5])

    if not isinstance(mapping, dict) or "error" in mapping:
        lowered = {h.lower().strip(): h for h in payload.headers}

        def find(*candidates):
            for c in candidates:
                if c in lowered:
                    return lowered[c]
            return None

        mapping = {
            "date_column": find("date", "txn_date", "transaction_date", "tx_date"),
            "amount_column": find("amount", "value", "amt", "total"),
            "description_column": find("description", "narration", "details", "particulars", "memo"),
            "category_column": find("category", "type"),
            "direction_column": find("direction", "dr/cr", "cr/dr", "debit/credit"),
        }

    date_col = mapping.get("date_column")
    amt_col = mapping.get("amount_column")
    desc_col = mapping.get("description_column")
    cat_col = mapping.get("category_column")
    dir_col = mapping.get("direction_column")

    # Preload existing transaction signatures for duplicate detection when saving
    existing_sigs = set()
    if save:
        existing_rows = db.exec(
            select(Transaction).where(Transaction.business_id == current_business_id)
        ).all()
        for t in existing_rows:
            sig = hashlib.sha256(
                f"{t.date.strftime('%Y-%m-%d')}|{t.direction}|{t.amount:.2f}|{(t.raw_text or '').strip().lower()}".encode()
            ).hexdigest()
            existing_sigs.add(sig)

    seen_batch_sigs = set()
    parsed_txs: List[Dict[str, Any]] = []
    errors: List[CSVRowError] = []
    duplicate_count = 0
    imported_count = 0
    to_save: List[Transaction] = []

    for idx, row in enumerate(payload.rows):
        # Preserve mapped canonical keys for backward compatibility
        mapped_row: Dict[str, Any] = {}
        for col, val in row.items():
            canonical = next(
                (k for k, v in mapping.items() if isinstance(v, str) and v == col),
                None,
            )
            mapped_row[canonical or col] = val

        raw_date = row.get(date_col) if date_col else mapped_row.get("date_column")
        raw_amt = row.get(amt_col) if amt_col else mapped_row.get("amount_column")
        raw_desc = str((row.get(desc_col) if desc_col else mapped_row.get("description_column")) or "").strip()
        raw_cat = str((row.get(cat_col) if cat_col else mapped_row.get("category_column")) or "other").strip() or "other"
        raw_dir = str((row.get(dir_col) if dir_col else mapped_row.get("direction_column")) or "").strip().lower()

        parsed_date = _parse_csv_date(raw_date)
        parsed_amt = _parse_csv_amount(raw_amt)

        if date_col and parsed_date is None:
            errors.append(CSVRowError(row_index=idx, error=f"Invalid or missing date '{raw_date}'", raw_row=row))
            continue
        if parsed_amt is None or parsed_amt == 0:
            errors.append(CSVRowError(row_index=idx, error=f"Invalid or zero amount '{raw_amt}'", raw_row=row))
            continue

        if raw_dir in ("inflow", "credit", "cr", "in", "receipt"):
            direction = "inflow"
        elif raw_dir in ("outflow", "debit", "dr", "out", "expense", "payment"):
            direction = "outflow"
        else:
            direction = "outflow" if parsed_amt < 0 else "inflow"

        abs_amount = round(abs(parsed_amt), 2)
        eff_date = parsed_date or datetime.utcnow()
        sig = hashlib.sha256(
            f"{eff_date.strftime('%Y-%m-%d')}|{direction}|{abs_amount:.2f}|{raw_desc.lower()}".encode()
        ).hexdigest()

        if sig in seen_batch_sigs or sig in existing_sigs:
            duplicate_count += 1
            continue
        seen_batch_sigs.add(sig)

        mapped_row["normalized"] = {
            "date": eff_date.strftime("%Y-%m-%d"),
            "amount": abs_amount,
            "direction": direction,
            "description": raw_desc,
            "category": raw_cat,
        }
        parsed_txs.append(mapped_row)

        if save:
            to_save.append(
                Transaction(
                    business_id=current_business_id,
                    direction=direction,
                    amount=abs_amount,
                    method="bank",
                    category=raw_cat,
                    date=eff_date,
                    raw_text=raw_desc or f"CSV row {idx + 1}",
                    source="csv",
                )
            )

    if save and to_save:
        # Safe batch commit
        batch_size = 100
        for i in range(0, len(to_save), batch_size):
            for tx in to_save[i:i + batch_size]:
                db.add(tx)
            db.commit()
        imported_count = len(to_save)

    raw_event.status = "parsed"
    db.add(raw_event)
    db.commit()

    return CSVParseResponse(
        total_rows=len(payload.rows),
        valid_count=len(parsed_txs),
        imported_count=imported_count,
        failed_count=len(errors),
        duplicate_count=duplicate_count,
        errors=errors,
        parsed_transactions=parsed_txs,
    )
