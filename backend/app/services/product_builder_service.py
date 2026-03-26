"""Product CRUD, publish, assets, Stripe sync."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product_engine import Product, ProductAsset, ProductVersion
from app.services.stripe_product_service import create_stripe_product_and_price

logger = structlog.get_logger()


async def publish_product(
    session: AsyncSession,
    product_id: uuid.UUID,
    *,
    sync_stripe: bool = True,
) -> Product:
    p = await session.get(Product, product_id)
    if not p:
        raise ValueError("product_not_found")
    if float(p.quality_score or 0) < float(p.quality_threshold or 0):
        raise ValueError("quality_below_threshold")

    p.status = "published"
    if sync_stripe:
        r = await asyncio.to_thread(
            create_stripe_product_and_price,
            name=p.name,
            description=p.description,
            unit_amount_cents=p.suggested_price_cents,
            currency=p.currency.lower(),
            metadata={"product_id": str(p.id)},
        )
        if not r.get("skipped"):
            p.stripe_product_id = r.get("stripe_product_id")
            p.stripe_default_price_id = r.get("stripe_price_id")

    vers = (
        await session.execute(
            select(ProductVersion)
            .where(ProductVersion.product_id == p.id)
            .order_by(ProductVersion.version_number.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if vers:
        vers.published_at = datetime.now(timezone.utc)
        vers.status = "published"

    await session.flush()
    logger.info("product_published", product_id=str(p.id))
    return p


async def add_asset(
    session: AsyncSession,
    *,
    product_id: uuid.UUID,
    asset_kind: str,
    storage_uri: str,
    version_id: uuid.UUID | None = None,
    file_name: str | None = None,
    byte_size: int | None = None,
    meta: dict | None = None,
) -> ProductAsset:
    a = ProductAsset(
        id=uuid.uuid4(),
        product_id=product_id,
        version_id=version_id,
        asset_kind=asset_kind,
        storage_uri=storage_uri,
        file_name=file_name,
        byte_size=byte_size,
        meta=meta,
    )
    session.add(a)
    await session.flush()
    return a
