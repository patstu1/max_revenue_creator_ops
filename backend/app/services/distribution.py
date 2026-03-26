import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.content_package import ContentPackage
from app.models.content_variant import ContentVariant
from app.models.enums import (
    AccountOperatingMode,
    PublishJobStatus,
    PublishQueueMode,
)
from app.models.platform import Platform
from app.models.post import Post
from app.models.publish_job import PublishJob
from app.models.publish_queue import PublishQueue


COOLDOWN_MINUTES_BY_MODE = {
    PublishQueueMode.TEST.value: 360,
    PublishQueueMode.MANUAL_ASSIST.value: 240,
    PublishQueueMode.SCALE.value: 120,
    PublishQueueMode.REVENUE_PRIORITY.value: 90,
    PublishQueueMode.AGGRESSIVE.value: 45,
}

MAX_DAILY_POSTS_BY_MODE = {
    PublishQueueMode.TEST.value: 1,
    PublishQueueMode.MANUAL_ASSIST.value: 2,
    PublishQueueMode.SCALE.value: 4,
    PublishQueueMode.REVENUE_PRIORITY.value: 5,
    PublishQueueMode.AGGRESSIVE.value: 8,
}

SCHEDULING_WINDOWS = {
    "early": (6, 9),
    "midday": (11, 14),
    "evening": (17, 20),
    "late_night": (21, 23),
}


async def list_queues(
    session: AsyncSession,
    *,
    page: int = 1,
    per_page: int = 25,
    account_id: uuid.UUID | None = None,
    platform_id: uuid.UUID | None = None,
    is_active: bool | None = None,
) -> tuple[list[PublishQueue], int]:
    count_stmt = select(func.count(PublishQueue.id))
    data_stmt = select(PublishQueue).order_by(desc(PublishQueue.created_at))

    if account_id:
        count_stmt = count_stmt.where(PublishQueue.account_id == account_id)
        data_stmt = data_stmt.where(PublishQueue.account_id == account_id)
    if platform_id:
        count_stmt = count_stmt.where(PublishQueue.platform_id == platform_id)
        data_stmt = data_stmt.where(PublishQueue.platform_id == platform_id)
    if is_active is not None:
        count_stmt = count_stmt.where(PublishQueue.is_active == is_active)
        data_stmt = data_stmt.where(PublishQueue.is_active == is_active)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def create_queue(session: AsyncSession, payload: dict) -> PublishQueue:
    queue = PublishQueue(**payload)
    session.add(queue)
    await session.commit()
    await session.refresh(queue)
    return queue


async def get_queue(session: AsyncSession, queue_id: uuid.UUID) -> PublishQueue | None:
    return (
        await session.execute(select(PublishQueue).where(PublishQueue.id == queue_id))
    ).scalar_one_or_none()


async def update_queue(session: AsyncSession, queue_id: uuid.UUID, payload: dict) -> PublishQueue | None:
    queue = await get_queue(session, queue_id)
    if queue is None:
        return None
    for key, value in payload.items():
        setattr(queue, key, value)
    await session.commit()
    await session.refresh(queue)
    return queue


async def delete_queue(session: AsyncSession, queue_id: uuid.UUID) -> bool:
    queue = await get_queue(session, queue_id)
    if queue is None:
        return False
    await session.delete(queue)
    await session.commit()
    return True


async def _check_content_family_collision(
    session: AsyncSession,
    account_id: uuid.UUID,
    content_package_id: uuid.UUID | None,
) -> bool:
    if content_package_id is None:
        return False
    existing = (
        await session.execute(
            select(func.count(PublishJob.id)).where(
                PublishJob.account_id == account_id,
                PublishJob.content_package_id == content_package_id,
                PublishJob.status.in_([
                    PublishJobStatus.QUEUED.value,
                    PublishJobStatus.SCHEDULED.value,
                    PublishJobStatus.PUBLISHING.value,
                    PublishJobStatus.PUBLISHED.value,
                ]),
            )
        )
    ).scalar() or 0
    return existing > 0


async def _check_cooldown(session: AsyncSession, account_id: uuid.UUID, mode: str) -> bool:
    cooldown_min = COOLDOWN_MINUTES_BY_MODE.get(mode, 240)
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=cooldown_min)
    recent = (
        await session.execute(
            select(func.count(PublishJob.id)).where(
                PublishJob.account_id == account_id,
                PublishJob.status.in_([
                    PublishJobStatus.PUBLISHED.value,
                    PublishJobStatus.PUBLISHING.value,
                ]),
                PublishJob.updated_at >= cutoff,
            )
        )
    ).scalar() or 0
    return recent > 0


async def _daily_post_count(session: AsyncSession, account_id: uuid.UUID) -> int:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        await session.execute(
            select(func.count(Post.id)).where(
                Post.account_id == account_id,
                Post.posted_at >= today_start,
            )
        )
    ).scalar() or 0


