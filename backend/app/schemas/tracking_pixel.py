import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import PixelProvider


class TrackingPixelCreate(BaseModel):
    name: str = Field(..., max_length=200)
    provider: PixelProvider
    pixel_id: str = Field(..., max_length=200)
    access_token: str | None = None
    inject_on_all_pages: bool = False
    niche_ids: list[str] = Field(default_factory=list)
    event_config: dict = Field(default_factory=dict)
    config: dict = Field(default_factory=dict)


class TrackingPixelUpdate(BaseModel):
    name: str | None = None
    pixel_id: str | None = None
    access_token: str | None = None
    is_active: bool | None = None
    inject_on_all_pages: bool | None = None
    niche_ids: list[str] | None = None
    event_config: dict | None = None
    config: dict | None = None


class TrackingPixelResponse(BaseModel):
    id: uuid.UUID
    name: str
    provider: str
    pixel_id: str
    is_active: bool
    inject_on_all_pages: bool
    niche_ids: list[str]
    event_config: dict
    config: dict
    fires_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TrackingPixelListResponse(BaseModel):
    items: list[TrackingPixelResponse]
    total: int
    page: int
    per_page: int


class LandingPagePixelAssign(BaseModel):
    landing_page_id: uuid.UUID
    pixel_id: uuid.UUID
    events: list[str] = Field(default_factory=lambda: ["PageView", "Lead", "Purchase"])


class LandingPagePixelResponse(BaseModel):
    id: uuid.UUID
    landing_page_id: uuid.UUID
    pixel_id: uuid.UUID
    is_active: bool
    events: list[str]
    assigned_at: datetime

    model_config = {"from_attributes": True}


class PixelSummary(BaseModel):
    total_pixels: int
    active_pixels: int
    page_assignments: int
