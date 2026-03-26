"""Add hook intelligence, psychology, watchlist, avatar, and funnel tables.

Revision ID: 004_intel_avatar
Revises: 003_high_rev
Create Date: 2026-03-24
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON

revision = "004_intel_avatar"
down_revision = "003_high_rev"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── hook_templates ────────────────────────────────────────────────
    op.create_table(
        "hook_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("niche", sa.String(100), nullable=False, index=True),
        sa.Column("hook_text", sa.Text, nullable=False),
        sa.Column("emotion_type", sa.String(50), nullable=False, index=True),
        sa.Column("intent_level", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("usage_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tags", JSON, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── hook_performance ──────────────────────────────────────────────
    op.create_table(
        "hook_performance",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("hook_id", UUID(as_uuid=True), nullable=False, unique=True, index=True),
        sa.Column("avg_views", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_retention", sa.Float, nullable=False, server_default="0"),
        sa.Column("ctr", sa.Float, nullable=False, server_default="0"),
        sa.Column("conversions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("revenue", sa.Float, nullable=False, server_default="0"),
        sa.Column("score", sa.Float, nullable=False, server_default="0"),
        sa.Column("sample_size", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["hook_id"], ["hook_templates.id"], ondelete="CASCADE"),
    )

    # ── psychology_profiles ───────────────────────────────────────────
    op.create_table(
        "psychology_profiles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("niche", sa.String(100), nullable=False, unique=True, index=True),
        sa.Column("avatar_name", sa.String(200), nullable=False),
        sa.Column("primary_desires", JSON, nullable=False, server_default="{}"),
        sa.Column("primary_fears", JSON, nullable=False, server_default="{}"),
        sa.Column("primary_frustrations", JSON, nullable=False, server_default="{}"),
        sa.Column("emotional_triggers", JSON, nullable=False, server_default="{}"),
        sa.Column("trust_drivers", JSON, nullable=False, server_default="{}"),
        sa.Column("objection_patterns", JSON, nullable=False, server_default="{}"),
        sa.Column("buying_motives", JSON, nullable=False, server_default="{}"),
        sa.Column("content_tone_rules", JSON, nullable=False, server_default="{}"),
        sa.Column("cta_preferences", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── psychology_angles ─────────────────────────────────────────────
    op.create_table(
        "psychology_angles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("niche", sa.String(100), nullable=False, index=True),
        sa.Column("angle_name", sa.String(200), nullable=False),
        sa.Column("angle_type", sa.String(100), nullable=False, index=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("emotion_type", sa.String(50), nullable=False),
        sa.Column("persuasion_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("buyer_intent_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("recommended_cta_style", sa.String(100), nullable=True),
        sa.Column("recommended_content_length", sa.String(50), nullable=True),
        sa.Column("recommended_hook_families", JSON, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── content_psychology_map ────────────────────────────────────────
    op.create_table(
        "content_psychology_map",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("content_package_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("psychology_profile_id", UUID(as_uuid=True), nullable=True),
        sa.Column("psychology_angle_id", UUID(as_uuid=True), nullable=True),
        sa.Column("emotional_trigger", sa.String(100), nullable=True),
        sa.Column("desire_target", sa.String(200), nullable=True),
        sa.Column("fear_target", sa.String(200), nullable=True),
        sa.Column("objection_handled", sa.String(200), nullable=True),
        sa.Column("trust_driver_used", sa.String(200), nullable=True),
        sa.Column("persuasion_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("revenue_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["content_package_id"], ["content_packages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["psychology_profile_id"], ["psychology_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["psychology_angle_id"], ["psychology_angles.id"], ondelete="SET NULL"),
    )

    # ── psychology_performance ────────────────────────────────────────
    op.create_table(
        "psychology_performance",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("niche", sa.String(100), nullable=False, index=True),
        sa.Column("platform", sa.String(100), nullable=True, index=True),
        sa.Column("psychology_angle_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("emotion_type", sa.String(50), nullable=False),
        sa.Column("cta_type", sa.String(100), nullable=True),
        sa.Column("avg_views", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_retention", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_ctr", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_conversions", sa.Float, nullable=False, server_default="0"),
        sa.Column("revenue_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("sample_size", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["psychology_angle_id"], ["psychology_angles.id"], ondelete="SET NULL"),
    )

    # ── watchlists ────────────────────────────────────────────────────
    op.create_table(
        "watchlists",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("watchlist_type", sa.String(50), nullable=False, index=True),
        sa.Column("keywords", JSON, nullable=False, server_default="[]"),
        sa.Column("niches", JSON, nullable=False, server_default="[]"),
        sa.Column("platforms", JSON, nullable=False, server_default="[]"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("schedule_interval_minutes", sa.Integer, nullable=False, server_default="120"),
        sa.Column("config", JSON, nullable=False, server_default="{}"),
        sa.Column("last_run_results", JSON, nullable=False, server_default="{}"),
        sa.Column("created_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
    )

    # ── avatar_personas ───────────────────────────────────────────────
    op.create_table(
        "avatar_personas",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(50), nullable=False, index=True),
        sa.Column("provider_avatar_id", sa.String(200), nullable=False),
        sa.Column("persona_name", sa.String(200), nullable=False),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("gender_presentation", sa.String(50), nullable=True),
        sa.Column("style_label", sa.String(100), nullable=True),
        sa.Column("trust_profile", sa.String(100), nullable=True),
        sa.Column("age_band", sa.String(50), nullable=True),
        sa.Column("accent_profile", sa.String(100), nullable=True),
        sa.Column("default_voice_id", UUID(as_uuid=True), nullable=True),
        sa.Column("default_template_id", UUID(as_uuid=True), nullable=True),
        sa.Column("default_scene_preset", sa.String(100), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("metadata_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── voice_profiles ────────────────────────────────────────────────
    op.create_table(
        "voice_profiles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(50), nullable=False, index=True),
        sa.Column("provider_voice_id", sa.String(200), nullable=False),
        sa.Column("voice_name", sa.String(200), nullable=False),
        sa.Column("language_code", sa.String(10), nullable=False, server_default="en-US"),
        sa.Column("gender_presentation", sa.String(50), nullable=True),
        sa.Column("tone_profile", sa.String(100), nullable=True),
        sa.Column("cadence_profile", sa.String(100), nullable=True),
        sa.Column("niche_fit", sa.String(100), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("metadata_json", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── avatar_templates ──────────────────────────────────────────────
    op.create_table(
        "avatar_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(50), nullable=False, index=True),
        sa.Column("provider_template_id", sa.String(200), nullable=True),
        sa.Column("template_name", sa.String(200), nullable=False),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("platform", sa.String(100), nullable=True, index=True),
        sa.Column("format_type", sa.String(50), nullable=True),
        sa.Column("background_style", sa.String(100), nullable=True),
        sa.Column("subtitle_style", sa.String(100), nullable=True),
        sa.Column("cta_slot_enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("branding_slot_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("layout_json", JSON, nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ── avatar_render_jobs ────────────────────────────────────────────
    op.create_table(
        "avatar_render_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("content_package_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("content_variant_id", UUID(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(50), nullable=False, index=True),
        sa.Column("persona_id", UUID(as_uuid=True), nullable=True),
        sa.Column("voice_profile_id", UUID(as_uuid=True), nullable=True),
        sa.Column("avatar_template_id", UUID(as_uuid=True), nullable=True),
        sa.Column("render_mode", sa.String(50), nullable=False, server_default="provider_script_mode"),
        sa.Column("source_script", sa.Text, nullable=True),
        sa.Column("source_audio_path", sa.String(1000), nullable=True),
        sa.Column("provider_job_id", sa.String(300), nullable=True),
        sa.Column("provider_video_id", sa.String(300), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending", index=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("logs_json", JSON, nullable=False, server_default="{}"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["content_package_id"], ["content_packages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["content_variant_id"], ["content_variants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["persona_id"], ["avatar_personas.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["voice_profile_id"], ["voice_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["avatar_template_id"], ["avatar_templates.id"], ondelete="SET NULL"),
    )

    # ── avatar_render_outputs ─────────────────────────────────────────
    op.create_table(
        "avatar_render_outputs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("render_job_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("media_asset_id", UUID(as_uuid=True), nullable=True),
        sa.Column("raw_provider_url", sa.String(1000), nullable=True),
        sa.Column("raw_provider_asset_id", sa.String(300), nullable=True),
        sa.Column("local_storage_path", sa.String(1000), nullable=True),
        sa.Column("duration_seconds", sa.Float, nullable=True),
        sa.Column("width", sa.Integer, nullable=True),
        sa.Column("height", sa.Integer, nullable=True),
        sa.Column("subtitles_burned", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("cta_added", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("branding_added", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("qc_status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("qc_notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["render_job_id"], ["avatar_render_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["media_asset_id"], ["media_assets.id"], ondelete="SET NULL"),
    )

    # ── avatar_performance_metrics ────────────────────────────────────
    op.create_table(
        "avatar_performance_metrics",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("persona_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("voice_profile_id", UUID(as_uuid=True), nullable=True),
        sa.Column("avatar_template_id", UUID(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("platform", sa.String(100), nullable=True),
        sa.Column("avg_views", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_retention", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_ctr", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_conversions", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_revenue", sa.Float, nullable=False, server_default="0"),
        sa.Column("sample_size", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["persona_id"], ["avatar_personas.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["voice_profile_id"], ["voice_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["avatar_template_id"], ["avatar_templates.id"], ondelete="SET NULL"),
    )

    # ── funnels ───────────────────────────────────────────────────────
    op.create_table(
        "funnels",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("funnel_type", sa.String(50), nullable=False, index=True),
        sa.Column("landing_url", sa.String(1000), nullable=True),
        sa.Column("offer_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("niche", sa.String(100), nullable=True, index=True),
        sa.Column("conversion_rate", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_order_value", sa.Float, nullable=False, server_default="0"),
        sa.Column("clicks", sa.Integer, nullable=False, server_default="0"),
        sa.Column("conversions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("revenue", sa.Float, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("config", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"], ondelete="SET NULL"),
    )


def downgrade() -> None:
    op.drop_table("funnels")
    op.drop_table("avatar_performance_metrics")
    op.drop_table("avatar_render_outputs")
    op.drop_table("avatar_render_jobs")
    op.drop_table("avatar_templates")
    op.drop_table("voice_profiles")
    op.drop_table("avatar_personas")
    op.drop_table("watchlists")
    op.drop_table("psychology_performance")
    op.drop_table("content_psychology_map")
    op.drop_table("psychology_angles")
    op.drop_table("psychology_profiles")
    op.drop_table("hook_performance")
    op.drop_table("hook_templates")
