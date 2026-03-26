"""Owned Distribution Engine — newsletter, web push, content hub, productization."""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.owned_distribution import (
    ContentCategory,
    ContentPage,
    EmailCampaign,
    EmailTemplate,
    PushCampaign,
    PushSubscriber,
)
from app.models.subscriber import Subscriber
from app.models.user import User
from app.schemas.owned_distribution import (
    ContentCategoryCreate,
    ContentPageCreate,
    EmailCampaignCreate,
    EmailCampaignSchedule,
    ProductizeDistributeBody,
    PushCampaignCreate,
    PushSubscribeBody,
)
from app.services import audit_service
from app.services.owned_distribution_service import (
    aggregate_email_metrics,
    create_resend_non_openers_campaign,
    preview_segment_count,
    record_click,
    record_open,
    schedule_campaign,
    send_email_campaign,
    send_push_campaign,
    unsubscribe_by_token,
)
from app.services.productization_engine import distribute_content_productized, emit_analytics_pipeline_event

router = APIRouter(prefix="/owned-distribution", tags=["owned-distribution"])

_PIXEL_GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!"
    b"\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


@router.get("/vapid-public-key")
async def vapid_public_key():
    from app.config import settings

    return {"publicKey": settings.VAPID_PUBLIC_KEY}


@router.post("/campaigns", status_code=201)
async def create_campaign(
    body: EmailCampaignCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    c = EmailCampaign(
        id=uuid.uuid4(),
        name=body.name,
        subject=body.subject,
        body_html=body.body_html,
        body_text=body.body_text,
        preview_text=body.preview_text,
        segment_filter=body.segment_filter,
        template_id=body.template_id,
        sender_from_name=body.sender_from_name,
        sender_from_email=body.sender_from_email,
        status="draft",
    )
    session.add(c)
    await session.flush()
    await audit_service.write_audit_log(
        session,
        action="owned_email_campaign_create",
        resource_type="email_campaign",
        resource_id=str(c.id),
        user_id=current_user.id,
        details={"name": body.name},
    )
    await session.commit()
    await session.refresh(c)
    return {"id": str(c.id), "status": c.status}


@router.get("/campaigns")
async def list_campaigns(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    q = await session.execute(select(EmailCampaign).order_by(desc(EmailCampaign.created_at)).limit(100))
    rows = q.scalars().all()
    return [
        {
            "id": str(x.id),
            "name": x.name,
            "status": x.status,
            "scheduled_at": x.scheduled_at.isoformat() if x.scheduled_at else None,
            "sent_at": x.sent_at.isoformat() if x.sent_at else None,
            "stats_cache": x.stats_cache,
        }
        for x in rows
    ]


@router.post("/campaigns/{campaign_id}/send")
async def post_send_campaign(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        stats = await send_email_campaign(session, campaign_id)
        await emit_analytics_pipeline_event("email_campaign_sent", {"campaign_id": str(campaign_id), **stats})
        await audit_service.write_audit_log(
            session,
            action="owned_email_campaign_send",
            resource_type="email_campaign",
            resource_id=str(campaign_id),
            user_id=current_user.id,
            details=stats,
        )
        await session.commit()
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"ok": True, "stats": stats}


@router.post("/campaigns/{campaign_id}/schedule")
async def post_schedule_campaign(
    campaign_id: uuid.UUID,
    body: EmailCampaignSchedule,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        c = await schedule_campaign(session, campaign_id, body.scheduled_at)
        await session.commit()
        await session.refresh(c)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"id": str(c.id), "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None}


@router.post("/campaigns/{parent_id}/resend-non-openers", status_code=201)
async def post_resend_non_openers(
    parent_id: uuid.UUID,
    name: str = Query(..., description="Name for the child campaign"),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        child = await create_resend_non_openers_campaign(session, parent_id, name)
        await session.commit()
        await session.refresh(child)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"id": str(child.id), "name": child.name}


@router.get("/segments/preview")
async def get_segment_preview(
    niche_id: uuid.UUID | None = Query(None),
    tags_any: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    sf: dict[str, Any] = {"status": "active"}
    if niche_id:
        sf["niche_id"] = str(niche_id)
    if tags_any:
        sf["tags_any"] = [t.strip() for t in tags_any.split(",") if t.strip()]
    count = await preview_segment_count(session, sf)
    return {"segment_filter": sf, "count": count}


@router.get("/metrics")
async def get_metrics(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    email = await aggregate_email_metrics(session)
    from sqlalchemy import func as sa_func

    push_count = await session.scalar(
        select(sa_func.count(PushSubscriber.id)).where(PushSubscriber.is_active.is_(True))
    )
    pages = await session.scalar(select(sa_func.count(ContentPage.id)).where(ContentPage.status == "published"))
    return {
        "email": email,
        "push_subscribers_active": int(push_count or 0),
        "content_pages_published": int(pages or 0),
    }


@router.post("/push/subscribe", status_code=201)
async def post_push_subscribe(
    body: PushSubscribeBody,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    keys = body.keys or {}
    p256 = keys.get("p256dh") or keys.get("p256dh_key") or ""
    auth = keys.get("auth") or ""
    if not p256 or not auth:
        raise HTTPException(400, "Missing push subscription keys")

    sub_id = None
    if body.subscriber_email:
        row = await session.execute(select(Subscriber).where(Subscriber.email == body.subscriber_email.lower()))
        s = row.scalar_one_or_none()
        if s:
            sub_id = s.id

    ps = PushSubscriber(
        id=uuid.uuid4(),
        endpoint=body.endpoint,
        p256dh=p256,
        auth=auth,
        subscriber_id=sub_id,
        niche_id=body.niche_id,
        tags=body.tags,
        user_agent=request.headers.get("user-agent"),
    )
    session.add(ps)
    await session.commit()
    await session.refresh(ps)
    await emit_analytics_pipeline_event("push_opt_in", {"push_subscriber_id": str(ps.id)})
    return {"id": str(ps.id)}


@router.post("/push/campaigns", status_code=201)
async def create_push_campaign(
    body: PushCampaignCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    c = PushCampaign(
        id=uuid.uuid4(),
        title=body.title,
        body=body.body,
        icon_url=body.icon_url,
        action_url=body.action_url,
        segment_filter=body.segment_filter,
        data=body.data,
        status="draft",
    )
    session.add(c)
    await session.commit()
    await session.refresh(c)
    return {"id": str(c.id)}


@router.post("/push/campaigns/{campaign_id}/send")
async def send_push(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        stats = await send_push_campaign(session, campaign_id)
        await emit_analytics_pipeline_event("push_campaign_sent", {"campaign_id": str(campaign_id), **stats})
        await session.commit()
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"ok": True, "stats": stats}


@router.get("/content/categories")
async def list_categories_public(
    session: AsyncSession = Depends(get_db),
):
    q = await session.execute(select(ContentCategory).order_by(ContentCategory.sort_order).limit(500))
    rows = q.scalars().all()
    return [{"id": str(x.id), "slug": x.slug, "name": x.name, "niche_id": str(x.niche_id) if x.niche_id else None} for x in rows]


@router.post("/content/categories", status_code=201)
async def create_category(
    body: ContentCategoryCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    c = ContentCategory(
        id=uuid.uuid4(),
        slug=body.slug,
        name=body.name,
        parent_id=body.parent_id,
        niche_id=body.niche_id,
        description=body.description,
        seo_title=body.seo_title,
        seo_description=body.seo_description,
    )
    session.add(c)
    await session.commit()
    return {"id": str(c.id)}


@router.get("/content/pages")
async def list_pages(
    status: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    stmt = select(ContentPage).order_by(desc(ContentPage.published_at))
    if status:
        stmt = stmt.where(ContentPage.status == status)
    q = await session.execute(stmt.limit(200))
    rows = q.scalars().all()
    return [
        {
            "id": str(x.id),
            "slug": x.slug,
            "title": x.title,
            "status": x.status,
            "published_at": x.published_at.isoformat() if x.published_at else None,
        }
        for x in rows
    ]


@router.get("/content/pages/public")
async def list_pages_public(session: AsyncSession = Depends(get_db)):
    q = await session.execute(
        select(ContentPage)
        .where(ContentPage.status == "published")
        .order_by(desc(ContentPage.published_at))
        .limit(100)
    )
    rows = q.scalars().all()
    return [
        {
            "slug": x.slug,
            "title": x.title,
            "excerpt": x.excerpt,
            "published_at": x.published_at.isoformat() if x.published_at else None,
            "canonical_path": x.canonical_path,
        }
        for x in rows
    ]


@router.get("/content/pages/by-slug/{slug}")
async def get_page_by_slug(slug: str, session: AsyncSession = Depends(get_db)):
    q = await session.execute(select(ContentPage).where(ContentPage.slug == slug))
    page = q.scalar_one_or_none()
    if not page or page.status != "published":
        raise HTTPException(404, "Not found")
    related = []
    for rid in page.related_page_ids or []:
        try:
            rid_uuid = uuid.UUID(str(rid))
        except ValueError:
            continue
        rq = await session.execute(select(ContentPage).where(ContentPage.id == rid_uuid))
        rp = rq.scalar_one_or_none()
        if rp:
            related.append({"slug": rp.slug, "title": rp.title, "canonical_path": rp.canonical_path})
    return {
        "id": str(page.id),
        "slug": page.slug,
        "title": page.title,
        "excerpt": page.excerpt,
        "body_html": page.body_html,
        "meta_title": page.meta_title,
        "meta_description": page.meta_description,
        "published_at": page.published_at.isoformat() if page.published_at else None,
        "revalidate_seconds": page.revalidate_seconds,
        "related": related,
    }


@router.post("/content/pages", status_code=201)
async def create_content_page(
    body: ContentPageCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    p = ContentPage(
        id=uuid.uuid4(),
        slug=body.slug,
        title=body.title,
        body_html=body.body_html,
        excerpt=body.excerpt,
        category_id=body.category_id,
        niche_id=body.niche_id,
        post_id=body.post_id,
        meta_title=body.meta_title,
        meta_description=body.meta_description,
        related_page_ids=body.related_page_ids,
        status=body.status,
        revalidate_seconds=body.revalidate_seconds,
        canonical_path=f"/hub/{body.slug}",
    )
    if body.status == "published":
        from datetime import datetime, timezone

        p.published_at = datetime.now(timezone.utc)
    session.add(p)
    await session.commit()
    return {"id": str(p.id)}


@router.post("/distribute/productize", status_code=201)
async def post_productize_distribute(
    body: ProductizeDistributeBody,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    result = await distribute_content_productized(
        session,
        post_id=body.post_id,
        title=body.title,
        body_html=body.body_html,
        excerpt=body.excerpt,
        niche_id=body.niche_id,
        slug=body.slug,
        publish_to_hub=body.publish_to_hub,
        email_campaign_name=body.email_campaign_name,
        push_title=body.push_title,
        push_body=body.push_body,
        segment_filter=body.segment_filter,
    )
    await emit_analytics_pipeline_event("productize_distribute", result)
    await session.commit()
    return result


@router.get("/track/open/{token}")
async def track_open(token: str, session: AsyncSession = Depends(get_db)):
    await record_open(session, token)
    await session.commit()
    return Response(content=_PIXEL_GIF, media_type="image/gif")


@router.get("/track/click/{token}")
async def track_click(
    token: str,
    redirect: str = Query(...),
    session: AsyncSession = Depends(get_db),
):
    url = await record_click(session, token, unquote(redirect))
    await session.commit()
    return RedirectResponse(url, status_code=302)


@router.get("/unsubscribe")
async def track_unsubscribe(token: str, session: AsyncSession = Depends(get_db)):
    ok = await unsubscribe_by_token(session, token)
    await session.commit()
    if not ok:
        raise HTTPException(404, "Invalid token")
    return {"status": "unsubscribed"}


@router.post("/templates", status_code=201)
async def create_template(
    data: dict[str, Any],
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    t = EmailTemplate(
        id=uuid.uuid4(),
        name=data.get("name", "Template"),
        subject=data["subject"],
        body_html=data["body_html"],
        body_text=data.get("body_text"),
        variables=data.get("variables") or [],
        niche_id=uuid.UUID(data["niche_id"]) if data.get("niche_id") else None,
    )
    session.add(t)
    await session.commit()
    return {"id": str(t.id)}
