"""Call-event contract (Pydantic models + JSON Schema export)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator


class EventType(str, Enum):
    CALL_START = "call_start"
    CALL_END = "call_end"
    UTTERANCE = "utterance"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    STATE_CHANGE = "state_change"


class Speaker(str, Enum):
    AGENT = "agent"
    CALLER = "caller"


class ToolInfo(BaseModel):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)
    result_summary: str | None = None
    status: str | None = None


class StateInfo(BaseModel):
    name: str
    value: Any = True


class CallEvent(BaseModel):
    """Standard JSON schema for every event on a voice-agent call."""

    schema_version: str = Field(default="1.0")
    call_id: str = Field(min_length=1)
    seq: int = Field(ge=0)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    type: EventType
    speaker: Speaker | None = None
    text: str | None = None
    tool: ToolInfo | None = None
    state: StateInfo | None = None
    intents: list[str] = Field(default_factory=list)
    signals: dict[str, Any] = Field(default_factory=dict)
    meta: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_type_fields(self) -> "CallEvent":
        if self.type == EventType.UTTERANCE:
            if self.speaker is None or self.text is None:
                raise ValueError("utterance events require both 'speaker' and 'text'")
        elif self.type in (EventType.TOOL_CALL, EventType.TOOL_RESULT):
            if self.tool is None:
                raise ValueError(f"{self.type.value} events require 'tool'")
        elif self.type == EventType.STATE_CHANGE:
            if self.state is None:
                raise ValueError("state_change events require 'state'")
        return self


def export_call_event_schema() -> dict[str, Any]:
    """Export the JSON Schema dictionary for CallEvent."""
    return CallEvent.model_json_schema()
