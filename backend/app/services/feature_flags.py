from sqlalchemy.ext.asyncio import AsyncSession

from app.services.settings_service import get_setting_by_key, upsert_setting

DEFAULT_FEATURE_FLAGS = {
    "trend_ingestion": {
        "label": "Trend Ingestion",
        "description": "Enable automated trend ingestion jobs",
        "default": False,
    },
    "pattern_extraction": {
        "label": "Pattern Extraction",
        "description": "Enable automated pattern extraction and clustering jobs",
        "default": True,
    },
    "content_generation": {
        "label": "Content Generation",
        "description": "Enable AI content generation engine",
        "default": False,
    },
    "media_pipeline": {
        "label": "Media Pipeline",
        "description": "Enable media rendering pipeline (FFmpeg)",
        "default": False,
    },
    "auto_publishing": {
        "label": "Auto Publishing",
        "description": "Enable automated content distribution",
        "default": False,
    },
    "optimization_engine": {
        "label": "Optimization Engine",
        "description": "Enable nightly optimization and scoring runs",
        "default": False,
    },
    "click_tracking": {
        "label": "Click Tracking",
        "description": "Enable click and conversion event tracking",
        "default": True,
    },
    "health_monitoring": {
        "label": "Health Monitoring",
        "description": "Enable account health score monitoring",
        "default": True,
    },
    "split_testing": {
        "label": "A/B Split Testing",
        "description": "Enable A/B split test creation and automated evaluation",
        "default": False,
    },
    "offer_rotation": {
        "label": "Offer Rotation",
        "description": "Enable dynamic offer rotation based on EPC and fatigue detection",
        "default": False,
    },
    "posting_optimizer": {
        "label": "Posting Time Optimizer",
        "description": "Enable per-account optimal posting time analysis",
        "default": False,
    },
    "hook_mutations": {
        "label": "Hook Mutations",
        "description": "Enable AI-powered hook variation generation from winners",
        "default": False,
    },
    "email_capture": {
        "label": "Email Capture",
        "description": "Enable email/SMS subscriber capture and drip sequences",
        "default": False,
    },
    "multi_offer": {
        "label": "Multi-Offer Pages",
        "description": "Enable multi-offer stacking on landing pages with EPC-based ranking",
        "default": False,
    },
    "pixel_tracking": {
        "label": "Pixel Tracking",
        "description": "Enable retargeting pixel injection on landing pages",
        "default": False,
    },
    "batch_generation": {
        "label": "Batch Content Generation",
        "description": "Enable high-volume batch content generation (50-500 packages per job)",
        "default": False,
    },
    "hook_intelligence": {
        "label": "Hook Intelligence",
        "description": "Enable hook template management, variation engine, and performance tracking",
        "default": False,
    },
    "psychology_engine": {
        "label": "Psychology Engine",
        "description": "Enable psychology profiles, persuasion angles, and content enrichment",
        "default": False,
    },
    "avatar_engine": {
        "label": "Avatar Engine",
        "description": "Enable avatar video generation via HeyGen/Synthesia providers",
        "default": False,
    },
    "funnel_engine": {
        "label": "Funnel Engine",
        "description": "Enable funnel selection, optimization, and conversion tracking",
        "default": False,
    },
    "trend_scoring": {
        "label": "Trend Scoring",
        "description": "Enable advanced trend scoring with freshness, velocity, and buyer intent",
        "default": False,
    },
    "watchlists": {
        "label": "Watchlists",
        "description": "Enable keyword/niche/platform watchlists for automated trend ingestion",
        "default": False,
    },
    "paid_ads": {
        "label": "Paid Amplification",
        "description": "Enable winner-to-ad promotion, ROAS tracking, and auto-scale/kill on Meta/TikTok/Google Ads",
        "default": False,
    },
    "ltv_offers": {
        "label": "High-Ticket / LTV Offers",
        "description": "Enable offer tiers, backend offer chains, subscription tracking, and LTV cohort analysis",
        "default": False,
    },
    "sms_engine": {
        "label": "SMS Engine",
        "description": "Enable SMS subscriber capture, Twilio-backed sequences, and SMS monetization",
        "default": False,
    },
    "account_fleet": {
        "label": "Account Fleet",
        "description": "Enable multi-account fleet management, winner cloning across accounts/languages/geos",
        "default": False,
    },
    "revenue_orchestrator": {
        "label": "Revenue Orchestrator Loop",
        "description": "Periodic snapshot of revenue/trend/account signals into audit trail (central loop)",
        "default": True,
    },
    "owned_distribution": {
        "label": "Owned Distribution Engine",
        "description": "Newsletter, web push, content hub, and scheduled owned campaigns (Celery)",
        "default": True,
    },
    "product_engine": {
        "label": "Product Engine",
        "description": "Digital products, bundles, upsells, Stripe sync, and capital allocation",
        "default": True,
    },
    "intelligent_ops": {
        "label": "Intelligent Ops Master Cycle",
        "description": "Unified policy-driven automation cycle (snapshot + optional chained engines)",
        "default": True,
    },
    "ops_advisor": {
        "label": "AI Ops Advisor",
        "description": "Daily monitoring digest, rule-based alerts, optional LLM brief, email/webhook notify",
        "default": True,
    },
}

FLAG_KEY_PREFIX = "feature."


def _flag_key(name: str) -> str:
    return f"{FLAG_KEY_PREFIX}{name}"


async def get_all_flags(session: AsyncSession) -> list[dict]:
    flags = []
    for name, definition in DEFAULT_FEATURE_FLAGS.items():
        setting = await get_setting_by_key(session, _flag_key(name))
        enabled = definition["default"]
        if setting is not None:
            enabled = setting.value.get("enabled", definition["default"])
        flags.append({
            "name": name,
            "label": definition["label"],
            "description": definition["description"],
            "enabled": enabled,
        })
    return flags


async def get_flag(session: AsyncSession, name: str) -> bool:
    definition = DEFAULT_FEATURE_FLAGS.get(name)
    if definition is None:
        return False
    setting = await get_setting_by_key(session, _flag_key(name))
    if setting is None:
        return definition["default"]
    return setting.value.get("enabled", definition["default"])


async def set_flag(session: AsyncSession, name: str, enabled: bool) -> dict:
    definition = DEFAULT_FEATURE_FLAGS.get(name)
    if definition is None:
        raise ValueError(f"Unknown feature flag: {name}")

    await upsert_setting(
        session,
        key=_flag_key(name),
        value={"enabled": enabled},
        category="feature_flags",
        description=definition["description"],
        is_secret=False,
    )
    return {
        "name": name,
        "label": definition["label"],
        "description": definition["description"],
        "enabled": enabled,
    }


async def initialize_flags(session: AsyncSession) -> int:
    created = 0
    for name, definition in DEFAULT_FEATURE_FLAGS.items():
        existing = await get_setting_by_key(session, _flag_key(name))
        if existing is None:
            await upsert_setting(
                session,
                key=_flag_key(name),
                value={"enabled": definition["default"]},
                category="feature_flags",
                description=definition["description"],
                is_secret=False,
            )
            created += 1
    return created


async def apply_max_revenue_profile(session: AsyncSession) -> int:
    """Enable every registered feature flag (aggressive revenue mode)."""
    n = 0
    for name in DEFAULT_FEATURE_FLAGS:
        await set_flag(session, name, True)
        n += 1
    return n
