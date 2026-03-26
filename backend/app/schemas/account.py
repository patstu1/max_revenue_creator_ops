import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import AccountOperatingMode, AccountStage


class AccountBase(BaseModel):
    platform_id: uuid.UUID
    niche_id: uuid.UUID | None = None
    username: str = Field(..., max_length=200)
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    stage: AccountStage = AccountStage.PLANNED
    operating_mode: AccountOperatingMode = AccountOperatingMode.NORMAL
    is_active: bool = True
    notes: str | None = None
    config: dict = Field(default_factory=dict)


class AccountCreate(AccountBase):
    pass


class AccountUpdate(BaseModel):
    niche_id: uuid.UUID | None = None
    username: str | None = None
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    stage: AccountStage | None = None
    operating_mode: AccountOperatingMode | None = None
    is_active: bool | None = None
    notes: str | None = None
    config: dict | None = None


class AccountResponse(BaseModel):
    id: uuid.UUID
    platform_id: uuid.UUID
    niche_id: uuid.UUID | None
    username: str
    display_name: str | None
    bio: str | None
    avatar_url: str | None
    stage: str
    operating_mode: str
    is_active: bool
    follower_count: int
    following_count: int
    post_count: int
    health_score: float | None
    created_externally_at: datetime | None
    notes: str | None
    config: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AccountListResponse(BaseModel):
    items: list[AccountResponse]
    total: int
    page: int
    per_page: int


class AccountStageHistoryResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    from_stage: str | None
    to_stage: str
    reason: str | None
    changed_by_id: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AccountHealthEventResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    health_score: float
    operating_mode: str
    factors: dict
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AccountTransitionRequest(BaseModel):
    to_stage: AccountStage
    reason: str | None = None


class AccountChecklistItem(BaseModel):
    id: str
    label: str
    done: bool = False
    required: bool = True


class AccountChecklistUpdateRequest(BaseModel):
    items: list[AccountChecklistItem]


class AccountPlanningUpdateRequest(BaseModel):
    planning: dict


class WarmupScheduleRequest(BaseModel):
    days: int = Field(default=14, ge=7, le=30)


class AccountBoardItem(BaseModel):
    id: uuid.UUID
    platform_id: uuid.UUID
    niche_id: uuid.UUID | None
    username: str
    display_name: str | None
    stage: str
    operating_mode: str
    is_active: bool
    follower_count: int
    post_count: int
    health_score: float | None
    notes: str | None
    config: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AccountBoardResponse(BaseModel):
    stages: dict[str, list[AccountBoardItem]]


class AccountDetailResponse(BaseModel):
    account: AccountResponse
    history: list[AccountStageHistoryResponse]
    eligibility: dict


class AccountForecastRow(BaseModel):
    platform_id: str | None = None
    platform_name: str
    niche_id: str | None = None
    niche_name: str
    trend_count_7d: int
    avg_trend_score_7d: float
    active_account_count: int
    demand_score: float
    recommended_new_accounts: int


class AccountForecastResponse(BaseModel):
    items: list[AccountForecastRow]


class AccountHealthRecalcResponse(BaseModel):
    updated_count: int
    event_ids: list[str]


class AccountHealthHeatmapCell(BaseModel):
    account_id: str
    username: str
    stage: str
    operating_mode: str
    health_score: float
    platform_id: str | None = None
    niche_id: str | None = None
    severity: str


class AccountHealthHeatmapResponse(BaseModel):
    items: list[AccountHealthHeatmapCell]


class AccountHealthSuggestion(BaseModel):
    from_account_id: str
    from_username: str
    to_account_id: str
    to_username: str
    reason: str
    priority: str


class AccountHealthSuggestionResponse(BaseModel):
    items: list[AccountHealthSuggestion]
