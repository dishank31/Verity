from datetime import datetime, timezone

from sqlmodel import Session, select
from models.transaction import Transaction
from models.invoice import Invoice
from models.contact import Contact
from services.invoice_services import recompute_invoice_status
from agents.parser_agent import parse_transaction_with_ai


def _parse_date(value):
    """LLM dates arrive as strings; tolerate the common shapes."""
    if not value:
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


def parse_and_save_transaction(session: Session, business_id: int, raw_text: str, source: str) -> Transaction:
    parsed = parse_transaction_with_ai(raw_text)

    direction = parsed.get("direction") or "inflow"
    amount = float(parsed.get("amount") or 0.0)

    # Contact
    name = parsed.get("counterparty_name")
    contact = None
    if name and str(name).strip() and str(name).strip().lower() != "unknown":
        name = str(name).strip()
        contact = session.exec(
            select(Contact).where(Contact.business_id == business_id, Contact.name == name)
        ).first()
        if not contact:
            contact = Contact(business_id=business_id, name=name)
            session.add(contact)
            session.flush()

    # Invoice if present — must use the current Invoice schema
    # (total_amount/direction/payment_status; there is no `amount`/`type` column).
    invoice_obj = None
    inv = parsed.get("invoice") or {}
    if isinstance(inv, dict) and inv.get("has_invoice") and inv.get("invoice_number"):
        invoice_obj = Invoice(
            business_id=business_id,
            contact_id=contact.id if contact else None,
            direction=direction,
            counterparty_name=name,
            counterparty_type="customer" if direction == "inflow" else "supplier",
            invoice_number=str(inv.get("invoice_number")),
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
    session.commit()
    session.refresh(tx)
    return tx
