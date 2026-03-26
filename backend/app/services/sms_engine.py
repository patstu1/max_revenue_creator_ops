"""SMS Engine service.

Twilio-backed SMS/MMS for owned audience monetization.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sms_engine import SMSSendLog, SMSSequence, SMSSequenceStep, SMSSubscriber
from app.services.settings_service import get_effective_value, get_setting_by_key

logger = structlog.get_logger()


async def _get_twilio_client():
    """Lazy-load Twilio client from provider config."""
    try:
        from twilio.rest import Client
    except ImportError:
        raise RuntimeError("twilio package not installed — run: pip install twilio")

    from app.database import async_session_factory
    async with async_session_factory() as session:
        sid_setting = await get_setting_by_key(session, "provider.twilio.account_sid")
        token_setting = await get_setting_by_key(session, "provider.twilio.auth_token")
        if not sid_setting or not token_setting:
            raise RuntimeError("Twilio credentials not configured in provider settings")
        sid = get_effective_value(sid_setting).get("value", "")
        token = get_effective_value(token_setting).get("value", "")
    return Client(sid, token)


async def _get_twilio_from_number() -> str:
    from app.database import async_session_factory
    async with async_session_factory() as session:
        setting = await get_setting_by_key(session, "provider.twilio.from_number")
        if not setting:
            raise RuntimeError("Twilio from_number not configured")
        return get_effective_value(setting).get("value", "")


# ── Subscriber management ────────────────────────────────────────────

async def add_subscriber(session: AsyncSession, **kwargs) -> SMSSubscriber:
    existing = (await session.execute(
        select(SMSSubscriber).where(SMSSubscriber.phone_e164 == kwargs.get("phone_e164"))
    )).scalar_one_or_none()
    if existing:
        if existing.opted_out:
            existing.opted_out = False
            existing.opted_out_at = None
            existing.opt_in_at = datetime.now(timezone.utc)
            await session.commit()
            await session.refresh(existing)
        return existing

    sub = SMSSubscriber(
        id=uuid.uuid4(),
        opt_in_at=datetime.now(timezone.utc),
        **kwargs,
    )
    session.add(sub)
    await session.commit()
    await session.refresh(sub)
    return sub


async def opt_out_subscriber(session: AsyncSession, phone_e164: str) -> bool:
    sub = (await session.execute(
        select(SMSSubscriber).where(SMSSubscriber.phone_e164 == phone_e164)
    )).scalar_one_or_none()
    if not sub:
        return False
    sub.opted_out = True
    sub.opted_out_at = datetime.now(timezone.utc)
    await session.commit()
    return True


async def list_subscribers(
    session: AsyncSession, niche: Optional[str] = None, active_only: bool = True, limit: int = 100,
) -> list[SMSSubscriber]:
    stmt = select(SMSSubscriber)
    if active_only:
        stmt = stmt.where(SMSSubscriber.opted_out == False)
    if niche:
        stmt = stmt.where(SMSSubscriber.niche == niche)
    stmt = stmt.order_by(desc(SMSSubscriber.opt_in_at)).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


# ── Sequence management ──────────────────────────────────────────────

async def create_sequence(session: AsyncSession, **kwargs) -> SMSSequence:
    seq = SMSSequence(id=uuid.uuid4(), **kwargs)
    session.add(seq)
    await session.commit()
    await session.refresh(seq)
    return seq


async def add_sequence_step(session: AsyncSession, **kwargs) -> SMSSequenceStep:
    step = SMSSequenceStep(id=uuid.uuid4(), **kwargs)
    session.add(step)
    seq = (await session.execute(
        select(SMSSequence).where(SMSSequence.id == step.sequence_id)
    )).scalar_one_or_none()
    if seq:
        seq.total_steps = (await session.execute(
            select(func.count(SMSSequenceStep.id)).where(SMSSequenceStep.sequence_id == seq.id)
        )).scalar() + 1
    await session.commit()
    await session.refresh(step)
    return step


async def list_sequences(session: AsyncSession, niche: Optional[str] = None) -> list[SMSSequence]:
    stmt = select(SMSSequence).where(SMSSequence.is_active == True)
    if niche:
        stmt = stmt.where(SMSSequence.niche == niche)
    stmt = stmt.order_by(desc(SMSSequence.created_at))
    result = await session.execute(stmt)
    return list(result.scalars().all())


# ── Sending ──────────────────────────────────────────────────────────

async def send_sms(
    session: AsyncSession,
    subscriber_id: uuid.UUID,
    message_body: str,
    media_url: Optional[str] = None,
    sequence_id: Optional[uuid.UUID] = None,
    step_id: Optional[uuid.UUID] = None,
) -> SMSSendLog:
    """Send a single SMS via Twilio."""
    sub = (await session.execute(
        select(SMSSubscriber).where(SMSSubscriber.id == subscriber_id)
    )).scalar_one_or_none()
    if not sub or sub.opted_out:
        raise ValueError("Subscriber not found or opted out")

    log_entry = SMSSendLog(
        id=uuid.uuid4(),
        subscriber_id=subscriber_id,
        sequence_id=sequence_id,
        step_id=step_id,
        status="queued",
    )
    session.add(log_entry)

    try:
        client = await _get_twilio_client()
        from_number = await _get_twilio_from_number()

        msg_kwargs = {
            "to": sub.phone_e164,
            "from_": from_number,
            "body": message_body,
        }
        if media_url:
            msg_kwargs["media_url"] = [media_url]

        message = client.messages.create(**msg_kwargs)

        log_entry.provider_message_id = message.sid
        log_entry.status = "sent"
        log_entry.sent_at = datetime.now(timezone.utc)
        log_entry.cost = float(getattr(message, "price", 0) or 0)
    except Exception as e:
        log_entry.status = "failed"
        log_entry.error_message = str(e)
        logger.error("sms_send_failed", subscriber=str(subscriber_id), error=str(e))

    await session.commit()
    await session.refresh(log_entry)
    return log_entry


async def process_sequence_sends(session: AsyncSession) -> dict:
    """Process pending sequence sends for all active subscribers."""
    sequences = await list_sequences(session)
    sent_count = 0
    error_count = 0

    for seq in sequences:
        steps_result = await session.execute(
            select(SMSSequenceStep)
            .where(SMSSequenceStep.sequence_id == seq.id, SMSSequenceStep.is_active == True)
            .order_by(SMSSequenceStep.step_order)
        )
        steps = list(steps_result.scalars().all())
        if not steps:
            continue

        subs = await list_subscribers(session, niche=seq.niche, active_only=True, limit=500)
        for sub in subs:
            last_send = (await session.execute(
                select(SMSSendLog)
                .where(SMSSendLog.subscriber_id == sub.id, SMSSendLog.sequence_id == seq.id)
                .order_by(desc(SMSSendLog.created_at))
                .limit(1)
            )).scalar_one_or_none()

            if last_send:
                last_step = (await session.execute(
                    select(SMSSequenceStep).where(SMSSequenceStep.id == last_send.step_id)
                )).scalar_one_or_none()
                if last_step:
                    next_steps = [s for s in steps if s.step_order > last_step.step_order]
                    if not next_steps:
                        continue
                    next_step = next_steps[0]
                    delay_ok = last_send.sent_at and (
                        datetime.now(timezone.utc) >= last_send.sent_at + timedelta(minutes=next_step.delay_minutes)
                    )
                    if not delay_ok:
                        continue
                else:
                    next_step = steps[0]
            else:
                next_step = steps[0]

            try:
                await send_sms(
                    session, sub.id, next_step.message_body,
                    media_url=next_step.media_url,
                    sequence_id=seq.id, step_id=next_step.id,
                )
                sent_count += 1
            except Exception as e:
                error_count += 1
                logger.error("sequence_send_error", sub=str(sub.id), error=str(e))

    return {"sent": sent_count, "errors": error_count}


# ── Summary ──────────────────────────────────────────────────────────

async def get_sms_summary(session: AsyncSession) -> dict:
    total_subs = (await session.execute(select(func.count(SMSSubscriber.id)))).scalar() or 0
    active_subs = (await session.execute(
        select(func.count(SMSSubscriber.id)).where(SMSSubscriber.opted_out == False)
    )).scalar() or 0
    total_sequences = (await session.execute(select(func.count(SMSSequence.id)))).scalar() or 0
    total_sent = (await session.execute(
        select(func.count(SMSSendLog.id)).where(SMSSendLog.status == "sent")
    )).scalar() or 0
    total_revenue = (await session.execute(
        select(func.sum(SMSSendLog.revenue)).where(SMSSendLog.converted == True)
    )).scalar() or 0

    return {
        "total_subscribers": total_subs,
        "active_subscribers": active_subs,
        "total_sequences": total_sequences,
        "total_sent": total_sent,
        "total_revenue": round(float(total_revenue or 0), 2),
    }
