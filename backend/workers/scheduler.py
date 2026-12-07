"""Periodic maintenance scheduler for invoice status recomputation and stale job recovery."""
import os
import threading
from datetime import datetime, timedelta
from typing import Dict

from sqlmodel import Session, select

try:
    from config import settings
    from models.background_job import BackgroundJob
    from models.invoice import Invoice
    from services.invoice_services import recompute_invoice_status
    from utils.logger import get_logger
    from workers.jobs import cleanup_staged_file, get_worker_engine
except ImportError:
    from ..config import settings
    from ..models.background_job import BackgroundJob
    from ..models.invoice import Invoice
    from ..services.invoice_services import recompute_invoice_status
    from ..utils.logger import get_logger
    from .jobs import cleanup_staged_file, get_worker_engine

logger = get_logger(__name__)

_scheduler_thread: threading.Thread | None = None
_scheduler_stop = threading.Event()


def recompute_all_overdue_invoices(session: Session) -> int:
    """Recompute payment_status for all confirmed unpaid/overdue invoices. Returns updated count."""
    invoices = session.exec(
        select(Invoice).where(
            Invoice.status == "confirmed",
            Invoice.payment_status.in_(["unpaid", "pending", "unknown", "overdue"]),  # type: ignore[attr-defined]
        )
    ).all()
    updated = 0
    for inv in invoices:
        before = inv.payment_status
        recompute_invoice_status(inv)
        if inv.payment_status != before:
            session.add(inv)
            updated += 1
    if updated:
        session.commit()
    return updated


def recover_stale_jobs(session: Session, timeout_seconds: int | None = None) -> int:
    """Mark stuck 'processing' jobs older than timeout_seconds as failed."""
    limit = timeout_seconds if timeout_seconds is not None else int(getattr(settings, "JOB_TIMEOUT_SECONDS", 180))
    cutoff = datetime.utcnow() - timedelta(seconds=limit)
    stale = session.exec(
        select(BackgroundJob).where(
            BackgroundJob.status == "processing",
            BackgroundJob.started_at < cutoff,  # type: ignore[operator]
        )
    ).all()
    recovered = 0
    for job in stale:
        staged_path = (job.payload_meta or {}).get("staged_path")
        has_input = (not staged_path) or os.path.exists(staged_path)
        if job.attempts < job.max_attempts and has_input:
            job.status = "pending"
            job.error_message = f"Recovered stale job after {limit}s timeout; queued for retry."
        else:
            job.status = "failed"
            job.error_message = f"Job timed out after {limit}s."
            job.completed_at = datetime.utcnow()
            cleanup_staged_file(staged_path)
        session.add(job)
        recovered += 1
    if recovered:
        session.commit()
    return recovered


def run_scheduled_maintenance() -> Dict[str, int]:
    """Run one maintenance pass in an isolated DB session."""
    with Session(get_worker_engine()) as session:
        invoices_updated = recompute_all_overdue_invoices(session)
        jobs_recovered = recover_stale_jobs(session)
    return {"invoices_updated": invoices_updated, "jobs_recovered": jobs_recovered}


def start_scheduler(interval_seconds: int = 300) -> None:
    global _scheduler_thread
    if _scheduler_thread is not None and _scheduler_thread.is_alive():
        return
    _scheduler_stop.clear()

    def _loop():
        while not _scheduler_stop.is_set():
            try:
                run_scheduled_maintenance()
            except Exception as exc:
                logger.warning(f"Scheduled maintenance pass failed: {exc}")
            _scheduler_stop.wait(interval_seconds)

    _scheduler_thread = threading.Thread(target=_loop, daemon=True, name="verity-scheduler")
    _scheduler_thread.start()


def stop_scheduler() -> None:
    _scheduler_stop.set()


if __name__ == "__main__":
    logger.info("Running one-off maintenance pass...")
    print(run_scheduled_maintenance())
