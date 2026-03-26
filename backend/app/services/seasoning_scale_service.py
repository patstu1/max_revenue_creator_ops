"""
Slice A: Seasoning — cap posts/day by account stage (WARMING/ACTIVE/SCALING), only safe drafts in WARMING.
Slice C: Viral — high attributed clicks → enqueue scale clone drafts for ACTIVE/SCALING accounts.

Uses sync Session + content_items.account_id (revenue loop). No social APIs.
"""

from __future__ import annotations

import uuid
from collections import deque
from datetime import datetime, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session, attributes

from app.config import settings
from app.models.account import Account
from app.models.enums import AccountOperatingMode
from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import revenue_loop_attribution_service, variant_bandit
from app.services.account_lifecycle import CADENCE_RULES

logger = structlog.get_logger()

STAGES_THAT_PUBLISH = frozenset({"warming", "active", "scaling"})


def _utc_day_start() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def count_posts_today_for_account(session: Session, account_id: uuid.UUID) -> int:
    start = _utc_day_start()
    return (
        session.scalar(
            select(func.count(RLContentPost.id))
            .join(ContentItem, ContentItem.id == RLContentPost.content_id)
            .where(
                ContentItem.account_id == account_id,
                ContentItem.status == "posted",
                RLContentPost.created_at >= start,
            )
        )
        or 0
    )


def _remaining_slots(session: Session, account: Account) -> int:
    if not account.is_active or account.operating_mode == AccountOperatingMode.PAUSED.value:
        return 0
    if account.stage not in STAGES_THAT_PUBLISH:
        return 0
    rules = CADENCE_RULES.get(account.stage, {})
    max_p = int(rules.get("max_posts_per_day", 0))
    used = count_posts_today_for_account(session, account.id)
    return max(0, max_p - used)


def _draft_allowed_for_stage(item: ContentItem, account: Account) -> bool:
    if account.stage == "warming":
        return bool((item.machine_meta or {}).get("seasoning_safe"))
    if account.stage in ("active", "scaling"):
        return True
    return False


def _draft_priority_score(session: Session, item: ContentItem, account: Account) -> float:
    """
    Prioritize drafts that are more likely to monetize:
    - variant bandit score (historical creative signal)
    - healthier accounts get slight boost (better delivery consistency)
    - viral scale clones get bonus to accelerate proven angles
    """
    base = float(variant_bandit.thompson_sample_priority(session, item))
    health = float(getattr(account, "health_score", 50.0) or 50.0)
    health_bonus = max(-0.25, min(0.25, (health - 50.0) / 200.0))
    clone_bonus = 0.15 if (item.machine_meta or {}).get("clone_of") else 0.0
    offer_angle_score = float((item.machine_meta or {}).get("offer_angle_score", 0.0) or 0.0)
    angle_bonus = max(-0.3, min(0.3, offer_angle_score * 0.3))
    return base + health_bonus + clone_bonus + angle_bonus


def select_drafts_to_post(session: Session, *, limit: int = 20) -> list[ContentItem]:
    """
    Pick drafts respecting per-account daily caps and WARMING=seasoning_safe only.
    Legacy drafts (account_id NULL) fill remaining slots first-come.
    """
    accounts = {a.id: a for a in session.scalars(select(Account)).all()}
    slot_map: dict[uuid.UUID, int] = {}
    for aid, acc in accounts.items():
        rem = _remaining_slots(session, acc)
        if rem > 0:
            slot_map[aid] = rem

    result: list[ContentItem] = []

    legacy = (
        session.scalars(
            select(ContentItem)
            .where(ContentItem.status == "draft", ContentItem.account_id.is_(None))
            .order_by(ContentItem.created_at)
        )
        .all()
    )
    for item in legacy:
        if len(result) >= limit:
            break
        result.append(item)

    by_account: dict[uuid.UUID, deque[ContentItem]] = {}
    for aid in slot_map:
        acc = accounts.get(aid)
        if acc is None:
            continue
        drafts = (
            session.scalars(
                select(ContentItem)
                .where(ContentItem.status == "draft", ContentItem.account_id == aid)
                .order_by(ContentItem.created_at)
            )
            .all()
        )
        drafts_ok = [d for d in drafts if _draft_allowed_for_stage(d, acc)]
        drafts_ok.sort(key=lambda d: _draft_priority_score(session, d, acc), reverse=True)
        if drafts_ok:
            by_account[aid] = deque(drafts_ok)

    while len(result) < limit and slot_map and by_account:
        progressed = False
        for aid in list(slot_map.keys()):
            if len(result) >= limit:
                break
            if slot_map.get(aid, 0) <= 0:
                continue
            dq = by_account.get(aid)
            if not dq:
                continue
            result.append(dq.popleft())
            slot_map[aid] -= 1
            progressed = True
            if not dq:
                del by_account[aid]
        if not progressed:
            break

    return result


