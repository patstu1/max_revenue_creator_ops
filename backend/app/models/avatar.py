import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class AvatarPersona(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "avatar_personas"

    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    provider_avatar_id: Mapped[str] = mapped_column(String(200), nullable=False)
    persona_name: Mapped[str] = mapped_column(String(200), nullable=False)
    niche: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    gender_presentation: Mapped[str | None] = mapped_column(String(50), nullable=True)
    style_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    trust_profile: Mapped[str | None] = mapped_column(String(100), nullable=True)
    age_band: Mapped[str | None] = mapped_column(String(50), nullable=True)
    accent_profile: Mapped[str | None] = mapped_column(String(100), nullable=True)
    default_voice_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    default_template_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    default_scene_preset: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class VoiceProfile(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "voice_profiles"

    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    provider_voice_id: Mapped[str] = mapped_column(String(200), nullable=False)
    voice_name: Mapped[str] = mapped_column(String(200), nullable=False)
    language_code: Mapped[str] = mapped_column(String(10), default="en-US", nullable=False)
    gender_presentation: Mapped[str | None] = mapped_column(String(50), nullable=True)
    tone_profile: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cadence_profile: Mapped[str | None] = mapped_column(String(100), nullable=True)
    niche_fit: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class AvatarTemplate(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "avatar_templates"

    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    provider_template_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    template_name: Mapped[str] = mapped_column(String(200), nullable=False)
    niche: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    platform: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    format_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    background_style: Mapped[str | None] = mapped_column(String(100), nullable=True)
    subtitle_style: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cta_slot_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    branding_slot_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    layout_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AvatarRenderJob(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "avatar_render_jobs"

    content_package_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_packages.id"), nullable=True, index=True
    )
    content_variant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_variants.id"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    persona_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("avatar_personas.id"), nullable=True
    )
    voice_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("voice_profiles.id"), nullable=True
    )
    avatar_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("avatar_templates.id"), nullable=True
    )
    render_mode: Mapped[str] = mapped_column(String(50), default="provider_script_mode", nullable=False)
    source_script: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_audio_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    provider_job_id: Mapped[str | None] = mapped_column(String(300), nullable=True)
    provider_video_id: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    logs_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    content_package = relationship("ContentPackage")
    content_variant = relationship("ContentVariant")
    persona = relationship("AvatarPersona")
    voice_profile = relationship("VoiceProfile")
    avatar_template = relationship("AvatarTemplate")
    outputs = relationship("AvatarRenderOutput", back_populates="render_job")


class AvatarRenderOutput(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "avatar_render_outputs"

    render_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("avatar_render_jobs.id"), nullable=False, index=True
    )
    media_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_assets.id"), nullable=True
    )
    raw_provider_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    raw_provider_asset_id: Mapped[str | None] = mapped_column(String(300), nullable=True)
    local_storage_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subtitles_burned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cta_added: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    branding_added: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    qc_status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    qc_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    render_job = relationship("AvatarRenderJob", back_populates="outputs")
    media_asset = relationship("MediaAsset")


class AvatarPerformanceMetric(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "avatar_performance_metrics"

    persona_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("avatar_personas.id"), nullable=True, index=True
    )
    voice_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("voice_profiles.id"), nullable=True
    )
    avatar_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("avatar_templates.id"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    platform: Mapped[str | None] = mapped_column(String(100), nullable=True)
    avg_views: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_retention: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_ctr: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_conversions: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_revenue: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    persona = relationship("AvatarPersona")
    voice_profile = relationship("VoiceProfile")
    avatar_template = relationship("AvatarTemplate")


class Funnel(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "funnels"

    name: Mapped[str] = mapped_column(String(300), nullable=False)
    funnel_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    landing_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    offer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("offers.id"), nullable=True, index=True
    )
    niche: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    conversion_rate: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_order_value: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conversions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    revenue: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    offer = relationship("Offer")
