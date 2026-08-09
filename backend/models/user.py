from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str
    business_id: Optional[int] = Field(default=None, foreign_key="business.id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
