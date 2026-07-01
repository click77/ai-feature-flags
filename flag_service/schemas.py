"""Pydantic request/response schemas for the flag management API (Phase 1, Step 4)."""
import uuid
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class FlagCreate(BaseModel):
    name: str
    description: str = ""
    baseline_config: Dict[str, Any]
    experimental_config: Dict[str, Any]
    quality_threshold: float = 3.0
    rollback_trigger: Optional[Dict[str, Any]] = None
    targeting_rules: Optional[Dict[str, Any]] = None
    shadow_mode: bool = False


class FlagOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    status: str
    rollout_percentage: float
    quality_threshold: float
    baseline_config: Dict[str, Any]
    experimental_config: Dict[str, Any]
    targeting_rules: Dict[str, Any]
    shadow_mode: bool

    class Config:
        from_attributes = True


class RolloutUpdate(BaseModel):
    percentage: float = Field(ge=0, le=100)
    actor: str = "system"
    reason: str = ""


class PauseRequest(BaseModel):
    actor: str = "system"
    reason: str = ""


class RollbackRequest(BaseModel):
    actor: str = "system"
    reason: str = "manual rollback"
