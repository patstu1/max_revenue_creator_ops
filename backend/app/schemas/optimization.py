import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    OptimizationRecommendationStatus,
    OptimizationRecommendationType,
    OptimizationRunStatus,
    OptimizationRunType,
)


class OptimizationRunCreate(BaseModel):
    run_type: OptimizationRunType


class OptimizationRunResponse(BaseModel):
    id: uuid.UUID
    run_type: str
    status: str
    started_at: datetime
    completed_at: datetime | None
    metrics: dict
    recommendations_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class OptimizationRunListResponse(BaseModel):
    items: list[OptimizationRunResponse]
    total: int
    page: int
    per_page: int


class OptimizationRecommendationCreate(BaseModel):
    run_id: uuid.UUID
    recommendation_type: OptimizationRecommendationType
    entity_type: str = Field(..., max_length=100)
    entity_id: str | None = None
    title: str = Field(..., max_length=500)
    description: str | None = None
    priority: int = 0
    score: float = 0
    action_data: dict = Field(default_factory=dict)


class OptimizationRecommendationUpdate(BaseModel):
    status: OptimizationRecommendationStatus | None = None
    priority: int | None = None


class OptimizationRecommendationResponse(BaseModel):
    id: uuid.UUID
    run_id: uuid.UUID
    recommendation_type: str
    entity_type: str
    entity_id: str | None
    title: str
    description: str | None
    priority: int
    score: float
    action_data: dict
    status: str
    resolved_at: datetime | None
    resolved_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OptimizationRecommendationListResponse(BaseModel):
    items: list[OptimizationRecommendationResponse]
    total: int
    page: int
    per_page: int
