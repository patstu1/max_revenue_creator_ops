"""Product engine: detection, AI generation, publishing, bundles, upsells, capital allocation."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.product_engine import Bundle, BundleProduct, CapitalAllocation, Product
from app.models.user import User
from app.schemas.product_engine import (
    AllocationRun,
    AssetCreate,
    BundleCreate,
    DetectCreate,
    GenerateBody,
    MetricIngest,
    ProductCreate,
    ProductUpdate,
    UpsellAttach,
)
from app.services import audit_service
from app.services.capital_allocation_service import run_allocation_pass
from app.services.product_builder_service import add_asset, publish_product
from app.services.product_detection_service import create_product_from_signal, detect_winning_signals
from app.services.product_generation_service import generate_product_content
from app.services.product_metrics_service import get_product_performance, record_metric_snapshot
from app.services.upsell_engine_service import attach_product_to_funnel, list_upsells_for_funnel

router = APIRouter(prefix="/product-engine", tags=["product-engine"])


@router.get("/detect")
async def get_detection(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    signals = await detect_winning_signals(session)
    return {"signals": signals}


@router.post("/detect/create", status_code=status.HTTP_201_CREATED)
async def post_detect_create(
    body: DetectCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    p = await create_product_from_signal(
        session,
        funnel_id=body.funnel_id,
        product_type=body.product_type,
        name=body.name,
        slug=body.slug,
        niche_id=body.niche_id,
    )
    await audit_service.write_audit_log(
        session,
        action="product_from_signal",
        resource_type="product",
        resource_id=str(p.id),
        user_id=current_user.id,
        details={"slug": body.slug},
    )
    await session.commit()
    await session.refresh(p)
    return {"id": str(p.id), "slug": p.slug}


@router.post("/products", status_code=status.HTTP_201_CREATED)
async def create_product(
    body: ProductCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    p = Product(
        id=uuid.uuid4(),
        slug=body.slug,
        name=body.name,
        description=body.description,
        product_type=body.product_type,
        niche_id=body.niche_id,
        source_funnel_id=body.source_funnel_id,
        suggested_price_cents=body.suggested_price_cents,
        currency=body.currency,
        quality_threshold=body.quality_threshold,
        status="draft",
    )
    session.add(p)
    await session.flush()
    await audit_service.write_audit_log(
        session,
        action="product_create",
        resource_type="product",
        resource_id=str(p.id),
        user_id=current_user.id,
        details={"name": body.name},
    )
    await session.commit()
    await session.refresh(p)
    return {"id": str(p.id)}


@router.get("/products")
async def list_products(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    q = await session.execute(select(Product).order_by(desc(Product.updated_at)).limit(200))
    rows = q.scalars().all()
    return [
        {
            "id": str(x.id),
            "slug": x.slug,
            "name": x.name,
            "product_type": x.product_type,
            "status": x.status,
            "quality_score": float(x.quality_score or 0),
            "suggested_price_cents": x.suggested_price_cents,
        }
        for x in rows
    ]


@router.get("/products/{product_id}")
async def get_product(
    product_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    p = await session.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Not found")
    return {
        "id": str(p.id),
        "slug": p.slug,
        "name": p.name,
        "description": p.description,
        "product_type": p.product_type,
        "status": p.status,
        "niche_id": str(p.niche_id) if p.niche_id else None,
        "source_funnel_id": str(p.source_funnel_id) if p.source_funnel_id else None,
        "source_signal": p.source_signal,
        "suggested_price_cents": p.suggested_price_cents,
        "currency": p.currency,
        "quality_score": float(p.quality_score or 0),
        "quality_threshold": float(p.quality_threshold or 0),
        "stripe_product_id": p.stripe_product_id,
        "stripe_default_price_id": p.stripe_default_price_id,
        "extra_data": p.extra_data,
    }


@router.patch("/products/{product_id}")
async def patch_product(
    product_id: uuid.UUID,
    body: ProductUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    p = await session.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Not found")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(p, k, v)
    await session.commit()
    await session.refresh(p)
    return {"id": str(p.id)}


@router.post("/products/{product_id}/generate")
async def post_generate(
    product_id: uuid.UUID,
    body: GenerateBody,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    p = await session.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Not found")
    try:
        pv, raw = await generate_product_content(session, product=p, brief=body.brief)
        await audit_service.write_audit_log(
            session,
            action="product_generate",
            resource_type="product",
            resource_id=str(p.id),
            user_id=current_user.id,
            details={"version_id": str(pv.id)},
        )
        await session.commit()
        await session.refresh(pv)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"version_id": str(pv.id), "ai": raw}


@router.post("/products/{product_id}/publish")
async def post_publish(
    product_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    try:
        p = await publish_product(session, product_id)
        await audit_service.write_audit_log(
            session,
            action="product_publish",
            resource_type="product",
            resource_id=str(p.id),
            user_id=current_user.id,
            details={},
        )
        await session.commit()
        await session.refresh(p)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"id": str(p.id), "status": p.status, "stripe_product_id": p.stripe_product_id}


@router.post("/products/{product_id}/assets", status_code=status.HTTP_201_CREATED)
async def post_asset(
    product_id: uuid.UUID,
    body: AssetCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    a = await add_asset(
        session,
        product_id=product_id,
        asset_kind=body.asset_kind,
        storage_uri=body.storage_uri,
        version_id=body.version_id,
        file_name=body.file_name,
        byte_size=body.byte_size,
        meta=body.meta,
    )
    await session.commit()
    return {"id": str(a.id)}


@router.get("/products/{product_id}/performance")
async def get_performance(
    product_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await get_product_performance(session, product_id)


@router.post("/products/{product_id}/metrics")
async def post_metrics(
    product_id: uuid.UUID,
    body: MetricIngest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    ps = date.fromisoformat(body.period_start)
    pe = date.fromisoformat(body.period_end)
    m = await record_metric_snapshot(
        session,
        product_id=product_id,
        period_start=ps,
        period_end=pe,
        conversions=body.conversions,
        revenue_cents=body.revenue_cents,
        refunds_cents=body.refunds_cents,
        views=body.views,
        engagement_score=body.engagement_score,
    )
    await session.commit()
    return {"id": str(m.id)}


@router.post("/bundles", status_code=status.HTTP_201_CREATED)
async def create_bundle(
    body: BundleCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    from decimal import Decimal

    b = Bundle(
        id=uuid.uuid4(),
        slug=body.slug,
        name=body.name,
        description=body.description,
        bundle_price_cents=body.bundle_price_cents,
        currency=body.currency,
        discount_pct=Decimal(str(body.discount_pct)) if body.discount_pct is not None else None,
    )
    session.add(b)
    await session.flush()
    for i, pid in enumerate(body.product_ids):
        session.add(
            BundleProduct(
                id=uuid.uuid4(),
                bundle_id=b.id,
                product_id=pid,
                quantity=1,
                sort_order=i,
            )
        )
    await session.commit()
    await session.refresh(b)
    return {"id": str(b.id)}


@router.post("/upsells/attach", status_code=status.HTTP_201_CREATED)
async def post_upsell_attach(
    body: UpsellAttach,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    u = await attach_product_to_funnel(
        session,
        funnel_id=body.funnel_id,
        target_product_id=body.target_product_id,
        upsell_kind=body.upsell_kind,
        source_product_id=body.source_product_id,
        order_bump=body.order_bump,
        priority=body.priority,
        conditions=body.conditions,
    )
    await session.commit()
    return {"id": str(u.id)}


@router.get("/funnels/{funnel_id}/upsells")
async def get_funnel_upsells(
    funnel_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    rows = await list_upsells_for_funnel(session, funnel_id)
    return [
        {
            "id": str(u.id),
            "target_product_id": str(u.target_product_id),
            "upsell_kind": u.upsell_kind,
            "order_bump": u.order_bump,
            "priority": u.priority,
        }
        for u in rows
    ]


@router.post("/capital-allocation/run")
async def post_capital_allocation(
    body: AllocationRun,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    rows = await run_allocation_pass(
        session,
        period_month=body.period_month,
        total_budget_cents=body.total_budget_cents,
    )
    await session.commit()
    return {"created": len(rows), "ids": [str(r.id) for r in rows]}


@router.get("/capital-allocation")
async def list_capital_allocations(
    period_month: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "analyst")),
):
    stmt = select(CapitalAllocation).order_by(desc(CapitalAllocation.created_at)).limit(200)
    if period_month:
        stmt = stmt.where(CapitalAllocation.period_month == period_month)
    q = await session.execute(stmt)
    rows = q.scalars().all()
    return [
        {
            "id": str(r.id),
            "product_id": str(r.product_id),
            "period_month": r.period_month,
            "recommended_spend_cents": r.recommended_spend_cents,
            "status": r.status,
            "expected_roi": float(r.expected_roi) if r.expected_roi is not None else None,
        }
        for r in rows
    ]