async def _check_daily_limit(session: AsyncSession, account_id: uuid.UUID, mode: str) -> bool:
    max_posts = MAX_DAILY_POSTS_BY_MODE.get(mode, 2)
    current = await _daily_post_count(session, account_id)
    return current >= max_posts


async def _pick_scheduling_window() -> datetime:
    now = datetime.now(timezone.utc)
    for _name, (start_h, end_h) in SCHEDULING_WINDOWS.items():
        if now.hour < start_h:
            return now.replace(hour=start_h, minute=0, second=0, microsecond=0)
    tomorrow = now + timedelta(days=1)
    return tomorrow.replace(hour=6, minute=0, second=0, microsecond=0)


async def create_job(
    session: AsyncSession,
    payload: dict,
    *,
    enforce_rules: bool = True,
) -> PublishJob:
    queue = await get_queue(session, payload["queue_id"])
    if queue is None:
        raise ValueError("Publish queue not found")

    account = (
        await session.execute(select(Account).where(Account.id == payload["account_id"]))
    ).scalar_one_or_none()
    if account is None:
        raise ValueError("Account not found")

    if enforce_rules:
        if account.operating_mode in (
            AccountOperatingMode.PAUSED.value,
        ):
            raise ValueError(f"Account operating mode '{account.operating_mode}' does not allow publishing")

        if await _check_content_family_collision(
            session, account.id, payload.get("content_package_id")
        ):
            raise ValueError("Content package already assigned to this account (family collision)")

        if await _check_cooldown(session, account.id, queue.mode):
            raise ValueError(f"Account is in cooldown (mode={queue.mode})")

        if await _check_daily_limit(session, account.id, queue.mode):
            raise ValueError(f"Daily post limit reached for mode '{queue.mode}'")

    if payload.get("scheduled_at") is None and queue.mode != PublishQueueMode.MANUAL_ASSIST.value:
        payload["scheduled_at"] = await _pick_scheduling_window()

    job = PublishJob(**payload)
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job


async def list_jobs(
    session: AsyncSession,
    *,
    page: int = 1,
    per_page: int = 25,
    queue_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    status: str | None = None,
) -> tuple[list[PublishJob], int]:
    count_stmt = select(func.count(PublishJob.id))
    data_stmt = select(PublishJob).order_by(desc(PublishJob.created_at))

    if queue_id:
        count_stmt = count_stmt.where(PublishJob.queue_id == queue_id)
        data_stmt = data_stmt.where(PublishJob.queue_id == queue_id)
    if account_id:
        count_stmt = count_stmt.where(PublishJob.account_id == account_id)
        data_stmt = data_stmt.where(PublishJob.account_id == account_id)
    if status:
        count_stmt = count_stmt.where(PublishJob.status == status)
        data_stmt = data_stmt.where(PublishJob.status == status)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def get_job(session: AsyncSession, job_id: uuid.UUID) -> PublishJob | None:
    return (
        await session.execute(select(PublishJob).where(PublishJob.id == job_id))
    ).scalar_one_or_none()


async def update_job(session: AsyncSession, job_id: uuid.UUID, payload: dict) -> PublishJob | None:
    job = await get_job(session, job_id)
    if job is None:
        return None
    for key, value in payload.items():
        setattr(job, key, value)
    await session.commit()
    await session.refresh(job)
    return job


async def cancel_job(session: AsyncSession, job_id: uuid.UUID) -> PublishJob | None:
    job = await get_job(session, job_id)
    if job is None:
        return None
    if job.status not in (PublishJobStatus.QUEUED.value, PublishJobStatus.SCHEDULED.value):
        raise ValueError(f"Cannot cancel job in status '{job.status}'")
    job.status = PublishJobStatus.CANCELLED.value
    await session.commit()
    await session.refresh(job)
    return job


async def execute_job(session: AsyncSession, job_id: uuid.UUID) -> PublishJob:
    job = await get_job(session, job_id)
    if job is None:
        raise ValueError("Job not found")

    if job.status not in (
        PublishJobStatus.QUEUED.value,
        PublishJobStatus.SCHEDULED.value,
    ):
        raise ValueError(f"Cannot execute job in status '{job.status}'")

    job.status = PublishJobStatus.PUBLISHING.value
    await session.commit()

    try:
        now = datetime.now(timezone.utc)

        post = Post(
            publish_job_id=job.id,
            account_id=job.account_id,
            platform_id=(await get_queue(session, job.queue_id)).platform_id,
            content_package_id=job.content_package_id,
            post_type="video",
            caption=await _resolve_caption(session, job),
            posted_at=now,
            status="published",
        )
        session.add(post)

        job.status = PublishJobStatus.PUBLISHED.value
        job.published_at = now
        await session.commit()
        await session.refresh(job)
        return job

    except Exception as exc:
        job.failure_reason = str(exc)[:500]
        job.retry_count = (job.retry_count or 0) + 1
        if job.retry_count >= job.max_retries:
            job.status = PublishJobStatus.FAILED.value
        else:
            job.status = PublishJobStatus.QUEUED.value
        await session.commit()
        await session.refresh(job)
        raise


