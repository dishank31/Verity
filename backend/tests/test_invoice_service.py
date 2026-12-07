"""Unit tests for invoice persistence, status lifecycle, duplicates, and payment transactions."""
from datetime import datetime, timedelta, timezone
from sqlmodel import select

from models.business import Business
from models.contact import Contact
from models.invoice import Invoice
from models.transaction import Transaction
from schemas.invoice import ExtractedInvoiceData
from services.invoice_services import (
    persist_extracted_invoice,
    recompute_invoice_status,
    record_invoice_payment,
)


def test_recompute_status_handles_partial_paid_and_overdue():
    inv = Invoice(
        business_id=1,
        direction="inflow",
        total_amount=1000.0,
        paid_amount=400.0,
        payment_status="unpaid",
        status="confirmed",
        due_date=datetime.now(timezone.utc) + timedelta(days=5),
    )
    recompute_invoice_status(inv)
    assert inv.payment_status == "partial"

    inv.paid_amount = 1000.0
    recompute_invoice_status(inv)
    assert inv.payment_status == "paid"

    inv2 = Invoice(
        business_id=1,
        direction="inflow",
        total_amount=1000.0,
        paid_amount=0.0,
        payment_status="unpaid",
        status="confirmed",
        due_date=datetime.now(timezone.utc) - timedelta(days=3),
    )
    recompute_invoice_status(inv2)
    assert inv2.payment_status == "overdue"


def test_unpaid_invoice_does_not_create_transaction(session):
    biz = Business(name="Test Shop", business_uid="VRT-TEST-MUM-01")
    session.add(biz)
    session.commit()
    session.refresh(biz)

    extracted = ExtractedInvoiceData.model_validate({
        "direction": "outflow",
        "invoice_number": "INV-UNPAID-1",
        "seller_name": "Metro Wholesale",
        "total_amount": 2500.0,
        "payment_status": "unpaid",
    })
    inv, is_dup = persist_extracted_invoice(session, biz.id, extracted, content_bytes=b"img1")
    assert is_dup is False
    assert inv.payment_status == "unpaid"
    txs = session.exec(select(Transaction).where(Transaction.business_id == biz.id)).all()
    assert len(txs) == 0


def test_duplicate_invoice_prevented_but_same_amount_distinct_invoices_allowed(session):
    biz = Business(name="Test Shop", business_uid="VRT-TEST-MUM-02")
    session.add(biz)
    session.commit()
    session.refresh(biz)

    ext1 = ExtractedInvoiceData.model_validate({
        "direction": "outflow",
        "invoice_number": "INV-100",
        "seller_name": "Alpha Traders",
        "total_amount": 1500.0,
    })
    inv1, dup1 = persist_extracted_invoice(session, biz.id, ext1, content_bytes=b"bytes-a")
    inv1_again, dup_again = persist_extracted_invoice(session, biz.id, ext1, content_bytes=b"bytes-a")
    assert dup1 is False
    assert dup_again is True
    assert inv1.id == inv1_again.id

    # Distinct invoice with the SAME amount must be allowed
    ext2 = ExtractedInvoiceData.model_validate({
        "direction": "outflow",
        "invoice_number": "INV-101",
        "seller_name": "Alpha Traders",
        "total_amount": 1500.0,
    })
    inv2, dup2 = persist_extracted_invoice(session, biz.id, ext2, content_bytes=b"bytes-b")
    assert dup2 is False
    assert inv2.id != inv1.id
    # Contact should NOT be duplicated
    contacts = session.exec(select(Contact).where(Contact.business_id == biz.id)).all()
    assert len(contacts) == 1


def test_record_invoice_payment_updates_status_and_links_transaction(session):
    biz = Business(name="Test Shop", business_uid="VRT-TEST-MUM-03")
    session.add(biz)
    session.commit()
    session.refresh(biz)

    extracted = ExtractedInvoiceData.model_validate({
        "direction": "inflow",
        "invoice_number": "SALE-1",
        "buyer_name": "Ramesh",
        "total_amount": 2000.0,
        "payment_status": "unpaid",
    })
    inv, _ = persist_extracted_invoice(session, biz.id, extracted)
    res1 = record_invoice_payment(session, inv, 500.0, method="upi")
    assert res1["payment_status"] == "partial"

    res2 = record_invoice_payment(session, inv, 1500.0, method="bank")
    assert res2["payment_status"] == "paid"
    txs = session.exec(select(Transaction).where(Transaction.invoice_id == inv.id)).all()
    assert len(txs) == 2
    assert sum(t.amount for t in txs) == 2000.0
