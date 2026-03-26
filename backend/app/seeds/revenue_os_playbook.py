"""
Revenue OS — first 3 niches, funnels, offers, and execution playbook (structured).

Idempotent seed: safe to run multiple times (upsert by slug).
Run via: python -m app.seeds.revenue_os_playbook
Or from root seed.py after taxonomy.
"""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.avatar import Funnel
from app.models.niche import Niche
from app.models.offer import Offer
from app.models.product_engine import Product

logger = structlog.get_logger()


async def _products_table_exists(session: AsyncSession) -> bool:
    r = await session.execute(
        text(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = 'products')"
        )
    )
    return bool(r.scalar())


# ── Structured playbook (maps to user-provided execution plan) ─────────────

LANDING_PAGE_BLUEPRINT = {
    "sections": [
        {"id": "hook", "goal": "Stop scrolling + curiosity", "blocks": ["headline", "subheadline", "visual", "cta"]},
        {"id": "pain", "goal": "Make problem feel real", "pattern": "You've probably noticed…", "bullets": 5},
        {"id": "authority", "goal": "Position system as solution", "tone": "simple and confident"},
        {"id": "quiz_entry", "cta": "Get My Personalized Plan", "links_to": "quiz"},
        {"id": "social_proof", "light": True, "lines": ["10,000+ have used this system", "1–2 line testimonials"]},
        {"id": "future_state", "outcomes": ["clearer skin", "sharper features", "more energy", "more income"]},
        {"id": "final_cta", "label": "Start My Plan"},
    ]
}

RESULT_PAGE_BLUEPRINT = {
    "sections": [
        "diagnosis",
        "explanation_simple",
        "emotional_hook",
        "solution",
        "offer_intro",
        "price",
        "cta_unlock",
    ]
}

UPSELL_FLOW = {
    "upsell_1": {
        "name": "Upgrade to Full System",
        "includes": ["deeper protocol", "advanced strategies", "bonus content"],
        "price_add_cents": [3900, 7900],
    },
    "upsell_2": {
        "name": "Done-for-you shortcut",
        "includes": ["templates", "checklists", "quick-start"],
        "price_add_cents": [1900, 3900],
    },
    "downsell": {"name": "Lite version"},
    "subscription": {
        "name": "Monthly Optimization",
        "includes": ["new protocols", "updates", "exclusive content"],
        "monthly_cents": [900, 2900],
        "when": ["after_purchase", "after_upsell_flow"],
    },
}

EMAIL_SEQUENCE_7_DAY = [
    {"day": 1, "theme": "result_explanation"},
    {"day": 2, "theme": "biggest_mistake"},
    {"day": 3, "theme": "quick_win"},
    {"day": 4, "theme": "story"},
    {"day": 5, "theme": "authority"},
    {"day": 6, "theme": "objection_handling"},
    {"day": 7, "theme": "strong_offer"},
]

AI_SALES_SCRIPT = {
    "tone": ["direct", "confident", "not_salesy", "solution_focused"],
    "steps": [
        "identify pain",
        "confirm problem",
        "show outcome",
        "recommend product",
        "remove friction",
    ],
}

CONTENT_RULES = {
    "daily": {"short_videos": [5, 10], "hook_variants": [1, 2]},
    "formats": [
        "You're doing this wrong",
        "Before vs after",
        "Most people don't know this",
        "This changed everything",
    ],
    "every_video_must": [
        "create curiosity",
        "introduce problem",
        "imply solution",
        "drive to quiz",
    ],
}

SCALING_RULES = {
    "do": [
        "repeat winning hook 10x with variations",
        "add 2 more funnels when one wins",
        "introduce subscription after purchase flow",
    ],
    "do_not": ["switch niches too early", "overbuild product"],
}

