"""Multi-Account Scaling Engine service.

Account fleet management, winner cloning across accounts/languages/geos.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account_fleet import AccountFleet, CloneJob, CloneJobTarget, FleetMembership
from app.models.post import Post
from app.services.cross_platform_engine import find_winners

logger = structlog.get_logger()


# ── Fleet management ─────────────────────────────────────────────────

async def create_fleet(session: AsyncSession, **kwargs) -> AccountFleet:
    fleet = AccountFleet(id=uuid.uuid4(), **kwargs)
    session.add(fleet)
    await session.commit()
    await session.refresh(fleet)
    return fleet


async def list_fleets(session: AsyncSession, active_only: bool = True) -> list[AccountFleet]:
    stmt = select(AccountFleet)
    if active_only:
        stmt = stmt.where(AccountFleet.is_active == True)
    stmt = stmt.order_by(desc(AccountFleet.created_at))
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_fleet(session: AsyncSession, fleet_id: uuid.UUID) -> AccountFleet:
    result = await session.execute(select(AccountFleet).where(AccountFleet.id == fleet_id))
    fleet = result.scalar_one_or_none()
    if not fleet:
        raise ValueError("Fleet not found")
    return fleet


async def add_account_to_fleet(
    session: AsyncSession, fleet_id: uuid.UUID, account_id: uuid.UUID, **kwargs,
) -> FleetMembership:
    existing = (await session.execute(
        select(FleetMembership).where(
            FleetMembership.fleet_id == fleet_id,
            FleetMembership.account_id == account_id,
        )
    )).scalar_one_or_none()
    if existing:
        return existing

    membership = FleetMembership(
        id=uuid.uuid4(),
        fleet_id=fleet_id,
        account_id=account_id,
        **kwargs,
    )
    session.add(membership)

    fleet = await get_fleet(session, fleet_id)
    fleet.total_accounts = (await session.execute(
        select(func.count(FleetMembership.id)).where(
            FleetMembership.fleet_id == fleet_id, FleetMembership.is_active == True,
        )
    )).scalar() + 1
    await session.commit()
    await session.refresh(membership)
    return membership


async def remove_account_from_fleet(
    session: AsyncSession, fleet_id: uuid.UUID, account_id: uuid.UUID,
) -> bool:
    membership = (await session.execute(
        select(FleetMembership).where(
            FleetMembership.fleet_id == fleet_id,
            FleetMembership.account_id == account_id,
        )
    )).scalar_one_or_none()
    if not membership:
        return False
    membership.is_active = False
    fleet = await get_fleet(session, fleet_id)
    fleet.total_accounts = max(fleet.total_accounts - 1, 0)
    await session.commit()
    return True


async def list_fleet_members(session: AsyncSession, fleet_id: uuid.UUID) -> list[FleetMembership]:
    result = await session.execute(
        select(FleetMembership).where(
            FleetMembership.fleet_id == fleet_id, FleetMembership.is_active == True,
        ).order_by(FleetMembership.priority)
    )
    return list(result.scalars().all())


# ── Clone Jobs ───────────────────────────────────────────────────────

async def create_clone_job(
    session: AsyncSession,
    fleet_id: uuid.UUID,
    source_post_id: uuid.UUID,
    target_language: str = "en",
    target_geo: Optional[str] = None,
    translate_caption: bool = False,
    stagger_minutes: int = 30,
) -> CloneJob:
    """Create a clone job to replicate a winning post across all fleet accounts."""
    fleet = await get_fleet(session, fleet_id)
    members = await list_fleet_members(session, fleet_id)

    if not members:
        raise ValueError("Fleet has no active accounts")

    post = (await session.execute(select(Post).where(Post.id == source_post_id))).scalar_one_or_none()
    if not post:
        raise ValueError("Source post not found")

    job = CloneJob(
        id=uuid.uuid4(),
        fleet_id=fleet_id,
        source_post_id=source_post_id,
        source_content_variant_id=getattr(post, "content_variant_id", None),
        target_language=target_language,
        target_geo=target_geo,
        status="pending",
        accounts_targeted=len(members),
        translate_caption=translate_caption,
        stagger_minutes=stagger_minutes,
    )
    session.add(job)

    base_time = datetime.now(timezone.utc) + timedelta(minutes=5)
    for i, member in enumerate(members):
        if member.account_id == getattr(post, "account_id", None):
            continue

        target = CloneJobTarget(
            id=uuid.uuid4(),
            clone_job_id=job.id,
            account_id=member.account_id,
            status="pending",
            scheduled_at=base_time + timedelta(minutes=stagger_minutes * i),
        )
        session.add(target)

    await session.commit()
    await session.refresh(job)
    logger.info("clone_job_created", job_id=str(job.id), fleet=str(fleet_id), targets=len(members))
    return job


async def list_clone_jobs(
    session: AsyncSession, fleet_id: Optional[uuid.UUID] = None, status: Optional[str] = None, limit: int = 50,
) -> list[CloneJob]:
    stmt = select(CloneJob)
    if fleet_id:
        stmt = stmt.where(CloneJob.fleet_id == fleet_id)
    if status:
        stmt = stmt.where(CloneJob.status == status)
    stmt = stmt.order_by(desc(CloneJob.created_at)).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_clone_job_targets(session: AsyncSession, job_id: uuid.UUID) -> list[CloneJobTarget]:
    result = await session.execute(
        select(CloneJobTarget).where(CloneJobTarget.clone_job_id == job_id).order_by(CloneJobTarget.scheduled_at)
    )
    return list(result.scalars().all())


# ── Auto-clone winners ───────────────────────────────────────────────

async def auto_clone_winners(
    session: AsyncSession,
    min_views: int = 10000,
    min_engagement: float = 0.08,
    lookback_days: int = 7,
) -> list[dict]:
    """Automatically find winners and clone them across all active fleets."""
    winners = await find_winners(
        session, min_views=min_views, min_engagement_rate=min_engagement, lookback_days=lookback_days, limit=10,
    )
    fleets = await list_fleets(session, active_only=True)

    if not winners or not fleets:
        return []

    jobs_created = []
    for winner in winners[:5]:
        post_id = uuid.UUID(winner["post_id"])
        for fleet in fleets:
            try:
                job = await create_clone_job(
                    session, fleet.id, post_id,
                    target_language=fleet.language,
                    target_geo=fleet.geo_region,
                )
                jobs_created.append({
                    "job_id": str(job.id),
                    "fleet": fleet.fleet_name,
                    "post_id": winner["post_id"],
                    "views": winner["views"],
                    "engagement_rate": winner["engagement_rate"],
                    "accounts_targeted": job.accounts_targeted,
                })
            except Exception as e:
                logger.error("auto_clone_error", fleet=str(fleet.id), post=winner["post_id"], error=str(e))

    logger.info("auto_clone_complete", winners=len(winners), fleets=len(fleets), jobs=len(jobs_created))
    return jobs_created


# ── Summary ──────────────────────────────────────────────────────────

async def get_fleet_summary(session: AsyncSession) -> dict:
    total_fleets = (await session.execute(select(func.count(AccountFleet.id)))).scalar() or 0
    active_fleets = (await session.execute(
        select(func.count(AccountFleet.id)).where(AccountFleet.is_active == True)
    )).scalar() or 0
    total_members = (await session.execute(
        select(func.count(FleetMembership.id)).where(FleetMembership.is_active == True)
    )).scalar() or 0
    total_clone_jobs = (await session.execute(select(func.count(CloneJob.id)))).scalar() or 0
    completed_jobs = (await session.execute(
        select(func.count(CloneJob.id)).where(CloneJob.status == "completed")
    )).scalar() or 0
    total_cloned_posts = (await session.execute(
        select(func.count(CloneJobTarget.id)).where(CloneJobTarget.status == "posted")
    )).scalar() or 0

    return {
        "total_fleets": total_fleets,
        "active_fleets": active_fleets,
        "total_fleet_accounts": total_members,
        "total_clone_jobs": total_clone_jobs,
        "completed_clone_jobs": completed_jobs,
        "total_cloned_posts": total_cloned_posts,
    }
