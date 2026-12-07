"""Cross-tenant authorization and JWT security tests."""
from datetime import timedelta
import jwt as pyjwt
import pytest

from models.invoice import Invoice
from services.token_service import create_access_token
from tests.conftest import register_business


def _setup_two_tenants(client):
    r1 = register_business(client, email="tenant_a@example.com", business_name="Tenant A Shop")
    r2 = register_business(client, email="tenant_b@example.com", business_name="Tenant B Shop")
    uid1 = r1.json()["business_uid"]
    uid2 = r2.json()["business_uid"]
    t1 = client.post("/auth/login", json={"business_id": uid1, "password": "SecurePass123"}).json()["access_token"]
    t2 = client.post("/auth/login", json={"business_id": uid2, "password": "SecurePass123"}).json()["access_token"]
    b1 = client.get("/auth/me", headers={"Authorization": f"Bearer {t1}"}).json()["business"]["id"]
    b2 = client.get("/auth/me", headers={"Authorization": f"Bearer {t2}"}).json()["business"]["id"]
    return {"t1": t1, "b1": b1, "t2": t2, "b2": b2}


def test_expired_jwt_is_rejected(client):
    r = register_business(client, email="exp@example.com")
    uid = r.json()["business_uid"]
    token = client.post("/auth/login", json={"business_id": uid, "password": "SecurePass123"}).json()["access_token"]
    user_sub = pyjwt.decode(token, options={"verify_signature": False})["sub"]
    expired = create_access_token(int(user_sub), expires_delta=timedelta(minutes=-5))

    res = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401


def test_cross_tenant_business_access_denied(client):
    tenants = _setup_two_tenants(client)
    h1 = {"Authorization": f"Bearer {tenants['t1']}"}

    assert client.get(f"/business/{tenants['b1']}", headers=h1).status_code == 200
    assert client.get(f"/business/{tenants['b2']}", headers=h1).status_code == 403
    assert client.get(f"/insights/{tenants['b2']}", headers=h1).status_code == 403
    assert client.get(f"/forecast/{tenants['b2']}", headers=h1).status_code == 403
    assert client.get(f"/cashflow/summary/{tenants['b2']}", headers=h1).status_code == 403
    assert client.post("/pitchdeck/generate", headers=h1, json={"business_id": tenants["b2"]}).status_code == 403


def test_cross_tenant_spoofed_transaction_business_id_denied(client):
    tenants = _setup_two_tenants(client)
    h1 = {"Authorization": f"Bearer {tenants['t1']}"}
    r = client.post(
        "/ingest/transaction",
        headers=h1,
        json={"business_id": tenants["b2"], "raw_text": "Paid 100"},
    )
    assert r.status_code == 403


def test_cross_tenant_invoice_access_denied(client, session):
    tenants = _setup_two_tenants(client)
    inv_b = Invoice(
        business_id=tenants["b2"],
        direction="outflow",
        total_amount=999.0,
        status="pending_review",
    )
    session.add(inv_b)
    session.commit()
    session.refresh(inv_b)

    h1 = {"Authorization": f"Bearer {tenants['t1']}"}
    assert client.put(f"/upload/{inv_b.id}", headers=h1, json={"total_amount": 1.0}).status_code == 404
    assert client.post(f"/upload/{inv_b.id}/confirm", headers=h1).status_code == 404
    assert client.post(f"/upload/{inv_b.id}/reject", headers=h1).status_code == 404
