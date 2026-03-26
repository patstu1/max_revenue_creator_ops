"""Newsletter campaigns, segments, metrics, push targeting, and content hub CRUD."""

from __future__ import annotations

import asyncio
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, unquote

from bs4 import BeautifulSoup
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.niche import Niche
from app.models.owned_distribution import (
    ContentCategory,
    ContentPage,
    EmailCampaign,
    EmailEvent,
    PushCampaign,
    PushEvent,
    PushSubscriber,
)
from app.models.subscriber import Subscriber
from app.services import email_provider


def _apply_subscriber_filters(q, segment_filter: dict):
    niche_id = segment_filter.get("niche_id")
    if niche_id:
        q = q.where(Subscriber.niche_id == uuid.UUID(str(niche_id)))
    tags_any = segment_filter.get("tags_any") or []
    for t in tags_any:
        q = q.where(Subscriber.tags.contains([t]))
    tags_all = segment_filter.get("tags_all") or []
    for t in tags_all:
        q = q.where(Subscriber.tags.contains([t]))
    status = segment_filter.get("status") or "active"
    q = q.where(Subscriber.status == status)
    return q


async def preview_segment_count(session: AsyncSession, segment_filter: dict) -> int:
    if segment_filter.get("subscriber_ids"):
        return len(segment_filter["subscriber_ids"])
    q = select(func.count(Subscriber.id))
    q = _apply_subscriber_filters(q, segment_filter)
    return int((await session.execute(q)).scalar_one() or 0)


async def list_segment_subscribers(session: AsyncSession, segment_filter: dict) -> list[Subscriber]:
    if segment_filter.get("subscriber_ids"):
        ids = [uuid.UUID(x) for x in segment_filter["subscriber_ids"]]
        stmt = select(Subscriber).where(Subscriber.id.in_(ids), Subscriber.status == "active")
        return list((await session.execute(stmt)).scalars().all())
    stmt = select(Subscriber)
    stmt = _apply_subscriber_filters(stmt, segment_filter).limit(10000)
    return list((await session.execute(stmt)).scalars().all())


def personalize_body(template: str, subscriber: Subscriber, niche_name: str | None) -> str:
    fn = subscriber.first_name or "there"
    ln = subscriber.last_name or ""
    tags = subscriber.tags or []
    behavior = subscriber.extra_data.get("behavior_hint") if subscriber.extra_data else None
    out = template
    rep = {
        "{{first_name}}": fn,
        "{{last_name}}": ln,
        "{{email}}": subscriber.email,
        "{{niche}}": niche_name or "",
        "{{behavior_hint}}": behavior or (tags[0] if tags else ""),
    }
    for k, v in rep.items():
        out = out.replace(k, str(v))
    return out


def _inject_tracking_and_footer(
    html: str,
    *,
    tracking_token: str,
    unsubscribe_url: str,
) -> str:
    soup = BeautifulSoup(html, "lxml")
    if not soup.body:
        soup = BeautifulSoup(f"<html><body>{html}</body></html>", "lxml")
    pixel_src = f"{settings.PUBLIC_API_BASE_URL.rstrip('/')}/api/owned-distribution/track/open/{tracking_token}"
    img = soup.new_tag("img", src=pixel_src, width="1", height="1", alt="")
    soup.body.append(img)
    footer = BeautifulSoup(
        f'<p style="font-size:12px;color:#888"><a href="{unsubscribe_url}">Unsubscribe</a></p>',
        "lxml",
    )
    if footer.body and footer.body.contents:
        soup.body.append(footer.body.contents[0])
    base = settings.PUBLIC_API_BASE_URL.rstrip("/")
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("http") and "unsubscribe" not in href.lower():
            enc = quote(href, safe="")
            a["href"] = f"{base}/api/owned-distribution/track/click/{tracking_token}?redirect={enc}"
    return str(soup)


