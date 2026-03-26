import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class UserBase(BaseModel):
    email: str
    username: str
    full_name: str


class UserResponse(UserBase):
    id: uuid.UUID
    is_active: bool
    role_name: str
    last_login_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)
    role_id: uuid.UUID
