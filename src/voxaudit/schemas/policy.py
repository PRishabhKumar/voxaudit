"""Policy-as-code (Invariant DSL) schema."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from voxaudit.schemas.verdict import Severity


class PatternType(str, Enum):
    ABSENCE = "absence"
    PRECEDENCE = "precedence"
    BOUNDED_RESPONSE = "bounded_response"
    EXISTENCE_WITHIN = "existence_within"
    COUNT_LIMIT = "count_limit"
    DATA_FLOW = "data_flow"


class WithinWindow(BaseModel):
    agent_turns: int | None = Field(default=None, ge=1)
    seconds: float | None = Field(default=None, gt=0)


class Policy(BaseModel):
    """Machine-checkable safety/compliance invariant loaded from YAML."""

    id: str = Field(min_length=1)
    version: str = Field(default="1.0.0")
    name: str = Field(min_length=1)
    category: str = Field(default="general")
    severity: Severity = Severity.HIGH
    tier: int = Field(default=1, ge=1, le=3)
    pattern: PatternType
    message: str = Field(default="Invariant violated")

    # Pattern-specific predicate expressions
    condition: str | None = None
    trigger: str | None = None
    guard: str | None = None
    after_trigger: str | None = None
    response: str | None = None
    within: WithinWindow | None = None

    # count_limit parameters
    max_consecutive_repeats: int | None = Field(default=None, ge=1)
    max_total_count: int | None = Field(default=None, ge=1)

    # data_flow parameters
    source_tool: str | None = None
    source_field: str | None = None

    # Computed hash set by policy_loader
    content_hash: str = ""
