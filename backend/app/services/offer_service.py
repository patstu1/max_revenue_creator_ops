import uuid
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.affiliate_link import AffiliateLink
from app.models.click_event import ClickEvent
from app.models.canonical_attribution import CanonicalAttributionEvent
from app.models.landing_page import LandingPage
from app.models.offer import Offer
from app.services.attribution import maybe_shorten_link_with_bitly


def _slugify(value: str) -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in value).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "landing-page"


def _merge_query_params(url: str, params: dict[str, str]) -> str:
    parsed = urlparse(url)
    existing = dict(parse_qsl(parsed.query, keep_blank_values=True))
    existing.update({k: v for k, v in params.items() if v})
    new_query = urlencode(existing)
    return urlunparse(parsed._replace(query=new_query))


async def list_offers(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    search: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[Offer], int]:
    count_stmt = select(func.count(Offer.id))
    data_stmt = select(Offer).order_by(Offer.created_at.desc())

    if search:
        like = f"%{search}%"
        count_stmt = count_stmt.where(Offer.name.ilike(like))
        data_stmt = data_stmt.where(Offer.name.ilike(like))
    if is_active is not None:
        count_stmt = count_stmt.where(Offer.is_active == is_active)
        data_stmt = data_stmt.where(Offer.is_active == is_active)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def create_offer(session: AsyncSession, payload: dict) -> Offer:
    offer = Offer(**payload)
    session.add(offer)
    await session.commit()
    await session.refresh(offer)
    return offer


async def get_offer(session: AsyncSession, offer_id: uuid.UUID) -> Offer | None:
    return (await session.execute(select(Offer).where(Offer.id == offer_id))).scalar_one_or_none()


async def update_offer(session: AsyncSession, offer_id: uuid.UUID, payload: dict) -> Offer | None:
    offer = await get_offer(session, offer_id)
    if offer is None:
        return None
    for key, value in payload.items():
        setattr(offer, key, value)
    await session.commit()
    await session.refresh(offer)
    return offer


async def delete_offer(session: AsyncSession, offer_id: uuid.UUID) -> bool:
    offer = await get_offer(session, offer_id)
    if offer is None:
        return False
    await session.delete(offer)
    await session.commit()
    return True


async def list_landing_pages(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    search: str | None = None,
    is_published: bool | None = None,
) -> tuple[list[LandingPage], int]:
    count_stmt = select(func.count(LandingPage.id))
    data_stmt = select(LandingPage).order_by(LandingPage.created_at.desc())

    if search:
        like = f"%{search}%"
        count_stmt = count_stmt.where(LandingPage.title.ilike(like))
        data_stmt = data_stmt.where(LandingPage.title.ilike(like))
    if is_published is not None:
        count_stmt = count_stmt.where(LandingPage.is_published == is_published)
        data_stmt = data_stmt.where(LandingPage.is_published == is_published)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def ensure_unique_slug(
    session: AsyncSession,
    *,
    title: str,
    requested_slug: str | None = None,
    current_page_id: uuid.UUID | None = None,
) -> str:
    base = _slugify(requested_slug or title)
    slug = base
    idx = 2
    while True:
        stmt = select(LandingPage).where(LandingPage.slug == slug)
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None or (current_page_id is not None and existing.id == current_page_id):
            return slug
        slug = f"{base}-{idx}"
        idx += 1


async def create_landing_page(session: AsyncSession, payload: dict) -> LandingPage:
    slug = await ensure_unique_slug(
        session,
        title=payload.get("title", "landing page"),
        requested_slug=payload.get("slug"),
    )
    payload["slug"] = slug
    page = LandingPage(**payload)
    session.add(page)
    await session.commit()
    await session.refresh(page)
    return page


