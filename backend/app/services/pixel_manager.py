import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import PixelProvider
from app.models.tracking_pixel import LandingPagePixel, TrackingPixel

logger = structlog.get_logger()

PIXEL_SNIPPETS = {
    PixelProvider.META.value: """
<!-- Meta Pixel Code -->
<script>
!function(f,b,e,v,n,t,s){{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)}};if(!f._fbq)f._fbq=n;
n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}}(window,
document,'script','https://connect.facebook.net/en_US/fbevents.js');
fbq('init', '{pixel_id}');
fbq('track', 'PageView');
</script>
<noscript><img height="1" width="1" style="display:none"
src="https://www.facebook.com/tr?id={pixel_id}&ev=PageView&noscript=1"/></noscript>
""",
    PixelProvider.TIKTOK.value: """
<!-- TikTok Pixel Code -->
<script>
!function(w,d,t){{w.TiktokAnalyticsObject=t;var ttq=w[t]=w[t]||[];ttq.methods=
["page","track","identify","instances","debug","on","off","once","ready","alias",
"group","enableCookie","disableCookie"],ttq.setAndDefer=function(t,e){{t[e]=
function(){{t.push([e].concat(Array.prototype.slice.call(arguments,0)))}}}}; for(var i=0;
i<ttq.methods.length;i++)ttq.setAndDefer(ttq,ttq.methods[i]);ttq.instance=function(t){{
for(var e=ttq._i[t]||[],n=0;n<ttq.methods.length;n++)ttq.setAndDefer(e,ttq.methods[n]);
return e}};ttq.load=function(e,n){{var i="https://analytics.tiktok.com/i18n/pixel/events.js";
ttq._i=ttq._i||{{}};ttq._i[e]=[];ttq._i[e]._u=i;ttq._t=ttq._t||{{}};ttq._t[e]=+new Date;
ttq._o=ttq._o||{{}};ttq._o[e]=n||{{}};var o=document.createElement("script");o.type=
"text/javascript";o.async=!0;o.src=i+"?sdkid="+e+"&lib="+t;var a=
document.getElementsByTagName("script")[0];a.parentNode.insertBefore(o,a)}};
ttq.load('{pixel_id}');ttq.page();}}(window,document,'ttq');
</script>
""",
    PixelProvider.GOOGLE.value: """
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id={pixel_id}"></script>
<script>
window.dataLayer = window.dataLayer || [];
function gtag(){{dataLayer.push(arguments);}}
gtag('js', new Date());
gtag('config', '{pixel_id}');
</script>
""",
    PixelProvider.TWITTER.value: """
<!-- Twitter Pixel Code -->
<script>
!function(e,t,n,s,u,a){{e.twq||(s=e.twq=function(){{s.exe?s.exe.apply(s,arguments):
s.queue.push(arguments);}},s.version='1.1',s.queue=[],u=t.createElement(n),u.async=!0,
u.src='https://static.ads-twitter.com/uwt.js',a=t.getElementsByTagName(n)[0],
a.parentNode.insertBefore(u,a))}}(window,document,'script');
twq('config','{pixel_id}');
</script>
""",
}


async def create_pixel(
    session: AsyncSession,
    *,
    name: str,
    provider: str,
    pixel_id: str,
    access_token: str | None = None,
    inject_on_all_pages: bool = False,
    niche_ids: list[str] | None = None,
    event_config: dict | None = None,
    config: dict | None = None,
) -> TrackingPixel:
    pixel = TrackingPixel(
        id=uuid.uuid4(),
        name=name,
        provider=provider,
        pixel_id=pixel_id,
        access_token=access_token,
        is_active=True,
        inject_on_all_pages=inject_on_all_pages,
        niche_ids=niche_ids or [],
        event_config=event_config or {},
        config=config or {},
    )
    session.add(pixel)
    await session.commit()
    await session.refresh(pixel)
    return pixel


async def update_pixel(
    session: AsyncSession,
    pixel_uuid: uuid.UUID,
    **kwargs,
) -> TrackingPixel | None:
    stmt = select(TrackingPixel).where(TrackingPixel.id == pixel_uuid)
    result = await session.execute(stmt)
    pixel = result.scalar_one_or_none()
    if pixel is None:
        return None

    for key, value in kwargs.items():
        if value is not None and hasattr(pixel, key):
            setattr(pixel, key, value)

    await session.commit()
    await session.refresh(pixel)
    return pixel


