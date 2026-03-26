#!/usr/bin/env python3
"""
Run inside API container (DB + Stripe env available):

  docker compose exec -T api python scripts/create_test_checkout.py

Requires: AUTOMATION_DEV_ROUTES_ENABLED irrelevant here — script uses DB + Stripe directly.
Requires: STRIPE_SECRET_KEY, seeded DB.
"""
from __future__ import annotations

import json
import os
import sys

# Ensure app imports work when run as script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SyncSessionLocal
from app.services import revenue_loop_dev_service, stripe_service


def main() -> None:
    amount = int(os.environ.get("STRIPE_PROOF_AMOUNT_CENTS", "1000"))
    with SyncSessionLocal() as session:
        content_id, post_id = revenue_loop_dev_service.create_posted_content_for_stripe_proof(session)
        session.commit()
    checkout_url, checkout_session_id = stripe_service.create_checkout_session(
        content_id=content_id,
        post_id=post_id,
        amount_cents=amount,
        offer_id=None,
    )
    print(
        json.dumps(
            {
                "content_id": str(content_id),
                "post_id": str(post_id),
                "amount_cents": amount,
                "checkout_url": checkout_url,
                "checkout_session_id": checkout_session_id,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
