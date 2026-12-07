"""Durable DB-backed asynchronous background job queue and worker runner.

Supports both embedded worker execution inside the FastAPI process and standalone
worker execution (`python -m workers.jobs`). Workers always open fresh SQLAlchemy
sessions rather than receiving live session objects.
"""
import hashlib
import os
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Dict, Optional

from sqlmodel import Session, select

try:
    from config import settings
    from db import engine as default_engine
    from models.background_job import BackgroundJob
    from utils.logger import get_logger
except ImportError:
    from ..config import settings
    from ..db import engine as default_engine
    from ..models.background_job import BackgroundJob
    from ..utils.logger import get_logger

logger = get_logger(__name__)

_worker_engine = default_engine
_executor: Optional[ThreadPoolExecutor] = None
_stop_event = threading.Event()
_dispatch_lock = threading.Lock()
_JOB_STAGING_DIR = os.path.join(tempfile.gettempdir(), "verity_jobs")


def set_worker_engine(eng) -> None:
    """Allow tests to bind the worker to an isolated test engine."""
    global _worker_engine
    _worker_engine = eng


def get_worker_engine():
    return _worker_engine


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    with _dispatch_lock:
        if _executor is None:
            workers = max(1, int(getattr(settings, "WORKER_MAX_CONCURRENCY", 2)))
            _executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="verity-job")
        return _executor


def stage_job_bytes(job_id: str, data: bytes) -> str:
    """Write uploaded bytes to a UUID-named temp staging file (never user filename)."""
    os.makedirs(_JOB_STAGING_DIR, exist_ok=True)
    safe_id = uuid.UUID(job_id).hex if _is_uuid(job_id) else uuid.uuid4().hex
    path = os.path.join(_JOB_STAGING_DIR, f"{safe_id}.bin")
    with open(path, "wb") as f:
        f.write(data)
    return path


def _is_uuid(val: str) -> bool:
    try:
        uuid.UUID(val)
        return True
    except ValueError:
        return False


def cleanup_staged_file(path: Optional[str]) -> None:
    if not path:
        return
    try:
        real_base = os.path.realpath(_JOB_STAGING_DIR)
        real_path = os.path.realpath(path)
        if real_path.startswith(real_base + os.sep) and os.path.exists(real_path):
            os.remove(real_path)
    except OSError as exc:
        logger.warning(f"Failed to clean up staged file: {exc}")


def create_and_enqueue_job(
    session: Session,
    *,
    business_id: int,
    user_id: Optional[int],
    job_type: str,
    payload_meta: Optional[Dict[str, Any]] = None,
    idempotency_key: Optional[str] = None,
    auto_dispatch: bool = True,
) -> tuple[BackgroundJob, bool]:
    """Persist a new BackgroundJob (or return existing active/completed duplicate) and enqueue it.

    Returns (job, deduplicated).
    """
    if idempotency_key:
        existing = session.exec(
            select(BackgroundJob).where(
                BackgroundJob.business_id == business_id,
                BackgroundJob.job_type == job_type,
                BackgroundJob.idempotency_key == idempotency_key,
                BackgroundJob.status.in_(["pending", "processing", "completed"]),  # type: ignore[attr-defined]
            )
        ).first()
        if existing is not None:
            return existing, True

    job_id = str(uuid.uuid4())
    job = BackgroundJob(
        job_id=job_id,
        business_id=business_id,
        user_id=user_id,
        job_type=job_type,
        status="pending",
        idempotency_key=idempotency_key,
        payload_meta=payload_meta or {},
        max_attempts=max(1, int(getattr(settings, "LLM_MAX_RETRIES", 3))),
    )
    session.add(job)
    session.commit()
    session.refresh(job)

    if auto_dispatch and getattr(settings, "EMBEDDED_WORKER_ENABLED", True):
        dispatch_job(job.job_id)

    return job, False


def dispatch_job(job_id: str) -> None:
    """Submit a job ID to the in-process worker pool (never passing DB sessions)."""
    _get_executor().submit(process_job_by_id, job_id)