async def list_pixels(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[TrackingPixel], int]:
    count_stmt = select(func.count(TrackingPixel.id))
    total = (await session.execute(count_stmt)).scalar() or 0

    data_stmt = (
        select(TrackingPixel)
        .order_by(desc(TrackingPixel.created_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def assign_pixel_to_landing_page(
    session: AsyncSession,
    landing_page_id: uuid.UUID,
    pixel_uuid: uuid.UUID,
    events: list[str] | None = None,
) -> LandingPagePixel:
    existing = await session.execute(
        select(LandingPagePixel).where(
            LandingPagePixel.landing_page_id == landing_page_id,
            LandingPagePixel.pixel_id == pixel_uuid,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise ValueError("Pixel already assigned to this landing page")

    assignment = LandingPagePixel(
        id=uuid.uuid4(),
        landing_page_id=landing_page_id,
        pixel_id=pixel_uuid,
        is_active=True,
        events=events or ["PageView", "Lead", "Purchase"],
    )
    session.add(assignment)
    await session.commit()
    await session.refresh(assignment)
    return assignment


async def auto_assign_pixels_to_page(
    session: AsyncSession, landing_page_id: uuid.UUID, niche_id: uuid.UUID | None = None
) -> list[LandingPagePixel]:
    stmt = select(TrackingPixel).where(TrackingPixel.is_active == True)
    result = await session.execute(stmt)
    pixels = result.scalars().all()

    assignments = []
    for pixel in pixels:
        should_assign = pixel.inject_on_all_pages
        if not should_assign and niche_id and str(niche_id) in pixel.niche_ids:
            should_assign = True

        if not should_assign:
            continue

        existing = await session.execute(
            select(LandingPagePixel).where(
                LandingPagePixel.landing_page_id == landing_page_id,
                LandingPagePixel.pixel_id == pixel.id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            continue

        assignment = LandingPagePixel(
            id=uuid.uuid4(),
            landing_page_id=landing_page_id,
            pixel_id=pixel.id,
            is_active=True,
            events=["PageView", "Lead", "Purchase"],
        )
        session.add(assignment)
        assignments.append(assignment)

    if assignments:
        await session.commit()
        for a in assignments:
            await session.refresh(a)

    return assignments


async def get_pixel_html_for_landing_page(
    session: AsyncSession, landing_page_id: uuid.UUID
) -> str:
    stmt = (
        select(LandingPagePixel)
        .where(LandingPagePixel.landing_page_id == landing_page_id)
        .where(LandingPagePixel.is_active == True)
    )
    result = await session.execute(stmt)
    assignments = result.scalars().all()

    if not assignments:
        return ""

    pixel_ids = [a.pixel_id for a in assignments]
    pixels_stmt = select(TrackingPixel).where(
        TrackingPixel.id.in_(pixel_ids),
        TrackingPixel.is_active == True,
    )
    pixels = (await session.execute(pixels_stmt)).scalars().all()

    html_parts = []
    for pixel in pixels:
        snippet_template = PIXEL_SNIPPETS.get(pixel.provider)
        if snippet_template:
            html_parts.append(snippet_template.format(pixel_id=pixel.pixel_id))
        elif pixel.provider == PixelProvider.CUSTOM.value:
            custom_snippet = pixel.config.get("snippet", "")
            if custom_snippet:
                html_parts.append(custom_snippet)

    return "\n".join(html_parts)


async def get_pixel_summary(session: AsyncSession) -> dict:
    total = (await session.execute(select(func.count(TrackingPixel.id)))).scalar() or 0
    active = (
        await session.execute(
            select(func.count(TrackingPixel.id)).where(TrackingPixel.is_active == True)
        )
    ).scalar() or 0
    assignments = (
        await session.execute(select(func.count(LandingPagePixel.id)))
    ).scalar() or 0

    return {
        "total_pixels": total,
        "active_pixels": active,
        "page_assignments": assignments,
    }
