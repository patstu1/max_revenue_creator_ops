import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class SubscriberCapture(BaseModel):
    email: EmailStr
    phone: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    source: str | None = None
    source_landing_page_id: uuid.UUID | None = None
    source_post_id: uuid.UUID | None = None
    niche_id: uuid.UUID | None = None
    tags: list[str] = Field(default_factory=list)


class SubscriberResponse(BaseModel):
    id: uuid.UUID
    email: str
    phone: str | None
    first_name: str | None
    last_name: str | None
    status: str
    source: str | None
    source_landing_page_id: uuid.UUID | None
    niche_id: uuid.UUID | None
    tags: list[str]
    opted_in_at: datetime
    unsubscribed_at: datetime | None
    lifetime_value: float
    emails_sent: int
    emails_opened: int
    emails_clicked: int
    conversions: int
    created_at: datetime

    model_config = {"from_attributes": True}


class SubscriberListResponse(BaseModel):
    items: list[SubscriberResponse]
    total: int
    page: int
    per_page: int


class DripStepCreate(BaseModel):
    step_type: str = "email"
    delay_minutes: int = 0
    subject: str | None = None
    body_html: str | None = None
    body_text: str | None = None
    offer_id: uuid.UUID | None = None
    cta_text: str | None = None
    cta_url: str | None = None
    config: dict = Field(default_factory=dict)


class DripStepResponse(BaseModel):
    id: uuid.UUID
    sequence_id: uuid.UUID
    position: int
    step_type: str
    delay_minutes: int
    subject: str | None
    body_html: str | None
    body_text: str | None
    offer_id: uuid.UUID | None
    cta_text: str | None
    cta_url: str | None
    config: dict
    sends: int
    opens: int
    clicks: int
    conversions: int
    revenue: float
    created_at: datetime

    model_config = {"from_attributes": True}


class DripSequenceCreate(BaseModel):
    name: str = Field(..., max_length=300)
    description: str | None = None
    niche_id: uuid.UUID | None = None
    trigger_on_opt_in: bool = True
    steps: list[DripStepCreate] = Field(..., min_length=1)
    config: dict = Field(default_factory=dict)


class DripSequenceResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    niche_id: uuid.UUID | None
    status: str
    trigger_on_opt_in: bool
    config: dict
    total_enrolled: int
    total_completed: int
    total_revenue: float
    steps: list[DripStepResponse]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DripSequenceListResponse(BaseModel):
    items: list[DripSequenceResponse]
    total: int
    page: int
    per_page: int


class EmailCaptureSummary(BaseModel):
    total_subscribers: int
    active_subscribers: int
    total_lifetime_value: float
    active_sequences: int
    pending_sends: int
