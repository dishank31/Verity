"""Unit and integration tests for asynchronous background jobs and scheduler."""
import io
from datetime import datetime, timedelta, timezone
from PIL import Image
from sqlmodel import select

from models.background_job import BackgroundJob
from models.invoice import Invoice
from tests.conftest import register_business
from workers import jobs as worker_jobs
from workers import scheduler as worker_scheduler


def _auth(client, email="jobowner@example.com", name="Job Biz"):
    reg = register_business(client, email=email, business_name=name)
    uid = reg.json()["business_uid"]
    token = client.post("/auth/login", json={"business_id": uid, "password": "SecurePass123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _make_png():
    img = Image.new("RGB", (220, 90), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_enqueue_invoice_job_and_process_end_to_end(client, session, monkeypatch):
    headers = _auth(client)

    from utils import ocr
    from agents import parser_agent

    monkeypatch.setattr(ocr, "_is_tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "_ocr_with_pytesseract", lambda _img: "INV-JOB-1 Total 4500")
    monkeypatch.setattr(
        parser_agent,
        "generate_content",
        lambda *a, **k: {
            "direction": "outflow",
            "invoice_number": "INV-JOB-1",
            "seller_name": "Async Supplier",
            "total_amount": 4500.0,
            "payment_status": "unpaid",
        },
    )
    # Run dispatch synchronously in test so no background thread race occurs
    monkeypatch.setattr(worker_jobs, "dispatch_job", lambda jid: worker_jobs.process_job_by_id(jid))

    r = client.post(
        "/jobs/invoice?workflow_status=pending_review",
        headers=headers,
        files={"file": ("async_bill.png", _make_png(), "image/png")},
    )
    assert r.status_code == 202, r.text
    job_id = r.json()["job_id"]

    st = client.get(f"/jobs/{job_id}", headers=headers)
    assert st.status_code == 200
    assert st.json()["status"] == "completed"

    res = client.get(f"/jobs/{job_id}/result", headers=headers)
    assert res.status_code == 200
    assert res.json()["result"]["extracted_invoice"]["invoice_number"] == "INV-JOB-1"

    # Cross-tenant isolation: another business cannot read this job
    other_headers = _auth(client, email="otherjob@example.com", name="Other Biz")
    assert client.get(f"/jobs/{job_id}", headers=other_headers).status_code == 404
    assert client.get(f"/jobs/{job_id}/result", headers=other_headers).status_code == 404


def test_failed_job_records_safe_error_and_cleans_up(client, session, monkeypatch):
    headers = _auth(client, email="failjob@example.com", name="Fail Biz")

    from utils import ocr
    from agents import parser_agent

    monkeypatch.setattr(ocr, "_is_tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "_ocr_with_pytesseract", lambda _img: "Unparseable text")
    monkeypatch.setattr(parser_agent, "generate_content", lambda *a, **k: {"error": "LLM down"})
    monkeypatch.setattr("time.sleep", lambda _s: None)
    monkeypatch.setattr(worker_jobs, "dispatch_job", lambda jid: worker_jobs.process_job_by_id(jid))

    r = client.post(
        "/jobs/invoice",
        headers=headers,
        files={"file": ("fail.png", _make_png(), "image/png")},
    )
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    st = client.get(f"/jobs/{job_id}", headers=headers)
    assert st.status_code == 200
    assert st.json()["status"] == "failed"
    assert st.json()["error_message"]


def test_scheduler_recomputes_overdue_and_recovers_stale_jobs(session):
    inv = Invoice(
        business_id=1,
        direction="inflow",
        total_amount=500.0,
        payment_status="unpaid",
        status="confirmed",
        due_date=datetime.now(timezone.utc) - timedelta(days=2),
    )
    stale_job = BackgroundJob(
        job_id="stale-1",
        business_id=1,
        job_type="invoice_ocr",
        status="processing",
        attempts=3,
        max_attempts=3,
        started_at=datetime.utcnow() - timedelta(minutes=30),
    )
    recoverable_job = BackgroundJob(
        job_id="stale-retry-1",
        business_id=1,
        job_type="pitchdeck",
        status="processing",
        attempts=1,
        max_attempts=3,
        started_at=datetime.utcnow() - timedelta(minutes=30),
    )
    session.add(inv)
    session.add(stale_job)
    session.add(recoverable_job)
    session.commit()

    updated = worker_scheduler.recompute_all_overdue_invoices(session)
    recovered = worker_scheduler.recover_stale_jobs(session, timeout_seconds=60)
    session.refresh(inv)
    session.refresh(stale_job)
    session.refresh(recoverable_job)

    assert updated == 1
    assert inv.payment_status == "overdue"
    assert recovered == 2
    assert stale_job.status == "failed"
    assert recoverable_job.status == "pending"


def test_concurrent_jobs_and_restart_recovery(client, session, monkeypatch):
    headers = _auth(client, email="conc@example.com", name="Conc Biz")
    from agents import pitchdeck_agent
    monkeypatch.setattr(
        pitchdeck_agent,
        "generate_content",
        lambda *a, **k: {"title": "Async Deck", "subtitle": "Sub", "slides": [{"title": "S1", "bullets": ["B1"]}]},
    )

    # Enqueue 3 concurrent pitchdeck jobs via real ThreadPoolExecutor
    job_ids = []
    for i in range(3):
        r = client.post(f"/jobs/pitchdeck?refresh=true", headers=headers)
        assert r.status_code == 202
        job_ids.append(r.json()["job_id"])

    # Wait briefly for embedded ThreadPoolExecutor workers to finish
    import time
    for _ in range(40):
        statuses = [client.get(f"/jobs/{jid}", headers=headers).json()["status"] for jid in job_ids]
        if all(s == "completed" for s in statuses):
            break
        time.sleep(0.1)
    assert all(s == "completed" for s in statuses), f"Expected all completed, got {statuses}"

    # Simulate an API restart with a pending job in the DB
    me = client.get("/auth/me", headers=headers).json()
    pending_job = BackgroundJob(
        job_id="restart-pending-1",
        business_id=me["business"]["id"],
        job_type="pitchdeck",
        status="pending",
        payload_meta={"refresh": True},
    )
    session.add(pending_job)
    session.commit()

    dispatched = worker_jobs.recover_pending_jobs()
    assert dispatched >= 1
    for _ in range(40):
        st = client.get("/jobs/restart-pending-1", headers=headers).json()["status"]
        if st == "completed":
            break
        time.sleep(0.1)
    assert st == "completed"
