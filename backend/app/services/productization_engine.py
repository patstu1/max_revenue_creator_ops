"""Orchestrates owned distribution when content is productized or published."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.owned_distribution import ContentPage, EmailCampaign, PushCampaign
logger = structlog.get_logger()


async def distribute_content_productized(
    session: AsyncSession,
    *,
    post_id: uuid.UUID,
    title: str,
    body_html: str,
    excerpt: str | None,
    niche_id: uuid.UUID | None,
    slug: str | None = None,
    category_id: uuid.UUID | None = None,
    related_page_ids: list[uuid.UUID] | None = None,
    publish_to_hub: bool = True,
    email_campaign_name: str | None = None,
    push_title: str | None = None,
    push_body: str | None = None,
    segment_filter: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish to content hub and optionally queue email + push to matching segments."""
    hub_slug = slug or f"post-{post_id}"
    out: dict[str, Any] = {"content_page_id": None, "email_campaign_id": None, "push_campaign_id": None}

    if publish_to_hub:
        from sqlalchemy import select

        q = await session.execute(select(ContentPage).where(ContentPage.slug == hub_slug))
        page = q.scalar_one_or_none()
        if page is None:
            page = ContentPage(
                id=uuid.uuid4(),
                slug=hub_slug,
                title=title,
                excerpt=excerpt,
                body_html=body_html,
                post_id=post_id,
                niche_id=niche_id,
                category_id=category_id,
                status="published",
                published_at=datetime.now(timezone.utc),
                meta_title=title[:500],
                meta_description=(excerpt or title)[:1000],
                canonical_path=f"/hub/{hub_slug}",
                related_page_ids=[str(x) for x in (related_page_ids or [])],
            )
            session.add(page)
        else:
            page.title = title
            page.body_html = body_html
            page.excerpt = excerpt
            page.niche_id = niche_id
            page.status = "published"
            page.published_at = datetime.now(timezone.utc)
            page.post_id = post_id
        await session.flush()
        out["content_page_id"] = str(page.id)

        logger.info(
            "productization_hub_page",
            content_page_id=str(page.id),
            slug=page.slug,
            post_id=str(post_id),
        )

    sf = segment_filter or {}
    if niche_id and "niche_id" not in sf:
        sf = {**sf, "niche_id": str(niche_id)}

    if email_campaign_name and sf:
        ec = EmailCampaign(
            id=uuid.uuid4(),
            name=email_campaign_name,
            subject=f"New: {title}",
            body_html=f"<p>{excerpt or title}</p><p><a href=\"{settings_public_hub_url()}/hub/{hub_slug}\">Read more</a></p>",
            segment_filter=sf,
            status="draft",
            automation_trigger="content_published",
        )
        session.add(ec)
        await session.flush()
        out["email_campaign_id"] = str(ec.id)

    if push_title and push_body and sf:
        pc = PushCampaign(
            id=uuid.uuid4(),
            title=push_title,
            body=push_body,
            action_url=f"{settings_public_hub_url()}/hub/{hub_slug}",
            segment_filter=sf,
            status="draft",
            data={"post_id": str(post_id)},
        )
        session.add(pc)
        await session.flush()
        out["push_campaign_id"] = str(pc.id)

    logger.info("productization_distributed", **out)
    return out


def settings_public_hub_url() -> str:
    from app.config import settings

    return settings.FRONTEND_PUBLIC_URL.rstrip("/")


async def emit_analytics_pipeline_event(event: str, payload: dict[str, Any]) -> None:
    logger.info("owned_distribution_analytics", event=event, payload=payload)
