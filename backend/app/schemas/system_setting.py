import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class SystemSettingBase(BaseModel):
    key: str = Field(..., max_length=200)
    value: dict
    category: str = Field(default="general", max_length=100)
    description: str | None = None
    is_secret: bool = False


class SystemSettingCreate(SystemSettingBase):
    pass


class SystemSettingUpdate(BaseModel):
    value: dict | None = None
    category: str | None = None
    description: str | None = None
    is_secret: bool | None = None


class SystemSettingResponse(BaseModel):
    id: uuid.UUID
    key: str
    value: dict
    category: str
    description: str | None
    is_secret: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SystemSettingListResponse(BaseModel):
    items: list[SystemSettingResponse]
    total: int
    page: int
    per_page: int
