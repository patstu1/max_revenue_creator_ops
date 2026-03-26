"""high revenue tables

Revision ID: 003_high_rev
Revises: 002_revenue
Create Date: 2026-03-24 11:20:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '003_high_rev'
down_revision: Union[str, None] = '002_revenue'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'subscribers',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('email', sa.String(length=500), nullable=False),
        sa.Column('phone', sa.String(length=50), nullable=True),
        sa.Column('first_name', sa.String(length=200), nullable=True),
        sa.Column('last_name', sa.String(length=200), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='active'),
        sa.Column('source', sa.String(length=200), nullable=True),
        sa.Column('source_landing_page_id', sa.UUID(), nullable=True),
        sa.Column('source_post_id', sa.UUID(), nullable=True),
        sa.Column('niche_id', sa.UUID(), nullable=True),
        sa.Column('tags', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('extra_data', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('ip_address', sa.String(length=100), nullable=True),
        sa.Column('user_agent', sa.String(length=500), nullable=True),
        sa.Column('opted_in_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('unsubscribed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('lifetime_value', sa.Float(), nullable=False, server_default='0'),
        sa.Column('emails_sent', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('emails_opened', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('emails_clicked', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('conversions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['source_landing_page_id'], ['landing_pages.id']),
        sa.ForeignKeyConstraint(['source_post_id'], ['posts.id']),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
    )
    op.create_index('ix_subscribers_email', 'subscribers', ['email'])
    op.create_index('ix_subscribers_status', 'subscribers', ['status'])
    op.create_index('ix_subscribers_niche_id', 'subscribers', ['niche_id'])
    op.create_index('ix_subscribers_phone', 'subscribers', ['phone'])
    op.create_index('ix_subscribers_source_landing_page_id', 'subscribers', ['source_landing_page_id'])

    op.create_table(
        'drip_sequences',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=300), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('niche_id', sa.UUID(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='draft'),
        sa.Column('trigger_on_opt_in', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('total_enrolled', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_completed', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_revenue', sa.Float(), nullable=False, server_default='0'),
        sa.Column('created_by_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id']),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_drip_sequences_niche_id', 'drip_sequences', ['niche_id'])
    op.create_index('ix_drip_sequences_status', 'drip_sequences', ['status'])

    op.create_table(
        'drip_steps',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('sequence_id', sa.UUID(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('step_type', sa.String(length=50), nullable=False),
        sa.Column('delay_minutes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('subject', sa.String(length=500), nullable=True),
        sa.Column('body_html', sa.Text(), nullable=True),
        sa.Column('body_text', sa.Text(), nullable=True),
        sa.Column('offer_id', sa.UUID(), nullable=True),
        sa.Column('cta_text', sa.String(length=200), nullable=True),
        sa.Column('cta_url', sa.String(length=1000), nullable=True),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('sends', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('opens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('clicks', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('conversions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('revenue', sa.Float(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['sequence_id'], ['drip_sequences.id']),
        sa.ForeignKeyConstraint(['offer_id'], ['offers.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_drip_steps_sequence_id', 'drip_steps', ['sequence_id'])

    op.create_table(
        'drip_enrollments',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('subscriber_id', sa.UUID(), nullable=False),
        sa.Column('sequence_id', sa.UUID(), nullable=False),
        sa.Column('current_step_position', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='active'),
        sa.Column('enrolled_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('next_send_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('emails_sent', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_revenue', sa.Float(), nullable=False, server_default='0'),
        sa.ForeignKeyConstraint(['subscriber_id'], ['subscribers.id']),
        sa.ForeignKeyConstraint(['sequence_id'], ['drip_sequences.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_drip_enrollments_subscriber_id', 'drip_enrollments', ['subscriber_id'])
    op.create_index('ix_drip_enrollments_sequence_id', 'drip_enrollments', ['sequence_id'])
    op.create_index('ix_drip_enrollments_status', 'drip_enrollments', ['status'])
    op.create_index('ix_drip_enrollments_next_send_at', 'drip_enrollments', ['next_send_at'])

    op.create_table(
        'tracking_pixels',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('pixel_id', sa.String(length=200), nullable=False),
        sa.Column('access_token', sa.String(length=500), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('inject_on_all_pages', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('niche_ids', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('event_config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('fires_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tracking_pixels_provider', 'tracking_pixels', ['provider'])

    op.create_table(
        'landing_page_pixels',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('landing_page_id', sa.UUID(), nullable=False),
        sa.Column('pixel_id', sa.UUID(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('events', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('assigned_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['landing_page_id'], ['landing_pages.id']),
        sa.ForeignKeyConstraint(['pixel_id'], ['tracking_pixels.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_landing_page_pixels_landing_page_id', 'landing_page_pixels', ['landing_page_id'])
    op.create_index('ix_landing_page_pixels_pixel_id', 'landing_page_pixels', ['pixel_id'])

    op.create_table(
        'batch_generation_jobs',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=300), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='queued'),
        sa.Column('niche_id', sa.UUID(), nullable=True),
        sa.Column('platform_id', sa.UUID(), nullable=True),
        sa.Column('offer_id', sa.UUID(), nullable=True),
        sa.Column('target_count', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('completed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('failed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('auto_approve', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('auto_qc', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('risk_threshold', sa.Float(), nullable=False, server_default='0.3'),
        sa.Column('prompt_config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('results', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id']),
        sa.ForeignKeyConstraint(['platform_id'], ['platforms.id']),
        sa.ForeignKeyConstraint(['offer_id'], ['offers.id']),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_batch_generation_jobs_status', 'batch_generation_jobs', ['status'])
    op.create_index('ix_batch_generation_jobs_niche_id', 'batch_generation_jobs', ['niche_id'])

    op.create_table(
        'landing_page_offers',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('landing_page_id', sa.UUID(), nullable=False),
        sa.Column('offer_id', sa.UUID(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('headline', sa.String(length=500), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('cta_text', sa.String(length=200), nullable=True),
        sa.Column('cta_url', sa.String(length=1000), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('impressions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('clicks', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('conversions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('revenue', sa.Float(), nullable=False, server_default='0'),
        sa.Column('assigned_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['landing_page_id'], ['landing_pages.id']),
        sa.ForeignKeyConstraint(['offer_id'], ['offers.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_landing_page_offers_landing_page_id', 'landing_page_offers', ['landing_page_id'])
    op.create_index('ix_landing_page_offers_offer_id', 'landing_page_offers', ['offer_id'])


def downgrade() -> None:
    op.drop_table('landing_page_offers')
    op.drop_table('batch_generation_jobs')
    op.drop_table('landing_page_pixels')
    op.drop_table('tracking_pixels')
    op.drop_table('drip_enrollments')
    op.drop_table('drip_steps')
    op.drop_table('drip_sequences')
    op.drop_table('subscribers')
