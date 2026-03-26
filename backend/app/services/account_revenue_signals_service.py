"""Promote account stages when the revenue loop proves traction (sync Session)."""

from __future__ import annotations

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.account import Account
from app.models.account_stage_history import AccountStageHistory
from app.models.enums import AccountOperatingMode, AccountStage
from app.models.revenue_loop import ContentItem
from app.services.account_lifecycle import CADENCE_RULES, VALID_TRANSITIONS

logger = structlog.get_logger()


def _transition(
    session: Session,
    account: Account,
    *,
    to_stage: str,
    reason: str,
) -> bool:
    current = account.stage
    allowed = VALID_TRANSITIONS.get(current, set())
    if to_stage not in allowed or to_stage == current:
        return False

    account.stage = to_stage
    if to_stage in {AccountStage.PAUSED.value, AccountStage.ARCHIVED.value}:
        account.operating_mode = AccountOperatingMode.PAUSED.value
    elif to_stage == AccountStage.RECOVERY.value:
        account.operating_mode = AccountOperatingMode.RECOVERY.value
    else:
        account.operating_mode = AccountOperatingMode.NORMAL.value

    cfg = dict(account.config or {})
    cfg["cadence_rules"] = CADENCE_RULES[to_stage]
    account.config = cfg

    session.add(
        AccountStageHistory(
            account_id=account.id,
            from_stage=current,
            to_stage=to_stage,
            reason=reason,
            changed_by_id=None,
        )
    )
    return True


def apply_revenue_based_stage_nudges(session: Session) -> dict[str, int]:
    if not settings.REVENUE_LOOP_STAGE_AUTO_PROMOTE_ENABLED:
        return {"skipped": 1, "promoted": 0}

    min_profit = max(0, int(settings.REVENUE_LOOP_STAGE_PROMOTE_MIN_PROFIT_CENTS))
    min_conv = max(1, int(settings.REVENUE_LOOP_STAGE_PROMOTE_MIN_CONVERSIONS))
    scale_mult = max(2, int(settings.REVENUE_LOOP_STAGE_SCALE_PROFIT_MULTIPLIER))

    promoted = 0
    accounts = session.scalars(select(Account).where(Account.is_active.is_(True))).all()
    for acc in accounts:
        revenue_c, cost_c, conv = session.execute(
            select(
                func.coalesce(func.sum(ContentItem.revenue_cents), 0),
                func.coalesce(func.sum(ContentItem.cost_cents), 0),
                func.coalesce(func.sum(ContentItem.attributed_conversions), 0),
            ).where(ContentItem.account_id == acc.id)
        ).one()

        profit = int(revenue_c) - int(cost_c)
        conversions = int(conv)

        if profit < min_profit or conversions < min_conv:
            continue

        target: str | None = None
        if acc.stage == AccountStage.WARMING.value:
            target = AccountStage.ACTIVE.value
        elif acc.stage == AccountStage.ACTIVE.value and profit >= min_profit * scale_mult:
            target = AccountStage.SCALING.value

        if target and _transition(session, acc, to_stage=target, reason="revenue_loop_signals"):
            promoted += 1
            logger.info(
                "account_stage_revenue_nudge",
                account_id=str(acc.id),
                to_stage=target,
                profit_cents=profit,
                conversions=conversions,
            )

    return {"promoted": promoted}
