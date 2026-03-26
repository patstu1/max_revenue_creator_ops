import uuid

from sqlalchemy import Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class PsychologyProfile(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "psychology_profiles"

    niche: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    avatar_name: Mapped[str] = mapped_column(String(200), nullable=False)
    primary_desires: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    primary_fears: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    primary_frustrations: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    emotional_triggers: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    trust_drivers: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    objection_patterns: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    buying_motives: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    content_tone_rules: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    cta_preferences: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    angles = relationship("PsychologyAngle", back_populates="profile", foreign_keys="PsychologyAngle.niche", primaryjoin="PsychologyProfile.niche == foreign(PsychologyAngle.niche)")


class PsychologyAngle(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "psychology_angles"

    niche: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    angle_name: Mapped[str] = mapped_column(String(200), nullable=False)
    angle_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotion_type: Mapped[str] = mapped_column(String(50), nullable=False)
    persuasion_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    buyer_intent_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    recommended_cta_style: Mapped[str | None] = mapped_column(String(100), nullable=True)
    recommended_content_length: Mapped[str | None] = mapped_column(String(50), nullable=True)
    recommended_hook_families: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    profile = relationship("PsychologyProfile", back_populates="angles", foreign_keys=[niche], primaryjoin="PsychologyAngle.niche == PsychologyProfile.niche")


class ContentPsychologyMap(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "content_psychology_map"

    content_package_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_packages.id"), nullable=False, index=True
    )
    psychology_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("psychology_profiles.id"), nullable=True
    )
    psychology_angle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("psychology_angles.id"), nullable=True
    )
    emotional_trigger: Mapped[str | None] = mapped_column(String(100), nullable=True)
    desire_target: Mapped[str | None] = mapped_column(String(200), nullable=True)
    fear_target: Mapped[str | None] = mapped_column(String(200), nullable=True)
    objection_handled: Mapped[str | None] = mapped_column(String(200), nullable=True)
    trust_driver_used: Mapped[str | None] = mapped_column(String(200), nullable=True)
    persuasion_score: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    revenue_score: Mapped[float] = mapped_column(Float, default=0, nullable=False)

    content_package = relationship("ContentPackage")
    psychology_profile = relationship("PsychologyProfile")
    psychology_angle = relationship("PsychologyAngle")


class PsychologyPerformance(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "psychology_performance"

    niche: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    platform: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    psychology_angle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("psychology_angles.id"), nullable=True, index=True
    )
    emotion_type: Mapped[str] = mapped_column(String(50), nullable=False)
    cta_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    avg_views: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_retention: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_ctr: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    avg_conversions: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    revenue_score: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    psychology_angle = relationship("PsychologyAngle")
