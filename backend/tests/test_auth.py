"""Tests for registration, login, JWT, refresh rotation, logout, and tenant isolation."""
import re
import pytest
from tests.conftest import register_business, register_payload


# ---------- Registration ----------

def test_register_success(client):
    r = register_business(client)
    assert r.status_code == 201, r.text
    data = r.json()
    assert re.match(r"^VRT-[A-Z]{2,5}-[A-Z]{3}-\d{2}$", data["business_uid"])
    assert data["business"]["verification_status"] == "UNVERIFIED"
    # Refresh cookie set
    assert "verity_refresh" in r.cookies


def test_register_no_plaintext_password(client, session):
    register_business(client)
    from models.user import User
    from sqlmodel import select
    u = session.exec(select(User)).first()
    assert u is not None
    assert u.password_hash != "SecurePass123"
    assert u.password_hash.startswith("$argon2")


def test_register_duplicate_email(client):
    register_business(client)
    r = register_business(client, business_name="Other Shop")
    assert r.status_code == 409


def test_register_weak_password(client):
    r = register_business(client, password="short", confirm_password="short")
    assert r.status_code == 422


def test_register_password_mismatch(client):
    r = register_business(client, confirm_password="Different123")
    assert r.status_code == 422


def test_business_ids_non_sequential(client):
    r1 = register_business(client, email="a@example.com")
    r2 = register_business(client, email="b@example.com", business_name="B Shop")
    uid1 = r1.json()["business_uid"]
    uid2 = r2.json()["business_uid"]
    assert uid1 != uid2


# ---------- Login ----------

def test_login_success(client):
    reg = register_business(client)
    uid = reg.json()["business_uid"]
    r = client.post("/auth/login", json={"business_id": uid, "password": "SecurePass123"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["business"]["business_uid"] == uid


def test_login_wrong_password(client):
    reg = register_business(client)
    uid = reg.json()["business_uid"]
    r = client.post("/auth/login", json={"business_id": uid, "password": "WrongPass123"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid Business ID or password."


def test_login_nonexistent_business_id(client):
    r = client.post("/auth/login", json={"business_id": "VRT-XXX-000000", "password": "SecurePass123"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid Business ID or password."


def test_login_case_insensitive_business_id(client):
    reg = register_business(client)
    uid = reg.json()["business_uid"]
    r = client.post("/auth/login", json={"business_id": uid.lower(), "password": "SecurePass123"})
    assert r.status_code == 200


# ---------- JWT / protected route ----------

def test_me_with_valid_token(client):
    reg = register_business(client)
    uid = reg.json()["business_uid"]
    login = client.post("/auth/login", json={"business_id": uid, "password": "SecurePass123"})
    token = login.json()["access_token"]
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["business"]["business_uid"] == uid


def test_me_without_token(client):
    r = client.get("/auth/me")
    assert r.status_code == 401


def test_me_with_malformed_token(client):
    r = client.get("/auth/me", headers={"Authorization": "Bearer not.a.token"})
    assert r.status_code == 401


def test_me_with_wrong_signature(client):
    import jwt as pyjwt
    reg = register_business(client)
    uid = reg.json()["business_uid"]
    login = client.post("/auth/login", json={"business_id": uid, "password": "SecurePass123"})
    token = login.json()["access_token"]
    payload = pyjwt.decode(token, options={"verify_signature": False})
    bad = pyjwt.encode(payload, "wrong-secret", algorithm="HS256")
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {bad}"})
    assert r.status_code == 401


# ---------- Refresh rotation ----------

def test_refresh_rotates_token(client):
    reg = register_business(client)
    old_cookie = reg.cookies.get("verity_refresh")
    r = client.post("/auth/refresh")
    assert r.status_code == 200
    assert r.json()["access_token"]
    new_cookie = r.cookies.get("verity_refresh")
    assert new_cookie and new_cookie != old_cookie


def test_refresh_without_cookie(client):
    # Use a fresh client with no cookies
    from fastapi.testclient import TestClient
    from main import app
    c = TestClient(app)
    r = c.post("/auth/refresh")
    assert r.status_code == 401


def test_old_refresh_token_rejected_after_rotation(client):
    reg = register_business(client)
    old_cookie = reg.cookies.get("verity_refresh")
    # First refresh rotates
    client.post("/auth/refresh")
    # Reuse old token -> should be rejected (reuse detection revokes family)
    client.cookies.set("verity_refresh", old_cookie)
    r = client.post("/auth/refresh")
    assert r.status_code == 401


# ---------- Logout ----------

def test_logout_revokes_session(client):
    reg = register_business(client)
    r = client.post("/auth/logout")
    assert r.status_code == 200
    # Refresh after logout should fail
    r2 = client.post("/auth/refresh")
    assert r2.status_code == 401


def test_logout_all(client):
    reg = register_business(client)
    uid = reg.json()["business_uid"]
    login = client.post("/auth/login", json={"business_id": uid, "password": "SecurePass123"})
    token = login.json()["access_token"]
    r = client.post("/auth/logout-all", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    r2 = client.post("/auth/refresh")
    assert r2.status_code == 401


# ---------- Tenant isolation ----------

def test_tenant_isolation_business_ids_differ(client):
    r1 = register_business(client, email="owner1@example.com")
    r2 = register_business(client, email="owner2@example.com", business_name="Second Shop")
    assert r1.json()["business_uid"] != r2.json()["business_uid"]


def _login_token(client, business_uid, password="SecurePass123"):
    r = client.post("/auth/login", json={"business_id": business_uid, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_tenant_isolation_cannot_access_other_business_cashflow(client, session):
    # Register two businesses
    r1 = register_business(client, email="a@example.com")
    r2 = register_business(client, email="b@example.com", business_name="B Shop")
    uid1 = r1.json()["business_uid"]
    uid2 = r2.json()["business_uid"]

    # Get their internal DB ids
    from models.business import Business
    from sqlmodel import select
    b1 = session.exec(select(Business).where(Business.business_uid == uid1)).first()
    b2 = session.exec(select(Business).where(Business.business_uid == uid2)).first()

    token1 = _login_token(client, uid1)

    # Business A accessing its own data -> allowed (may 404 if no data, but NOT 403)
    own = client.get(f"/cashflow/summary/{b1.id}", headers={"Authorization": f"Bearer {token1}"})
    assert own.status_code != 403

    # Business A accessing Business B's data -> denied
    other = client.get(f"/cashflow/summary/{b2.id}", headers={"Authorization": f"Bearer {token1}"})
    assert other.status_code == 403


def test_protected_route_requires_auth(client):
    r = client.get("/cashflow/summary/1")
    assert r.status_code == 401
