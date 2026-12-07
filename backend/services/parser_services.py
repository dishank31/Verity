from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import func
from sqlmodel import Session, select
from models.transaction import Transaction
from models.invoice import Invoice
from models.contact import Contact
from models.raw_event import RawEvent
from services.invoice_services import recompute_invoice_status
from agents.parser_agent import parse_transaction_with_ai


def _parse_date(value):
    """LLM dates arrive as strings; tolerate the common shapes (ISO & Indian DD/MM/YYYY)."""
    if not value:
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


def parse_and_save_transaction(
    session: Session,
    business_id: int,
    raw_text: str,
    source: str = "text",
    parsed: Optional[Dict[str, Any]] = None,
    raw_event: Optional[RawEvent] = None,
) -> Transaction:
    """Parse raw text (if not already parsed) and atomically persist Contact, optional Invoice ref, and Transaction."""
    if parsed is None:
        parsed = parse_transaction_with_ai(raw_text)

    if not isinstance(parsed, dict) or parsed.get("parsing_error") or parsed.get("error"):
        err_msg = (parsed or {}).get("parsing_error") or (parsed or {}).get("error") or "Transaction parsing failed"
        if raw_event is not None:
            raw_event.status = "failed"
            raw_event.error_message = str(err_msg)[:500]
            session.add(raw_event)
            session.commit()
        raise ValueError(str(err_msg))

    direction = parsed.get("direction") or "inflow"
    if direction not in ("inflow", "outflow"):
        direction = "inflow"

    try:
        amount = float(parsed.get("amount") or 0.0)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid transaction amount.") from exc

    if amount <= 0:
        if raw_event is not None:
            raw_event.status = "failed"
            raw_event.error_message = "Transaction amount must be positive"
            session.add(raw_event)
            session.commit()
        raise ValueError("Transaction amount must be positive; refusing to persist zero or negative amount.")

    # Contact (case-insensitive lookup to avoid duplicates)
    name = parsed.get("counterparty_name")
    contact = None
    if name and str(name).strip() and str(name).strip().lower() not in ("unknown", "none", "null"):
        name = str(name).strip()
        contact = session.exec(
            select(Contact).where(
                Contact.business_id == business_id,
                func.lower(Contact.name) == name.lower(),
            )
        ).first()
        if not contact:
            ctype = "customer" if direction == "inflow" else "supplier"
            contact = Contact(business_id=business_id, name=name, type=ctype)
            session.add(contact)
            session.flush()

    # Invoice reference if present — reuse existing invoice if same number exists
    invoice_obj = None
    inv = parsed.get("invoice") or {}
    if isinstance(inv, dict) and inv.get("has_invoice") and inv.get("invoice_number"):
        inv_num = str(inv.get("invoice_number")).strip()
        invoice_obj = session.exec(
            select(Invoice).where(
                Invoice.business_id == business_id,
                Invoice.invoice_number == inv_num,
            )
        ).first()
        if not invoice_obj:
            invoice_obj = Invoice(
                business_id=business_id,
                contact_id=contact.id if contact else None,
                direction=direction,
                counterparty_name=name if isinstance(name, str) else None,
                counterparty_type="customer" if direction == "inflow" else "supplier",
                invoice_number=inv_num,
                due_date=_parse_date(inv.get("due_date")),
                total_amount=amount,
                payment_status="unpaid",
                status="confirmed",
                confirmed_at=datetime.now(timezone.utc),
                source=source,
            )
            recompute_invoice_status(invoice_obj)
            session.add(invoice_obj)
            session.flush()

    # Transaction
    tx = Transaction(
        business_id=business_id,
        invoice_id=invoice_obj.id if invoice_obj else None,
        direction=direction,
        amount=amount,
        method=parsed.get("method") or "other",
        category=parsed.get("category") or "other",
        raw_text=raw_text,
        source=source,
    )
    session.add(tx)
    if raw_event is not None:
        raw_event.status = "parsed"
        session.add(raw_event)
    session.commit()
    session.refresh(tx)
    return tx
