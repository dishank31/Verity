from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from db import get_session
from models.background_job import BackgroundJob
from models.user import User
from schemas.ingest import CSVParseRequest
from schemas.jobs import (
    JobCreatedResponse,
    JobListResponse,
    JobResultResponse,
    JobStatusResponse,
)
from utils.auth import get_current_business_id, get_current_user
from utils.ocr import UploadValidationError, validate_uploaded_file
from workers.jobs import (
    compute_file_idempotency_key,
    create_and_enqueue_job,
    stage_job_bytes,
)

router = APIRouter()


def _get_owned_job(session: Session, job_id: str, current_business_id: int) -> BackgroundJob:
    job = session.exec(select(BackgroundJob).where(BackgroundJob.job_id == job_id)).first()
    if job is None or job.business_id != current_business_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/invoice", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
async def enqueue_invoice_job(
    file: UploadFile = File(...),
    workflow_status: str = Query(
        default="confirmed",
        pattern="^(confirmed|pending_review)$",
    ),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    current_business_id: int = Depends(get_current_business_id),
):
    """Validate an uploaded invoice and queue OCR + AI extraction in the background (HTTP 202)."""
    content = await file.read()
    try:
        _, norm_mime = validate_uploaded_file(
            content,
            filename=file.filename,
            content_type=file.content_type,
            allow_pdf=True,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    idem_key = compute_file_idempotency_key(
        current_business_id, "invoice_ocr", content, extra=workflow_status
    )

    # Check duplicate job before staging a temp file
    existing = db.exec(
        select(BackgroundJob).where(
            BackgroundJob.business_id == current_business_id,
            BackgroundJob.job_type == "invoice_ocr",
            BackgroundJob.idempotency_key == idem_key,
            BackgroundJob.status.in_(["pending", "processing", "completed"]),  # type: ignore[attr-defined]
        )
    ).first()
    if existing is not None:
        return JobCreatedResponse(
            job_id=existing.job_id,
            job_type=existing.job_type,
            status=existing.status,
            deduplicated=True,
            status_url=f"/jobs/{existing.job_id}",
            result_url=f"/jobs/{existing.job_id}/result",
        )

    import uuid
    temp_job_id = str(uuid.uuid4())
    staged_path = stage_job_bytes(temp_job_id, content)

    job, dedup = create_and_enqueue_job(
        db,
        business_id=current_business_id,
        user_id=current_user.id,
        job_type="invoice_ocr",
        payload_meta={
            "staged_path": staged_path,
            "filename": file.filename or "invoice",
            "content_type": norm_mime,
            "workflow_status": workflow_status,
            "size_bytes": len(content),
        },
        idempotency_key=idem_key,
    )
    return JobCreatedResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        deduplicated=dedup,
        status_url=f"/jobs/{job.job_id}",
        result_url=f"/jobs/{job.job_id}/result",
    )


@router.post("/csv", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
def enqueue_csv_job(
    payload: CSVParseRequest,
    save: bool = Query(default=True),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    current_business_id: int = Depends(get_current_business_id),
):
    """Queue a large CSV ingestion job asynchronously (HTTP 202)."""
    if not payload.headers:
        raise HTTPException(status_code=400, detail="CSV headers cannot be empty.")
    job, dedup = create_and_enqueue_job(
        db,
        business_id=current_business_id,
        user_id=current_user.id,
        job_type="csv_import",
        payload_meta={"headers": payload.headers, "rows": payload.rows, "save": save},
    )
    return JobCreatedResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        deduplicated=dedup,
        status_url=f"/jobs/{job.job_id}",
        result_url=f"/jobs/{job.job_id}/result",
    )


@router.post("/report", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
def enqueue_report_job(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    current_business_id: int = Depends(get_current_business_id),
):
    """Queue financial health report generation asynchronously (HTTP 202)."""
    job, dedup = create_and_enqueue_job(
        db,
        business_id=current_business_id,
        user_id=current_user.id,
        job_type="financial_report",
    )
    return JobCreatedResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        deduplicated=dedup,
        status_url=f"/jobs/{job.job_id}",
        result_url=f"/jobs/{job.job_id}/result",
    )


@router.post("/pitchdeck", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
def enqueue_pitchdeck_job(
    refresh: bool = Query(default=False),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    current_business_id: int = Depends(get_current_business_id),
):
    """Queue investor pitch-deck generation asynchronously (HTTP 202)."""
    job, dedup = create_and_enqueue_job(
        db,
        business_id=current_business_id,
        user_id=current_user.id,
        job_type="pitchdeck",
        payload_meta={"refresh": refresh},
    )
    return JobCreatedResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        deduplicated=dedup,
        status_url=f"/jobs/{job.job_id}",
        result_url=f"/jobs/{job.job_id}/result",
    )


@router.post("/risk", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
def enqueue_risk_job(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    current_business_id: int = Depends(get_current_business_id),
):
    """Queue risk & demand analysis asynchronously (HTTP 202)."""
    job, dedup = create_and_enqueue_job(
        db,
        business_id=current_business_id,
        user_id=current_user.id,
        job_type="risk_analysis",
    )
    return JobCreatedResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        deduplicated=dedup,
        status_url=f"/jobs/{job.job_id}",
        result_url=f"/jobs/{job.job_id}/result",
    )


@router.get("/", response_model=JobListResponse)
def list_jobs(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """List background jobs belonging to the authenticated business."""
    jobs = db.exec(
        select(BackgroundJob)
        .where(BackgroundJob.business_id == current_business_id)
        .order_by(BackgroundJob.created_at.desc())  # type: ignore[attr-defined]
        .limit(limit)
    ).all()
    return JobListResponse(
        jobs=[JobStatusResponse.model_validate(j, from_attributes=True) for j in jobs]
    )


@router.get("/{job_id}", response_model=JobStatusResponse)
def get_job_status(
    job_id: str,
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Retrieve job status (strictly scoped to the authenticated business)."""
    job = _get_owned_job(db, job_id, current_business_id)
    return JobStatusResponse.model_validate(job, from_attributes=True)


@router.get("/{job_id}/result", response_model=JobResultResponse)
def get_job_result(
    job_id: str,
    db: Session = Depends(get_session),
    current_business_id: int = Depends(get_current_business_id),
):
    """Retrieve completed job result, 202 while still processing, or error details if failed."""
    job = _get_owned_job(db, job_id, current_business_id)
    if job.status in ("pending", "processing"):
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=JobResultResponse(
                job_id=job.job_id,
                job_type=job.job_type,
                status=job.status,
                result=None,
                error_message=None,
            ).model_dump(mode="json"),
        )
    return JobResultResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        result=job.result,
        error_message=job.error_message,
    )
