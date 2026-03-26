import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import OfferType, PayoutType


class OfferBase(BaseModel):
    name: str = Field(..., max_length=300)
    description: str | None = None
    offer_type: OfferType
    niche_id: uuid.UUID | None = None
    payout_amount: Decimal = Decimal("0")
    payout_type: PayoutType
    url: str | None = None
    provider: str | None = None
    is_active: bool = True
    config: dict = Field(default_factory=dict)


class OfferCreate(OfferBase):
    pass


class OfferUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    offer_type: OfferType | None = None
    niche_id: uuid.UUID | None = None
    payout_amount: Decimal | None = None
    payout_type: PayoutType | None = None
    url: str | None = None
    provider: str | None = None
    is_active: bool | None = None
    config: dict | None = None


class OfferResponse(OfferBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OfferListResponse(BaseModel):
    items: list[OfferResponse]
    total: int
    page: int
    per_page: int
