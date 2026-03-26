"""Master automation policy (stored in system_settings, no extra migration)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.settings_service import get_raw_value, upsert_setting

POLICY_KEY = "automation.master_policy"

DEFAULT_MASTER_POLICY: dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "safe_mode": False,
    "execute_pipeline": True,
    "eligible_stages": [
        "warming",
        "active",
        "scaling",
        "mature",
    ],
    "max_assignments_per_cycle": 100,
    "chain": {
        "revenue_snapshot": True,
        "distribution_auto_assign": False,
        "trend_ingestion": False,
    },
}


def _deep_merge(base: dict, override: dict | None) -> dict:
    if not override:
        return deepcopy(base)
    out = deepcopy(base)
    for k, v in override.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = deepcopy(v) if isinstance(v, dict) else v
    return out


async def get_master_policy(session: AsyncSession) -> dict[str, Any]:
    raw = await get_raw_value(session, POLICY_KEY)
    if not isinstance(raw, dict):
        return deepcopy(DEFAULT_MASTER_POLICY)
    return _deep_merge(DEFAULT_MASTER_POLICY, raw)


async def set_master_policy(session: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    current = await get_master_policy(session)
    merged = _deep_merge(current, payload)
    await upsert_setting(
        session,
        key=POLICY_KEY,
        value=merged,
        category="automation",
        description="Master automation policy: safe_mode, chain steps, stage gates",
        is_secret=False,
    )
    return merged
