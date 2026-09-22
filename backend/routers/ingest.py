from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session
from db import get_session
from schemas.ingest import (
    TransactionParseRequest, TransactionParseResponse,
    InvoiceParseRequest, InvoiceParseResponse,
    CSVParseRequest, CSVParseResponse
)
from agents.parser_agent import parse_transaction_with_ai, parse_invoice_with_ai
from agents.csv_agent import map_csv_columns_with_ai
from models.raw_event import RawEvent
from services.parser_services import parse_and_save_transaction
from utils.auth import get_current_business_id

router = APIRouter()

@router.post("/transaction", response_model=TransactionParseResponse)
def ingest_transaction(payload: TransactionParseRequest, db: Session = Depends(get_session),
                       current_business_id: int = Depends(get_current_business_id),
                       save: bool = Query(default=False,
                                          description="Persist the parsed transaction to the ledger.")):
    # Always log the raw input for audit / re-parsing.
    db.add(RawEvent(business_id=current_business_id,
                    source="text", raw_text=payload.raw_text))
    db.commit()

    # Preview calls may reuse a recent parse of the same message; ledger-saving
    # calls always parse fresh so every save creates its own transaction.
    preview_ttl = 600 if not save else None
    parsed = parse_transaction_with_ai(payload.raw_text, cache_ttl=preview_ttl)

    saved_id = None
    if save and "error" not in parsed:
        tx = parse_and_save_transaction(db, current_business_id, payload.raw_text)
        saved_id = tx.id

    return {"parsed_transaction": {**parsed, "saved_transaction_id": saved_id}}

@router.post("/invoice", response_model=InvoiceParseResponse)
def ingest_invoice(payload: InvoiceParseRequest, db: Session = Depends(get_session),
                   current_business_id: int = Depends(get_current_business_id)):
    # Log the raw OCR text against the caller's business.
    db.add(RawEvent(business_id=current_business_id,
                    source="ocr", raw_text=payload.ocr_text[:20000]))
    db.commit()

    parsed = parse_invoice_with_ai(payload.ocr_text)
    return {"parsed_invoice": parsed}

@router.post("/csv", response_model=CSVParseResponse)
def ingest_csv(payload: CSVParseRequest, current_business_id: int = Depends(get_current_business_id)):
    mapping = map_csv_columns_with_ai(payload.headers, payload.rows[:5])

    # If the LLM failed, fall back to a case-insensitive heuristic mapping so the
    # caller still gets usable canonical keys instead of silently passthrough rows.
    if not isinstance(mapping, dict) or "error" in mapping:
        lowered = {h.lower(): h for h in payload.headers}
        def find(*candidates):
            for c in candidates:
                if c in lowered:
                    return lowered[c]
            return None
        mapping = {
            "date_column": find("date", "txn_date", "transaction_date"),
            "amount_column": find("amount", "value", "amt"),
            "description_column": find("description", "narration", "details", "particulars"),
            "category_column": find("category", "type"),
        }

    parsed_txs = []
    for row in payload.rows:
        tx = {}
        for col, val in row.items():
            canonical = next(
                (k for k, v in mapping.items() if isinstance(v, str) and v == col), None
            )
            if canonical:
                tx[canonical] = val
            else:
                tx[col] = val  # Keep original if no mapping
        parsed_txs.append(tx)

    return {"parsed_transactions": parsed_txs}