async def send_email_campaign(session: AsyncSession, campaign_id: uuid.UUID) -> dict[str, Any]:
    camp = await session.get(EmailCampaign, campaign_id)
    if not camp:
        raise ValueError("campaign_not_found")
    if camp.status not in ("draft", "scheduled"):
        raise ValueError("campaign_not_sendable")

    camp.status = "sending"
    await session.flush()

    subs = await list_segment_subscribers(session, camp.segment_filter or {})
    sent = 0
    errors: list[str] = []

    for sub in subs:
        niche_name = None
        if sub.niche_id:
            n = await session.get(Niche, sub.niche_id)
            niche_name = n.name if n else None
        subject = personalize_body(camp.subject, sub, niche_name)
        body = personalize_body(camp.body_html, sub, niche_name)
        text = personalize_body(camp.body_text or "", sub, niche_name) if camp.body_text else None
        token = secrets.token_urlsafe(24)
        unsub_url = f"{settings.PUBLIC_API_BASE_URL.rstrip('/')}/api/owned-distribution/unsubscribe?token={token}"
        tracked = _inject_tracking_and_footer(body, tracking_token=token, unsubscribe_url=unsub_url)

        ev = EmailEvent(
            id=uuid.uuid4(),
            campaign_id=camp.id,
            subscriber_id=sub.id,
            event_type="queued",
            tracking_token=token,
            meta={"subject": subject},
        )
        session.add(ev)
        await session.flush()

        try:
            result = await email_provider.send_email(
                to_email=sub.email,
                subject=subject,
                html=tracked,
                text=text,
                from_email=camp.sender_from_email,
                from_name=camp.sender_from_name,
                tags={"campaign_id": str(camp.id)},
            )
            ev.event_type = "sent"
            ev.external_message_id = str(result.get("id")) if result.get("id") else None
            sub.emails_sent = (sub.emails_sent or 0) + 1
            sent += 1
        except Exception as e:
            ev.event_type = "failed"
            ev.meta = {**(ev.meta or {}), "error": str(e)}
            errors.append(str(e))

    camp.status = "sent"
    camp.sent_at = datetime.now(timezone.utc)
    camp.stats_cache = {
        "recipients": len(subs),
        "sent": sent,
        "failed": len(errors),
        "errors_sample": errors[:5],
    }
    await session.flush()
    return camp.stats_cache


async def schedule_campaign(session: AsyncSession, campaign_id: uuid.UUID, when: datetime) -> EmailCampaign:
    camp = await session.get(EmailCampaign, campaign_id)
    if not camp:
        raise ValueError("campaign_not_found")
    camp.scheduled_at = when
    camp.status = "scheduled"
    await session.flush()
    return camp


async def aggregate_email_metrics(session: AsyncSession) -> dict[str, Any]:
    total_sent = await session.scalar(
        select(func.count(EmailEvent.id)).where(
            EmailEvent.event_type.in_(("sent", "opened", "clicked"))
        )
    )
    total_opened = await session.scalar(
        select(func.count(EmailEvent.id)).where(EmailEvent.event_type.in_(("opened", "clicked")))
    )
    total_clicked = await session.scalar(
        select(func.count(EmailEvent.id)).where(EmailEvent.event_type == "clicked")
    )
    subs = await session.scalar(select(func.count(Subscriber.id)).where(Subscriber.status == "active"))
    denom = float(total_sent or 1)
    return {
        "email_events_sent": int(total_sent or 0),
        "email_events_opened": int(total_opened or 0),
        "email_events_clicked": int(total_clicked or 0),
        "active_subscribers": int(subs or 0),
        "open_rate": float(total_opened or 0) / denom,
        "click_rate": float(total_clicked or 0) / denom,
    }


async def record_open(session: AsyncSession, token: str) -> None:
    ev = (
        await session.execute(select(EmailEvent).where(EmailEvent.tracking_token == token))
    ).scalar_one_or_none()
    if not ev or ev.event_type in ("clicked", "unsubscribed", "failed", "queued"):
        return
    if ev.event_type == "opened":
        return
    meta = dict(ev.meta or {})
    if meta.get("opened"):
        return
    meta["opened"] = True
    meta["opened_at"] = datetime.now(timezone.utc).isoformat()
    ev.meta = meta
    if ev.event_type == "sent":
        ev.event_type = "opened"
    sub = await session.get(Subscriber, ev.subscriber_id)
    if sub:
        sub.emails_opened = (sub.emails_opened or 0) + 1
    await session.flush()


