import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class NicheBase(BaseModel):
    name: str = Field(..., max_length=100)
    slug: str = Field(..., max_length=100)
    description: str | None = None
    parent_id: uuid.UUID | None = None
    is_active: bool = True


class NicheCreate(NicheBase):
    pass


class NicheUpdate(BaseModel):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    parent_id: uuid.UUID | None = None
    is_active: bool | None = None


class NicheResponse(NicheBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NicheListResponse(BaseModel):
    items: list[NicheResponse]
    total: int
    page: int
    per_page: int
