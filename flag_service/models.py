"""
Phase 1, Step 1: AI feature flag schema.

Beyond traditional booleans, an AI flag carries:
  - rollout_percentage : 0-100, how much traffic gets the experimental variant
  - quality_threshold   : minimum acceptable quality score before rollback
  - rollback_trigger    : JSON describing the condition (metric + window + count)
  - baseline_config     : what to serve when the flag is off / rolled back
  - experimental_config : the new AI feature being tested
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, Float, Integer, Boolean, DateTime, JSON, Enum, ForeignKey, Text
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from .database import Base


class FlagStatus(str, enum.Enum):
    OFF = "off"
    ROLLING_OUT = "rolling_out"
    PAUSED = "paused"
    FULLY_ON = "fully_on"
    ROLLED_BACK = "rolled_back"


class Flag(Base):
    __tablename__ = "flags"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, unique=True, nullable=False, index=True)
    description = Column(Text, default="")

    status = Column(Enum(FlagStatus), default=FlagStatus.OFF, nullable=False)
    rollout_percentage = Column(Float, default=0.0, nullable=False)

    quality_threshold = Column(Float, default=3.0, nullable=False)  # 1-5 scale
    rollback_trigger = Column(
        JSON,
        default=lambda: {"metric": "p10_quality", "window": 50, "min_consecutive": 50},
    )

    baseline_config = Column(JSON, nullable=False)       # e.g. {"prompt_version": "v1"}
    experimental_config = Column(JSON, nullable=False)   # e.g. {"prompt_version": "v2"}

    # targeting rules: segments, geography, metadata filters, allow/blocklists
    targeting_rules = Column(JSON, default=dict)

    shadow_mode = Column(Boolean, default=False)  # Phase 3 Step 4: dark launch

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    audit_events = relationship("FlagAuditEvent", back_populates="flag", cascade="all, delete-orphan")
    quality_scores = relationship("QualityScore", back_populates="flag", cascade="all, delete-orphan")
    rollout_stages = relationship("RolloutStageRun", back_populates="flag", cascade="all, delete-orphan")


class FlagAuditEvent(Base):
    """Every mutating action (rollout %, pause, rollback) is logged with actor + reason."""
    __tablename__ = "flag_audit_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    flag_id = Column(UUID(as_uuid=True), ForeignKey("flags.id"), nullable=False)
    action = Column(String, nullable=False)   # "rollout" | "pause" | "rollback" | "create" | "update"
    actor = Column(String, default="system")
    reason = Column(Text, default="")
    payload = Column(JSON, default=dict)      # snapshot of relevant state at the time
    created_at = Column(DateTime, default=datetime.utcnow)

    flag = relationship("Flag", back_populates="audit_events")


class QualityScore(Base):
    """One row per async quality evaluation (Phase 2)."""
    __tablename__ = "quality_scores"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    flag_id = Column(UUID(as_uuid=True), ForeignKey("flags.id"), nullable=False)
    variant = Column(String, nullable=False)  # "experimental" | "baseline"
    score = Column(Float, nullable=False)     # 1-5 LLM-as-judge score
    latency_ms = Column(Float, default=0.0)
    error = Column(Boolean, default=False)
    raw_output = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    flag = relationship("Flag", back_populates="quality_scores")


class RolloutStageRun(Base):
    """Tracks progress through the staged rollout schedule (Phase 3)."""
    __tablename__ = "rollout_stage_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    flag_id = Column(UUID(as_uuid=True), ForeignKey("flags.id"), nullable=False)
    stage_index = Column(Integer, nullable=False)
    target_percentage = Column(Float, nullable=False)
    duration_hours = Column(Float, nullable=False)
    started_at = Column(DateTime, default=datetime.utcnow)
    advanced_at = Column(DateTime, nullable=True)
    canary_result = Column(JSON, default=dict)  # p-value, verdict, etc.

    flag = relationship("Flag", back_populates="rollout_stages")
