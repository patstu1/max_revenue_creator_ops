import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class ConversionEventCreate(BaseModel):
    click_event_id: uuid.UUID | None = None
    affiliate_link_id: uuid.UUID
    offer_id: uuid.UUID
    conversion_type: str | None = None
    external_conversion_id: str | None = None
    payout_amount: Decimal = Decimal("0")
    extra_data: dict | None = None
    converted_at: datetime | None = None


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


class RevenueEventCreate(BaseModel):
    conversion_event_id: uuid.UUID | None = None
    offer_id: uuid.UUID
    account_id: uuid.UUID | None = None
    post_id: uuid.UUID | None = None
    affiliate_link_id: uuid.UUID | None = None
    amount: Decimal = Field(..., gt=Decimal("0"))
    currency: str = "USD"
    source: str | None = None
    extra_data: dict | None = None
    recorded_at: datetime | None = None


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


class AttributionKPIResponse(BaseModel):
    clicks: int
    conversions: int
    revenue: float
    epc: float
    ctr: float
    cvr: float


class AttributionFunnelRow(BaseModel):
    id: str
    label: str
    clicks: int
    conversions: int
    revenue: float
    epc: float
    ctr: float
    cvr: float


class AttributionDashboardResponse(BaseModel):
    kpis: AttributionKPIResponse
    by_offer: list[AttributionFunnelRow]
    by_account: list[AttributionFunnelRow]
    by_platform: list[AttributionFunnelRow]