async def record_click(session: AsyncSession, token: str, redirect: str) -> str:
    redirect = unquote(redirect)
    ev = (
        await session.execute(select(EmailEvent).where(EmailEvent.tracking_token == token))
    ).scalar_one_or_none()
    if not ev:
        return redirect
    meta = dict(ev.meta or {})
    meta["clicked"] = True
    meta["clicked_at"] = datetime.now(timezone.utc).isoformat()
    ev.meta = meta
    ev.event_type = "clicked"
    ev.click_url = redirect
    sub = await session.get(Subscriber, ev.subscriber_id)
    if sub:
        sub.emails_clicked = (sub.emails_clicked or 0) + 1
    await session.flush()
    return redirect


async def unsubscribe_by_token(session: AsyncSession, token: str) -> bool:
    ev = (
        await session.execute(select(EmailEvent).where(EmailEvent.tracking_token == token))
    ).scalar_one_or_none()
    if not ev:
        return False
    sub = await session.get(Subscriber, ev.subscriber_id)
    if not sub:
        return False
    sub.status = "unsubscribed"
    sub.unsubscribed_at = datetime.now(timezone.utc)
    ev.event_type = "unsubscribed"
    await session.flush()
    return True


async def send_push_campaign(session: AsyncSession, campaign_id: uuid.UUID) -> dict[str, Any]:
    from app.services.push_webpush import send_web_push

    camp = await session.get(PushCampaign, campaign_id)
    if not camp:
        raise ValueError("push_campaign_not_found")
    camp.status = "sending"
    await session.flush()

    stmt = select(PushSubscriber).where(PushSubscriber.is_active.is_(True))
    sf = camp.segment_filter or {}
    if sf.get("niche_id"):
        stmt = stmt.where(PushSubscriber.niche_id == uuid.UUID(str(sf["niche_id"])))
    rows = list((await session.execute(stmt)).scalars().all())
    ok = 0
    for ps in rows:
        r = await asyncio.to_thread(
            send_web_push,
            endpoint=ps.endpoint,
            p256dh=ps.p256dh,
            auth=ps.auth,
            title=camp.title,
            body=camp.body,
            icon_url=camp.icon_url,
            action_url=camp.action_url,
            data=camp.data,
        )
        pe = PushEvent(
            id=uuid.uuid4(),
            push_campaign_id=camp.id,
            push_subscriber_id=ps.id,
            event_type="delivered" if r.get("ok") else "failed",
            detail=r,
        )
        session.add(pe)
        if r.get("ok"):
            ok += 1
    camp.status = "sent"
    camp.sent_at = datetime.now(timezone.utc)
    camp.stats_cache = {"targeted": len(rows), "delivered": ok}
    await session.flush()
    return camp.stats_cache


async def create_resend_non_openers_campaign(
    session: AsyncSession, parent_campaign_id: uuid.UUID, name: str
) -> EmailCampaign:
    parent = await session.get(EmailCampaign, parent_campaign_id)
    if not parent:
        raise ValueError("parent_not_found")

    opened_subq = select(EmailEvent.subscriber_id).where(
        EmailEvent.campaign_id == parent_campaign_id,
        EmailEvent.event_type.in_(("opened", "clicked")),
    )
    sent_stmt = select(EmailEvent.subscriber_id).where(
        EmailEvent.campaign_id == parent_campaign_id,
        EmailEvent.event_type.in_(("sent", "opened", "clicked")),
    )
    sent_ids = list((await session.execute(sent_stmt)).scalars().all())
    opened_ids = set((await session.execute(opened_subq)).scalars().all())
    non_openers = [sid for sid in sent_ids if sid not in opened_ids]

    child = EmailCampaign(
        id=uuid.uuid4(),
        name=name,
        subject=f"Re: {parent.subject}",
        body_html=parent.body_html,
        body_text=parent.body_text,
        segment_filter={"subscriber_ids": [str(x) for x in non_openers]},
        status="draft",
        resend_parent_campaign_id=parent.id,
        resend_target_non_openers=True,
        sender_from_email=parent.sender_from_email,
        sender_from_name=parent.sender_from_name,
    )
    session.add(child)
    await session.flush()
    return child
