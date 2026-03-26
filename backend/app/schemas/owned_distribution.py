"""Schemas for owned distribution APIs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SegmentFilterBody(BaseModel):
    niche_id: str | None = None
    tags_any: list[str] = Field(default_factory=list)
    tags_all: list[str] = Field(default_factory=list)
    status: str = "active"
    subscriber_ids: list[str] | None = None


class EmailCampaignCreate(BaseModel):
    name: str
    subject: str
    body_html: str
    body_text: str | None = None
    preview_text: str | None = None
    segment_filter: dict[str, Any] = Field(default_factory=dict)
    template_id: uuid.UUID | None = None
    sender_from_name: str | None = None
    sender_from_email: str | None = None


class EmailCampaignSchedule(BaseModel):
    scheduled_at: datetime


class PushSubscribeBody(BaseModel):
    endpoint: str
    keys: dict[str, str]
    niche_id: uuid.UUID | None = None
    tags: list[str] = Field(default_factory=list)
    subscriber_email: str | None = None


class PushCampaignCreate(BaseModel):
    title: str
    body: str
    icon_url: str | None = None
    action_url: str | None = None
    segment_filter: dict[str, Any] = Field(default_factory=dict)
    data: dict[str, Any] = Field(default_factory=dict)


class ContentCategoryCreate(BaseModel):
    slug: str
    name: str
    parent_id: uuid.UUID | None = None
    niche_id: uuid.UUID | None = None
    description: str | None = None
    seo_title: str | None = None
    seo_description: str | None = None


class ContentPageCreate(BaseModel):
    slug: str
    title: str
    body_html: str
    excerpt: str | None = None
    category_id: uuid.UUID | None = None
    niche_id: uuid.UUID | None = None
    post_id: uuid.UUID | None = None
    meta_title: str | None = None
    meta_description: str | None = None
    related_page_ids: list[str] = Field(default_factory=list)
    status: str = "draft"
    revalidate_seconds: int = 3600


class ProductizeDistributeBody(BaseModel):
    post_id: uuid.UUID
    title: str
    body_html: str
    excerpt: str | None = None
    niche_id: uuid.UUID | None = None
    slug: str | None = None
    publish_to_hub: bool = True
    email_campaign_name: str | None = None
    push_title: str | None = None
    push_body: str | None = None
    segment_filter: dict[str, Any] | None = None
