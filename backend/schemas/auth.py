from pydantic import BaseModel, EmailStr
from typing import Optional

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    business_name: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    email: str
    business_id: Optional[int]
    
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
