import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.batch_generation import BatchGenerationJob
from app.models.content_package import ContentPackage
from app.models.enums import BatchGenerationStatus, ContentStatus
from app.models.extracted_pattern import ExtractedPattern
from app.models.niche import Niche
from app.models.offer import Offer
from app.models.platform import Platform
from app.services.content_generation import generate_content_package

logger = structlog.get_logger()


async def create_batch_job(
    session: AsyncSession,
    *,
    name: str,
    niche_id: uuid.UUID | None,
    platform_id: uuid.UUID | None,
    offer_id: uuid.UUID | None,
    target_count: int,
    auto_approve: bool,
    auto_qc: bool,
    risk_threshold: float,
    prompt_config: dict,
    created_by_id: uuid.UUID | None,
) -> BatchGenerationJob:
    job = BatchGenerationJob(
        id=uuid.uuid4(),
        name=name,
        status=BatchGenerationStatus.QUEUED.value,
        niche_id=niche_id,
        platform_id=platform_id,
        offer_id=offer_id,
        target_count=target_count,
        auto_approve=auto_approve,
        auto_qc=auto_qc,
        risk_threshold=risk_threshold,
        prompt_config=prompt_config,
        results={},
        created_by_id=created_by_id,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job


async def run_batch_generation(
    session: AsyncSession, job_id: uuid.UUID
) -> BatchGenerationJob:
    stmt = select(BatchGenerationJob).where(BatchGenerationJob.id == job_id)
    result = await session.execute(stmt)
    job = result.scalar_one_or_none()
    if job is None:
        raise ValueError("Batch generation job not found")

    job.status = BatchGenerationStatus.RUNNING.value
    job.started_at = datetime.now(timezone.utc)
    await session.commit()

    logger.info(
        "batch_generation_started",
        job_id=str(job.id),
        target_count=job.target_count,
    )

    completed = 0
    failed = 0
    package_ids = []
    errors = []

    patterns = await _get_patterns_for_job(session, job)

    for i in range(job.target_count):
        try:
            pattern = patterns[i % len(patterns)] if patterns else None

            package = await _generate_single_package(
                session,
                job=job,
                pattern=pattern,
                index=i,
            )

            if package:
                if job.auto_qc and package.risk_score is not None:
                    if package.risk_score > job.risk_threshold:
                        package.status = ContentStatus.REJECTED.value
                        failed += 1
                        errors.append({
                            "index": i,
                            "reason": f"Risk score {package.risk_score:.2f} exceeds threshold {job.risk_threshold}",
                        })
                        await session.commit()
                        continue

                if job.auto_approve:
                    package.status = ContentStatus.APPROVED.value

                completed += 1
                package_ids.append(str(package.id))
            else:
                failed += 1
                errors.append({"index": i, "reason": "Generation returned None"})

        except Exception as e:
            failed += 1
            errors.append({"index": i, "reason": str(e)})
            logger.error(
                "batch_generation_item_error",
                job_id=str(job.id),
                index=i,
                error=str(e),
            )

        job.completed_count = completed
        job.failed_count = failed
        if i % 5 == 0:
            await session.commit()

    job.completed_count = completed
    job.failed_count = failed
    job.completed_at = datetime.now(timezone.utc)
    job.results = {
        "package_ids": package_ids,
        "errors": errors[:50],
        "total_generated": completed,
        "total_failed": failed,
    }

    if failed == 0:
        job.status = BatchGenerationStatus.COMPLETED.value
    elif completed == 0:
        job.status = BatchGenerationStatus.FAILED.value
    else:
        job.status = BatchGenerationStatus.PARTIAL.value

    await session.commit()
    await session.refresh(job)

    logger.info(
        "batch_generation_completed",
        job_id=str(job.id),
        completed=completed,
        failed=failed,
    )

    return job


async def _get_patterns_for_job(
    session: AsyncSession, job: BatchGenerationJob
) -> list[ExtractedPattern]:
    stmt = (
        select(ExtractedPattern)
        .order_by(desc(ExtractedPattern.created_at))
        .limit(100)
    )
    if job.niche_id:
        stmt = stmt.where(ExtractedPattern.niche_id == job.niche_id)

    result = await session.execute(stmt)
    patterns = result.scalars().all()

    if not patterns:
        stmt_fallback = (
            select(ExtractedPattern)
            .order_by(desc(ExtractedPattern.created_at))
            .limit(50)
        )
        result = await session.execute(stmt_fallback)
        patterns = result.scalars().all()

    return list(patterns)


async def _generate_single_package(
    session: AsyncSession,
    job: BatchGenerationJob,
    pattern: ExtractedPattern | None,
    index: int,
) -> ContentPackage | None:
    niche_id = job.niche_id
    platform_id = job.platform_id
    offer_id = job.offer_id

    if niche_id is None and pattern and hasattr(pattern, "niche_id"):
        niche_id = pattern.niche_id

    if niche_id is None:
        niche = (
            await session.execute(
                select(Niche).where(Niche.is_active == True).limit(1)
            )
        ).scalar_one_or_none()
        if niche:
            niche_id = niche.id

    if platform_id is None:
        platform = (
            await session.execute(select(Platform).limit(1))
        ).scalar_one_or_none()
        if platform:
            platform_id = platform.id

    if niche_id is None or platform_id is None:
        raise ValueError("Cannot generate: no niche or platform available")

    from app.models.user import User

    creator = None
    if job.created_by_id:
        creator = (
            await session.execute(
                select(User).where(User.id == job.created_by_id)
            )
        ).scalar_one_or_none()

    if creator is None:
        creator = (
            await session.execute(select(User).limit(1))
        ).scalar_one_or_none()
        if creator is None:
            raise ValueError("No user available for batch generation")

    package, _variants, _meta = await generate_content_package(
        session,
        niche_id=niche_id,
        platform_id=platform_id,
        offer_id=offer_id,
        landing_page_id=None,
        pattern_id=pattern.id if pattern else None,
        batch_index=index,
        current_user=creator,
    )

    return package


async def list_batch_jobs(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
) -> tuple[list[BatchGenerationJob], int]:
    count_stmt = select(func.count(BatchGenerationJob.id))
    data_stmt = select(BatchGenerationJob).order_by(
        desc(BatchGenerationJob.created_at)
    )

    if status:
        count_stmt = count_stmt.where(BatchGenerationJob.status == status)
        data_stmt = data_stmt.where(BatchGenerationJob.status == status)

    total = (await session.execute(count_stmt)).scalar() or 0
    data_stmt = data_stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def get_batch_job(
    session: AsyncSession, job_id: uuid.UUID
) -> BatchGenerationJob | None:
    stmt = select(BatchGenerationJob).where(BatchGenerationJob.id == job_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_batch_summary(session: AsyncSession) -> dict:
    total_jobs = (
        await session.execute(select(func.count(BatchGenerationJob.id)))
    ).scalar() or 0
    total_generated = (
        await session.execute(
            select(func.coalesce(func.sum(BatchGenerationJob.completed_count), 0))
        )
    ).scalar() or 0
    running_jobs = (
        await session.execute(
            select(func.count(BatchGenerationJob.id)).where(
                BatchGenerationJob.status == BatchGenerationStatus.RUNNING.value
            )
        )
    ).scalar() or 0

    return {
        "total_jobs": total_jobs,
        "total_packages_generated": int(total_generated),
        "running_jobs": running_jobs,
    }