def seed_seasoning_drafts_for_warming_accounts(session: Session) -> dict[str, int]:
    """
    Ensure each WARMING account has up to REVENUE_LOOP_SEASONING_DRAFT_BUFFER safe drafts (no OpenAI).
    """
    from app.services.content_service import generate_seasoning_draft

    buf = max(1, int(settings.REVENUE_LOOP_SEASONING_DRAFT_BUFFER))
    created = 0
    accounts = session.scalars(
        select(Account).where(
            Account.stage == "warming",
            Account.is_active.is_(True),
        )
    ).all()
    for acc in accounts:
        if acc.operating_mode == AccountOperatingMode.PAUSED.value:
            continue
        n_season = 0
        for row in session.scalars(
            select(ContentItem).where(
                ContentItem.account_id == acc.id,
                ContentItem.status == "draft",
            )
        ).all():
            if (row.machine_meta or {}).get("seasoning_safe"):
                n_season += 1
        need = max(0, buf - n_season)
        for _ in range(need):
            generate_seasoning_draft(session, acc.id)
            created += 1
    logger.info("seasoning_drafts_seeded", accounts=len(accounts), drafts_created=created)
    return {"accounts_considered": len(accounts), "drafts_created": created}


def detect_viral_and_enqueue_scale_clones(session: Session) -> dict[str, int]:
    """
    Posted items with attributed_clicks >= threshold → create clone drafts for ACTIVE/SCALING accounts.
    """
    threshold = max(1, int(settings.REVENUE_LOOP_VIRAL_ATTRIBUTED_CLICKS))
    clones_n = max(1, min(5, int(settings.REVENUE_LOOP_VIRAL_SCALE_CLONES)))

    items = session.scalars(
        select(ContentItem).where(
            ContentItem.status == "posted",
            ContentItem.account_id.is_not(None),
            ContentItem.attributed_clicks >= threshold,
        )
    ).all()

    clones = 0
    for item in items:
        meta = dict(item.machine_meta or {})
        if meta.get("viral_clone_done"):
            continue
        acc = session.get(Account, item.account_id)
        if acc is None or acc.stage not in ("active", "scaling"):
            continue
        if not acc.is_active or acc.operating_mode == AccountOperatingMode.PAUSED.value:
            continue

        for v in range(clones_n):
            _clone_for_scale(session, item, variant_index=v)
            clones += 1

        meta["viral_clone_done"] = True
        item.machine_meta = meta
        attributes.flag_modified(item, "machine_meta")

    logger.info("viral_scale_clones", sources=len(items), clones_created=clones)
    return {"sources_scanned": len(items), "clones_created": clones}


def _clone_for_scale(session: Session, source: ContentItem, *, variant_index: int) -> ContentItem:
    suffix = f"\n\n— Scale variant {variant_index + 1} (from viral performer)"
    cap = (source.caption or "")[:7900] + suffix
    script = (source.script_text or "")[:31000]
    if script:
        script = f"{script}\n\n[Variant {variant_index + 1} — remix hook/caption for A/B.]"

    new = ContentItem(
        id=uuid.uuid4(),
        account_id=source.account_id,
        machine_meta={
            "clone_of": str(source.id),
            "scale_variant": variant_index,
            "seasoning_safe": False,
        },
        platform=source.platform,
        video_url=None,
        caption=cap,
        script_text=script or None,
        bitly_link=None,
        status="draft",
        views=0,
        likes=0,
        comments=0,
        ready_for_ads=False,
    )
    session.add(new)
    session.flush()
    revenue_loop_attribution_service.record_generation_cost_if_absent(session, new.id)
    return new


def sync_account_health_from_revenue_loop(session: Session) -> dict[str, int]:
    """Lightweight health nudge from summed attribution signals (sync path for Celery)."""
    aids = session.scalars(
        select(ContentItem.account_id)
        .where(ContentItem.account_id.is_not(None))
        .distinct()
    ).all()
    updated = 0
    for aid in aids:
        if aid is None:
            continue
        acc = session.get(Account, aid)
        if acc is None:
            continue
        rows = session.scalars(
            select(ContentItem).where(ContentItem.account_id == aid, ContentItem.status == "posted")
        ).all()
        if not rows:
            continue
        signal = sum(int(r.attributed_clicks) + int(r.attributed_conversions) * 5 for r in rows) / max(
            len(rows), 1
        )
        base = float(acc.health_score) if acc.health_score is not None else 55.0
        blended = base * 0.88 + min(signal * 2.0, 18.0)
        acc.health_score = float(min(100.0, max(0.0, blended)))
        updated += 1
    logger.info("account_health_synced_from_loop", accounts_updated=updated)
    return {"accounts_updated": updated}
