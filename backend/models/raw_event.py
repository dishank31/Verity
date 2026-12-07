from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field

class RawEvent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    business_id: int = Field(foreign_key="business.id", index=True)
    source: str
    raw_text: str
    status: str = Field(default="received")
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