async def get_landing_page(session: AsyncSession, page_id: uuid.UUID) -> LandingPage | None:
    stmt = select(LandingPage).where(LandingPage.id == page_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_landing_page_by_slug(session: AsyncSession, slug: str) -> LandingPage | None:
    stmt = select(LandingPage).where(LandingPage.slug == slug, LandingPage.is_published == True)  # noqa: E712
    return (await session.execute(stmt)).scalar_one_or_none()


async def update_landing_page(
    session: AsyncSession,
    page_id: uuid.UUID,
    payload: dict,
) -> LandingPage | None:
    page = await get_landing_page(session, page_id)
    if page is None:
        return None
    if "slug" in payload or "title" in payload:
        payload["slug"] = await ensure_unique_slug(
            session,
            title=payload.get("title", page.title),
            requested_slug=payload.get("slug", page.slug),
            current_page_id=page.id,
        )
    for key, value in payload.items():
        setattr(page, key, value)
    await session.commit()
    await session.refresh(page)
    return page


async def delete_landing_page(session: AsyncSession, page_id: uuid.UUID) -> bool:
    page = await get_landing_page(session, page_id)
    if page is None:
        return False
    await session.delete(page)
    await session.commit()
    return True


async def list_affiliate_links(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    offer_id: uuid.UUID | None = None,
) -> tuple[list[AffiliateLink], int]:
    count_stmt = select(func.count(AffiliateLink.id))
    data_stmt = select(AffiliateLink).order_by(AffiliateLink.created_at.desc())
    if offer_id:
        count_stmt = count_stmt.where(AffiliateLink.offer_id == offer_id)
        data_stmt = data_stmt.where(AffiliateLink.offer_id == offer_id)
    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


def _build_affiliate_url(payload: dict) -> str:
    attribution_id = str(uuid.uuid4())
    utm = {
        "utm_source": payload.get("utm_source") or "creator_ops",
        "utm_medium": payload.get("utm_medium") or "social",
        "utm_campaign": payload.get("utm_campaign") or "default_campaign",
        "utm_content": payload.get("utm_content") or "",
        "utm_term": payload.get("utm_term") or "",
        "attr_id": attribution_id,
    }
    return _merge_query_params(payload["url"], utm)


async def create_affiliate_link(session: AsyncSession, payload: dict) -> AffiliateLink:
    payload["url"] = _build_affiliate_url(payload)
    payload["short_url"] = await maybe_shorten_link_with_bitly(session, payload["url"])
    link = AffiliateLink(**payload)
    session.add(link)
    await session.commit()
    await session.refresh(link)
    return link


async def get_affiliate_link(session: AsyncSession, link_id: uuid.UUID) -> AffiliateLink | None:
    stmt = select(AffiliateLink).where(AffiliateLink.id == link_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def update_affiliate_link(
    session: AsyncSession,
    link_id: uuid.UUID,
    payload: dict,
) -> AffiliateLink | None:
    link = await get_affiliate_link(session, link_id)
    if link is None:
        return None
    for key, value in payload.items():
        setattr(link, key, value)
    await session.commit()
    await session.refresh(link)
    return link


async def delete_affiliate_link(session: AsyncSession, link_id: uuid.UUID) -> bool:
    link = await get_affiliate_link(session, link_id)
    if link is None:
        return False
    await session.delete(link)
    await session.commit()
    return True


async def track_affiliate_click(
    session: AsyncSession,
    *,
    link: AffiliateLink,
    ip_address: str | None,
    user_agent: str | None,
    referer: str | None,
) -> ClickEvent:
    link.click_count += 1
    click = ClickEvent(
        affiliate_link_id=link.id,
        post_id=link.post_id,
        ip_address=ip_address,
        user_agent=user_agent,
        referer=referer,
        country=None,
        device_type=None,
    )
    session.add(click)
    await session.flush()
    idempotency_key = f"legacy_click:{click.id}"
    existing = (
        await session.execute(
            select(CanonicalAttributionEvent).where(
                CanonicalAttributionEvent.idempotency_key == idempotency_key
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        session.add(
            CanonicalAttributionEvent(
                id=uuid.uuid4(),
                event_type="legacy_affiliate_click",
                source_system="legacy_affiliate_redirect",
                source_event_id=str(click.id),
                idempotency_key=idempotency_key,
                offer_id=link.offer_id,
                channel_account_id=link.account_id,
                landing_page_id=link.landing_page_id,
                payload={
                    "affiliate_link_id": str(link.id),
                    "legacy_post_id": str(link.post_id) if link.post_id else None,
                    "ip_address": ip_address,
                    "user_agent": user_agent,
                    "referer": referer,
                },
            )
        )
    await session.commit()
    await session.refresh(click)
    return click
