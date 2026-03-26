import math
import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import SplitTestStatus, SplitTestVariantStatus
from app.models.split_test import SplitTest, SplitTestVariant

logger = structlog.get_logger()


async def create_split_test(
    session: AsyncSession,
    *,
    name: str,
    entity_type: str,
    niche_id: uuid.UUID | None,
    platform_id: uuid.UUID | None,
    content_package_id: uuid.UUID | None,
    min_sample_size: int,
    confidence_threshold: float,
    winning_metric: str,
    variants_data: list[dict],
    config: dict,
    created_by_id: uuid.UUID | None,
) -> SplitTest:
    test = SplitTest(
        id=uuid.uuid4(),
        name=name,
        entity_type=entity_type,
        status=SplitTestStatus.DRAFT.value,
        niche_id=niche_id,
        platform_id=platform_id,
        content_package_id=content_package_id,
        min_sample_size=min_sample_size,
        confidence_threshold=confidence_threshold,
        winning_metric=winning_metric,
        config=config,
        created_by_id=created_by_id,
    )
    session.add(test)
    await session.flush()

    for vd in variants_data:
        variant = SplitTestVariant(
            id=uuid.uuid4(),
            split_test_id=test.id,
            label=vd["label"],
            variant_data=vd.get("variant_data", {}),
            status=SplitTestVariantStatus.ACTIVE.value,
            is_control=vd.get("is_control", False),
        )
        session.add(variant)

    await session.commit()
    await session.refresh(test)

    result = await session.execute(
        select(SplitTest)
        .where(SplitTest.id == test.id)
        .options(selectinload(SplitTest.variants))
    )
    return result.scalar_one()


async def start_split_test(session: AsyncSession, test_id: uuid.UUID) -> SplitTest:
    test = await _get_test_with_variants(session, test_id)
    if test is None:
        raise ValueError("Split test not found")
    if test.status != SplitTestStatus.DRAFT.value:
        raise ValueError(f"Cannot start test in {test.status} status")

    test.status = SplitTestStatus.RUNNING.value
    test.started_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(test)
    logger.info("split_test_started", test_id=str(test_id))
    return test


async def update_variant_metrics(
    session: AsyncSession,
    variant_id: uuid.UUID,
    impressions: int | None = None,
    clicks: int | None = None,
    conversions: int | None = None,
    revenue: float | None = None,
) -> SplitTestVariant:
    stmt = select(SplitTestVariant).where(SplitTestVariant.id == variant_id)
    result = await session.execute(stmt)
    variant = result.scalar_one_or_none()
    if variant is None:
        raise ValueError("Variant not found")

    if impressions is not None:
        variant.impressions = impressions
    if clicks is not None:
        variant.clicks = clicks
    if conversions is not None:
        variant.conversions = conversions
    if revenue is not None:
        variant.revenue = revenue

    variant.ctr = (variant.clicks / max(1, variant.impressions)) * 100
    variant.cvr = (variant.conversions / max(1, variant.clicks)) * 100
    variant.epc = variant.revenue / max(1, variant.clicks)

    await session.commit()
    await session.refresh(variant)
    return variant


async def evaluate_split_test(session: AsyncSession, test_id: uuid.UUID) -> SplitTest:
    test = await _get_test_with_variants(session, test_id)
    if test is None:
        raise ValueError("Split test not found")
    if test.status != SplitTestStatus.RUNNING.value:
        raise ValueError(f"Cannot evaluate test in {test.status} status")

    active_variants = [
        v for v in test.variants if v.status == SplitTestVariantStatus.ACTIVE.value
    ]
    if len(active_variants) < 2:
        raise ValueError("Need at least 2 active variants to evaluate")

    all_have_min_sample = all(
        v.impressions >= test.min_sample_size for v in active_variants
    )
    if not all_have_min_sample:
        logger.info(
            "split_test_insufficient_data",
            test_id=str(test_id),
            variants=[
                {"id": str(v.id), "impressions": v.impressions}
                for v in active_variants
            ],
        )
        return test

    metric_key = test.winning_metric
    metric_map = {
        "click_count": lambda v: v.ctr,
        "ctr": lambda v: v.ctr,
        "cvr": lambda v: v.cvr,
        "epc": lambda v: v.epc,
        "revenue": lambda v: v.revenue,
        "engagement": lambda v: v.ctr,
    }
    get_metric = metric_map.get(metric_key, lambda v: v.ctr)

    scored = [(v, get_metric(v)) for v in active_variants]
    scored.sort(key=lambda x: x[1], reverse=True)

    best_variant, best_score = scored[0]
    runner_up, runner_score = scored[1]

    significant = _z_test_significance(
        best_variant.impressions,
        best_variant.clicks,
        runner_up.impressions,
        runner_up.clicks,
        test.confidence_threshold,
    )

    if significant:
        best_variant.status = SplitTestVariantStatus.WINNER.value
        for v, _ in scored[1:]:
            v.status = SplitTestVariantStatus.LOSER.value
        test.status = SplitTestStatus.COMPLETED.value
        test.completed_at = datetime.now(timezone.utc)
        test.winner_variant_id = best_variant.id
        logger.info(
            "split_test_winner_found",
            test_id=str(test_id),
            winner_id=str(best_variant.id),
            winner_label=best_variant.label,
            best_score=best_score,
            runner_score=runner_score,
        )
    else:
        logger.info(
            "split_test_not_significant_yet",
            test_id=str(test_id),
            best_score=best_score,
            runner_score=runner_score,
        )

    await session.commit()
    await session.refresh(test)
    return test