async def _resolve_caption(session: AsyncSession, job: PublishJob) -> str:
    if job.content_variant_id:
        variant = (
            await session.execute(
                select(ContentVariant).where(ContentVariant.id == job.content_variant_id)
            )
        ).scalar_one_or_none()
        if variant and variant.caption:
            return variant.caption

    if job.content_package_id:
        pkg = (
            await session.execute(
                select(ContentPackage).where(ContentPackage.id == job.content_package_id)
            )
        ).scalar_one_or_none()
        if pkg and pkg.short_caption:
            return pkg.short_caption

    return ""


async def retry_job(session: AsyncSession, job_id: uuid.UUID) -> PublishJob:
    job = await get_job(session, job_id)
    if job is None:
        raise ValueError("Job not found")
    if job.status != PublishJobStatus.FAILED.value:
        raise ValueError("Only failed jobs can be retried")

    job.status = PublishJobStatus.QUEUED.value
    job.failure_reason = None
    job.retry_count = 0
    await session.commit()
    await session.refresh(job)
    return job


async def auto_assign_content_to_queues(session: AsyncSession) -> list[dict]:
    queues = (
        await session.execute(
            select(PublishQueue)
            .where(PublishQueue.is_active == True)  # noqa: E712
            .order_by(PublishQueue.priority.desc())
        )
    ).scalars().all()

    assignments = []
    for queue in queues:
        account = (
            await session.execute(select(Account).where(Account.id == queue.account_id))
        ).scalar_one_or_none()
        if account is None or not account.is_active:
            continue
        if account.operating_mode == AccountOperatingMode.PAUSED.value:
            continue
        if await _check_daily_limit(session, account.id, queue.mode):
            continue
        if await _check_cooldown(session, account.id, queue.mode):
            continue

        already_assigned_pkg_ids = set()
        existing = (
            await session.execute(
                select(PublishJob.content_package_id).where(
                    PublishJob.account_id == account.id,
                    PublishJob.status.in_([
                        PublishJobStatus.QUEUED.value,
                        PublishJobStatus.SCHEDULED.value,
                        PublishJobStatus.PUBLISHING.value,
                        PublishJobStatus.PUBLISHED.value,
                    ]),
                )
            )
        ).scalars().all()
        already_assigned_pkg_ids.update(pid for pid in existing if pid is not None)

        candidates = (
            await session.execute(
                select(ContentPackage)
                .where(
                    ContentPackage.platform_id == queue.platform_id,
                    ContentPackage.status.in_(["approved", "generated"]),
                    ContentPackage.id.notin_(already_assigned_pkg_ids) if already_assigned_pkg_ids else True,
                )
                .order_by(ContentPackage.created_at.desc())
                .limit(5)
            )
        ).scalars().all()

        if not candidates:
            continue

        pkg = candidates[0]
        try:
            job = await create_job(
                session,
                {
                    "queue_id": queue.id,
                    "content_package_id": pkg.id,
                    "account_id": account.id,
                    "status": PublishJobStatus.QUEUED.value,
                },
                enforce_rules=True,
            )
            assignments.append({
                "queue_id": str(queue.id),
                "queue_name": queue.name,
                "account_username": account.username,
                "content_package_title": pkg.title,
                "job_id": str(job.id),
            })
        except ValueError:
            continue

    return assignments


async def process_scheduled_jobs(session: AsyncSession) -> list[str]:
    now = datetime.now(timezone.utc)
    stmt = select(PublishJob).where(
        PublishJob.status == PublishJobStatus.SCHEDULED.value,
        PublishJob.scheduled_at <= now,
    )
    jobs = (await session.execute(stmt)).scalars().all()
    executed = []
    for job in jobs:
        try:
            await execute_job(session, job.id)
            executed.append(str(job.id))
        except (ValueError, Exception):
            continue
    return executed


async def queue_stats(session: AsyncSession) -> list[dict]:
    queues = (
        await session.execute(
            select(PublishQueue).order_by(PublishQueue.priority.desc())
        )
    ).scalars().all()
    stats = []
    for queue in queues:
        job_counts = {}
        for s in [e.value for e in PublishJobStatus]:
            count = (
                await session.execute(
                    select(func.count(PublishJob.id)).where(
                        PublishJob.queue_id == queue.id,
                        PublishJob.status == s,
                    )
                )
            ).scalar() or 0
            job_counts[s] = count

        account = (
            await session.execute(select(Account).where(Account.id == queue.account_id))
        ).scalar_one_or_none()

        stats.append({
            "queue_id": str(queue.id),
            "queue_name": queue.name,
            "account_username": account.username if account else "unknown",
            "mode": queue.mode,
            "is_active": queue.is_active,
            "priority": queue.priority,
            "job_counts": job_counts,
            "total_jobs": sum(job_counts.values()),
        })
    return stats
