from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


class BackgroundJob(SQLModel, table=True):
    """Durable background job record scoped to a business."""
    __tablename__ = "backgroundjob"

    id: Optional[int] = Field(default=None, primary_key=True)
    job_id: str = Field(unique=True, index=True)
    business_id: int = Field(foreign_key="business.id", index=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)
    job_type: str = Field(index=True)  # invoice_ocr | csv_import | financial_report | pitchdeck | risk_analysis
    status: str = Field(default="pending", index=True)  # pending | processing | completed | failed
    idempotency_key: Optional[str] = Field(default=None, index=True)
    payload_meta: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    result: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    error_message: Optional[str] = None
    attempts: int = Field(default=0)
    max_attempts: int = Field(default=3)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
