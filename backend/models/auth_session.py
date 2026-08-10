from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import UniqueConstraint


class AuthSession(SQLModel, table=True):
    __tablename__ = "authsession"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    # Only the SHA-256 hash of the opaque refresh token is stored.
    refresh_token_hash: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime
    last_used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    # Points to the session that replaced this one during rotation.
    replaced_by: Optional[int] = Field(default=None)
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None

    user: Optional["User"] = Relationship(back_populates="sessions")


class UserIdentity(SQLModel, table=True):
    """Maps an external OAuth identity (e.g. Google) to a Verity user."""
    __tablename__ = "useridentity"
    __table_args__ = (
        UniqueConstraint("provider", "provider_subject", name="uq_identity_provider_subject"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    provider: str  # e.g. "google"
    provider_subject: str  # the `sub` claim from the provider
    created_at: datetime = Field(default_factory=datetime.utcnow)
