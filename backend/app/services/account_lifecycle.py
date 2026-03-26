import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.account_stage_history import AccountStageHistory
from app.models.enums import AccountOperatingMode, AccountStage
from app.models.niche import Niche
from app.models.platform import Platform
from app.models.trend_item import TrendItem

STAGE_ORDER = [
    AccountStage.PLANNED.value,
    AccountStage.PENDING_CREATION.value,
    AccountStage.CREATED.value,
    AccountStage.WARMING.value,
    AccountStage.ACTIVE.value,
    AccountStage.SCALING.value,
    AccountStage.MATURE.value,
    AccountStage.RECOVERY.value,
    AccountStage.PAUSED.value,
    AccountStage.ARCHIVED.value,
]

VALID_TRANSITIONS = {
    AccountStage.PLANNED.value: {
        AccountStage.PENDING_CREATION.value,
        AccountStage.ARCHIVED.value,
    },
    AccountStage.PENDING_CREATION.value: {
        AccountStage.CREATED.value,
        AccountStage.PAUSED.value,
        AccountStage.ARCHIVED.value,
    },
    AccountStage.CREATED.value: {
        AccountStage.WARMING.value,
        AccountStage.PAUSED.value,
        AccountStage.ARCHIVED.value,
    },
    AccountStage.WARMING.value: {
        AccountStage.ACTIVE.value,
        AccountStage.RECOVERY.value,
        AccountStage.PAUSED.value,
    },
    AccountStage.ACTIVE.value: {
        AccountStage.SCALING.value,
        AccountStage.RECOVERY.value,
        AccountStage.PAUSED.value,
    },
    AccountStage.SCALING.value: {
        AccountStage.MATURE.value,
        AccountStage.RECOVERY.value,
        AccountStage.PAUSED.value,
    },
    AccountStage.MATURE.value: {
        AccountStage.SCALING.value,
        AccountStage.RECOVERY.value,
        AccountStage.PAUSED.value,
        AccountStage.ARCHIVED.value,
    },
    AccountStage.RECOVERY.value: {
        AccountStage.WARMING.value,
        AccountStage.ACTIVE.value,
        AccountStage.PAUSED.value,
    },
    AccountStage.PAUSED.value: {
        AccountStage.RECOVERY.value,
        AccountStage.WARMING.value,
        AccountStage.ARCHIVED.value,
    },
    AccountStage.ARCHIVED.value: set(),
}

CADENCE_RULES = {
    AccountStage.PLANNED.value: {"min_posts_per_day": 0, "max_posts_per_day": 0},
    AccountStage.PENDING_CREATION.value: {"min_posts_per_day": 0, "max_posts_per_day": 0},
    AccountStage.CREATED.value: {"min_posts_per_day": 0, "max_posts_per_day": 1},
    AccountStage.WARMING.value: {"min_posts_per_day": 1, "max_posts_per_day": 2},
    AccountStage.ACTIVE.value: {"min_posts_per_day": 1, "max_posts_per_day": 3},
    AccountStage.SCALING.value: {"min_posts_per_day": 2, "max_posts_per_day": 5},
    AccountStage.MATURE.value: {"min_posts_per_day": 1, "max_posts_per_day": 4},
    AccountStage.RECOVERY.value: {"min_posts_per_day": 0, "max_posts_per_day": 1},
    AccountStage.PAUSED.value: {"min_posts_per_day": 0, "max_posts_per_day": 0},
    AccountStage.ARCHIVED.value: {"min_posts_per_day": 0, "max_posts_per_day": 0},
}

ELIGIBILITY_RULES = {
    AccountStage.PLANNED.value: {"can_publish": False, "allowed_content_statuses": []},
    AccountStage.PENDING_CREATION.value: {"can_publish": False, "allowed_content_statuses": []},
    AccountStage.CREATED.value: {"can_publish": False, "allowed_content_statuses": ["approved"]},
    AccountStage.WARMING.value: {"can_publish": True, "allowed_content_statuses": ["approved"]},
    AccountStage.ACTIVE.value: {"can_publish": True, "allowed_content_statuses": ["approved", "generated"]},
    AccountStage.SCALING.value: {"can_publish": True, "allowed_content_statuses": ["approved", "generated"]},
    AccountStage.MATURE.value: {"can_publish": True, "allowed_content_statuses": ["approved", "generated"]},
    AccountStage.RECOVERY.value: {"can_publish": True, "allowed_content_statuses": ["approved"]},
    AccountStage.PAUSED.value: {"can_publish": False, "allowed_content_statuses": []},
    AccountStage.ARCHIVED.value: {"can_publish": False, "allowed_content_statuses": []},
}

