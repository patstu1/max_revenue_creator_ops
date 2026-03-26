import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AffiliateLinkBase(BaseModel):
    offer_id: uuid.UUID
    landing_page_id: uuid.UUID | None = None
    account_id: uuid.UUID | None = None
    post_id: uuid.UUID | None = None
    url: str = Field(..., max_length=1000)
    short_url: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    utm_content: str | None = None
    utm_term: str | None = None
    is_active: bool = True


class AffiliateLinkCreate(AffiliateLinkBase):
    pass


class AffiliateLinkUpdate(BaseModel):
    short_url: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    utm_content: str | None = None
    utm_term: str | None = None
    is_active: bool | None = None


class AffiliateLinkResponse(AffiliateLinkBase):
    id: uuid.UUID
    click_count: int
    conversion_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AffiliateLinkListResponse(BaseModel):
    items: list[AffiliateLinkResponse]
    total: int
    page: int
    per_page: int
