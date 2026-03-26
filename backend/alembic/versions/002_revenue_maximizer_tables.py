"""revenue maximizer tables

Revision ID: 002_revenue
Revises: 365675085817
Create Date: 2026-03-24 11:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '002_revenue'
down_revision: Union[str, None] = '365675085817'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'split_tests',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=300), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='draft'),
        sa.Column('niche_id', sa.UUID(), nullable=True),
        sa.Column('platform_id', sa.UUID(), nullable=True),
        sa.Column('content_package_id', sa.UUID(), nullable=True),
        sa.Column('min_sample_size', sa.Integer(), nullable=False, server_default='100'),
        sa.Column('confidence_threshold', sa.Float(), nullable=False, server_default='0.95'),
        sa.Column('winning_metric', sa.String(length=50), nullable=False, server_default='click_count'),
        sa.Column('winner_variant_id', sa.UUID(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_by_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id']),
        sa.ForeignKeyConstraint(['platform_id'], ['platforms.id']),
        sa.ForeignKeyConstraint(['content_package_id'], ['content_packages.id']),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_split_tests_entity_type', 'split_tests', ['entity_type'])
    op.create_index('ix_split_tests_status', 'split_tests', ['status'])

    op.create_table(
        'split_test_variants',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('split_test_id', sa.UUID(), nullable=False),
        sa.Column('label', sa.String(length=200), nullable=False),
        sa.Column('variant_data', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='active'),
        sa.Column('impressions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('clicks', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('conversions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('revenue', sa.Float(), nullable=False, server_default='0'),
        sa.Column('ctr', sa.Float(), nullable=False, server_default='0'),
        sa.Column('cvr', sa.Float(), nullable=False, server_default='0'),
        sa.Column('epc', sa.Float(), nullable=False, server_default='0'),
        sa.Column('is_control', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['split_test_id'], ['split_tests.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_split_test_variants_split_test_id', 'split_test_variants', ['split_test_id'])

    op.create_table(
        'offer_rotation_rules',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('niche_id', sa.UUID(), nullable=True),
        sa.Column('platform_id', sa.UUID(), nullable=True),
        sa.Column('strategy', sa.String(length=50), nullable=False, server_default='highest_epc'),
        sa.Column('min_impressions_before_rotate', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('fatigue_threshold_pct', sa.Float(), nullable=False, server_default='20.0'),
        sa.Column('fatigue_window_days', sa.Integer(), nullable=False, server_default='7'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id']),
        sa.ForeignKeyConstraint(['platform_id'], ['platforms.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'offer_performance_snapshots',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('rotation_rule_id', sa.UUID(), nullable=True),
        sa.Column('offer_id', sa.UUID(), nullable=False),
        sa.Column('niche_id', sa.UUID(), nullable=True),
        sa.Column('platform_id', sa.UUID(), nullable=True),
        sa.Column('impressions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('clicks', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('conversions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('revenue', sa.Float(), nullable=False, server_default='0'),
        sa.Column('epc', sa.Float(), nullable=False, server_default='0'),
        sa.Column('cvr', sa.Float(), nullable=False, server_default='0'),
        sa.Column('ctr', sa.Float(), nullable=False, server_default='0'),
        sa.Column('prior_epc', sa.Float(), nullable=True),
        sa.Column('fatigue_detected', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('recommended_action', sa.String(length=100), nullable=True),
        sa.Column('snapshot_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['rotation_rule_id'], ['offer_rotation_rules.id']),
        sa.ForeignKeyConstraint(['offer_id'], ['offers.id']),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id']),
        sa.ForeignKeyConstraint(['platform_id'], ['platforms.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_offer_performance_snapshots_offer_id', 'offer_performance_snapshots', ['offer_id'])
    op.create_index('ix_offer_performance_snapshots_rotation_rule_id', 'offer_performance_snapshots', ['rotation_rule_id'])
    op.create_index('ix_offer_performance_snapshots_snapshot_at', 'offer_performance_snapshots', ['snapshot_at'])

    op.create_table(
        'posting_time_analyses',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('account_id', sa.UUID(), nullable=False),
        sa.Column('platform_id', sa.UUID(), nullable=False),
        sa.Column('day_of_week', sa.Integer(), nullable=False),
        sa.Column('hour_utc', sa.Integer(), nullable=False),
        sa.Column('sample_size', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('avg_views', sa.Float(), nullable=False, server_default='0'),
        sa.Column('avg_engagement_rate', sa.Float(), nullable=False, server_default='0'),
        sa.Column('avg_clicks', sa.Float(), nullable=False, server_default='0'),
        sa.Column('avg_revenue', sa.Float(), nullable=False, server_default='0'),
        sa.Column('composite_score', sa.Float(), nullable=False, server_default='0'),
        sa.Column('analyzed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['accounts.id']),
        sa.ForeignKeyConstraint(['platform_id'], ['platforms.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_posting_time_analyses_account_id', 'posting_time_analyses', ['account_id'])
    op.create_index('ix_posting_time_analyses_platform_id', 'posting_time_analyses', ['platform_id'])
    op.create_index('ix_posting_time_analyses_day_of_week', 'posting_time_analyses', ['day_of_week'])
    op.create_index('ix_posting_time_analyses_hour_utc', 'posting_time_analyses', ['hour_utc'])

    op.create_table(
        'optimal_posting_windows',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('account_id', sa.UUID(), nullable=False),
        sa.Column('platform_id', sa.UUID(), nullable=False),
        sa.Column('day_of_week', sa.Integer(), nullable=False),
        sa.Column('optimal_hour_utc', sa.Integer(), nullable=False),
        sa.Column('fallback_hour_utc', sa.Integer(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='0'),
        sa.Column('expected_views', sa.Float(), nullable=False, server_default='0'),
        sa.Column('expected_engagement', sa.Float(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['accounts.id']),
        sa.ForeignKeyConstraint(['platform_id'], ['platforms.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_optimal_posting_windows_account_id', 'optimal_posting_windows', ['account_id'])
    op.create_index('ix_optimal_posting_windows_platform_id', 'optimal_posting_windows', ['platform_id'])

    op.create_table(
        'hook_mutations',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('source_content_package_id', sa.UUID(), nullable=False),
        sa.Column('source_hook', sa.Text(), nullable=False),
        sa.Column('mutated_hook', sa.Text(), nullable=False),
        sa.Column('mutation_strategy', sa.String(length=100), nullable=False),
        sa.Column('similarity_score', sa.Float(), nullable=False, server_default='0'),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('generation_model', sa.String(length=100), nullable=True),
        sa.Column('niche_id', sa.UUID(), nullable=True),
        sa.Column('platform_id', sa.UUID(), nullable=True),
        sa.Column('deployed_package_id', sa.UUID(), nullable=True),
        sa.Column('performance_data', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_by_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['source_content_package_id'], ['content_packages.id']),
        sa.ForeignKeyConstraint(['deployed_package_id'], ['content_packages.id']),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id']),
        sa.ForeignKeyConstraint(['platform_id'], ['platforms.id']),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_hook_mutations_source_content_package_id', 'hook_mutations', ['source_content_package_id'])
    op.create_index('ix_hook_mutations_status', 'hook_mutations', ['status'])
    op.create_index('ix_hook_mutations_niche_id', 'hook_mutations', ['niche_id'])
    op.create_index('ix_hook_mutations_platform_id', 'hook_mutations', ['platform_id'])


def downgrade() -> None:
    op.drop_table('hook_mutations')
    op.drop_table('optimal_posting_windows')
    op.drop_table('posting_time_analyses')
    op.drop_table('offer_performance_snapshots')
    op.drop_table('offer_rotation_rules')
    op.drop_table('split_test_variants')
    op.drop_table('split_tests')
