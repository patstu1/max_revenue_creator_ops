"""Add paid ads, LTV offers, SMS engine, and account fleet tables.

Revision ID: 005_scaling
Revises: 004_intel_avatar
Create Date: 2026-03-24
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON

revision = "005_scaling"
down_revision = "004_intel_avatar"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── ad_platform_accounts ──────────────────────────────────────────
    op.create_table(
        "ad_platform_accounts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("platform", sa.String(50), nullable=False, index=True),
        sa.Column("platform_account_id", sa.String(300), nullable=False),
        sa.Column("account_name", sa.String(300), nullable=False),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("timezone_name", sa.String(100), nullable=False, server_default="UTC"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("daily_budget_cap", sa.Float, nullable=False, server_default="0"),
        sa.Column("monthly_budget_cap", sa.Float, nullable=False, server_default="0"),
        sa.Column("credentials_json", JSON, nullable=False, server_default="{}"),
        sa.Column("metadata_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── ad_campaigns ──────────────────────────────────────────────────
    op.create_table(
        "ad_campaigns",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("ad_platform_account_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("platform", sa.String(50), nullable=False, index=True),
        sa.Column("platform_campaign_id", sa.String(300), nullable=True),
        sa.Column("campaign_name", sa.String(500), nullable=False),
        sa.Column("campaign_objective", sa.String(100), nullable=False, server_default="conversions"),
        sa.Column("status", sa.String(50), nullable=False, server_default="draft", index=True),
        sa.Column("daily_budget", sa.Float, nullable=False, server_default="0"),
        sa.Column("lifetime_budget", sa.Float, nullable=False, server_default="0"),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("offer_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_content_variant_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_post_id", UUID(as_uuid=True), nullable=True),
        sa.Column("target_roas", sa.Float, nullable=False, server_default="3.0"),
        sa.Column("auto_scale_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("auto_kill_enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("kill_threshold_roas", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("scale_threshold_roas", sa.Float, nullable=False, server_default="3.0"),
        sa.Column("scale_increment_pct", sa.Float, nullable=False, server_default="20.0"),
        sa.Column("max_daily_budget", sa.Float, nullable=False, server_default="500.0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("config_json", JSON, nullable=False, server_default="{}"),
        sa.Column("targeting_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["ad_platform_account_id"], ["ad_platform_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_content_variant_id"], ["content_variants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_post_id"], ["posts.id"], ondelete="SET NULL"),
    )

    # ── ad_sets ───────────────────────────────────────────────────────
    op.create_table(
        "ad_sets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("platform_ad_set_id", sa.String(300), nullable=True),
        sa.Column("ad_set_name", sa.String(500), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="draft"),
        sa.Column("daily_budget", sa.Float, nullable=False, server_default="0"),
        sa.Column("bid_strategy", sa.String(100), nullable=False, server_default="lowest_cost"),
        sa.Column("bid_amount", sa.Float, nullable=True),
        sa.Column("targeting_json", JSON, nullable=False, server_default="{}"),
        sa.Column("placements_json", JSON, nullable=False, server_default="{}"),
        sa.Column("audience_type", sa.String(100), nullable=True),
        sa.Column("geo_targets", JSON, nullable=False, server_default="[]"),
        sa.Column("age_min", sa.Integer, nullable=True),
        sa.Column("age_max", sa.Integer, nullable=True),
        sa.Column("gender", sa.String(20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["campaign_id"], ["ad_campaigns.id"], ondelete="CASCADE"),
    )

    # ── ad_creatives ──────────────────────────────────────────────────
    op.create_table(
        "ad_creatives",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("ad_set_id", UUID(as_uuid=True), nullable=True),
        sa.Column("platform_creative_id", sa.String(300), nullable=True),
        sa.Column("creative_name", sa.String(500), nullable=False),
        sa.Column("creative_type", sa.String(50), nullable=False, server_default="video"),
        sa.Column("source_content_variant_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_render_output_id", UUID(as_uuid=True), nullable=True),
        sa.Column("headline", sa.String(500), nullable=True),
        sa.Column("primary_text", sa.Text, nullable=True),
        sa.Column("call_to_action", sa.String(100), nullable=True),
        sa.Column("destination_url", sa.String(2000), nullable=True),
        sa.Column("media_url", sa.String(2000), nullable=True),
        sa.Column("thumbnail_url", sa.String(2000), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="draft"),
        sa.Column("is_winner", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("metadata_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["campaign_id"], ["ad_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ad_set_id"], ["ad_sets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_content_variant_id"], ["content_variants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_render_output_id"], ["avatar_render_outputs.id"], ondelete="SET NULL"),
    )

    # ── ad_spend_records ──────────────────────────────────────────────
    op.create_table(
        "ad_spend_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("ad_set_id", UUID(as_uuid=True), nullable=True),
        sa.Column("ad_creative_id", UUID(as_uuid=True), nullable=True),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("spend", sa.Float, nullable=False, server_default="0"),
        sa.Column("impressions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("clicks", sa.Integer, nullable=False, server_default="0"),
        sa.Column("conversions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("revenue", sa.Float, nullable=False, server_default="0"),
        sa.Column("cpc", sa.Float, nullable=False, server_default="0"),
        sa.Column("cpm", sa.Float, nullable=False, server_default="0"),
        sa.Column("ctr", sa.Float, nullable=False, server_default="0"),
        sa.Column("roas", sa.Float, nullable=False, server_default="0"),
        sa.Column("cost_per_conversion", sa.Float, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["campaign_id"], ["ad_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ad_set_id"], ["ad_sets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ad_creative_id"], ["ad_creatives.id"], ondelete="SET NULL"),
    )

    # ── ad_performance_snapshots ──────────────────────────────────────
    op.create_table(
        "ad_performance_snapshots",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("snapshot_date", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("total_spend", sa.Float, nullable=False, server_default="0"),
        sa.Column("total_impressions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_clicks", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_conversions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_revenue", sa.Float, nullable=False, server_default="0"),
        sa.Column("roas", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_cpc", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_cpm", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_ctr", sa.Float, nullable=False, server_default="0"),
        sa.Column("profit", sa.Float, nullable=False, server_default="0"),
        sa.Column("is_profitable", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("recommendation", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["campaign_id"], ["ad_campaigns.id"], ondelete="CASCADE"),
    )

    # ── offer_tiers ───────────────────────────────────────────────────
    op.create_table(
        "offer_tiers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tier_name", sa.String(100), nullable=False, unique=True),
        sa.Column("tier_level", sa.Integer, nullable=False, index=True),
        sa.Column("min_payout", sa.Float, nullable=False, server_default="0"),
        sa.Column("max_payout", sa.Float, nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("strategy_notes", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── high_ticket_offers ────────────────────────────────────────────
    op.create_table(
        "high_ticket_offers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("offer_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("tier_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("payout_amount", sa.Float, nullable=False, server_default="0"),
        sa.Column("payout_type", sa.String(50), nullable=False, server_default="cpa"),
        sa.Column("is_recurring", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("recurring_amount", sa.Float, nullable=False, server_default="0"),
        sa.Column("recurring_interval_days", sa.Integer, nullable=False, server_default="30"),
        sa.Column("avg_retention_months", sa.Float, nullable=False, server_default="0"),
        sa.Column("estimated_ltv", sa.Float, nullable=False, server_default="0"),
        sa.Column("has_backend_offer", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("backend_offer_id", UUID(as_uuid=True), nullable=True),
        sa.Column("upsell_rate", sa.Float, nullable=False, server_default="0"),
        sa.Column("refund_rate", sa.Float, nullable=False, server_default="0"),
        sa.Column("approval_rate", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("qualification_rules", JSON, nullable=False, server_default="{}"),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("network", sa.String(200), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tier_id"], ["offer_tiers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["backend_offer_id"], ["offers.id"], ondelete="SET NULL"),
    )

    # ── backend_offer_chains ──────────────────────────────────────────
    op.create_table(
        "backend_offer_chains",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("chain_name", sa.String(300), nullable=False),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("frontend_offer_id", UUID(as_uuid=True), nullable=True),
        sa.Column("upsell_offer_id", UUID(as_uuid=True), nullable=True),
        sa.Column("backend_offer_id", UUID(as_uuid=True), nullable=True),
        sa.Column("frontend_payout", sa.Float, nullable=False, server_default="0"),
        sa.Column("upsell_payout", sa.Float, nullable=False, server_default="0"),
        sa.Column("backend_payout", sa.Float, nullable=False, server_default="0"),
        sa.Column("upsell_conversion_rate", sa.Float, nullable=False, server_default="0"),
        sa.Column("backend_conversion_rate", sa.Float, nullable=False, server_default="0"),
        sa.Column("total_chain_value", sa.Float, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["frontend_offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["upsell_offer_id"], ["offers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["backend_offer_id"], ["offers.id"], ondelete="SET NULL"),
    )

    # ── subscription_trackers ─────────────────────────────────────────
    op.create_table(
        "subscription_trackers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("offer_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("subscriber_ref", sa.String(500), nullable=False, index=True),
        sa.Column("source_post_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_campaign_id", UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="active", index=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payments_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_paid", sa.Float, nullable=False, server_default="0"),
        sa.Column("monthly_amount", sa.Float, nullable=False, server_default="0"),
        sa.Column("ltv_to_date", sa.Float, nullable=False, server_default="0"),
        sa.Column("acquisition_cost", sa.Float, nullable=False, server_default="0"),
        sa.Column("profit_to_date", sa.Float, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_post_id"], ["posts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_campaign_id"], ["ad_campaigns.id"], ondelete="SET NULL"),
    )

    # ── ltv_cohorts ───────────────────────────────────────────────────
    op.create_table(
        "ltv_cohorts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("cohort_month", sa.String(7), nullable=False, index=True),
        sa.Column("offer_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("source_type", sa.String(50), nullable=False, server_default="organic"),
        sa.Column("subscribers_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("active_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("churned_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("avg_ltv", sa.Float, nullable=False, server_default="0"),
        sa.Column("total_revenue", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_acquisition_cost", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_retention_months", sa.Float, nullable=False, server_default="0"),
        sa.Column("roi", sa.Float, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
    )

    # ── sms_subscribers ───────────────────────────────────────────────
    op.create_table(
        "sms_subscribers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("phone_e164", sa.String(20), nullable=False, unique=True, index=True),
        sa.Column("country_code", sa.String(5), nullable=False, server_default="US"),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("source_post_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_campaign_id", UUID(as_uuid=True), nullable=True),
        sa.Column("opt_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opted_out", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("opted_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tags", JSON, nullable=False, server_default="[]"),
        sa.Column("metadata_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["source_post_id"], ["posts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_campaign_id"], ["ad_campaigns.id"], ondelete="SET NULL"),
    )

    # ── sms_sequences ─────────────────────────────────────────────────
    op.create_table(
        "sms_sequences",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("trigger_type", sa.String(50), nullable=False, server_default="opt_in"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("total_steps", sa.Integer, nullable=False, server_default="0"),
        sa.Column("config_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── sms_sequence_steps ────────────────────────────────────────────
    op.create_table(
        "sms_sequence_steps",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("sequence_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("step_order", sa.Integer, nullable=False),
        sa.Column("delay_minutes", sa.Integer, nullable=False, server_default="0"),
        sa.Column("message_body", sa.Text, nullable=False),
        sa.Column("media_url", sa.String(2000), nullable=True),
        sa.Column("offer_id", UUID(as_uuid=True), nullable=True),
        sa.Column("link_url", sa.String(2000), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["sequence_id"], ["sms_sequences.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
    )

    # ── sms_send_logs ─────────────────────────────────────────────────
    op.create_table(
        "sms_send_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("subscriber_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("sequence_id", UUID(as_uuid=True), nullable=True),
        sa.Column("step_id", UUID(as_uuid=True), nullable=True),
        sa.Column("provider_message_id", sa.String(300), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="queued", index=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("clicked", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("converted", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("revenue", sa.Float, nullable=False, server_default="0"),
        sa.Column("cost", sa.Float, nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["subscriber_id"], ["sms_subscribers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sequence_id"], ["sms_sequences.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["step_id"], ["sms_sequence_steps.id"], ondelete="SET NULL"),
    )

    # ── account_fleets ────────────────────────────────────────────────
    op.create_table(
        "account_fleets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("fleet_name", sa.String(300), nullable=False),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("geo_region", sa.String(100), nullable=True, index=True),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("strategy", sa.String(100), nullable=False, server_default="clone_winners"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("total_accounts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("config_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── fleet_memberships ─────────────────────────────────────────────
    op.create_table(
        "fleet_memberships",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("fleet_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("account_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("role", sa.String(50), nullable=False, server_default="clone_target"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("posting_cap_per_day", sa.Integer, nullable=False, server_default="3"),
        sa.Column("cooldown_minutes", sa.Integer, nullable=False, server_default="120"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["fleet_id"], ["account_fleets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
    )

    # ── clone_jobs ────────────────────────────────────────────────────
    op.create_table(
        "clone_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("fleet_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("source_post_id", UUID(as_uuid=True), nullable=True),
        sa.Column("source_content_variant_id", UUID(as_uuid=True), nullable=True),
        sa.Column("target_language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("target_geo", sa.String(100), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending", index=True),
        sa.Column("accounts_targeted", sa.Integer, nullable=False, server_default="0"),
        sa.Column("accounts_posted", sa.Integer, nullable=False, server_default="0"),
        sa.Column("accounts_failed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("translate_caption", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("adapt_hashtags", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("stagger_minutes", sa.Integer, nullable=False, server_default="30"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("results_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["fleet_id"], ["account_fleets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_post_id"], ["posts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_content_variant_id"], ["content_variants.id"], ondelete="SET NULL"),
    )

    # ── clone_job_targets ─────────────────────────────────────────────
    op.create_table(
        "clone_job_targets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("clone_job_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("account_id", UUID(as_uuid=True), nullable=False),
        sa.Column("created_post_id", UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("adapted_caption", sa.Text, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["clone_job_id"], ["clone_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_post_id"], ["posts.id"], ondelete="SET NULL"),
    )


def downgrade() -> None:
    op.drop_table("clone_job_targets")
    op.drop_table("clone_jobs")
    op.drop_table("fleet_memberships")
    op.drop_table("account_fleets")
    op.drop_table("sms_send_logs")
    op.drop_table("sms_sequence_steps")
    op.drop_table("sms_sequences")
    op.drop_table("sms_subscribers")
    op.drop_table("ltv_cohorts")
    op.drop_table("subscription_trackers")
    op.drop_table("backend_offer_chains")
    op.drop_table("high_ticket_offers")
    op.drop_table("offer_tiers")
    op.drop_table("ad_performance_snapshots")
    op.drop_table("ad_spend_records")
    op.drop_table("ad_creatives")
    op.drop_table("ad_sets")
    op.drop_table("ad_campaigns")
    op.drop_table("ad_platform_accounts")
