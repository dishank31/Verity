"""Integration tests for transaction, invoice OCR, and CSV ingestion workflows."""
import io
from PIL import Image
from sqlmodel import select

from models.invoice import Invoice
from models.raw_event import RawEvent
from models.transaction import Transaction
from tests.conftest import register_business


def _auth_token(client, email="owner@example.com"):
    reg = register_business(client, email=email)
    uid = reg.json()["business_uid"]
    login = client.post("/auth/login", json={"business_id": uid, "password": "SecurePass123"})
    return login.json()["access_token"]


def _make_png():
    img = Image.new("RGB", (200, 80), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_transaction_ingestion_workflow_persists_rawevent_contact_and_tx(client, session, monkeypatch):
    token = _auth_token(client)

    from agents import parser_agent
    monkeypatch.setattr(
        parser_agent,
        "generate_content",
        lambda *a, **k: {
            "direction": "inflow",
            "amount": 3250.0,
            "currency": "INR",
            "method": "upi",
            "counterparty_name": "Suresh Kirana",
            "category": "sales",
            "invoice": {"has_invoice": False},
        },
    )

    r = client.post(
        "/ingest/transaction?save=true",
        headers={"Authorization": f"Bearer {token}"},
        json={"raw_text": "Received Rs 3250 via UPI from Suresh Kirana"},
    )
    assert r.status_code == 200, r.text
    data = r.json()["parsed_transaction"]
    assert data["saved_transaction_id"] is not None

    raw_events = session.exec(select(RawEvent)).all()
    assert len(raw_events) == 1
    assert raw_events[0].status == "parsed"

    txs = session.exec(select(Transaction)).all()
    assert len(txs) == 1
    assert txs[0].amount == 3250.0


def test_transaction_ingestion_rejects_zero_amount_on_save(client, session, monkeypatch):
    token = _auth_token(client, email="zerotx@example.com")

    from agents import parser_agent
    monkeypatch.setattr(
        parser_agent,
        "generate_content",
        lambda *a, **k: {"error": "LLM unavailable"},
    )

    r = client.post(
        "/ingest/transaction?save=true",
        headers={"Authorization": f"Bearer {token}"},
        json={"raw_text": "garbled unparseable msg"},
    )
    assert r.status_code == 422
    assert session.exec(select(Transaction)).all() == []


def test_invoice_upload_workflow_end_to_end_and_duplicate_safe(client, session, monkeypatch):
    token = _auth_token(client, email="inv@example.com")

    from utils import ocr
    from services import invoice_services
    from agents import parser_agent

    monkeypatch.setattr(ocr, "_is_tesseract_available", lambda: True)
    monkeypatch.setattr(
        ocr,
        "_ocr_with_pytesseract",
        lambda _img: "TAX INVOICE #INV-9901 Date: 12/08/2026 Seller: Bharat Paper Total: 1180.00",
    )
    monkeypatch.setattr(
        parser_agent,
        "generate_content",
        lambda *a, **k: {
            "direction": "outflow",
            "invoice_number": "INV-9901",
            "invoice_date": "12/08/2026",
            "seller_name": "Bharat Paper",
            "subtotal": 1000.0,
            "tax_amount": 180.0,
            "total_amount": 1180.0,
            "payment_status": "unpaid",
        },
    )

    png = _make_png()
    r = client.post(
        "/ingest/invoice/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("bill.png", png, "image/png")},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["validation_status"] == "valid"
    assert body["invoice_id"] is not None
    assert body["duplicate_detected"] is False
    assert body["extracted_invoice"]["total_amount"] == 1180.0

    # Uploading same invoice again must detect duplicate and NOT create a second invoice or transaction
    r2 = client.post(
        "/ingest/invoice",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("bill.png", png, "image/png")},
    )
    assert r2.status_code == 200, r2.text
    assert r2.json()["duplicate_detected"] is True
    assert r2.json()["invoice_id"] == body["invoice_id"]

    invoices = session.exec(select(Invoice)).all()
    assert len(invoices) == 1
    assert session.exec(select(Transaction)).all() == []


def test_invoice_upload_rejects_invalid_and_corrupted_files(client, session):
    token = _auth_token(client, email="badfile@example.com")

    r_bad_type = client.post(
        "/ingest/invoice/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("script.sh", b"#!/bin/sh", "application/x-sh")},
    )
    assert r_bad_type.status_code == 415

    r_corrupt = client.post(
        "/ingest/invoice/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("corrupt.png", b"not-a-real-png", "image/png")},
    )
    assert r_corrupt.status_code == 400
    assert session.exec(select(Invoice)).all() == []


def test_invoice_llm_failure_does_not_persist_corrupted_record(client, session, monkeypatch):
    token = _auth_token(client, email="failai@example.com")

    from utils import ocr
    from agents import parser_agent

    monkeypatch.setattr(ocr, "_is_tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "_ocr_with_pytesseract", lambda _img: "Some invoice text 12345")
    monkeypatch.setattr(parser_agent, "generate_content", lambda *a, **k: {"bad": "output"})
    monkeypatch.setattr("time.sleep", lambda _s: None)

    r = client.post(
        "/ingest/invoice/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("bill.png", _make_png(), "image/png")},
    )
    assert r.status_code == 422
    assert session.exec(select(Invoice)).all() == []


def test_csv_ingestion_partial_errors_and_duplicates(client, session, monkeypatch):
    token = _auth_token(client, email="csv@example.com")

    from agents import csv_agent
    monkeypatch.setattr(
        csv_agent,
        "generate_content",
        lambda *a, **k: {
            "date_column": "Date",
            "amount_column": "Amount",
            "description_column": "Particulars",
            "category_column": "Category",
        },
    )

    payload = {
        "headers": ["Date", "Amount", "Particulars", "Category"],
        "rows": [
            {"Date": "10/08/2026", "Amount": "₹1,500", "Particulars": "Sale 1", "Category": "sales"},
            {"Date": "10/08/2026", "Amount": "₹1,500", "Particulars": "Sale 1", "Category": "sales"},  # duplicate
            {"Date": "bad-date", "Amount": "500", "Particulars": "Invalid row", "Category": "sales"},  # invalid
            {"Date": "11/08/2026", "Amount": "-400", "Particulars": "Stationery", "Category": "office"},
        ],
    }

    r = client.post("/ingest/csv?save=true", headers={"Authorization": f"Bearer {token}"}, json=payload)
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["total_rows"] == 4
    assert res["imported_count"] == 2
    assert res["duplicate_count"] == 1
    assert res["failed_count"] == 1
    assert len(session.exec(select(Transaction)).all()) == 2
