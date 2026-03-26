import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class ClickEventCreate(BaseModel):
    affiliate_link_id: uuid.UUID
    post_id: uuid.UUID | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    referer: str | None = None
    country: str | None = None
    device_type: str | None = None


class ClickEventResponse(BaseModel):
    id: uuid.UUID
    affiliate_link_id: uuid.UUID
    post_id: uuid.UUID | None
    ip_address: str | None
    user_agent: str | None
    referer: str | None
    country: str | None
    device_type: str | None
    clicked_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class ClickEventListResponse(BaseModel):
    items: list[ClickEventResponse]
    total: int
    page: int
    per_page: int


class ConversionEventCreate(BaseModel):
    click_event_id: uuid.UUID | None = None
    affiliate_link_id: uuid.UUID
    offer_id: uuid.UUID
    conversion_type: str | None = None
    external_conversion_id: str | None = None
    payout_amount: Decimal = Decimal("0")
    extra_data: dict | None = None


class ConversionEventResponse(BaseModel):
    id: uuid.UUID
    click_event_id: uuid.UUID | None
    affiliate_link_id: uuid.UUID
    offer_id: uuid.UUID
    conversion_type: str | None
    external_conversion_id: str | None
    payout_amount: Decimal
    extra_data: dict | None
    converted_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversionEventListResponse(BaseModel):
    items: list[ConversionEventResponse]
    total: int
    page: int
    per_page: int


class RevenueEventCreate(BaseModel):
    conversion_event_id: uuid.UUID | None = None
    offer_id: uuid.UUID
    account_id: uuid.UUID | None = None
    post_id: uuid.UUID | None = None
    affiliate_link_id: uuid.UUID | None = None
    amount: Decimal
    currency: str = "USD"
    source: str | None = None
    extra_data: dict | None = None


class RevenueEventResponse(BaseModel):
    id: uuid.UUID
    conversion_event_id: uuid.UUID | None
    offer_id: uuid.UUID
    account_id: uuid.UUID | None
    post_id: uuid.UUID | None
    affiliate_link_id: uuid.UUID | None
    amount: Decimal
    currency: str
    source: str | None
    extra_data: dict | None
    recorded_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class RevenueEventListResponse(BaseModel):
    items: list[RevenueEventResponse]
    total: int
    page: int
    per_page: int