DEFAULT_SETUP_CHECKLIST = [
    {"id": "email_created", "label": "Create account email", "done": False, "required": True},
    {"id": "profile_image", "label": "Upload branded profile image", "done": False, "required": True},
    {"id": "bio_optimized", "label": "Write bio with CTA", "done": False, "required": True},
    {"id": "tracking_links", "label": "Attach tracked affiliate links", "done": False, "required": True},
    {"id": "security_2fa", "label": "Enable 2FA", "done": False, "required": True},
]


def _default_checklist() -> list[dict]:
    return [dict(item) for item in DEFAULT_SETUP_CHECKLIST]


async def list_accounts(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    search: str | None,
    stage: str | None,
    platform_id: uuid.UUID | None,
    niche_id: uuid.UUID | None,
) -> tuple[list[Account], int]:
    count_stmt = select(func.count(Account.id))
    data_stmt = select(Account).order_by(desc(Account.created_at))

    if search:
        like = f"%{search}%"
        count_stmt = count_stmt.where(
            Account.username.ilike(like) | Account.display_name.ilike(like)
        )
        data_stmt = data_stmt.where(
            Account.username.ilike(like) | Account.display_name.ilike(like)
        )
    if stage:
        count_stmt = count_stmt.where(Account.stage == stage)
        data_stmt = data_stmt.where(Account.stage == stage)
    if platform_id:
        count_stmt = count_stmt.where(Account.platform_id == platform_id)
        data_stmt = data_stmt.where(Account.platform_id == platform_id)
    if niche_id:
        count_stmt = count_stmt.where(Account.niche_id == niche_id)
        data_stmt = data_stmt.where(Account.niche_id == niche_id)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def create_account(session: AsyncSession, payload: dict) -> Account:
    config = dict(payload.get("config") or {})
    config.setdefault("setup_checklist", _default_checklist())
    config.setdefault("planning", {})
    config.setdefault("warmup_schedule", [])
    config.setdefault("cadence_rules", CADENCE_RULES.get(payload.get("stage", AccountStage.PLANNED.value), {}))
    payload["config"] = config

    account = Account(**payload)
    session.add(account)
    await session.flush()

    history = AccountStageHistory(
        account_id=account.id,
        from_stage=None,
        to_stage=account.stage,
        reason="account_created",
        changed_by_id=None,
    )
    session.add(history)
    await session.commit()
    await session.refresh(account)
    return account


async def get_account(session: AsyncSession, account_id: uuid.UUID) -> Account | None:
    return (await session.execute(select(Account).where(Account.id == account_id))).scalar_one_or_none()


async def update_account(session: AsyncSession, account_id: uuid.UUID, payload: dict) -> Account | None:
    account = await get_account(session, account_id)
    if account is None:
        return None
    for key, value in payload.items():
        setattr(account, key, value)
    await session.commit()
    await session.refresh(account)
    return account


async def delete_account(session: AsyncSession, account_id: uuid.UUID) -> bool:
    account = await get_account(session, account_id)
    if account is None:
        return False
    await session.delete(account)
    await session.commit()
    return True


async def transition_stage(
    session: AsyncSession,
    *,
    account_id: uuid.UUID,
    to_stage: str,
    reason: str | None,
    changed_by_id: uuid.UUID | None,
) -> Account:
    account = await get_account(session, account_id)
    if account is None:
        raise ValueError("Account not found")
    current = account.stage
    if to_stage not in STAGE_ORDER:
        raise ValueError(f"Invalid stage: {to_stage}")
    allowed = VALID_TRANSITIONS.get(current, set())
    if to_stage not in allowed and to_stage != current:
        raise ValueError(f"Invalid transition from {current} to {to_stage}")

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

    history = AccountStageHistory(
        account_id=account.id,
        from_stage=current,
        to_stage=to_stage,
        reason=reason,
        changed_by_id=changed_by_id,
    )
    session.add(history)
    await session.commit()
    await session.refresh(account)
    return account


def generate_warmup_schedule(
    *,
    start_date: datetime | None = None,
    days: int = 14,
) -> list[dict]:
    start = (start_date or datetime.now(timezone.utc)).date()
    schedule = []
    for idx in range(days):
        day = start + timedelta(days=idx)
        if idx < 3:
            posts = 0
            tasks = ["Profile tune-up", "Engage with 10 niche posts"]
        elif idx < 7:
            posts = 1
            tasks = ["Publish 1 low-risk post", "Reply to comments"]
        elif idx < 11:
            posts = 1
            tasks = ["Publish 1 post", "Cross-engage with 15 accounts"]
        else:
            posts = 2
            tasks = ["Publish 2 posts", "Track retention and watch time"]
        schedule.append(
            {
                "day_index": idx + 1,
                "date": day.isoformat(),
                "target_posts": posts,
                "tasks": tasks,
            }
        )
    return schedule


