import uuid
from datetime import datetime, timedelta, timezone

import httpx
import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.drip_sequence import DripEnrollment, DripSequence, DripStep
from app.models.enums import (
    DripEnrollmentStatus,
    DripSequenceStatus,
    DripStepType,
    SubscriberStatus,
)
from app.models.subscriber import Subscriber
from app.services.identity_integration import sync_subscriber_lead
from app.services.provider_registry import get_provider_config

logger = structlog.get_logger()


async def capture_subscriber(
    session: AsyncSession,
    *,
    email: str,
    phone: str | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    source: str | None = None,
    source_landing_page_id: uuid.UUID | None = None,
    source_post_id: uuid.UUID | None = None,
    niche_id: uuid.UUID | None = None,
    tags: list[str] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[Subscriber, bool]:
    stmt = select(Subscriber).where(Subscriber.email == email.lower().strip())
    result = await session.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing is not None:
        if existing.status == SubscriberStatus.UNSUBSCRIBED.value:
            existing.status = SubscriberStatus.ACTIVE.value
            existing.unsubscribed_at = None
            existing.opted_in_at = datetime.now(timezone.utc)
        if tags:
            existing.tags = list(set(existing.tags + tags))
        await session.commit()
        await session.refresh(existing)
        try:
            await sync_subscriber_lead(session, existing)
            await session.commit()
        except Exception as e:
            logger.error("identity_sync_failed", subscriber_id=str(existing.id), error=str(e))
        return existing, False

    subscriber = Subscriber(
        id=uuid.uuid4(),
        email=email.lower().strip(),
        phone=phone,
        first_name=first_name,
        last_name=last_name,
        status=SubscriberStatus.ACTIVE.value,
        source=source,
        source_landing_page_id=source_landing_page_id,
        source_post_id=source_post_id,
        niche_id=niche_id,
        tags=tags or [],
        ip_address=ip_address,
        user_agent=user_agent,
    )
    session.add(subscriber)
    await session.commit()
    await session.refresh(subscriber)

    await _auto_enroll_drip_sequences(session, subscriber)

    try:
        await sync_subscriber_lead(session, subscriber)
        await session.commit()
    except Exception as e:
        logger.error("identity_sync_failed", subscriber_id=str(subscriber.id), error=str(e))

    logger.info(
        "subscriber_captured",
        subscriber_id=str(subscriber.id),
        email=subscriber.email,
        source=source,
        niche_id=str(niche_id) if niche_id else None,
    )

    return subscriber, True


async def _auto_enroll_drip_sequences(
    session: AsyncSession, subscriber: Subscriber
) -> None:
    stmt = (
        select(DripSequence)
        .where(DripSequence.status == DripSequenceStatus.ACTIVE.value)
        .where(DripSequence.trigger_on_opt_in == True)
    )
    if subscriber.niche_id:
        stmt = stmt.where(
            (DripSequence.niche_id == subscriber.niche_id)
            | (DripSequence.niche_id.is_(None))
        )
    else:
        stmt = stmt.where(DripSequence.niche_id.is_(None))

    result = await session.execute(stmt)
    sequences = result.scalars().all()

    for seq in sequences:
        existing_enrollment = await session.execute(
            select(DripEnrollment).where(
                DripEnrollment.subscriber_id == subscriber.id,
                DripEnrollment.sequence_id == seq.id,
            )
        )
        if existing_enrollment.scalar_one_or_none() is not None:
            continue

        first_step = await session.execute(
            select(DripStep)
            .where(DripStep.sequence_id == seq.id)
            .order_by(DripStep.position)
            .limit(1)
        )
        step = first_step.scalar_one_or_none()
        delay = step.delay_minutes if step else 0

        enrollment = DripEnrollment(
            id=uuid.uuid4(),
            subscriber_id=subscriber.id,
            sequence_id=seq.id,
            current_step_position=0,
            status=DripEnrollmentStatus.ACTIVE.value,
            next_send_at=datetime.now(timezone.utc) + timedelta(minutes=delay),
        )
        session.add(enrollment)

        seq.total_enrolled = (seq.total_enrolled or 0) + 1

    await session.commit()


async def process_drip_sends(session: AsyncSession) -> list[dict]:
    now = datetime.now(timezone.utc)

    stmt = (
        select(DripEnrollment)
        .where(DripEnrollment.status == DripEnrollmentStatus.ACTIVE.value)
        .where(DripEnrollment.next_send_at <= now)
        .options(
            selectinload(DripEnrollment.subscriber),
            selectinload(DripEnrollment.sequence).selectinload(DripSequence.steps),
        )
        .limit(100)
    )

    result = await session.execute(stmt)
    enrollments = result.scalars().unique().all()

    results = []
    for enrollment in enrollments:
        try:
            send_result = await _process_single_enrollment(session, enrollment)
            results.append(send_result)
        except Exception as e:
            logger.error(
                "drip_send_error",
                enrollment_id=str(enrollment.id),
                error=str(e),
            )
            results.append({
                "enrollment_id": str(enrollment.id),
                "error": str(e),
            })

    await session.commit()
    return results


async def _process_single_enrollment(
    session: AsyncSession, enrollment: DripEnrollment
) -> dict:
    subscriber = enrollment.subscriber
    if subscriber.status != SubscriberStatus.ACTIVE.value:
        enrollment.status = DripEnrollmentStatus.UNSUBSCRIBED.value
        return {"enrollment_id": str(enrollment.id), "action": "skipped_unsubscribed"}

    sequence = enrollment.sequence
    steps = sorted(sequence.steps, key=lambda s: s.position)

    current_step = None
    for step in steps:
        if step.position == enrollment.current_step_position:
            current_step = step
            break

    if current_step is None:
        enrollment.status = DripEnrollmentStatus.COMPLETED.value
        enrollment.completed_at = datetime.now(timezone.utc)
        sequence.total_completed = (sequence.total_completed or 0) + 1
        return {"enrollment_id": str(enrollment.id), "action": "completed"}

    if current_step.step_type == DripStepType.WAIT.value:
        next_step_pos = enrollment.current_step_position + 1
        next_step = None
        for step in steps:
            if step.position == next_step_pos:
                next_step = step
                break

        if next_step is None:
            enrollment.status = DripEnrollmentStatus.COMPLETED.value
            enrollment.completed_at = datetime.now(timezone.utc)
            return {"enrollment_id": str(enrollment.id), "action": "completed"}

        enrollment.current_step_position = next_step_pos
        enrollment.next_send_at = datetime.now(timezone.utc) + timedelta(
            minutes=next_step.delay_minutes
        )
        return {"enrollment_id": str(enrollment.id), "action": "wait_advanced"}

    if current_step.step_type in (DripStepType.EMAIL.value, DripStepType.SMS.value):
        sent = await _send_drip_message(session, subscriber, current_step)

        current_step.sends = (current_step.sends or 0) + 1
        subscriber.emails_sent = (subscriber.emails_sent or 0) + 1
        enrollment.emails_sent = (enrollment.emails_sent or 0) + 1

        next_step_pos = enrollment.current_step_position + 1
        next_step = None
        for step in steps:
            if step.position == next_step_pos:
                next_step = step
                break

        if next_step is None:
            enrollment.status = DripEnrollmentStatus.COMPLETED.value
            enrollment.completed_at = datetime.now(timezone.utc)
            sequence.total_completed = (sequence.total_completed or 0) + 1
        else:
            enrollment.current_step_position = next_step_pos
            enrollment.next_send_at = datetime.now(timezone.utc) + timedelta(
                minutes=next_step.delay_minutes
            )

        return {
            "enrollment_id": str(enrollment.id),
            "action": "sent",
            "step_type": current_step.step_type,
            "subject": current_step.subject,
            "sent": sent,
        }

    enrollment.current_step_position += 1
    return {"enrollment_id": str(enrollment.id), "action": "skipped_unknown_type"}


async def _send_drip_message(
    session: AsyncSession, subscriber: Subscriber, step: DripStep
) -> bool:
    try:
        email_config = await get_provider_config(session, "email")
        api_key = email_config.get("api_key")
        from_email = email_config.get("from_address") or "noreply@creatorops.io"
        provider = email_config.get("provider_name") or "resend"

        if not api_key:
            logger.warning("email_provider_not_configured")
            return False

        body = step.body_html or step.body_text or ""
        body = body.replace("{{first_name}}", subscriber.first_name or "")
        body = body.replace("{{email}}", subscriber.email)

        if step.cta_url:
            body = body.replace("{{cta_url}}", step.cta_url)
        if step.cta_text:
            body = body.replace("{{cta_text}}", step.cta_text)

        if provider == "resend":
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    "https://api.resend.com/emails",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "from": from_email,
                        "to": [subscriber.email],
                        "subject": step.subject or "Update from Creator Ops",
                        "html": body,
                    },
                )
                response.raise_for_status()
                logger.info(
                    "drip_email_sent",
                    subscriber_id=str(subscriber.id),
                    step_id=str(step.id),
                )
                return True

        elif provider == "sendgrid":
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "personalizations": [{"to": [{"email": subscriber.email}]}],
                        "from": {"email": from_email},
                        "subject": step.subject or "Update from Creator Ops",
                        "content": [{"type": "text/html", "value": body}],
                    },
                )
                response.raise_for_status()
                return True

        logger.warning("unknown_email_provider", provider=provider)
        return False

    except Exception as e:
        logger.error(
            "drip_email_send_error",
            subscriber_id=str(subscriber.id),
            error=str(e),
        )
        return False


