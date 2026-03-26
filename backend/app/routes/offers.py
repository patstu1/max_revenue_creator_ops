import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.affiliate import (
    AffiliateLinkCreate,
    AffiliateLinkListResponse,
    AffiliateLinkResponse,
    AffiliateLinkUpdate,
)
from app.schemas.landing_page import (
    LandingPageCreate,
    LandingPageListResponse,
    LandingPageResponse,
    LandingPageUpdate,
)
from app.schemas.offer import OfferCreate, OfferListResponse, OfferResponse, OfferUpdate
from app.services.audit_service import write_audit_log
from app.services.offer_service import (
    create_affiliate_link,
    create_landing_page,
    create_offer,
    delete_affiliate_link,
    delete_landing_page,
    delete_offer,
    get_affiliate_link,
    get_landing_page,
    get_landing_page_by_slug,
    get_offer,
    list_affiliate_links,
    list_landing_pages,
    list_offers,
    track_affiliate_click,
    update_affiliate_link,
    update_landing_page,
    update_offer,
)

router = APIRouter(tags=["offers"])


@router.get("/offers", response_model=OfferListResponse)
async def get_offers(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    search: str | None = Query(None),
    is_active: bool | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_offers(
        session,
        page=page,
        per_page=per_page,
        search=search,
        is_active=is_active,
    )
    return OfferListResponse(
        items=[OfferResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/offers", response_model=OfferResponse, status_code=201)
async def post_offer(
    body: OfferCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    offer = await create_offer(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="offer_create",
        resource_type="offer",
        resource_id=str(offer.id),
        user_id=current_user.id,
        details={"name": offer.name, "offer_type": str(offer.offer_type)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return OfferResponse.model_validate(offer)


@router.get("/offers/{offer_id}", response_model=OfferResponse)
async def get_offer_by_id(
    offer_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    offer = await get_offer(session, offer_id)
    if offer is None:
        raise HTTPException(status_code=404, detail="Offer not found")
    return OfferResponse.model_validate(offer)


@router.put("/offers/{offer_id}", response_model=OfferResponse)
async def put_offer(
    offer_id: uuid.UUID,
    body: OfferUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    offer = await update_offer(session, offer_id, body.model_dump(exclude_unset=True))
    if offer is None:
        raise HTTPException(status_code=404, detail="Offer not found")
    await write_audit_log(
        session=session,
        action="offer_update",
        resource_type="offer",
        resource_id=str(offer.id),
        user_id=current_user.id,
        details={"updated_fields": list(body.model_dump(exclude_unset=True).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return OfferResponse.model_validate(offer)


@router.delete("/offers/{offer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_offer(
    offer_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_offer(session, offer_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Offer not found")
    await write_audit_log(
        session=session,
        action="offer_delete",
        resource_type="offer",
        resource_id=str(offer_id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/landing-pages", response_model=LandingPageListResponse)
async def get_pages(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    search: str | None = Query(None),
    is_published: bool | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_landing_pages(
        session,
        page=page,
        per_page=per_page,
        search=search,
        is_published=is_published,
    )
    return LandingPageListResponse(
        items=[LandingPageResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/landing-pages", response_model=LandingPageResponse, status_code=201)
async def post_page(
    body: LandingPageCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    page = await create_landing_page(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="landing_page_create",
        resource_type="landing_page",
        resource_id=str(page.id),
        user_id=current_user.id,
        details={"slug": page.slug, "title": page.title},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return LandingPageResponse.model_validate(page)


@router.get("/landing-pages/{page_id}", response_model=LandingPageResponse)
async def get_page_by_id(
    page_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    page = await get_landing_page(session, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Landing page not found")
    return LandingPageResponse.model_validate(page)


@router.put("/landing-pages/{page_id}", response_model=LandingPageResponse)
async def put_page(
    page_id: uuid.UUID,
    body: LandingPageUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    page = await update_landing_page(session, page_id, body.model_dump(exclude_unset=True))
    if page is None:
        raise HTTPException(status_code=404, detail="Landing page not found")
    await write_audit_log(
        session=session,
        action="landing_page_update",
        resource_type="landing_page",
        resource_id=str(page.id),
        user_id=current_user.id,
        details={"updated_fields": list(body.model_dump(exclude_unset=True).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return LandingPageResponse.model_validate(page)


@router.delete("/landing-pages/{page_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_page(
    page_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_landing_page(session, page_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Landing page not found")
    await write_audit_log(
        session=session,
        action="landing_page_delete",
        resource_type="landing_page",
        resource_id=str(page_id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/affiliate-links", response_model=AffiliateLinkListResponse)
async def get_links(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    offer_id: uuid.UUID | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await list_affiliate_links(
        session,
        page=page,
        per_page=per_page,
        offer_id=offer_id,
    )
    return AffiliateLinkListResponse(
        items=[AffiliateLinkResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/affiliate-links", response_model=AffiliateLinkResponse, status_code=201)
async def post_link(
    body: AffiliateLinkCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    link = await create_affiliate_link(session, body.model_dump())
    await write_audit_log(
        session=session,
        action="affiliate_link_create",
        resource_type="affiliate_link",
        resource_id=str(link.id),
        user_id=current_user.id,
        details={"offer_id": str(link.offer_id)},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AffiliateLinkResponse.model_validate(link)


@router.get("/affiliate-links/{link_id}", response_model=AffiliateLinkResponse)
async def get_link_by_id(
    link_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    link = await get_affiliate_link(session, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="Affiliate link not found")
    return AffiliateLinkResponse.model_validate(link)


@router.put("/affiliate-links/{link_id}", response_model=AffiliateLinkResponse)
async def put_link(
    link_id: uuid.UUID,
    body: AffiliateLinkUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    link = await update_affiliate_link(session, link_id, body.model_dump(exclude_unset=True))
    if link is None:
        raise HTTPException(status_code=404, detail="Affiliate link not found")
    await write_audit_log(
        session=session,
        action="affiliate_link_update",
        resource_type="affiliate_link",
        resource_id=str(link.id),
        user_id=current_user.id,
        details={"updated_fields": list(body.model_dump(exclude_unset=True).keys())},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return AffiliateLinkResponse.model_validate(link)


@router.delete("/affiliate-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_link(
    link_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await delete_affiliate_link(session, link_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Affiliate link not found")
    await write_audit_log(
        session=session,
        action="affiliate_link_delete",
        resource_type="affiliate_link",
        resource_id=str(link_id),
        user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/public/landing-pages/{slug}", response_model=LandingPageResponse)
async def public_landing_page(
    slug: str,
    session: AsyncSession = Depends(get_db),
):
    page = await get_landing_page_by_slug(session, slug)
    if page is None:
        raise HTTPException(status_code=404, detail="Published landing page not found")
    return LandingPageResponse.model_validate(page)


@router.get("/public/affiliate/{link_id}/click")
async def public_affiliate_click(
    link_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    link = await get_affiliate_link(session, link_id)
    if link is None or not link.is_active:
        raise HTTPException(status_code=404, detail="Affiliate link unavailable")
    await track_affiliate_click(
        session,
        link=link,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        referer=request.headers.get("referer"),
    )
    return RedirectResponse(url=link.url, status_code=302)
