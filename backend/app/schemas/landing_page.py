import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class LandingPageBase(BaseModel):
    offer_id: uuid.UUID | None = None
    title: str = Field(..., max_length=300)
    slug: str = Field(..., max_length=200)
    headline: str | None = None
    body_html: str | None = None
    cta_text: str | None = None
    cta_url: str | None = None
    is_published: bool = False
    template_name: str | None = None
    config: dict = Field(default_factory=dict)


class LandingPageCreate(LandingPageBase):
    pass


class LandingPageUpdate(BaseModel):
    offer_id: uuid.UUID | None = None
    title: str | None = None
    slug: str | None = None
    headline: str | None = None
    body_html: str | None = None
    cta_text: str | None = None
    cta_url: str | None = None
    is_published: bool | None = None
    template_name: str | None = None
    config: dict | None = None


class LandingPageResponse(LandingPageBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LandingPageListResponse(BaseModel):
    items: list[LandingPageResponse]
    total: int
    page: int
    per_page: int
