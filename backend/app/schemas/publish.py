import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import PublishJobStatus, PublishQueueMode


class PublishQueueBase(BaseModel):
    name: str = Field(..., max_length=200)
    account_id: uuid.UUID
    platform_id: uuid.UUID
    priority: int = 0
    mode: PublishQueueMode = PublishQueueMode.MANUAL_ASSIST
    is_active: bool = True
    config: dict = Field(default_factory=dict)


class PublishQueueCreate(PublishQueueBase):
    pass


class PublishQueueUpdate(BaseModel):
    name: str | None = None
    priority: int | None = None
    mode: PublishQueueMode | None = None
    is_active: bool | None = None
    config: dict | None = None


class PublishQueueResponse(PublishQueueBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PublishQueueListResponse(BaseModel):
    items: list[PublishQueueResponse]
    total: int
    page: int
    per_page: int


class PublishJobBase(BaseModel):
    queue_id: uuid.UUID
    content_variant_id: uuid.UUID | None = None
    content_package_id: uuid.UUID | None = None
    account_id: uuid.UUID
    scheduled_at: datetime | None = None
    status: PublishJobStatus = PublishJobStatus.QUEUED


class PublishJobCreate(PublishJobBase):
    publisher_notes: str | None = None


class PublishJobUpdate(BaseModel):
    status: PublishJobStatus | None = None
    scheduled_at: datetime | None = None
    publisher_notes: str | None = None
    failure_reason: str | None = None


class PublishJobResponse(BaseModel):
    id: uuid.UUID
    queue_id: uuid.UUID
    content_variant_id: uuid.UUID | None
    content_package_id: uuid.UUID | None
    account_id: uuid.UUID
    scheduled_at: datetime | None
    published_at: datetime | None
    status: str
    retry_count: int
    max_retries: int
    failure_reason: str | None
    publisher_notes: str | None
    extra_data: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PublishJobListResponse(BaseModel):
    items: list[PublishJobResponse]
    total: int
    page: int
    per_page: int
