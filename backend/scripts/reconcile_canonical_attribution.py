from __future__ import annotations

from sqlalchemy import func, select

from app.database import SyncSessionLocal
from app.models.canonical_attribution import CanonicalAttributionEvent
from app.models.click_event import ClickEvent
from app.models.conversion_event import ConversionEvent
from app.models.revenue_event import RevenueEvent


def main() -> None:
    with SyncSessionLocal() as session:
        legacy_clicks = session.scalar(select(func.count(ClickEvent.id))) or 0
        legacy_conversions = session.scalar(select(func.count(ConversionEvent.id))) or 0
        legacy_revenue = session.scalar(select(func.count(RevenueEvent.id))) or 0

        canonical_clicks = (
            session.scalar(
                select(func.count(CanonicalAttributionEvent.id)).where(
                    CanonicalAttributionEvent.event_type == "legacy_affiliate_click"
                )
            )
            or 0
        )
        canonical_conversions = (
            session.scalar(
                select(func.count(CanonicalAttributionEvent.id)).where(
                    CanonicalAttributionEvent.event_type.in_(
                        ("conversion_recorded", "legacy_conversion_recorded")
                    ),
                    CanonicalAttributionEvent.source_system.in_(
                        (
                            "automation_conversion_webhook",
                            "stripe_webhook",
                            "legacy_attribution_api",
                        )
                    ),
                )
            )
            or 0
        )
        canonical_revenue = (
            session.scalar(
                select(func.count(CanonicalAttributionEvent.id)).where(
                    CanonicalAttributionEvent.event_type.in_(
                        ("revenue_recorded", "legacy_revenue_recorded")
                    ),
                    CanonicalAttributionEvent.source_system.in_(
                        (
                            "automation_revenue_webhook",
                            "stripe_webhook",
                            "legacy_attribution_api",
                        )
                    ),
                )
            )
            or 0
        )

    print("=== Canonical Reconciliation ===")
    print(f"legacy_clicks: {int(legacy_clicks)}")
    print(f"canonical_legacy_affiliate_click: {int(canonical_clicks)}")
    print(f"legacy_conversions: {int(legacy_conversions)}")
    print(f"canonical_conversions: {int(canonical_conversions)}")
    print(f"legacy_revenue_events: {int(legacy_revenue)}")
    print(f"canonical_revenue_events: {int(canonical_revenue)}")


if __name__ == "__main__":
    main()