NICHE_SPECS = [
    {
        "slug": "revenue-os-aesthetics",
        "name": "Aesthetics / Looks / Glow-Up",
        "description": "Facial optimization, glow-up, skincare angles — affiliate + digital + subscription.",
        "hooks": [
            "Most people are aging their face wrong",
            "Your face is inflamed and you don't know it",
        ],
        "quiz_headline": "Get your personalized facial score in 30 seconds",
        "score_label": "facial score",
        "funnel_name": "Aesthetics — Quiz → Email → Product",
        "starter_product": {
            "slug": "facial-optimization-blueprint",
            "name": "Facial Optimization Blueprint",
            "product_type": "digital_guide",
            "price_cents": 2900,
            "includes": ["daily routine", "treatments explained", "supplements", "mistakes to avoid"],
        },
        "offers": [
            {"name": "Skincare / supplements (affiliate)", "offer_type": "affiliate", "payout_type": "per_sale", "amount": 15.0},
            {"name": "Looks protocol (subscription)", "offer_type": "digital_product", "payout_type": "per_sale", "amount": 19.0},
        ],
    },
    {
        "slug": "revenue-os-biohacking",
        "name": "Biohacking / Energy / Longevity",
        "description": "Energy, longevity, supplement stacks — high-ticket friendly.",
        "hooks": [
            "You're using supplements incorrectly",
            "Most people drain energy before noon",
        ],
        "quiz_headline": "Get your personalized energy score in 30 seconds",
        "score_label": "energy score",
        "funnel_name": "Biohacking — Quiz → Email → Product",
        "starter_product": {
            "slug": "daily-energy-protocol",
            "name": "Daily Energy Protocol",
            "product_type": "digital_guide",
            "price_cents": 2900,
            "includes": ["morning stack", "night stack", "habits", "timing"],
        },
        "offers": [
            {"name": "Stack affiliates (NAC, spermidine, etc.)", "offer_type": "affiliate", "payout_type": "per_sale", "amount": 20.0},
            {"name": "Biohack stack plan (subscription)", "offer_type": "digital_product", "payout_type": "per_sale", "amount": 24.0},
        ],
    },
    {
        "slug": "revenue-os-ai-income",
        "name": "Make Money / AI Income",
        "description": "AI workflows, tools, prompts — fastest cash + highest ceiling.",
        "hooks": [
            "You're wasting hours trying to make money online",
            "Most people use AI backwards",
        ],
        "quiz_headline": "Get your income readiness score in 30 seconds",
        "score_label": "income readiness score",
        "funnel_name": "AI Income — Quiz → Email → Product",
        "starter_product": {
            "slug": "ai-income-starter-system",
            "name": "AI Income Starter System",
            "product_type": "digital_guide",
            "price_cents": 3900,
            "includes": ["simple workflows", "tools", "step-by-step"],
        },
        "offers": [
            {"name": "AI tools (affiliate)", "offer_type": "affiliate", "payout_type": "per_sale", "amount": 25.0},
            {"name": "Prompts + workflows (subscription)", "offer_type": "digital_product", "payout_type": "per_sale", "amount": 29.0},
        ],
    },
]

PLAYBOOK_META = {
    "positioning": "3 focused revenue machines in parallel — not a generic system",
    "phases": {
        "0": "Positioning — 3 niches, each with own funnels, offers, content streams",
        "1": "One primary funnel per niche: Quiz → Email → Product",
        "2": "Content: daily volume + winning formats",
        "3": "Simple starter products first ($29–$49)",
        "4": "AI sales agent: pain → confirm → outcome → product → friction removal",
        "5": "Week 1–4 rollout sequence",
        "6": "Scale: variations, more funnels, subscription",
    },
    "rules": [
        "Launch fast → optimize",
        "Focus on ONE winner then scale",
        "Hooks matter more than anything",
        "Offers must be simple",
        "Volume + iteration wins",
    ],
    "week_rollout": {
        "week_1": ["3 niches", "3 funnels live", "3 products live", "content engine running"],
        "week_2": ["more content", "first sales", "winning hooks"],
        "week_3_4": ["double down", "upsells", "email sequences"],
    },
}


