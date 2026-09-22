from datetime import datetime
from typing import Optional, List, Dict
from sqlmodel import SQLModel, Field
from sqlalchemy import Column, JSON


class AICacheEntry(SQLModel, table=True):
    """Persistent store for AI results.

    One row per (namespace + key). Rows outlive their TTL so they can be
    served stale when every provider is down (stale-if-error), but only
    fresh rows are served normally.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    cache_key: str = Field(unique=True, index=True)
    namespace: str = Field(index=True)
    business_id: Optional[int] = Field(default=None, index=True)
    payload: Dict = Field(default={}, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None  # None => never expires
