import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class PlatformBase(BaseModel):
    name: str = Field(..., max_length=100)
    slug: str = Field(..., max_length=100)
    icon_url: str | None = None
    base_url: str | None = None
    is_active: bool = True
    config: dict = Field(default_factory=dict)


class PlatformCreate(PlatformBase):
    pass


class PlatformUpdate(BaseModel):
    name: str | None = None
    slug: str | None = None
    icon_url: str | None = None
    base_url: str | None = None
    is_active: bool | None = None
    config: dict | None = None


class PlatformResponse(PlatformBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PlatformListResponse(BaseModel):
    items: list[PlatformResponse]
    total: int
    page: int
    per_page: int
