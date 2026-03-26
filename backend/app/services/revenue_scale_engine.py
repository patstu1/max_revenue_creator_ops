"""
Advanced revenue scaling intelligence: multi-factor segment scoring, portfolio risk,
velocity, saturation, and readiness — advisory outputs for capital and creator-fleet decisions.
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.niche import Niche
from app.models.platform import Platform
from app.models.revenue_event import RevenueEvent
from app.models.trend_item import TrendItem
from app.services.account_lifecycle import demand_forecast

W_DEMAND = 0.26
W_TREND_VELOCITY = 0.18
W_REVENUE_VELOCITY = 0.18
W_REVENUE_INTENSITY = 0.12
W_GAP_SATURATION = 0.14
W_READINESS = 0.12

STAGE_WEIGHTS: dict[str, float] = {
    "planned": 0.08,
    "pending_creation": 0.12,
    "created": 0.18,
    "warming": 0.55,
    "active": 1.0,
    "scaling": 1.0,
    "mature": 0.85,
    "recovery": 0.35,
    "paused": 0.0,
    "archived": 0.0,
}


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _safe_div(num: float, den: float) -> float:
    if den == 0 or den == 0.0:
        return 0.0
    return num / den


def _percentile_rank(value: float, population: list[float]) -> float:
    if not population:
        return 0.5
    below = sum(1 for p in population if p < value)
    return _clamp(below / len(population), 0.0, 1.0)


def _parse_uuid(val: str | None) -> uuid.UUID | None:
    if not val:
        return None
    try:
        return uuid.UUID(str(val))
    except ValueError:
        return None


async def _trend_segment_counts(
    session: AsyncSession,
    start: datetime,
    end: datetime,
) -> dict[tuple[uuid.UUID | None, uuid.UUID | None], dict[str, float]]:
    q = (
        select(
            TrendItem.platform_id,
            TrendItem.niche_id,
            func.count(TrendItem.id).label("cnt"),
            func.avg(TrendItem.trending_score).label("avg_sc"),
        )
        .where(TrendItem.created_at >= start, TrendItem.created_at < end)
        .group_by(TrendItem.platform_id, TrendItem.niche_id)
    )
    try:
        rows = (await session.execute(q)).all()
    except ProgrammingError:
        return {}
    out: dict[tuple, dict[str, float]] = {}
    for row in rows:
        key = (row.platform_id, row.niche_id)
        out[key] = {"count": float(row.cnt or 0), "avg_score": float(row.avg_sc or 0)}
    return out


async def _revenue_by_segment(
    session: AsyncSession,
    start: datetime,
    end: datetime,
) -> dict[tuple[uuid.UUID | None, uuid.UUID | None], float]:
    q = (
        select(
            Account.platform_id,
            Account.niche_id,
            func.coalesce(func.sum(RevenueEvent.amount), 0),
        )
        .select_from(RevenueEvent)
        .join(Account, RevenueEvent.account_id == Account.id)
        .where(
            RevenueEvent.recorded_at >= start,
            RevenueEvent.recorded_at < end,
            RevenueEvent.account_id.is_not(None),
        )
        .group_by(Account.platform_id, Account.niche_id)
    )
    try:
        rows = (await session.execute(q)).all()
    except ProgrammingError:
        return {}
    return {(row[0], row[1]): float(row[2] or 0) for row in rows}


async def _accounts_detail_by_segment(
    session: AsyncSession,
) -> dict[tuple[uuid.UUID | None, uuid.UUID | None], dict[str, Any]]:
    q = (
        select(Account.platform_id, Account.niche_id, Account.stage, func.count(Account.id))
        .where(Account.is_active.is_(True))
        .group_by(Account.platform_id, Account.niche_id, Account.stage)
    )
    try:
        rows = (await session.execute(q)).all()
    except ProgrammingError:
        return {}
    agg: dict[tuple, dict[str, Any]] = {}
    for platform_id, niche_id, stage, cnt in rows:
        key = (platform_id, niche_id)
        if key not in agg:
            agg[key] = {"total": 0, "weighted_readiness": 0.0, "stages": {}}
        n = int(cnt or 0)
        agg[key]["total"] += n
        w = STAGE_WEIGHTS.get(str(stage), 0.2)
        agg[key]["weighted_readiness"] += w * n
        agg[key]["stages"][str(stage)] = n
    for k in agg:
        t = max(agg[k]["total"], 1)
        agg[k]["readiness_score"] = _clamp(agg[k]["weighted_readiness"] / t, 0.0, 1.0)
    return agg


async def compute_revenue_scale_intelligence(session: AsyncSession) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    d7 = now - timedelta(days=7)
    d14 = now - timedelta(days=14)

    base_forecast = await demand_forecast(session)
    trend_recent = await _trend_segment_counts(session, d7, now)
    trend_prev = await _trend_segment_counts(session, d14, d7)
    rev_recent = await _revenue_by_segment(session, d7, now)
    rev_prev = await _revenue_by_segment(session, d14, d7)
    acc_map = await _accounts_detail_by_segment(session)

    platforms = {p.id: p for p in (await session.execute(select(Platform))).scalars().all()}
    niches = {n.id: n for n in (await session.execute(select(Niche))).scalars().all()}

    keys: set[tuple[uuid.UUID | None, uuid.UUID | None]] = set()
    for row in base_forecast:
        keys.add(
            (
                _parse_uuid(row.get("platform_id")),
                _parse_uuid(row.get("niche_id")),
            )
        )
    keys |= set(trend_recent.keys()) | set(trend_prev.keys()) | set(rev_recent.keys()) | set(acc_map.keys())

    demand_by_key: dict[tuple, dict] = {}
    for row in base_forecast:
        k = (_parse_uuid(row.get("platform_id")), _parse_uuid(row.get("niche_id")))
        demand_by_key[k] = row

    raw_rows: list[dict[str, Any]] = []

    for key in keys:
        pid, nid = key
        pl = platforms.get(pid) if pid else None
        nc = niches.get(nid) if nid else None
        platform_name = pl.name if pl else "Unknown"
        niche_name = nc.name if nc else "General"

        drow = demand_by_key.get(key, {})
        demand_score = float(drow.get("demand_score", 0) or 0)
        rec_raw = int(drow.get("recommended_new_accounts", 0) or 0)
        active_c = int(
            drow.get("active_account_count", 0) or acc_map.get(key, {}).get("total", 0) or 0
        )

        tr = trend_recent.get(key, {"count": 0.0, "avg_score": 0.0})
        tp = trend_prev.get(key, {"count": 0.0, "avg_score": 0.0})
        c_now, c_prev = tr["count"], tp["count"]
        trend_vel = _clamp(_safe_div(c_now - c_prev, max(c_prev, 1.0)), -1.5, 1.5)

        rr = float(rev_recent.get(key, 0.0))
        rp = float(rev_prev.get(key, 0.0))
        rev_vel = _clamp(_safe_div(rr - rp, max(rp, 1.0)), -1.5, 1.5)

        rpa = _safe_div(rr, max(active_c, 1))
        readiness = float(acc_map.get(key, {}).get("readiness_score", 0.25))

        headroom = max(rec_raw, 1)
        saturation_score = _clamp(
            1.0 - _safe_div(active_c, max(active_c + headroom, 1)), 0.0, 1.0
        )

        conf = _clamp(
            math.log1p(c_now + 1) / 5.0 * 0.5
            + (1.0 if rr > 0 else 0.0) * 0.25
            + (1.0 if active_c > 0 else 0.0) * 0.25,
            0.15,
            1.0,
        )

        demand_norm = min(demand_score, 100.0) / 100.0
        trend_v_norm = (math.tanh(trend_vel) + 1.0) / 2.0
        rev_v_norm = (math.tanh(rev_vel) + 1.0) / 2.0
        gap_norm = _clamp(_safe_div(rec_raw, max(headroom + active_c, 1)), 0.0, 1.0)

        raw_rows.append({
            "key": key,
            "platform_id": str(pid) if pid else None,
            "niche_id": str(nid) if nid else None,
            "platform_name": platform_name,
            "niche_name": niche_name,
            "demand_score": demand_score,
            "demand_norm": demand_norm,
            "trend_vel": trend_vel,
            "trend_v_norm": trend_v_norm,
            "rev_vel": rev_vel,
            "rev_v_norm": rev_v_norm,
            "rpa": rpa,
            "gap_norm": gap_norm,
            "readiness": readiness,
            "saturation": saturation_score,
            "conf": conf,
            "rec_raw": rec_raw,
            "active_c": active_c,
            "rr": rr,
            "drow": drow,
        })

    rpa_all = [r["rpa"] for r in raw_rows]

    scored: list[dict[str, Any]] = []
    for r in raw_rows:
        rev_i_norm = _percentile_rank(r["rpa"], rpa_all)
        composite = (
            r["demand_norm"] * W_DEMAND
            + r["trend_v_norm"] * W_TREND_VELOCITY
            + r["rev_v_norm"] * W_REVENUE_VELOCITY
            + rev_i_norm * W_REVENUE_INTENSITY
            + r["gap_norm"] * W_GAP_SATURATION
            + r["readiness"] * W_READINESS
        )
        adj = composite * (0.65 + 0.35 * r["conf"])
        scored.append({**r, "rev_i_norm": rev_i_norm, "composite_scale_score": round(adj * 100.0, 2)})

    scored.sort(key=lambda x: x["composite_scale_score"], reverse=True)

    total_rev = sum(rev_recent.values()) or 1.0
    shares = [(s["rr"] / total_rev) ** 2 for s in scored if s["rr"] > 0]
    hhi = float(sum(shares)) if shares else 0.0
    top_share = max((s["rr"] / total_rev for s in scored), default=0.0)

    w_den = sum(s["rr"] for s in scored) or 1.0
    gtv = sum(s["trend_vel"] * s["rr"] for s in scored) / w_den
    if gtv > 0.15:
        global_trend = "accelerating"
    elif gtv < -0.1:
        global_trend = "cooling"
    else:
        global_trend = "stable"

    out_segments: list[dict[str, Any]] = []
    for s in scored[:50]:
        score = s["composite_scale_score"]
        tier = "hold"
        if score >= 85:
            tier = "S"
        elif score >= 72:
            tier = "A"
        elif score >= 58:
            tier = "B"
        elif score >= 42:
            tier = "C"

        rec = s["rec_raw"]
        boost = math.sqrt(max(score, 1.0) / 100.0)
        point = max(0, int(round(rec * boost)))
        if score >= 70 and point == 0 and rec == 0 and s["demand_norm"] > 0.55:
            point = 1

        action = "maintain"
        if score >= 72 and (point > 0 or s["rev_vel"] > 0.2):
            action = "aggressive_scale" if tier in ("S", "A") else "scale"
        elif score >= 55 and point > 0:
            action = "scale"
        elif score < 38 and s["saturation"] > 0.85 and s["rev_vel"] < 0:
            action = "consolidate"
        elif score < 35:
            action = "hold"

        risk_notes: list[str] = []
        if s["conf"] < 0.35:
            risk_notes.append("Low signal volume — validate before scaling spend or new accounts.")
        if s["trend_vel"] < -0.3:
            risk_notes.append("Trend momentum negative vs prior week.")
        if s["rev_vel"] < -0.2 and s["rr"] > 0:
            risk_notes.append("Revenue decelerating in this segment.")

        out_segments.append({
            "platform_id": s["platform_id"],
            "niche_id": s["niche_id"],
            "platform_name": s["platform_name"],
            "niche_name": s["niche_name"],
            "composite_scale_score": score,
            "tier": tier,
            "recommended_action": action,
            "confidence": round(s["conf"], 3),
            "signals": {
                "demand_score": round(s["demand_score"], 2),
                "trend_velocity": round(s["trend_vel"], 4),
                "revenue_velocity": round(s["rev_vel"], 4),
                "revenue_7d": round(s["rr"], 2),
                "revenue_per_active_account_7d": round(s["rpa"], 4),
                "active_accounts": s["active_c"],
                "saturation_index": round(s["saturation"], 3),
                "readiness_score": round(s["readiness"], 3),
                "recommended_new_accounts_raw": rec,
            },
            "suggested_new_accounts": {
                "point_estimate": point,
                "range_low": max(0, point - 1),
                "range_high": point + 2,
            },
            "risk_notes": risk_notes,
        })

    primary = out_segments[0] if out_segments else None
    div_warn = None
    if hhi > 0.35 and top_share > 0.45:
        div_warn = "Revenue is concentrated in few segments — consider diversification or hedged bets."

    # Hypothetical cross-segment budget split (softmax on scores) — advisory only, 1M cent reference
    ref_budget_cents = 100_000_000  # $1.00M reference (cents) for hypothetical split
    hypo: list[dict[str, Any]] = []
    if out_segments:
        top_k = out_segments[:12]
        raw = [max(s["composite_scale_score"], 0.5) for s in top_k]
        m = max(raw)
        exps = [math.exp((x - m) / 18.0) for x in raw]
        es = sum(exps) or 1.0
        shares = [e / es for e in exps]
        for i, s in enumerate(top_k):
            hypo.append({
                "platform_name": s["platform_name"],
                "niche_name": s["niche_name"],
                "share_of_budget": round(shares[i], 5),
                "allocated_cents_reference": int(ref_budget_cents * shares[i]),
                "tier": s["tier"],
            })

    return {
        "engine_version": 2,
        "generated_at": now.isoformat(),
        "weights": {
            "demand": W_DEMAND,
            "trend_velocity": W_TREND_VELOCITY,
            "revenue_velocity": W_REVENUE_VELOCITY,
            "revenue_intensity": W_REVENUE_INTENSITY,
            "gap_saturation": W_GAP_SATURATION,
            "readiness": W_READINESS,
        },
        "portfolio": {
            "total_revenue_7d": round(float(sum(rev_recent.values())), 2),
            "revenue_concentration_hhi": round(hhi, 4),
            "top_segment_revenue_share": round(top_share, 4),
            "global_trend_momentum": global_trend,
            "global_trend_velocity_weighted": round(gtv, 4),
        },
        "segments_ranked": out_segments,
        "executive_summary": {
            "primary_opportunity": primary,
            "diversification_warning": div_warn,
        },
        "hypothetical_budget_allocation": {
            "reference_total_cents": ref_budget_cents,
            "method": "softmax_temperature_18_on_composite_score_top_12",
            "segments": hypo,
        },
    }
