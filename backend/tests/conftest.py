"""Shared fixtures for auth tests.

Uses an in-memory SQLite database so tests are fast and isolated,
and overrides the app's get_session dependency.
"""
import os
import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine
from sqlmodel.pool import StaticPool

# Set required env vars BEFORE importing app modules.
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-0123456789abcdef")
os.environ.setdefault("DATABASE_URL", "postgresql://unused:unused@localhost/unused")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ["RATE_LIMIT_ENABLED"] = "false"  # disable rate limiting in tests

from main import app  # noqa: E402
from db import get_session  # noqa: E402
from models import business, user, auth_session, ai_cache, background_job, invoice, transaction, contact, raw_event  # noqa: E402,F401
from workers import jobs as worker_jobs  # noqa: E402
from services import ai_cache as ai_cache_svc  # noqa: E402


@pytest.fixture(name="engine")
def engine_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    prev_worker_eng = worker_jobs.get_worker_engine()
    prev_cache_eng = ai_cache_svc._engine
    worker_jobs.set_worker_engine(engine)
    ai_cache_svc.set_engine(engine)
    yield engine
    worker_jobs.set_worker_engine(prev_worker_eng)
    ai_cache_svc.set_engine(prev_cache_eng)
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(name="session")
def session_fixture(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(engine):
    def get_session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


# ---------- Helpers ----------

def register_payload(**overrides):
    base = {
        "business_name": "Sharma General Store",
        "owner_name": "Ramesh Sharma",
        "business_type": "Retail",
        "industry": "Grocery",
        "city": "Mumbai",
        "area": "Andheri",
        "state": "Maharashtra",
        "pincode": "400053",
        "address": "Shop 12, MG Road",
        "email": "ramesh@example.com",
        "phone": "9876543210",
        "password": "SecurePass123",
        "confirm_password": "SecurePass123",
    }
    base.update(overrides)
    return base


def register_business(client, **overrides):
    return client.post("/auth/register", json=register_payload(**overrides))
