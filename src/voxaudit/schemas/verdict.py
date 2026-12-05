"""Verdict and Witness models emitted by Tier-1, Tier-2, and Tier-3 monitors."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class VerdictStatus(str, Enum):
    OK = "OK"
    VIOLATED = "VIOLATED"
    PENDING = "PENDING"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Witness(BaseModel):
    """Explainable evidence pointing to the exact event sequence numbers that broke an invariant."""

    events: list[int] = Field(default_factory=list)
    explanation: str = ""


class Verdict(BaseModel):
    call_id: str
    invariant_id: str
    invariant_version: str
    verdict: VerdictStatus
    severity: Severity
    tier: int = Field(ge=1, le=3, default=1)
    witness: Witness = Field(default_factory=Witness)
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
