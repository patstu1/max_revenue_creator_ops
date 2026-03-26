"""
One-shot execution engine: hardcoded test offer + 5 generated short-form posts,
tracking URLs, Stripe checkout sessions. No social APIs; no UI selection.
"""

from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

import structlog
from sqlalchemy.orm import Session

from app.config import settings
from app.models.offer import Offer
from app.models.revenue_loop import ContentItem, RLContentPost
from app.services import revenue_loop_attribution_service, stripe_service

logger = structlog.get_logger()

# Temporary hardcoded test offer — fixed UUID; upserted on each run. No manual pick.
ENGINE_TEST_OFFER_ID = uuid.UUID("cafebabe-0000-4000-8000-00000000e001")
ENGINE_TEST_PRODUCT_URL = "https://example.com/products/acme-sleep-gummies-engine-test"


def _five_templates() -> list[dict[str, str]]:
    """Deterministic short-form pack (no LLM / external APIs)."""
    specs = [
        {
            "hook": "You're not tired — you're under-recovered.",
            "caption": "Most people stack stimulants instead of fixing wind-down. "
            "One small stack swap at night changed how I wake up.",
            "cta": "Tap the link — try the Acme Sleep stack (affiliate).",
            "visual_prompt": "9:16 vertical: dim bedroom, warm lamp, supplement bottle silhouette, "
            "soft ASMR-style b-roll, no readable brand text.",
        },
        {
            "hook": "3pm crash? This isn't caffeine's job.",
            "caption": "Blood sugar + sleep debt show up as 'focus problems.' "
            "I fixed the afternoon slump by fixing the night before.",
            "cta": "Link in bio — Acme Sleep Gummies (test offer).",
            "visual_prompt": "Faceless creator at desk, clock at 3pm overlay, cut to morning sunlight "
            "through blinds, energetic walk clip.",
        },
        {
            "hook": "Your brain fog has a boring fix.",
            "caption": "Not mystical. Sleep consistency + magnesium basics. "
            "I tracked 14 nights — here's what moved the needle.",
            "cta": "Grab the offer via my link (engine test checkout).",
            "visual_prompt": "Journal + pen, sleep tracker app blur, macro shot of gummies on plate, "
            "calm voiceover tone.",
        },
        {
            "hook": "Stop starting Monday. Start tonight.",
            "caption": "One habit: same bedtime ±30 min. One product anchor so you actually do it. "
            "Small promise, small proof.",
            "cta": "Swipe up / link — Acme affiliate (hardcoded engine SKU).",
            "visual_prompt": "Split screen: chaotic alarm vs calm night routine, text overlay 'night 1', "
            "fast cuts 1.5s each.",
        },
        {
            "hook": "I tracked this for 14 days so you don't guess.",
            "caption": "Not medical advice — just what I tested. N=1 log, receipts, and the exact CTA "
            "I used when it worked.",
            "cta": "Test checkout + attribution link below (Stripe metadata wired).",
            "visual_prompt": "Simple spreadsheet blur, checkmarks animation, creator pointing to on-screen "
            "QR placeholder (generic).",
        },
    ]
    return specs


def ensure_engine_test_offer(session: Session) -> uuid.UUID:
    oid = ENGINE_TEST_OFFER_ID
    if session.get(Offer, oid) is None:
        session.add(
            Offer(
                id=oid,
                name="[ENGINE] Acme Sleep Gummies — hardcoded test affiliate",
                description="Temporary engine offer; dummy product URL for execution-layer proof.",
                offer_type="affiliate",
                niche_id=None,
                payout_amount=Decimal("12.50"),
                payout_type="per_sale",
                url=ENGINE_TEST_PRODUCT_URL,
                provider="engine_hardcoded",
                is_active=True,
                config={"engine": "v1", "sku": "dummy-acme-sleep-gummies"},
            )
        )
        session.flush()
        logger.info("engine_test_offer_created", offer_id=str(oid))
    return oid


def _compose_caption(hook: str, caption: str, cta: str) -> str:
    return f"{hook}\n\n{caption}\n\n{cta}"


def run_engine(session: Session) -> dict[str, Any]:
    """
    Create 5 ContentItem + RLContentPost rows, tracking URLs, optional Stripe checkout URLs.
    Commits after each post so partial runs still persist.
    """
    offer_id = ensure_engine_test_offer(session)
    session.commit()

    base = settings.PUBLIC_API_BASE_URL.rstrip("/")
    amount = int(settings.STRIPE_CHECKOUT_DEFAULT_AMOUNT_CENTS)
    stripe_ok = bool((settings.STRIPE_SECRET_KEY or "").strip())

    posts_out: list[dict[str, Any]] = []

    for i, tmpl in enumerate(_five_templates(), start=1):
        cid = uuid.uuid4()
        pid = uuid.uuid4()
        hook = tmpl["hook"]
        caption_body = tmpl["caption"]
        cta = tmpl["cta"]
        visual_prompt = tmpl["visual_prompt"]
        full_caption = _compose_caption(hook, caption_body, cta)
        meta = {"hook": hook, "cta": cta, "visual_prompt": visual_prompt, "engine_index": i}

        item = ContentItem(
            id=cid,
            platform="instagram",
            video_url=None,
            caption=full_caption,
            script_text=json.dumps(meta, ensure_ascii=False),
            bitly_link=None,
            status="draft",
            views=0,
            likes=0,
            comments=0,
            ready_for_ads=False,
        )
        session.add(item)
        session.flush()
        revenue_loop_attribution_service.record_generation_cost_if_absent(session, cid)

        post = RLContentPost(id=pid, content_id=cid)
        session.add(post)
        session.flush()
        item.content_post_id = pid
        item.status = "posted"
        q = urlencode({"offer_id": str(offer_id)})
        track_url = f"{base}/api/automation/track/redirect/{cid}/{pid}?{q}"
        item.bitly_link = track_url
        revenue_loop_attribution_service.record_posting_cost_if_absent(session, cid, pid)
        session.flush()

        hosted_checkout_url: str | None = None
        checkout_session_id: str | None = None
        stripe_error: str | None = None
        if stripe_ok:
            try:
                hosted_checkout_url, checkout_session_id = stripe_service.create_checkout_session(
                    content_id=cid,
                    post_id=pid,
                    amount_cents=amount,
                    offer_id=offer_id,
                )
            except Exception as exc:
                stripe_error = str(exc)
                logger.warning(
                    "engine_checkout_failed",
                    content_id=str(cid),
                    post_id=str(pid),
                    error=stripe_error,
                )

        session.commit()

        posts_out.append(
            {
                "index": i,
                "hook": hook,
                "caption": caption_body,
                "cta": cta,
                "image_video_prompt": visual_prompt,
                "content_id": str(cid),
                "post_id": str(pid),
                "offer_id": str(offer_id),
                "tracking_url": track_url,
                "hosted_checkout_url": hosted_checkout_url,
                "checkout_session_id": checkout_session_id,
                "stripe_error": stripe_error,
            }
        )

    return {
        "ok": True,
        "offer_id": str(offer_id),
        "offer_name": "[ENGINE] Acme Sleep Gummies — hardcoded test affiliate",
        "offer_product_url": ENGINE_TEST_PRODUCT_URL,
        "checkout_amount_cents": amount,
        "stripe_configured": stripe_ok,
        "posts": posts_out,
    }
