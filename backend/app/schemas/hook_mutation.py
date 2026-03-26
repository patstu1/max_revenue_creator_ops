import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import HookMutationStatus


class HookMutationCreate(BaseModel):
    source_content_package_id: uuid.UUID
    mutation_count: int = Field(5, ge=1, le=20)
    mutation_strategy: str = "semantic_variation"


class HookMutationResponse(BaseModel):
    id: uuid.UUID
    source_content_package_id: uuid.UUID
    source_hook: str
    mutated_hook: str
    mutation_strategy: str
    similarity_score: float
    status: str
    generation_model: str | None
    niche_id: uuid.UUID | None
    platform_id: uuid.UUID | None
    deployed_package_id: uuid.UUID | None
    performance_data: dict
    created_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class HookMutationListResponse(BaseModel):
    items: list[HookMutationResponse]
    total: int
    page: int
    per_page: int


class HookMutationStatusUpdate(BaseModel):
    status: HookMutationStatus


class HookMutationBatchResponse(BaseModel):
    source_hook: str
    mutations: list[HookMutationResponse]
    count: int