def _execute_invoice_ocr(session: Session, job: BackgroundJob) -> Dict[str, Any]:
    from services.invoice_services import ingest_invoice_document
    from routers.upload import save_upload

    meta = job.payload_meta or {}
    staged_path = meta.get("staged_path")
    filename = meta.get("filename") or "invoice"
    content_type = meta.get("content_type") or "image/jpeg"
    workflow_status = meta.get("workflow_status") or "confirmed"

    if not staged_path or not os.path.exists(staged_path):
        raise ValueError("Staged invoice file is missing or expired.")

    with open(staged_path, "rb") as f:
        file_bytes = f.read()

    source_file_path = None
    if workflow_status == "pending_review" and str(content_type).startswith("image/"):
        source_file_path = save_upload(job.business_id, filename, file_bytes)

    result = ingest_invoice_document(
        session,
        job.business_id,
        file_bytes,
        filename,
        content_type,
        workflow_status=workflow_status,
        source_file_path=source_file_path,
        request_id=job.job_id,
    )
    if result.get("duplicate_detected") and source_file_path:
        from routers.upload import UPLOAD_DIR
        try:
            os.remove(os.path.join(UPLOAD_DIR, source_file_path))
        except OSError:
            pass
    if result.get("validation_status") == "failed":
        raise RuntimeError(result.get("error") or "Invoice extraction failed.")
    return result


def _execute_csv_import(session: Session, job: BackgroundJob) -> Dict[str, Any]:
    from routers.ingest import ingest_csv
    from schemas.ingest import CSVParseRequest

    meta = job.payload_meta or {}
    req = CSVParseRequest(headers=meta.get("headers", []), rows=meta.get("rows", []))
    res = ingest_csv(req, db=session, current_business_id=job.business_id, save=bool(meta.get("save", True)))
    return res.model_dump(mode="json")


def _execute_financial_report(session: Session, job: BackgroundJob) -> Dict[str, Any]:
    from services.pitchdeck_service import compute_business_metrics
    from agents.report_agent import generate_financial_report

    metrics = compute_business_metrics(session, job.business_id)
    report = generate_financial_report(metrics)
    if isinstance(report, dict) and "error" in report:
        raise RuntimeError(report["error"])
    return {"report": report}


def _execute_pitchdeck(session: Session, job: BackgroundJob) -> Dict[str, Any]:
    from services.pitchdeck_service import create_pitchdeck

    refresh = bool((job.payload_meta or {}).get("refresh", True))
    return create_pitchdeck(session, job.business_id, refresh=refresh)


def _execute_risk_analysis(session: Session, job: BackgroundJob) -> Dict[str, Any]:
    from models.transaction import Transaction
    from services.pitchdeck_service import compute_business_metrics
    from agents.risk_agent import analyze_risk_and_demand

    metrics = compute_business_metrics(session, job.business_id)
    txs = session.exec(
        select(Transaction).where(Transaction.business_id == job.business_id)
    ).all()
    recent = [
        {
            "id": t.id,
            "direction": t.direction,
            "amount": t.amount,
            "category": t.category,
            "date": t.date.isoformat(),
        }
        for t in txs[-50:]
    ]
    res = analyze_risk_and_demand(recent, metrics)
    if isinstance(res, dict) and "error" in res:
        raise RuntimeError(res["error"])
    return {"risk_analysis": res}


_HANDLERS = {
    "invoice_ocr": _execute_invoice_ocr,
    "csv_import": _execute_csv_import,
    "financial_report": _execute_financial_report,
    "pitchdeck": _execute_pitchdeck,
    "risk_analysis": _execute_risk_analysis,
}


