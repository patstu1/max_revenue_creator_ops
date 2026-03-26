import uuid
from datetime import datetime, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.affiliate_link import AffiliateLink
from app.models.canonical_attribution import CanonicalAttributionEvent
from app.models.click_event import ClickEvent
from app.models.content_package import ContentPackage
from app.models.conversion_event import ConversionEvent
from app.models.offer import Offer
from app.models.platform import Platform
from app.models.post import Post
from app.models.post_metric import PostMetric
from app.models.revenue_event import RevenueEvent
from app.config import settings
from app.services.settings_service import get_effective_value, get_setting_by_key


async def maybe_shorten_link_with_bitly(session: AsyncSession, url: str) -> str | None:
    setting = await get_setting_by_key(session, "provider.bitly.access_token")
    token = None
    if setting:
        ev = get_effective_value(setting)
        token = ev.get("token") or ev.get("access_token")
    if not token:
        return None
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            "https://api-ssl.bitly.com/v4/shorten",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"long_url": url},
        )
        if resp.status_code >= 400:
            return None
        data = resp.json()
        return data.get("link")


async def create_conversion_event(session: AsyncSession, payload: dict) -> ConversionEvent:
    link = (
        await session.execute(
            select(AffiliateLink).where(AffiliateLink.id == payload["affiliate_link_id"])
        )
    ).scalar_one_or_none()
    if link is None:
        raise ValueError("Affiliate link not found")

    if payload.get("click_event_id"):
        click = (
            await session.execute(
                select(ClickEvent).where(ClickEvent.id == payload["click_event_id"])
            )
        ).scalar_one_or_none()
        if click is None:
            raise ValueError("Click event not found")

    conversion = ConversionEvent(
        click_event_id=payload.get("click_event_id"),
        affiliate_link_id=payload["affiliate_link_id"],
        offer_id=payload["offer_id"],
        conversion_type=payload.get("conversion_type"),
        external_conversion_id=payload.get("external_conversion_id"),
        payout_amount=payload.get("payout_amount", 0),
        extra_data=payload.get("extra_data"),
        converted_at=payload.get("converted_at") or datetime.now(timezone.utc),
    )
    session.add(conversion)
    await session.flush()

    link.conversion_count = (link.conversion_count or 0) + 1
    if settings.LEGACY_DUAL_WRITE:
        idem = f"legacy_conversion:{conversion.id}"
        existing = (
            await session.execute(
                select(CanonicalAttributionEvent).where(
                    CanonicalAttributionEvent.idempotency_key == idem
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                CanonicalAttributionEvent(
                    id=uuid.uuid4(),
                    event_type="legacy_conversion_recorded",
                    source_system="legacy_attribution_api",
                    source_event_id=str(conversion.id),
                    idempotency_key=idem,
                    offer_id=conversion.offer_id,
                    channel_account_id=link.account_id,
                    landing_page_id=link.landing_page_id,
                    payload={
                        "affiliate_link_id": str(link.id),
                        "click_event_id": str(conversion.click_event_id) if conversion.click_event_id else None,
                        "external_conversion_id": conversion.external_conversion_id,
                        "payout_amount": str(conversion.payout_amount),
                    },
                )
            )
    await session.commit()
    await session.refresh(conversion)
    return conversion


async def create_revenue_event(session: AsyncSession, payload: dict) -> RevenueEvent:
    conversion = None
    if payload.get("conversion_event_id"):
        conversion = (
            await session.execute(
                select(ConversionEvent).where(ConversionEvent.id == payload["conversion_event_id"])
            )
        ).scalar_one_or_none()
        if conversion is None:
            raise ValueError("Conversion event not found")
        payload.setdefault("affiliate_link_id", conversion.affiliate_link_id)
        payload.setdefault("offer_id", conversion.offer_id)

    revenue = RevenueEvent(
        conversion_event_id=payload.get("conversion_event_id"),
        offer_id=payload["offer_id"],
        account_id=payload.get("account_id"),
        post_id=payload.get("post_id"),
        affiliate_link_id=payload.get("affiliate_link_id"),
        amount=payload["amount"],
        currency=payload.get("currency") or "USD",
        source=payload.get("source"),
        extra_data=payload.get("extra_data"),
        recorded_at=payload.get("recorded_at") or datetime.now(timezone.utc),
    )
    session.add(revenue)
    await session.flush()
    if settings.LEGACY_DUAL_WRITE:
        link = None
        if revenue.affiliate_link_id:
            link = (
                await session.execute(
                    select(AffiliateLink).where(AffiliateLink.id == revenue.affiliate_link_id)
                )
            ).scalar_one_or_none()
        idem = f"legacy_revenue:{revenue.id}"
        existing = (
            await session.execute(
                select(CanonicalAttributionEvent).where(
                    CanonicalAttributionEvent.idempotency_key == idem
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                CanonicalAttributionEvent(
                    id=uuid.uuid4(),
                    event_type="legacy_revenue_recorded",
                    source_system="legacy_attribution_api",
                    source_event_id=str(revenue.id),
                    idempotency_key=idem,
                    offer_id=revenue.offer_id,
                    channel_account_id=(revenue.account_id or (link.account_id if link else None)),
                    landing_page_id=(link.landing_page_id if link else None),
                    payload={
                        "conversion_event_id": str(revenue.conversion_event_id) if revenue.conversion_event_id else None,
                        "affiliate_link_id": str(revenue.affiliate_link_id) if revenue.affiliate_link_id else None,
                        "amount": str(revenue.amount),
                        "currency": revenue.currency,
                        "source": revenue.source,
                        "external_conversion_id": conversion.external_conversion_id if conversion else None,
                    },
                )
            )
    await session.commit()
    await session.refresh(revenue)
    return revenue


def _safe_div(a: float, b: float) -> float:
    if not b:
        return 0.0
    return a / b


async def attribution_dashboard(session: AsyncSession, start: datetime, end: datetime) -> dict:
    clicks = (
        await session.execute(
            select(func.count(ClickEvent.id)).where(ClickEvent.clicked_at >= start, ClickEvent.clicked_at <= end)
        )
    ).scalar() or 0
    conversions = (
        await session.execute(
            select(func.count(ConversionEvent.id)).where(
                ConversionEvent.converted_at >= start, ConversionEvent.converted_at <= end
            )
        )
    ).scalar() or 0
    revenue = (
        await session.execute(
            select(func.coalesce(func.sum(RevenueEvent.amount), 0)).where(
                RevenueEvent.recorded_at >= start, RevenueEvent.recorded_at <= end
            )
        )
    ).scalar() or 0
    impressions = (
        await session.execute(
            select(func.coalesce(func.sum(PostMetric.impressions), 0)).where(
                PostMetric.collected_at >= start, PostMetric.collected_at <= end
            )
        )
    ).scalar() or 0

    revenue_f = float(revenue or 0.0)
    clicks_i = int(clicks or 0)
    conversions_i = int(conversions or 0)
    impressions_i = int(impressions or 0)

    kpis = {
        "clicks": clicks_i,
        "conversions": conversions_i,
        "revenue": revenue_f,
        "epc": round(_safe_div(revenue_f, clicks_i), 4),
        "ctr": round(_safe_div(clicks_i, impressions_i), 6),
        "cvr": round(_safe_div(conversions_i, clicks_i), 6),
    }

    by_offer_rows = (
        await session.execute(
            select(
                Offer.id,
                Offer.name,
                func.count(func.distinct(ClickEvent.id)).label("clicks"),
                func.count(func.distinct(ConversionEvent.id)).label("conversions"),
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("revenue"),
            )
            .join(AffiliateLink, AffiliateLink.offer_id == Offer.id)
            .outerjoin(ClickEvent, ClickEvent.affiliate_link_id == AffiliateLink.id)
            .outerjoin(ConversionEvent, ConversionEvent.affiliate_link_id == AffiliateLink.id)
            .outerjoin(RevenueEvent, RevenueEvent.offer_id == Offer.id)
            .group_by(Offer.id, Offer.name)
            .order_by(func.coalesce(func.sum(RevenueEvent.amount), 0).desc())
            .limit(12)
        )
    ).all()

    by_account_rows = (
        await session.execute(
            select(
                Account.id,
                Account.username,
                func.count(func.distinct(ClickEvent.id)).label("clicks"),
                func.count(func.distinct(ConversionEvent.id)).label("conversions"),
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("revenue"),
            )
            .join(AffiliateLink, AffiliateLink.account_id == Account.id)
            .outerjoin(ClickEvent, ClickEvent.affiliate_link_id == AffiliateLink.id)
            .outerjoin(ConversionEvent, ConversionEvent.affiliate_link_id == AffiliateLink.id)
            .outerjoin(RevenueEvent, RevenueEvent.account_id == Account.id)
            .group_by(Account.id, Account.username)
            .order_by(func.coalesce(func.sum(RevenueEvent.amount), 0).desc())
            .limit(12)
        )
    ).all()

    by_platform_rows = (
        await session.execute(
            select(
                Platform.id,
                Platform.name,
                func.count(func.distinct(ClickEvent.id)).label("clicks"),
                func.count(func.distinct(ConversionEvent.id)).label("conversions"),
                func.coalesce(func.sum(RevenueEvent.amount), 0).label("revenue"),
            )
            .join(Post, Post.platform_id == Platform.id)
            .join(AffiliateLink, AffiliateLink.post_id == Post.id)
            .outerjoin(ClickEvent, ClickEvent.affiliate_link_id == AffiliateLink.id)
            .outerjoin(ConversionEvent, ConversionEvent.affiliate_link_id == AffiliateLink.id)
            .outerjoin(RevenueEvent, RevenueEvent.post_id == Post.id)
            .group_by(Platform.id, Platform.name)
            .order_by(func.coalesce(func.sum(RevenueEvent.amount), 0).desc())
            .limit(12)
        )
    ).all()

    def map_rows(rows):
        out = []
        for r in rows:
            c = int(r.clicks or 0)
            conv = int(r.conversions or 0)
            rev = float(r.revenue or 0)
            out.append(
                {
                    "id": str(r.id),
                    "label": r.name,
                    "clicks": c,
                    "conversions": conv,
                    "revenue": rev,
                    "epc": round(_safe_div(rev, c), 4),
                    "ctr": 0.0,
                    "cvr": round(_safe_div(conv, c), 6),
                }
            )
        return out

    return {
        "kpis": kpis,
        "by_offer": map_rows(by_offer_rows),
        "by_account": map_rows(by_account_rows),
        "by_platform": map_rows(by_platform_rows),
    }
