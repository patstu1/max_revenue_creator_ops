"""
Describes what is simulated vs ready for real publisher integrations.

Meta / TikTok / Google Ads APIs are not embedded here (OAuth, creative upload, review).
Use ads-ready export + REVENUE_LOOP_ADS_READY_WEBHOOK_URL to hand winners to your ads stack.
"""


def describe_distribution_capabilities() -> dict:
    return {
        "short_form_publish": {
            "revenue_loop": "webhook_bridge_with_simulation_fallback",
            "webhook_url_setting": "REVENUE_LOOP_PUBLISHER_WEBHOOK_URL",
            "mode_setting": "REVENUE_LOOP_PUBLISHING_REQUIRE_REAL",
            "note": (
                "When webhook URL is configured, posting_service calls external publisher worker "
                "to execute real platform publish; otherwise it falls back to simulation."
            ),
        },
        "queue_publish": {
            "publish_jobs": "internal_scheduler",
            "note": "Links ContentPackage/Variant to Account; execution path depends on worker integration.",
        },
        "paid_ads_scale": {
            "mode": "export_and_webhook",
            "ads_ready_flag": "content_items.ready_for_ads",
            "export": "GET /api/automation/revenue/ads-export",
            "webhook": "REVENUE_LOOP_ADS_READY_WEBHOOK_URL",
        },
        "owned_channels": {
            "email": "resend_or_sendgrid",
            "web_push": "vapid",
            "hooks": "REVENUE_LOOP_OWNED_CHANNEL_WEBHOOK_URL",
        },
    }
