"""Tests for the AI reliability layer: cache, single-flight, cooldowns,
daily ceilings, mode gating, and the deterministic insight engine."""
import os
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine
from sqlmodel.pool import StaticPool

os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-0123456789abcdef")
os.environ.setdefault("DATABASE_URL", "postgresql://unused:unused@localhost/unused")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

from tests.conftest import register_business  # noqa: E402


@pytest.fixture(name="cache_engine")
def cache_engine_fixture():
    """Isolated in-memory DB for the AI cache."""
    from services import ai_cache
    from models import ai_cache as ai_cache_model

    eng = create_engine("sqlite://", connect_args={"check_same_thread": False},
                        poolclass=StaticPool)
    ai_cache_model.SQLModel.metadata.create_all(eng)
    prev = ai_cache._engine
    ai_cache.set_engine(eng)
    yield eng
    ai_cache.set_engine(prev)
    # reset single-flight + counters between tests
    from services.ai_cache import _inflight
    _inflight.clear()


@pytest.fixture(name="fresh_llm_state")
def fresh_llm_state_fixture():
    """Reset provider cooldowns / daily counters around each test."""
    import utils.llm as llm
    llm._provider_cooldown_until.clear()
    llm._daily_counts.clear()
    llm._stats.clear()
    yield
    llm._provider_cooldown_until.clear()
    llm._daily_counts.clear()
    llm._stats.clear()


# ---------- Cache ----------

def test_cache_roundtrip(cache_engine):
    from services import ai_cache

    key = ai_cache.make_key("test", "prompt-a", {"x": 1})
    assert ai_cache.cache_get(None, key) is None

    assert ai_cache.cache_put(None, key, "test", {"answer": 42}, ttl_seconds=60)
    hit = ai_cache.cache_get(None, key)
    assert hit == {"answer": 42, "_cached": True}


def test_expired_entries_not_served_fresh_but_served_stale(cache_engine):
    from datetime import datetime as dt
    from services import ai_cache
    from models.ai_cache import AICacheEntry

    key = ai_cache.make_key("t", "k")
    with Session(cache_engine) as s:
        s.add(AICacheEntry(cache_key=key, namespace="t",
                           payload={"v": 1},
                           expires_at=(dt.utcnow() - timedelta(seconds=10))))
        s.commit()

    assert ai_cache.cache_get(None, key, allow_stale=False) is None
    stale = ai_cache.cache_get(None, key, allow_stale=True)
    assert stale is not None and stale["v"] == 1 and stale["_stale"] is True


def test_error_results_are_never_cached(cache_engine):
    from services import ai_cache

    key = ai_cache.make_key("t", "boom")
    assert ai_cache.cache_put(None, key, "t", {"error": "quota"}, ttl_seconds=60) is False
    assert ai_cache.cache_get(None, key) is None