async def unsubscribe(session: AsyncSession, email: str) -> bool:
    stmt = select(Subscriber).where(Subscriber.email == email.lower().strip())
    result = await session.execute(stmt)
    subscriber = result.scalar_one_or_none()
    if subscriber is None:
        return False

    subscriber.status = SubscriberStatus.UNSUBSCRIBED.value
    subscriber.unsubscribed_at = datetime.now(timezone.utc)

    enrollment_stmt = (
        select(DripEnrollment)
        .where(DripEnrollment.subscriber_id == subscriber.id)
        .where(DripEnrollment.status == DripEnrollmentStatus.ACTIVE.value)
    )
    enrollments = (await session.execute(enrollment_stmt)).scalars().all()
    for enrollment in enrollments:
        enrollment.status = DripEnrollmentStatus.UNSUBSCRIBED.value

    await session.commit()
    return True


async def create_drip_sequence(
    session: AsyncSession,
    *,
    name: str,
    description: str | None,
    niche_id: uuid.UUID | None,
    trigger_on_opt_in: bool,
    steps_data: list[dict],
    config: dict,
    created_by_id: uuid.UUID | None,
) -> DripSequence:
    seq = DripSequence(
        id=uuid.uuid4(),
        name=name,
        description=description,
        niche_id=niche_id,
        status=DripSequenceStatus.DRAFT.value,
        trigger_on_opt_in=trigger_on_opt_in,
        config=config,
        created_by_id=created_by_id,
    )
    session.add(seq)
    await session.flush()

    for i, sd in enumerate(steps_data):
        step = DripStep(
            id=uuid.uuid4(),
            sequence_id=seq.id,
            position=i,
            step_type=sd.get("step_type", "email"),
            delay_minutes=sd.get("delay_minutes", 0),
            subject=sd.get("subject"),
            body_html=sd.get("body_html"),
            body_text=sd.get("body_text"),
            offer_id=sd.get("offer_id"),
            cta_text=sd.get("cta_text"),
            cta_url=sd.get("cta_url"),
            config=sd.get("config", {}),
        )
        session.add(step)

    await session.commit()

    result = await session.execute(
        select(DripSequence)
        .where(DripSequence.id == seq.id)
        .options(selectinload(DripSequence.steps))
    )
    return result.scalar_one()