def process_job_by_id(job_id: str) -> Optional[str]:
    """Claim and execute a job inside a fresh database session. Returns final status."""
    engine = get_worker_engine()
    staged_path: Optional[str] = None

    with Session(engine) as session:
        job = session.exec(select(BackgroundJob).where(BackgroundJob.job_id == job_id)).first()
        if job is None:
            logger.warning(f"Worker could not find job_id={job_id}")
            return None
        if job.status in ("completed", "failed", "processing"):
            return job.status

        staged_path = (job.payload_meta or {}).get("staged_path")
        job.status = "processing"
        job.started_at = datetime.utcnow()
        job.attempts += 1
        session.add(job)
        session.commit()
        session.refresh(job)

        handler = _HANDLERS.get(job.job_type)
        if handler is None:
            job.status = "failed"
            job.error_message = f"Unsupported job_type: {job.job_type}"
            job.completed_at = datetime.utcnow()
            session.add(job)
            session.commit()
            cleanup_staged_file(staged_path)
            return job.status

        try:
            logger.info(
                f"Processing job_id={job.job_id} type={job.job_type} "
                f"business_id={job.business_id} attempt={job.attempts}/{job.max_attempts}"
            )
            result = handler(session, job)
            job.result = result
            job.status = "completed"
            job.error_message = None
            job.completed_at = datetime.utcnow()
            session.add(job)
            session.commit()
            cleanup_staged_file(staged_path)
            logger.info(f"Completed job_id={job.job_id} status=completed")
            return job.status
        except Exception as exc:
            session.rollback()
            job = session.exec(select(BackgroundJob).where(BackgroundJob.job_id == job_id)).first()
            if job is None:
                cleanup_staged_file(staged_path)
                return None
            safe_err = f"{type(exc).__name__}: {str(exc)[:400]}"
            non_retryable = isinstance(exc, ValueError)
            if not non_retryable and job.attempts < job.max_attempts:
                job.status = "pending"
                job.error_message = safe_err
                session.add(job)
                session.commit()
                logger.warning(f"Job job_id={job.job_id} failed attempt {job.attempts}, re-queuing: {safe_err}")
            else:
                job.status = "failed"
                job.error_message = safe_err
                job.completed_at = datetime.utcnow()
                session.add(job)
                session.commit()
                cleanup_staged_file(staged_path)
                logger.error(f"Job job_id={job.job_id} permanently failed: {safe_err}")
                return job.status

    # Retry outside the previous session
    if job_id:
        time.sleep(min(2.0, 0.25 * (job.attempts if job else 1)))
        return process_job_by_id(job_id)
    return None


def compute_file_idempotency_key(business_id: int, job_type: str, data: bytes, extra: str = "") -> str:
    digest = hashlib.sha256(data).hexdigest()
    return hashlib.sha256(f"{business_id}|{job_type}|{digest}|{extra}".encode("utf-8")).hexdigest()


def recover_pending_jobs(limit: int = 50) -> int:
    """Re-dispatch any pending jobs left in the DB (e.g. after an API restart)."""
    with Session(get_worker_engine()) as session:
        pending_ids = session.exec(
            select(BackgroundJob.job_id)
            .where(BackgroundJob.status == "pending")
            .order_by(BackgroundJob.created_at.asc())  # type: ignore[attr-defined]
            .limit(limit)
        ).all()
    for jid in pending_ids:
        dispatch_job(jid)
    return len(pending_ids)


def stop_worker() -> None:
    global _executor
    _stop_event.set()
    with _dispatch_lock:
        if _executor is not None:
            _executor.shutdown(wait=False, cancel_futures=False)
            _executor = None


def run_worker_loop(poll_interval: Optional[float] = None) -> None:
    """Standalone worker polling loop (`python -m workers.jobs`)."""
    interval = poll_interval or float(getattr(settings, "WORKER_POLL_INTERVAL_SECONDS", 1.0))
    _stop_event.clear()
    logger.info("Starting standalone Verity background worker...")
    while not _stop_event.is_set():
        with Session(get_worker_engine()) as session:
            pending_ids = session.exec(
                select(BackgroundJob.job_id)
                .where(BackgroundJob.status == "pending")
                .order_by(BackgroundJob.created_at.asc())  # type: ignore[attr-defined]
                .limit(10)
            ).all()
        for jid in pending_ids:
            if _stop_event.is_set():
                break
            process_job_by_id(jid)
        _stop_event.wait(interval)


if __name__ == "__main__":
    run_worker_loop()
