import uuid
from datetime import datetime, timezone
from decimal import Decimal

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.affiliate_link import AffiliateLink
from app.models.canonical_attribution import CanonicalAttributionEvent
from app.models.click_event import ClickEvent
from app.models.revenue_loop import ContentItem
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
    if settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        raise RuntimeError(
            "Legacy attribution writes are disabled. Use canonical automation/webhook ingestion endpoints."
        )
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
    if settings.CANONICAL_ATTRIBUTION_DISABLE_LEGACY_WRITES:
        raise RuntimeError(
            "Legacy attribution writes are disabled. Use canonical automation/webhook ingestion endpoints."
        )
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


def _canonical_revenue_usd(payload: dict | None) -> float:
    p = payload or {}
    if "amount_cents" in p and p.get("amount_cents") is not None:
        return float(int(p["amount_cents"])) / 100.0
    amt = p.get("amount")
    if amt is None:
        return 0.0
    try:
        return float(Decimal(str(amt)))
    except Exception:
        return 0.0


async def _attribution_dashboard_canonical(session: AsyncSession, start: datetime, end: datetime) -> dict:
    rows = (
        await session.execute(
            select(CanonicalAttributionEvent).where(
                CanonicalAttributionEvent.occurred_at >= start,
                CanonicalAttributionEvent.occurred_at <= end,
                CanonicalAttributionEvent.event_type.in_(
                    (
                        "redirect_clicked",
                        "legacy_affiliate_click",
                        "conversion_recorded",
                        "legacy_conversion_recorded",
                        "revenue_recorded",
                        "legacy_revenue_recorded",
                    )
                ),
            )
        )
    ).scalars().all()

    clicks = 0
    conversions = 0
    revenue = 0.0
    by_offer: dict[str, dict] = {}
    by_account: dict[str, dict] = {}
    by_platform: dict[str, dict] = {}
    offer_ids: set[uuid.UUID] = set()
    account_ids: set[uuid.UUID] = set()
    content_ids: set[uuid.UUID] = set()

    for ev in rows:
        if ev.offer_id:
            offer_ids.add(ev.offer_id)
        if ev.channel_account_id:
            account_ids.add(ev.channel_account_id)
        if ev.content_id:
            content_ids.add(ev.content_id)

    offer_names = {}
    if offer_ids:
        offer_names = {
            x.id: x.name
            for x in (
                await session.execute(select(Offer).where(Offer.id.in_(offer_ids)))
            ).scalars()
        }
    account_names = {}
    if account_ids:
        account_names = {
            x.id: x.username
            for x in (
                await session.execute(select(Account).where(Account.id.in_(account_ids)))
            ).scalars()
        }
    content_platform = {}
    if content_ids:
        content_platform = {
            x.id: x.platform
            for x in (
                await session.execute(select(ContentItem).where(ContentItem.id.in_(content_ids)))
            ).scalars()
        }

    for ev in rows:
        et = ev.event_type
        if et in {"redirect_clicked", "legacy_affiliate_click"}:
            clicks += 1
        elif et in {"conversion_recorded", "legacy_conversion_recorded"}:
            conversions += 1
        elif et in {"revenue_recorded", "legacy_revenue_recorded"}:
            revenue += _canonical_revenue_usd(ev.payload)
        else:
            continue

        offer_key = str(ev.offer_id) if ev.offer_id else "unknown"
        offer_label = offer_names.get(ev.offer_id, "unknown")
        offer_cell = by_offer.setdefault(
            offer_key, {"id": offer_key, "label": offer_label, "clicks": 0, "conversions": 0, "revenue": 0.0}
        )
        account_key = str(ev.channel_account_id) if ev.channel_account_id else "unknown"
        account_label = account_names.get(ev.channel_account_id, "unknown")
        account_cell = by_account.setdefault(
            account_key,
            {"id": account_key, "label": account_label, "clicks": 0, "conversions": 0, "revenue": 0.0},
        )
        platform_label = "unknown"
        if ev.content_id:
            platform_label = content_platform.get(ev.content_id, "unknown")
        platform_cell = by_platform.setdefault(
            platform_label,
            {"id": platform_label, "label": platform_label, "clicks": 0, "conversions": 0, "revenue": 0.0},
        )

        if et in {"redirect_clicked", "legacy_affiliate_click"}:
            offer_cell["clicks"] += 1
            account_cell["clicks"] += 1
            platform_cell["clicks"] += 1
        elif et in {"conversion_recorded", "legacy_conversion_recorded"}:
            offer_cell["conversions"] += 1
            account_cell["conversions"] += 1
            platform_cell["conversions"] += 1
        else:
            amt = _canonical_revenue_usd(ev.payload)
            offer_cell["revenue"] += amt
            account_cell["revenue"] += amt
            platform_cell["revenue"] += amt

    def _rows(d: dict[str, dict]) -> list[dict]:
        out = []
        for v in d.values():
            c = int(v["clicks"])
            conv = int(v["conversions"])
            rev = float(v["revenue"])
            out.append(
                {
                    "id": v["id"],
                    "label": v["label"],
                    "clicks": c,
                    "conversions": conv,
                    "revenue": rev,
                    "epc": round(_safe_div(rev, c), 4),
                    "ctr": 0.0,
                    "cvr": round(_safe_div(conv, c), 6),
                }
            )
        out.sort(key=lambda x: x["revenue"], reverse=True)
        return out[:12]

    kpis = {
        "clicks": int(clicks),
        "conversions": int(conversions),
        "revenue": float(revenue),
        "epc": round(_safe_div(float(revenue), int(clicks)), 4),
        "ctr": 0.0,
        "cvr": round(_safe_div(int(conversions), int(clicks)), 6),
    }
    return {
        "kpis": kpis,
        "by_offer": _rows(by_offer),
        "by_account": _rows(by_account),
        "by_platform": _rows(by_platform),
    }


async def attribution_dashboard(session: AsyncSession, start: datetime, end: datetime) -> dict:
    if settings.CANONICAL_ATTRIBUTION_READS_ENABLED:
        return await _attribution_dashboard_canonical(session, start, end)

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