async def activate_drip_sequence(
    session: AsyncSession, sequence_id: uuid.UUID
) -> DripSequence:
    stmt = (
        select(DripSequence)
        .where(DripSequence.id == sequence_id)
        .options(selectinload(DripSequence.steps))
    )
    result = await session.execute(stmt)
    seq = result.scalar_one_or_none()
    if seq is None:
        raise ValueError("Drip sequence not found")
    if not seq.steps:
        raise ValueError("Cannot activate sequence with no steps")

    seq.status = DripSequenceStatus.ACTIVE.value
    await session.commit()
    await session.refresh(seq)
    return seq


async def pause_drip_sequence(
    session: AsyncSession, sequence_id: uuid.UUID
) -> DripSequence:
    stmt = select(DripSequence).where(DripSequence.id == sequence_id)
    result = await session.execute(stmt)
    seq = result.scalar_one_or_none()
    if seq is None:
        raise ValueError("Drip sequence not found")
    seq.status = DripSequenceStatus.PAUSED.value
    await session.commit()
    await session.refresh(seq)
    return seq


async def list_subscribers(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 50,
    status: str | None = None,
    niche_id: uuid.UUID | None = None,
) -> tuple[list[Subscriber], int]:
    count_stmt = select(func.count(Subscriber.id))
    data_stmt = select(Subscriber).order_by(desc(Subscriber.opted_in_at))

    if status:
        count_stmt = count_stmt.where(Subscriber.status == status)
        data_stmt = data_stmt.where(Subscriber.status == status)
    if niche_id:
        count_stmt = count_stmt.where(Subscriber.niche_id == niche_id)
        data_stmt = data_stmt.where(Subscriber.niche_id == niche_id)

    total = (await session.execute(count_stmt)).scalar() or 0
    data_stmt = data_stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def list_drip_sequences(
    session: AsyncSession,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[DripSequence], int]:
    count_stmt = select(func.count(DripSequence.id))
    total = (await session.execute(count_stmt)).scalar() or 0

    data_stmt = (
        select(DripSequence)
        .options(selectinload(DripSequence.steps))
        .order_by(desc(DripSequence.created_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await session.execute(data_stmt)
    return result.scalars().unique().all(), total


async def get_email_capture_summary(session: AsyncSession) -> dict:
    total_subs = (
        await session.execute(select(func.count(Subscriber.id)))
    ).scalar() or 0
    active_subs = (
        await session.execute(
            select(func.count(Subscriber.id)).where(
                Subscriber.status == SubscriberStatus.ACTIVE.value
            )
        )
    ).scalar() or 0
    total_ltv = (
        await session.execute(select(func.coalesce(func.sum(Subscriber.lifetime_value), 0)))
    ).scalar() or 0
    active_sequences = (
        await session.execute(
            select(func.count(DripSequence.id)).where(
                DripSequence.status == DripSequenceStatus.ACTIVE.value
            )
        )
    ).scalar() or 0
    pending_sends = (
        await session.execute(
            select(func.count(DripEnrollment.id)).where(
                DripEnrollment.status == DripEnrollmentStatus.ACTIVE.value,
                DripEnrollment.next_send_at <= datetime.now(timezone.utc),
            )
        )
    ).scalar() or 0

    return {
        "total_subscribers": total_subs,
        "active_subscribers": active_subs,
        "total_lifetime_value": float(total_ltv),
        "active_sequences": active_sequences,
        "pending_sends": pending_sends,
    }
