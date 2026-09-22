"""Regression tests for the fixes in this review:

- Tenant isolation on pitchdeck / upload / actions / ingest / business routers
- Invoice schema usage in parser_services (no silently-dropped fields)
- recompute_invoice_status overdue detection
- compute_business_metrics overdue_amount on the current schema
"""
import os
import pytest
from datetime import datetime, timedelta, timezone

os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-0123456789abcdef")
os.environ.setdefault("DATABASE_URL", "postgresql://unused:unused@localhost/unused")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

from tests.conftest import register_business, register_payload  # noqa: E402


def _login_token(client, business_uid, password="SecurePass123"):
    r = client.post("/auth/login", json={"business_id": business_uid, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(name="two_businesses")
def two_businesses_fixture(client):
    r1 = register_business(client, email="a@example.com")
    r2 = register_business(client, email="b@example.com", business_name="B Shop")
    from models.business import Business
    from sqlmodel import select
    # The register endpoint commits to the overridden session; read ids via the API instead.
    uid1 = r1.json()["business_uid"]
    token1 = _login_token(client, uid1)
    me = client.get("/auth/me", headers=_auth(token1)).json()
    b1_id = me["business"]["id"]
    uid2 = r2.json()["business_uid"]
    token2 = _login_token(client, uid2)
    me2 = client.get("/auth/me", headers=_auth(token2)).json()
    b2_id = me2["business"]["id"]
    return {"b1": b1_id, "token1": token1, "uid1": uid1,
            "b2": b2_id, "token2": token2, "uid2": uid2}


# ---------- Endpoint auth enforcement ----------

def test_pitchdeck_requires_auth(client):
    r = client.post("/pitchdeck/generate", json={})
    assert r.status_code == 401


def test_reports_requires_auth(client):
    r = client.post("/reports/financial", json={"metrics": {}})
    assert r.status_code == 401


def test_risk_requires_auth(client):
    r = client.post("/risk/analyze", json={"history": [], "context": {}})
    assert r.status_code == 401


def test_enrichment_requires_auth(client):
    r = client.post("/enrichment/match", json={"transaction": {}, "ledger_context": {}})
    assert r.status_code == 401


def test_ingest_requires_auth(client):
    r = client.post("/ingest/transaction", json={"raw_text": "paid 100"})
    assert r.status_code == 401


def test_upload_pending_requires_auth(client):
    r = client.get("/upload/pending?business_id=1")
    assert r.status_code == 401


def test_actions_reminder_requires_auth(client):
    r = client.post("/actions/send_whatsapp_reminder", json={
        "customer_name": "x", "customer_phone": "+919876543210",
        "invoice_number": "INV-1", "amount_due": 10, "due_date": "2026-01-01",
    })
    assert r.status_code == 401


def test_business_list_only_returns_own(two_businesses, client):
    r = client.get("/business/list", headers=_auth(two_businesses["token1"]))
    assert r.status_code == 200
    ids = [b["id"] for b in r.json()]
    assert ids == [two_businesses["b1"]]


def test_upload_file_of_other_business_is_404(two_businesses, client):
    """An invoice file belonging to business B must not be readable by A."""
    from models.invoice import Invoice
    from db import get_session

    # Insert an invoice for B through the dependency-overridden session.
    session = next(iter(client.app.dependency_overrides.values()))().__next__()
    inv = Invoice(business_id=two_businesses["b2"], direction="outflow",
                  total_amount=100.0, status="pending_review",
                  source_file_path=os.path.join(str(two_businesses["b2"]), "x.jpg"))
    session.add(inv)
    session.commit()
    invoice_id = inv.id
    session.close()

    r = client.get(f"/upload/{invoice_id}/file", headers=_auth(two_businesses["token1"]))
    assert r.status_code == 404


def test_confirm_upload_scopes_to_caller_business(two_businesses, client):
    """Legacy bulk confirm must ignore client-supplied business ids entirely."""
    from models.transaction import Transaction
    from sqlmodel import select

    get_override = next(iter(client.app.dependency_overrides.values()))
    gen = get_override()
    session = next(gen)
    r = client.post("/upload/confirm", headers=_auth(two_businesses["token1"]),
                    json={"transactions": [
                        {"direction": "inflow", "amount": 500.0,
                         "date": "2026-08-01", "description": "sale"}]})
    assert r.status_code == 200
    txs = session.exec(select(Transaction)).all()
    assert len(txs) == 1
    assert txs[0].business_id == two_businesses["b1"]
    session.close()


def test_reminder_rejects_non_e164_phone(client, two_businesses):
    r = client.post("/actions/send_whatsapp_reminder",
                    headers=_auth(two_businesses["token1"]),
                    json={"customer_name": "x", "customer_phone": "not-a-phone",
                          "invoice_number": "INV-1", "amount_due": 10,
                          "due_date": "2026-01-01"})
    assert r.status_code == 422


# ---------- Services ----------

def _make_invoice(**overrides) -> "Invoice":
    from models.invoice import Invoice
    base = dict(
        business_id=1,
        direction="inflow",
        total_amount=5000.0,
        payment_status="unpaid",
        status="confirmed",
        due_date=datetime.now(timezone.utc) - timedelta(days=5),
    )
    base.update(overrides)
    return Invoice(**base)


def test_recompute_marks_overdue_when_past_due_and_unpaid():
    from services.invoice_services import recompute_invoice_status
    inv = _make_invoice()
    recompute_invoice_status(inv)
    assert inv.payment_status == "overdue"


def test_recompute_leaves_paid_invoices_alone():
    from services.invoice_services import recompute_invoice_status
    inv = _make_invoice(payment_status="paid")
    recompute_invoice_status(inv)
    assert inv.payment_status == "paid"


def test_metrics_counts_overdue_on_current_schema():
    """overdue_amount must come from due_date/payment_status — not a legacy status."""
    from unittest.mock import MagicMock
    from services.pitchdeck_service import compute_business_metrics

    session = MagicMock()
    business = type("B", (), {"id": 1, "name": "T", "industry": None, "location": None})()
    overdue_inv = _make_invoice(total_amount=25000.0)
    paid_inv = _make_invoice(payment_status="paid", total_amount=9999.0)

    session.get.return_value = business
    # First exec() call -> transactions query; second -> invoices query.
    tx_result = MagicMock(all=lambda: [])
    inv_result = MagicMock(all=lambda: [overdue_inv, paid_inv])
    session.exec.side_effect = [tx_result, inv_result]

    metrics = compute_business_metrics(session, 1)

    assert metrics["overdue_amount"] == 25000.0


def test_cashflow_summary_includes_briefing_data(client, two_businesses):
    """The dashboard briefing needs monthly series + overdue_amount from cashflow."""
    from unittest.mock import patch

    fake_metrics = {
        "business_id": two_businesses["b1"],
        "monthly_revenue": {"2026-07": 100000.0, "2026-08": 112000.0},
        "monthly_outflow": {"2026-07": 80000.0, "2026-08": 90000.0},
        "total_inflow_last_3m": 212000.0,
        "total_outflow_last_3m": 170000.0,
        "revenue_growth_percent": 12.0,
        "overdue_amount": 27400.0,
    }
    with patch("routers.cashflow.compute_business_metrics", return_value=fake_metrics):
        r = client.get(f"/cashflow/summary/{two_businesses['b1']}",
                       headers=_auth(two_businesses["token1"]))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["overdue_amount"] == 27400.0
    assert data["net_balance"] == 42000.0
    months = data["monthly_in"]
    assert [m["label"] for m in months] == ["Jul", "Aug"]
    assert months[1]["inflow"] == 112000.0
    assert months[1]["outflow"] == 90000.0


def test_parser_services_uses_current_invoice_fields(monkeypatch):
    """Invoice created from a parsed message must carry amount/direction properly."""
    from services import parser_services
    from models.transaction import Transaction

    monkeypatch.setattr(parser_services, "parse_transaction_with_ai", lambda text: {
        "direction": "inflow", "amount": 1500.0, "method": "upi",
        "counterparty_name": "Raju", "category": "sales",
        "invoice": {"has_invoice": True, "invoice_number": "INV-101",
                    "due_date": "2027-01-15"},
    })

    saved = {}

    class EmptyResult:
        def first(self):
            return None

    class FakeSession:
        def exec(self, *_a, **_k):
            return EmptyResult()
        def add(self, obj):
            saved.setdefault(type(obj).__name__, []).append(obj)
            if isinstance(obj, Transaction):
                obj.id = 1
        def flush(self): pass
        def commit(self): pass
        def refresh(self, obj): pass

    tx = parser_services.parse_and_save_transaction(FakeSession(), 1, "msg", "test")
    invoices = saved["Invoice"]
    assert len(invoices) == 1
    inv = invoices[0]
    assert inv.total_amount == 1500.0      # not the dropped `amount` kwarg → 0.0
    assert inv.direction == "inflow"
    assert inv.payment_status == "unpaid"
    assert inv.invoice_number == "INV-101"
    assert tx.amount == 1500.0
