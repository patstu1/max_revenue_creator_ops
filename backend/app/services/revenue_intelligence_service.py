"""Unified rollups, cockpit metrics, and ads-ready export (sync Session)."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.account import Account
from app.models.content_package import ContentPackage
from app.models.publish_job import PublishJob
from app.models.revenue_loop import ContentItem
from app.services import revenue_loop_attribution_service


def global_loop_profit_cents(session: Session) -> int:
    rev = session.scalar(select(func.coalesce(func.sum(ContentItem.revenue_cents), 0))) or 0
    cost = session.scalar(select(func.coalesce(func.sum(ContentItem.cost_cents), 0))) or 0
    return int(rev) - int(cost)


def cockpit_summary(session: Session) -> dict:
    now = datetime.now(timezone.utc)
    since_7d = now - timedelta(days=7)
    totals = revenue_loop_attribution_service.profit_summary_totals(session)

    posted_7d = (
        session.scalar(
            select(func.count(ContentItem.id)).where(
                ContentItem.status == "posted",
                ContentItem.updated_at >= since_7d,
            )
        )
        or 0
    )

    winners = (
        session.scalar(select(func.count(ContentItem.id)).where(ContentItem.status == "winner")) or 0
    )
    ads_ready = (
        session.scalar(select(func.count(ContentItem.id)).where(ContentItem.ready_for_ads.is_(True)))
        or 0
    )

    top = revenue_loop_attribution_service.revenue_winners_rows(session, limit=10)

    underfed = (
        session.execute(
            select(ContentItem)
            .where(
                ContentItem.status == "posted",
                ContentItem.attributed_clicks >= 10,
                ContentItem.attributed_conversions == 0,
            )
            .order_by(ContentItem.attributed_clicks.desc())
            .limit(10)
        )
        .scalars()
        .all()
    )

    low_cvr_threshold = float(settings.REVENUE_LOOP_LOW_CVR_MAX_CVR)
    low_cvr_min_clicks = int(settings.REVENUE_LOOP_LOW_CVR_MIN_CLICKS)
    low_cvr_candidates = (
        session.execute(
            select(ContentItem)
            .where(
                ContentItem.status == "posted",
                ContentItem.attributed_clicks >= low_cvr_min_clicks,
                ContentItem.revenue_cents <= ContentItem.cost_cents,
            )
            .order_by(ContentItem.attributed_clicks.desc())
            .limit(10)
        )
        .scalars()
        .all()
    )

    return {
        "generated_at": now.isoformat(),
        "profit_summary_totals": totals,
        "revenue_loop": {
            "winners_count": int(winners),
            "ready_for_ads_count": int(ads_ready),
            "posted_updated_last_7d": int(posted_7d),
            "global_profit_cents": global_loop_profit_cents(session),
        },
        "top_by_profit": [
            {
                "id": str(r.id),
                "platform": r.platform,
                "status": r.status,
                "profit_cents": int(r.revenue_cents) - int(r.cost_cents),
                "attributed_clicks": r.attributed_clicks,
                "attributed_conversions": r.attributed_conversions,
                "bitly_link": r.bitly_link,
                "account_id": str(r.account_id) if r.account_id else None,
            }
            for r in top
        ],
        "high_click_no_conversion": [
            {
                "id": str(r.id),
                "attributed_clicks": r.attributed_clicks,
                "bitly_link": r.bitly_link,
                "account_id": str(r.account_id) if r.account_id else None,
            }
            for r in underfed
        ],
        "low_cvr_candidates": [
            {
                "id": str(r.id),
                "attributed_clicks": int(r.attributed_clicks),
                "attributed_conversions": int(r.attributed_conversions),
                "cvr": round(
                    (float(r.attributed_conversions) / float(r.attributed_clicks))
                    if int(r.attributed_clicks) > 0
                    else 0.0,
                    6,
                ),
                "low_cvr_threshold": low_cvr_threshold,
                "profit_cents": int(r.revenue_cents) - int(r.cost_cents),
            }
            for r in low_cvr_candidates
        ],
    }


def unified_rollup(session: Session) -> dict:
    """Cross-pipeline snapshot: revenue loop by account + package/job counts."""
    rl_by_account: dict[uuid.UUID | None, dict] = defaultdict(
        lambda: {
            "items": 0,
            "posted": 0,
            "revenue_cents": 0,
            "cost_cents": 0,
            "clicks": 0,
            "conversions": 0,
        }
    )
    rows = session.scalars(select(ContentItem)).all()
    for r in rows:
        aid = r.account_id
        cell = rl_by_account[aid]
        cell["items"] += 1
        if r.status == "posted":
            cell["posted"] += 1
        cell["revenue_cents"] += int(r.revenue_cents)
        cell["cost_cents"] += int(r.cost_cents)
        cell["clicks"] += int(r.attributed_clicks)
        cell["conversions"] += int(r.attributed_conversions)

    account_ids = [k for k in rl_by_account if k is not None]
    usernames: dict[uuid.UUID, str] = {}
    stages: dict[uuid.UUID, str] = {}
    if account_ids:
        for acc in session.scalars(select(Account).where(Account.id.in_(account_ids))).all():
            usernames[acc.id] = acc.username
            stages[acc.id] = acc.stage

    rl_list = []
    for aid, agg in rl_by_account.items():
        profit = agg["revenue_cents"] - agg["cost_cents"]
        entry = {
            "account_id": str(aid) if aid else None,
            "username": usernames.get(aid) if aid else None,
            "stage": stages.get(aid) if aid else None,
            **agg,
            "profit_cents": profit,
        }
        rl_list.append(entry)
    rl_list.sort(key=lambda x: x["profit_cents"], reverse=True)

    pkg_by_status: dict[str, int] = defaultdict(int)
    for st, c in session.execute(
        select(ContentPackage.status, func.count(ContentPackage.id)).group_by(ContentPackage.status)
    ).all():
        pkg_by_status[str(st)] = int(c)

    job_by_status: dict[str, int] = defaultdict(int)
    for st, c in session.execute(
        select(PublishJob.status, func.count(PublishJob.id)).group_by(PublishJob.status)
    ).all():
        job_by_status[str(st)] = int(c)

    return {
        "revenue_loop_by_account": rl_list,
        "content_packages_by_status": dict(pkg_by_status),
        "publish_jobs_by_status": dict(job_by_status),
    }


def export_ads_ready_rows(session: Session, *, limit: int = 200) -> list[dict]:
    rows = (
        session.execute(
            select(ContentItem)
            .where(ContentItem.ready_for_ads.is_(True))
            .order_by(ContentItem.updated_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    out = []
    for r in rows:
        out.append(
            {
                "content_id": str(r.id),
                "account_id": str(r.account_id) if r.account_id else "",
                "platform": r.platform,
                "bitly_link": r.bitly_link or "",
                "video_url": r.video_url or "",
                "caption": (r.caption or "")[:2000],
                "script_text": (r.script_text or "")[:4000],
                "profit_cents": int(r.revenue_cents) - int(r.cost_cents),
                "attributed_clicks": int(r.attributed_clicks),
                "attributed_conversions": int(r.attributed_conversions),
                "status": r.status,
            }
        )
    return out
