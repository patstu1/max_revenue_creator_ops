"""Owned Distribution Engine: newsletter, web push, content hub tables.

Revision ID: 008_owned_distribution
Revises: 007_unified_identity
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON


revision = "008_owned_distribution"
down_revision = "007_unified_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("body_html", sa.Text(), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=True),
        sa.Column("variables", JSON, nullable=False, server_default="[]"),
        sa.Column("niche_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["niche_id"], ["niches.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_email_templates_name", "email_templates", ["name"])
    op.create_index("ix_email_templates_niche_id", "email_templates", ["niche_id"])

    op.create_table(
        "email_campaigns",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(400), nullable=False),
        sa.Column("template_id", UUID(as_uuid=True), nullable=True),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("preview_text", sa.String(300), nullable=True),
        sa.Column("body_html", sa.Text(), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=True),
        sa.Column("segment_filter", JSON, nullable=False, server_default="{}"),
        sa.Column("status", sa.String(40), nullable=False, server_default="draft"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sender_from_name", sa.String(200), nullable=True),
        sa.Column("sender_from_email", sa.String(300), nullable=True),
        sa.Column("resend_parent_campaign_id", UUID(as_uuid=True), nullable=True),
        sa.Column("resend_target_non_openers", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("automation_trigger", sa.String(80), nullable=True),
        sa.Column("stats_cache", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["template_id"], ["email_templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resend_parent_campaign_id"], ["email_campaigns.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_email_campaigns_name", "email_campaigns", ["name"])
    op.create_index("ix_email_campaigns_status", "email_campaigns", ["status"])
    op.create_index("ix_email_campaigns_scheduled_at", "email_campaigns", ["scheduled_at"])

    op.create_table(
        "email_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("campaign_id", UUID(as_uuid=True), nullable=False),
        sa.Column("subscriber_id", UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("external_message_id", sa.String(300), nullable=True),
        sa.Column("tracking_token", sa.String(80), nullable=False),
        sa.Column("click_url", sa.String(2000), nullable=True),
        sa.Column("meta", JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["email_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscriber_id"], ["subscribers.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("tracking_token"),
    )
    op.create_index("ix_email_events_campaign_id", "email_events", ["campaign_id"])
    op.create_index("ix_email_events_subscriber_id", "email_events", ["subscriber_id"])
    op.create_index("ix_email_events_event_type", "email_events", ["event_type"])
    op.create_index("ix_email_events_external_message_id", "email_events", ["external_message_id"])
    op.create_index("ix_email_events_created_at", "email_events", ["created_at"])

    op.create_table(
        "push_subscribers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False),
        sa.Column("p256dh", sa.String(500), nullable=False),
        sa.Column("auth", sa.String(300), nullable=False),
        sa.Column("subscriber_id", UUID(as_uuid=True), nullable=True),
        sa.Column("niche_id", UUID(as_uuid=True), nullable=True),
        sa.Column("tags", JSON, nullable=False, server_default="[]"),
        sa.Column("user_agent", sa.String(500), nullable=True),
        sa.Column("opt_in_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("opted_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["subscriber_id"], ["subscribers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["niche_id"], ["niches.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_push_subscribers_subscriber_id", "push_subscribers", ["subscriber_id"])
    op.create_index("ix_push_subscribers_niche_id", "push_subscribers", ["niche_id"])
    op.create_index("ix_push_subscribers_is_active", "push_subscribers", ["is_active"])

    op.create_table(
        "push_campaigns",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("icon_url", sa.String(1000), nullable=True),
        sa.Column("action_url", sa.String(2000), nullable=True),
        sa.Column("segment_filter", JSON, nullable=False, server_default="{}"),
        sa.Column("status", sa.String(40), nullable=False, server_default="draft"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data", JSON, nullable=False, server_default="{}"),
        sa.Column("stats_cache", JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_push_campaigns_status", "push_campaigns", ["status"])
    op.create_index("ix_push_campaigns_scheduled_at", "push_campaigns", ["scheduled_at"])

    op.create_table(
        "push_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("push_campaign_id", UUID(as_uuid=True), nullable=False),
        sa.Column("push_subscriber_id", UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("detail", JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["push_campaign_id"], ["push_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["push_subscriber_id"], ["push_subscribers.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_push_events_push_campaign_id", "push_events", ["push_campaign_id"])
    op.create_index("ix_push_events_push_subscriber_id", "push_events", ["push_subscriber_id"])
    op.create_index("ix_push_events_event_type", "push_events", ["event_type"])
    op.create_index("ix_push_events_created_at", "push_events", ["created_at"])

    op.create_table(
        "content_categories",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(200), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("parent_id", UUID(as_uuid=True), nullable=True),
        sa.Column("niche_id", UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("seo_title", sa.String(500), nullable=True),
        sa.Column("seo_description", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["parent_id"], ["content_categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["niche_id"], ["niches.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_content_categories_slug", "content_categories", ["slug"])
    op.create_index("ix_content_categories_niche_id", "content_categories", ["niche_id"])

    op.create_table(
        "content_pages",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(220), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column("body_html", sa.Text(), nullable=False),
        sa.Column("category_id", UUID(as_uuid=True), nullable=True),
        sa.Column("niche_id", UUID(as_uuid=True), nullable=True),
        sa.Column("post_id", UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(40), nullable=False, server_default="draft"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("meta_title", sa.String(500), nullable=True),
        sa.Column("meta_description", sa.String(1000), nullable=True),
        sa.Column("canonical_path", sa.String(500), nullable=True),
        sa.Column("related_page_ids", JSON, nullable=False, server_default="[]"),
        sa.Column("revalidate_seconds", sa.Integer(), nullable=False, server_default="3600"),
        sa.Column("is_indexable", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["content_categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["niche_id"], ["niches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_content_pages_slug", "content_pages", ["slug"])
    op.create_index("ix_content_pages_category_id", "content_pages", ["category_id"])
    op.create_index("ix_content_pages_niche_id", "content_pages", ["niche_id"])
    op.create_index("ix_content_pages_post_id", "content_pages", ["post_id"])
    op.create_index("ix_content_pages_status", "content_pages", ["status"])
    op.create_index("ix_content_pages_published_at", "content_pages", ["published_at"])


def downgrade() -> None:
    op.drop_table("content_pages")
    op.drop_table("content_categories")
    op.drop_table("push_events")
    op.drop_table("push_campaigns")
    op.drop_table("push_subscribers")
    op.drop_table("email_events")
    op.drop_table("email_campaigns")
    op.drop_table("email_templates")
