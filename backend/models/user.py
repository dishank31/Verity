from typing import Optional, List
from datetime import datetime
from sqlmodel import SQLModel, Field, Relationship


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    business_id: Optional[int] = Field(default=None, foreign_key="business.id", index=True)
    name: Optional[str] = None
    email: str = Field(unique=True, index=True)
    phone: Optional[str] = None
    password_hash: str
    is_active: bool = Field(default=True)
    is_verified: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login_at: Optional[datetime] = None

    business: Optional["Business"] = Relationship(back_populates="users")
    sessions: List["AuthSession"] = Relationship(back_populates="user")