async def seed_revenue_os_playbook(session: AsyncSession) -> dict[str, int]:
    counts = {"niches": 0, "offers": 0, "funnels": 0, "products": 0}
    seed_products = await _products_table_exists(session)
    if not seed_products:
        logger.warning(
            "revenue_os_playbook_skip_products",
            reason="products table missing — run: alembic upgrade head",
        )

    for spec in NICHE_SPECS:
        slug = spec["slug"]
        q = await session.execute(select(Niche).where(Niche.slug == slug))
        niche = q.scalar_one_or_none()
        if niche is None:
            niche = Niche(
                id=uuid.uuid4(),
                name=spec["name"],
                slug=slug,
                description=spec["description"],
                is_active=True,
            )
            session.add(niche)
            await session.flush()
            counts["niches"] += 1

        for off in spec["offers"]:
            oq = await session.execute(
                select(Offer).where(Offer.name == off["name"], Offer.niche_id == niche.id)
            )
            if oq.scalar_one_or_none() is None:
                o = Offer(
                    id=uuid.uuid4(),
                    name=off["name"],
                    description=spec["description"],
                    offer_type=off["offer_type"],
                    niche_id=niche.id,
                    payout_amount=Decimal(str(off["amount"])),
                    payout_type=off["payout_type"],
                    is_active=True,
                    config={"revenue_os_playbook": True, "niche_slug": slug},
                )
                session.add(o)
                await session.flush()
                counts["offers"] += 1

        primary_row = await session.execute(
            select(Offer.id).where(
                Offer.niche_id == niche.id,
                Offer.offer_type == "digital_product",
            ).limit(1)
        )
        primary_offer_id = primary_row.scalar_one_or_none()

        sp = spec["starter_product"]
        if seed_products:
            pq = await session.execute(select(Product).where(Product.slug == sp["slug"]))
            if pq.scalar_one_or_none() is None:
                prod = Product(
                    id=uuid.uuid4(),
                    slug=sp["slug"],
                    name=sp["name"],
                    description=" | ".join(sp["includes"]),
                    product_type=sp["product_type"],
                    status="draft",
                    niche_id=niche.id,
                    suggested_price_cents=sp["price_cents"],
                    source_signal={
                        "playbook": "revenue_os_v1",
                        "includes": sp["includes"],
                        "niche_slug": slug,
                    },
                    extra_data={"launch_price_usd": sp["price_cents"] / 100},
                )
                session.add(prod)
                await session.flush()
                counts["products"] += 1

        funnel_config = {
            "revenue_os_playbook_version": 1,
            "niche_slug": slug,
            "structure": "quiz_email_product",
            "steps": [
                {"id": "hook_content", "hooks": spec["hooks"]},
                {"id": "quiz", "headline": spec["quiz_headline"], "score": spec["score_label"]},
                {"id": "results", "template": RESULT_PAGE_BLUEPRINT},
                {"id": "offer", "price_range_usd": [19, 49], "upsell_range_usd": [49, 99]},
                {"id": "capture", "email_required": True, "sms_optional": True},
            ],
            "landing_page": LANDING_PAGE_BLUEPRINT,
            "result_page": RESULT_PAGE_BLUEPRINT,
            "upsell_flow": UPSELL_FLOW,
            "email_sequence_7_day": EMAIL_SEQUENCE_7_DAY,
            "ongoing_email": {"per_week": [3, 4], "mix": ["value", "story", "offers"]},
            "ai_sales_script": AI_SALES_SCRIPT,
            "content": CONTENT_RULES,
            "scaling": SCALING_RULES,
            "meta": PLAYBOOK_META,
            "starter_product_slug": sp["slug"],
        }

        fq = await session.execute(
            select(Funnel).where(Funnel.name == spec["funnel_name"])
        )
        if fq.scalar_one_or_none() is None:
            fn = Funnel(
                id=uuid.uuid4(),
                name=spec["funnel_name"],
                funnel_type="quiz_email_product",
                landing_url=None,
                offer_id=primary_offer_id,
                niche=spec["name"][:100],
                conversion_rate=0,
                avg_order_value=0,
                clicks=0,
                conversions=0,
                revenue=0,
                is_active=True,
                config=funnel_config,
            )
            session.add(fn)
            await session.flush()
            counts["funnels"] += 1

    await session.commit()
    logger.info("revenue_os_playbook_seeded", **counts)
    return counts


async def _main():
    async with AsyncSessionLocal() as session:
        c = await seed_revenue_os_playbook(session)
        print("Revenue OS playbook seed:", c)


if __name__ == "__main__":
    asyncio.run(_main())
