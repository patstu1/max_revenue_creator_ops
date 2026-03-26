"""Offer-angle trend scoring for draft prioritization."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, attributes

from app.config import settings
from app.models.revenue_loop import ContentItem


def _extract_offer_angle_key(meta: dict | None) -> tuple[str, str] | None:
    m = meta or {}
    offer = m.get("offer_id") or m.get("offer_hint")
    angle = m.get("angle_id") or m.get("angle") or m.get("hook_type")
    if not offer or not angle:
        return None
    return str(offer), str(angle)


def _compute_trend_score(*, recent_epc: float, prior_epc: float, recent_cvr: float, prior_cvr: float) -> float:
    # cvr is a small ratio, so amplify it to similar scale as epc movement.
    score = (recent_epc - prior_epc) + ((recent_cvr - prior_cvr) * 5000.0)
    return max(-1.0, min(1.0, score))


def apply_offer_angle_scores(session: Session) -> dict[str, int]:
    if not settings.REVENUE_LOOP_OFFER_ANGLE_ROTATION_ENABLED:
        return {"scored_drafts": 0, "keys_evaluated": 0}

    now = datetime.now(timezone.utc)
    lookback_days = max(7, int(settings.REVENUE_LOOP_OFFER_ANGLE_LOOKBACK_DAYS))
    min_samples = max(1, int(settings.REVENUE_LOOP_OFFER_ANGLE_MIN_SAMPLES))
    start = now - timedelta(days=lookback_days)
    mid = now - timedelta(days=max(1, lookback_days // 2))

    perf_rows = (
        session.execute(
            select(ContentItem).where(
                ContentItem.status.in_(("posted", "winner", "loser")),
                ContentItem.updated_at >= start,
            )
        )
        .scalars()
        .all()
    )

    buckets: dict[tuple[str, str], dict[str, float]] = {}
    for row in perf_rows:
        key = _extract_offer_angle_key(row.machine_meta or {})
        if key is None:
            continue
        clicks = max(1, int(row.attributed_clicks or 0))
        conv = max(0, int(row.attributed_conversions or 0))
        epc = float(int(row.revenue_cents or 0) - int(row.cost_cents or 0)) / float(clicks)
        cvr = float(conv) / float(clicks)
        cell = buckets.setdefault(
            key,
            {"recent_n": 0.0, "recent_epc": 0.0, "recent_cvr": 0.0, "prior_n": 0.0, "prior_epc": 0.0, "prior_cvr": 0.0},
        )
        if (row.updated_at or now) >= mid:
            cell["recent_n"] += 1.0
            cell["recent_epc"] += epc
            cell["recent_cvr"] += cvr
        else:
            cell["prior_n"] += 1.0
            cell["prior_epc"] += epc
            cell["prior_cvr"] += cvr

    scores: dict[tuple[str, str], float] = {}
    for key, v in buckets.items():
        n_recent = int(v["recent_n"])
        n_prior = int(v["prior_n"])
        if (n_recent + n_prior) < min_samples:
            continue
        recent_epc = (v["recent_epc"] / n_recent) if n_recent > 0 else 0.0
        recent_cvr = (v["recent_cvr"] / n_recent) if n_recent > 0 else 0.0
        prior_epc = (v["prior_epc"] / n_prior) if n_prior > 0 else recent_epc
        prior_cvr = (v["prior_cvr"] / n_prior) if n_prior > 0 else recent_cvr
        scores[key] = _compute_trend_score(
            recent_epc=recent_epc, prior_epc=prior_epc, recent_cvr=recent_cvr, prior_cvr=prior_cvr
        )

    draft_rows = (
        session.execute(select(ContentItem).where(ContentItem.status == "draft").limit(1000))
        .scalars()
        .all()
    )
    scored = 0
    for row in draft_rows:
        key = _extract_offer_angle_key(row.machine_meta or {})
        if key is None:
            continue
        if key not in scores:
            continue
        meta = dict(row.machine_meta or {})
        meta["offer_angle_score"] = float(scores[key])
        meta["offer_angle_score_updated_at"] = now.isoformat()
        row.machine_meta = meta
        attributes.flag_modified(row, "machine_meta")
        scored += 1

    session.flush()
    return {"scored_drafts": int(scored), "keys_evaluated": int(len(scores))}
