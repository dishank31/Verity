from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class JobCreatedResponse(BaseModel):
    job_id: str
    job_type: str
    status: str
    deduplicated: bool = False
    status_url: str
    result_url: str


class JobStatusResponse(BaseModel):
    job_id: str
    business_id: int
    job_type: str
    status: str
    attempts: int
    max_attempts: int
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class JobResultResponse(BaseModel):
    job_id: str
    job_type: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class JobListResponse(BaseModel):
    jobs: List[JobStatusResponse]
