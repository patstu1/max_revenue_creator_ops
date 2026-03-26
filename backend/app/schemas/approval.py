"""Schemas for human approval queue API."""

from __future__ import annotations

import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

_KIND_RE = re.compile(r"^[a-z0-9_]{1,64}$")


class ApprovalRequestCreate(BaseModel):
    kind: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=500)
    payload: dict = Field(default_factory=dict)

    @field_validator("kind")
    @classmethod
    def kind_slug(cls, v: str) -> str:
        s = v.strip().lower()
        if not _KIND_RE.match(s):
            raise ValueError("kind must match ^[a-z0-9_]{1,64}$")
        return s


class ApprovalRequestResponse(BaseModel):
    id: UUID
    kind: str
    title: str
    payload: dict
    status: str
    requested_by_user_id: UUID
    requested_by_email: str | None = None
    decided_by_user_id: UUID | None = None
    decided_by_email: str | None = None
    decided_at: datetime | None = None
    reviewer_comment: str | None = None
    created_at: datetime
    updated_at: datetime


class ApprovalRequestListResponse(BaseModel):
    items: list[ApprovalRequestResponse]
    total: int
    page: int
    per_page: int


class ReviewBody(BaseModel):
    comment: str | None = Field(None, max_length=4000)