def _z_test_significance(
    n1: int, x1: int, n2: int, x2: int, confidence: float
) -> bool:
    if n1 == 0 or n2 == 0:
        return False

    p1 = x1 / n1
    p2 = x2 / n2
    p_pool = (x1 + x2) / (n1 + n2)

    if p_pool == 0 or p_pool == 1:
        return False

    se = math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    if se == 0:
        return False

    z = abs(p1 - p2) / se

    z_thresholds = {
        0.90: 1.645,
        0.95: 1.960,
        0.99: 2.576,
    }
    z_critical = z_thresholds.get(confidence, 1.960)
    return z > z_critical


async def cancel_split_test(session: AsyncSession, test_id: uuid.UUID) -> SplitTest:
    test = await _get_test_with_variants(session, test_id)
    if test is None:
        raise ValueError("Split test not found")
    if test.status == SplitTestStatus.COMPLETED.value:
        raise ValueError("Cannot cancel a completed test")

    test.status = SplitTestStatus.CANCELLED.value
    test.completed_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(test)
    return test


async def list_split_tests(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
    entity_type: str | None = None,
) -> tuple[list[SplitTest], int]:
    count_stmt = select(func.count(SplitTest.id))
    data_stmt = (
        select(SplitTest)
        .options(selectinload(SplitTest.variants))
        .order_by(desc(SplitTest.created_at))
    )

    if status:
        count_stmt = count_stmt.where(SplitTest.status == status)
        data_stmt = data_stmt.where(SplitTest.status == status)
    if entity_type:
        count_stmt = count_stmt.where(SplitTest.entity_type == entity_type)
        data_stmt = data_stmt.where(SplitTest.entity_type == entity_type)

    total = (await session.execute(count_stmt)).scalar() or 0
    data_stmt = data_stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(data_stmt)
    return result.scalars().unique().all(), total


async def get_split_test(session: AsyncSession, test_id: uuid.UUID) -> SplitTest | None:
    return await _get_test_with_variants(session, test_id)


async def _get_test_with_variants(
    session: AsyncSession, test_id: uuid.UUID
) -> SplitTest | None:
    stmt = (
        select(SplitTest)
        .where(SplitTest.id == test_id)
        .options(selectinload(SplitTest.variants))
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def evaluate_all_running_tests(session: AsyncSession) -> list[dict]:
    stmt = (
        select(SplitTest)
        .where(SplitTest.status == SplitTestStatus.RUNNING.value)
        .options(selectinload(SplitTest.variants))
    )
    result = await session.execute(stmt)
    tests = result.scalars().unique().all()

    results = []
    for test in tests:
        try:
            evaluated = await evaluate_split_test(session, test.id)
            results.append({
                "test_id": str(test.id),
                "name": test.name,
                "status": evaluated.status,
                "winner_variant_id": str(evaluated.winner_variant_id)
                if evaluated.winner_variant_id
                else None,
            })
        except Exception as e:
            logger.error(
                "split_test_evaluation_error",
                test_id=str(test.id),
                error=str(e),
            )
            results.append({
                "test_id": str(test.id),
                "name": test.name,
                "error": str(e),
            })
    return results