async def apply_warmup_schedule(
    session: AsyncSession,
    *,
    account_id: uuid.UUID,
    days: int = 14,
) -> Account:
    account = await get_account(session, account_id)
    if account is None:
        raise ValueError("Account not found")
    cfg = dict(account.config or {})
    cfg["warmup_schedule"] = generate_warmup_schedule(days=days)
    cfg["cadence_rules"] = CADENCE_RULES.get(account.stage, {})
    account.config = cfg
    await session.commit()
    await session.refresh(account)
    return account


async def update_setup_checklist(
    session: AsyncSession,
    *,
    account_id: uuid.UUID,
    checklist: list[dict],
) -> Account:
    account = await get_account(session, account_id)
    if account is None:
        raise ValueError("Account not found")
    cfg = dict(account.config or {})
    cfg["setup_checklist"] = checklist
    account.config = cfg
    await session.commit()
    await session.refresh(account)
    return account


async def update_planning_workflow(
    session: AsyncSession,
    *,
    account_id: uuid.UUID,
    planning: dict,
) -> Account:
    account = await get_account(session, account_id)
    if account is None:
        raise ValueError("Account not found")
    cfg = dict(account.config or {})
    cfg["planning"] = planning
    account.config = cfg
    await session.commit()
    await session.refresh(account)
    return account


async def account_history(session: AsyncSession, account_id: uuid.UUID) -> list[AccountStageHistory]:
    stmt = (
        select(AccountStageHistory)
        .where(AccountStageHistory.account_id == account_id)
        .order_by(desc(AccountStageHistory.created_at))
    )
    return (await session.execute(stmt)).scalars().all()


async def stage_board(session: AsyncSession) -> dict:
    rows = (await session.execute(select(Account).order_by(Account.created_at.asc()))).scalars().all()
    board = {stage: [] for stage in STAGE_ORDER}
    for acc in rows:
        board.setdefault(acc.stage, []).append(acc)
    return board


async def pending_creation_queue(session: AsyncSession) -> list[Account]:
    stmt = (
        select(Account)
        .where(Account.stage.in_([AccountStage.PLANNED.value, AccountStage.PENDING_CREATION.value]))
        .order_by(Account.created_at.asc())
    )
    return (await session.execute(stmt)).scalars().all()


def eligibility_by_stage(stage: str) -> dict:
    cadence = CADENCE_RULES.get(stage, {"min_posts_per_day": 0, "max_posts_per_day": 0})
    eligibility = ELIGIBILITY_RULES.get(stage, {"can_publish": False, "allowed_content_statuses": []})
    return {
        "stage": stage,
        **eligibility,
        "cadence_rules": cadence,
    }


async def demand_forecast(session: AsyncSession) -> list[dict]:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    trend_rows = (
        await session.execute(
            select(
                TrendItem.platform_id,
                TrendItem.niche_id,
                func.count(TrendItem.id).label("trend_count"),
                func.avg(TrendItem.trending_score).label("avg_trend_score"),
            )
            .where(TrendItem.created_at >= since)
            .group_by(TrendItem.platform_id, TrendItem.niche_id)
        )
    ).all()

    active_accounts = (
        await session.execute(
            select(
                Account.platform_id,
                Account.niche_id,
                func.count(Account.id).label("active_account_count"),
            )
            .where(Account.is_active == True)  # noqa: E712
            .group_by(Account.platform_id, Account.niche_id)
        )
    ).all()
    active_map = {
        (row.platform_id, row.niche_id): int(row.active_account_count or 0)
        for row in active_accounts
    }

    platforms = {
        p.id: p
        for p in (await session.execute(select(Platform))).scalars().all()
    }
    niches = {
        n.id: n
        for n in (await session.execute(select(Niche))).scalars().all()
    }

    forecast = []
    for row in trend_rows:
        key = (row.platform_id, row.niche_id)
        trend_count = int(row.trend_count or 0)
        avg_score = float(row.avg_trend_score or 0.0)
        active_count = active_map.get(key, 0)
        demand_score = round((avg_score * 0.7) + (min(100, trend_count) * 0.3), 2)
        recommended = max(0, int(round(demand_score / 30.0)) - active_count)

        platform = platforms.get(row.platform_id)
        niche = niches.get(row.niche_id) if row.niche_id else None

        forecast.append(
            {
                "platform_id": str(row.platform_id) if row.platform_id else None,
                "platform_name": platform.name if platform else "Unknown",
                "niche_id": str(row.niche_id) if row.niche_id else None,
                "niche_name": niche.name if niche else "General",
                "trend_count_7d": trend_count,
                "avg_trend_score_7d": round(avg_score, 2),
                "active_account_count": active_count,
                "demand_score": demand_score,
                "recommended_new_accounts": recommended,
            }
        )

    forecast.sort(key=lambda item: item["demand_score"], reverse=True)
    return forecast