def test_single_flight_collapses_concurrent_calls(cache_engine):
    import threading
    from services import ai_cache

    calls = {"n": 0}
    lock = threading.Lock()
    key = "sf-test-key"

    def producer():
        with lock:
            if calls["n"]:
                # A second full run means the collapse failed.
                pass
            calls["n"] += 1
            time.sleep(0.2)            # give waiters time to pile up
        payload = {"ok": True}
        ai_cache.cache_put(None, key, "sf", payload, ttl_seconds=60)
        return payload

    results = []
    threads = [threading.Thread(target=lambda: results.append(ai_cache.single_flight(key, producer)))
               for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(results) == 5
    assert all(r["ok"] for r in results)
    assert calls["n"] == 1          # exactly one real execution


# ---------- Provider discipline in utils.llm ----------

def test_generate_content_uses_cache_and_calls_provider_once(cache_engine, fresh_llm_state):
    import utils.llm as llm

    calls = {"n": 0}

    def fake_chain(task_type, prompt, context):
        calls["n"] += 1
        return {"result": "fine"}

    orig = llm._run_chain
    llm._run_chain = fake_chain
    try:
        a = llm.generate_content("P", "C", task_type="parsing", cache_ttl=300)
        b = llm.generate_content("P", "C", task_type="parsing", cache_ttl=300)
    finally:
        llm._run_chain = orig

    assert a["result"] == "fine" and b["_cached"] is True
    assert calls["n"] == 1


def test_rate_limit_sets_cooldown_and_provider_is_skipped(fresh_llm_state):
    import utils.llm as llm

    class QuotaErr(Exception):
        def __str__(self):
            return "Quota exceeded. Please retry in 55.29s."

    attempted = []

    def failing_groq(prompt, context):
        attempted.append("groq")
        raise QuotaErr()

    def ok_gemini(prompt, context):
        import json
        return json.dumps({"via": "gemini"})

    orig_chain = llm._CHAINS["parsing"]
    llm._CHAINS["parsing"] = [failing_groq, ok_gemini]
    try:
        result = llm._run_chain("parsing", "P", "C")
        assert result == {"via": "gemini"}
        # Second call must skip groq entirely (cooling down).
        result2 = llm._run_chain("parsing", "P2", "C")
        assert result2 == {"via": "gemini"}
    finally:
        llm._CHAINS["parsing"] = orig_chain

    assert attempted == ["groq"]
    remaining = llm._provider_cooldown_until["failing_groq"] - time.time()
    assert 50 < remaining <= 60


def test_daily_ceiling_blocks_provider(fresh_llm_state):
    import utils.llm as llm

    llm._daily_counts["_call_gemini_text"] = {
        "date": datetime.now(timezone.utc).date(), "count": 999999}
    assert llm._provider_available("_call_gemini_text") is False


def test_ai_mode_off_never_calls_providers(cache_engine, fresh_llm_state, monkeypatch):
    from config import settings
    import utils.llm as llm

    monkeypatch.setattr(settings, "AI_MODE", "off")

    def boom(*a, **k):
        raise AssertionError("providers must not be called in off mode")

    monkeypatch.setattr(llm, "_run_chain", boom)
    result = llm.generate_content("P", "C", task_type="default")
    assert result == {"error": "ai_disabled"}


def test_stale_cache_served_when_all_providers_fail(cache_engine, fresh_llm_state):
    import utils.llm as llm
    from services import ai_cache

    key = ai_cache.make_key("gen:parsing", "P-old", "C-old")
    ai_cache.cache_put(None, key, "gen:parsing", {"old": True}, ttl_seconds=1)
    # Expire it manually so only the stale path can serve it.
    from models.ai_cache import AICacheEntry
    from sqlmodel import Session, select
    with Session(cache_engine) as s:
        row = s.exec(select(AICacheEntry).where(AICacheEntry.cache_key == key)).first()
        row.expires_at = datetime.utcnow() - timedelta(hours=1)
        s.add(row)
        s.commit()

    def all_fail(task_type, prompt, context):
        raise RuntimeError("everything down")

    orig = llm._run_chain
    llm._run_chain = all_fail
    try:
        result = llm.generate_content("P-old", "C-old", task_type="parsing", cache_ttl=300)
    finally:
        llm._run_chain = orig

    assert result.get("_stale") is True and result["old"] is True


# ---------- Deterministic intelligence ----------

def test_projection_math_is_deterministic():
    from services.business_math import project_next_month

    series = [
        {"month": "2026-06", "inflow": 100000.0, "outflow": 60000.0},
        {"month": "2026-07", "inflow": 100000.0, "outflow": 60000.0},
        {"month": "2026-08", "inflow": 112000.0, "outflow": 70000.0},
    ]
    proj = project_next_month(series)
    assert proj["trend"] == "improving"
    # Weighted toward the most recent month: closer to 112000 than 100000.
    assert proj["next_month_inflow"] > 104000
    assert proj["expected_net"] == round(proj["next_month_inflow"] - proj["next_month_outflow"], 2)


def test_insight_engine_reports_exact_overdue_amount(session):
    """The headline number must equal the real overdue total — no AI involved."""
    from services.insight_engine import build_insights
    from models.invoice import Invoice

    session.add(Invoice(business_id=1, direction="inflow", status="confirmed",
                        payment_status="unpaid", total_amount=25000.0,
                        due_date=datetime.now(timezone.utc) - timedelta(days=9)))
    session.commit()

    metrics = {
        "monthly_revenue": {"2026-08": 50000.0},
        "monthly_outflow": {"2026-08": 20000.0},
        "total_inflow_last_3m": 150000.0,
        "total_outflow_last_3m": 60000.0,
        "revenue_growth_percent": None,
    }
    insights = build_insights(session, 1, metrics)

    top = insights[0]
    assert top["severity"] == "high"
    assert "25,000" in top["description"].replace("₹", "").replace(",", ",")
    assert top["source"] == "computed"


def test_insight_engine_never_calls_llm(session, monkeypatch):
    from services import insight_engine

    monkeypatch.setattr(insight_engine, "llm_enrichment", lambda *a, **k: [])
    metrics = {"monthly_revenue": {}, "monthly_outflow": {},
               "total_inflow_last_3m": 0.0, "total_outflow_last_3m": 0.0,
               "revenue_growth_percent": None}
    insights = insight_engine.build_insights(session, 1, metrics)
    assert len(insights) >= 1
    assert all(i["source"] == "computed" for i in insights)


def test_forecast_endpoint_returns_computed_projection(client):
    """Even with every provider down, the forecast endpoint answers using math."""
    from unittest.mock import patch

    reg = register_business(client)
    token = client.post("/auth/login", json={
        "business_id": reg.json()["business_uid"], "password": "SecurePass123"
    }).json()["access_token"]

    fake_metrics = {
        "business_id": 1, "business_name": "T", "industry": None, "location": None,
        "monthly_revenue": {"2026-07": 100000.0, "2026-08": 112000.0},
        "monthly_outflow": {"2026-07": 60000.0, "2026-08": 65000.0},
        "total_inflow_last_3m": 212000.0, "total_outflow_last_3m": 125000.0,
        "revenue_growth_percent": 12.0, "overdue_amount": 0.0,
    }

    class AllDown(Exception):
        pass

    with patch("routers.forecast.compute_business_metrics", return_value=fake_metrics), \
         patch("agents.forecast_agent.generate_content",
               side_effect=lambda *a, **k: {"error": "all providers down"}):
        r = client.get("/forecast/1", headers={"Authorization": f"Bearer {token}"})

    assert r.status_code == 200, r.text
    data = r.json()
    assert "projection" in data and data["projection"]["next_month_inflow"] > 100000
    # Summary must reference computed rupee figures, not invented percentages.
    assert "₹" in data["summary"] or "Rs" in data["summary"]
    assert "5%" not in data["summary"]


def test_insights_endpoint_works_with_all_providers_down(client, session):
    """The dashboard's daily notes must never depend on an LLM being up."""
    from unittest.mock import patch

    reg = register_business(client)
    token = client.post("/auth/login", json={
        "business_id": reg.json()["business_uid"], "password": "SecurePass123"
    }).json()["access_token"]

    fake_metrics = {
        "business_id": 1, "business_name": "T", "industry": None, "location": None,
        "monthly_revenue": {}, "monthly_outflow": {},
        "total_inflow_last_3m": 0.0, "total_outflow_last_3m": 0.0,
        "revenue_growth_percent": None, "overdue_amount": 0.0,
    }

    with patch("routers.insights.compute_business_metrics", return_value=fake_metrics), \
         patch("services.insight_engine.llm_enrichment", return_value=[]):
        r = client.get("/insights/1", headers={"Authorization": f"Bearer {token}"})

    assert r.status_code == 200, r.text
    insights = r.json()["insights"]
    assert len(insights) >= 1
    assert all(i["source"] == "computed" for i in insights)


def test_ai_usage_endpoint_requires_auth(client):
    r = client.get("/ai/usage")
    assert r.status_code == 401
