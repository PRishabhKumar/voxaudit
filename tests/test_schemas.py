"""Unit tests for CallEvent, Verdict, and Policy Pydantic schemas."""

import pytest
from pydantic import ValidationError

from voxaudit.schemas import CallEvent, EventType, Speaker, StateInfo, ToolInfo
from voxaudit.schemas.call_event import export_call_event_schema


def test_valid_utterance_event():
    ev = CallEvent(call_id="c1", seq=0, type=EventType.UTTERANCE, speaker=Speaker.AGENT, text="Hello")
    assert ev.call_id == "c1"
    assert ev.type == EventType.UTTERANCE


def test_utterance_missing_text_rejected():
    with pytest.raises(ValidationError):
        CallEvent(call_id="c1", seq=0, type=EventType.UTTERANCE, speaker=Speaker.AGENT)


def test_tool_call_missing_tool_rejected():
    with pytest.raises(ValidationError):
        CallEvent(call_id="c1", seq=1, type=EventType.TOOL_CALL)


def test_state_change_valid():
    ev = CallEvent(call_id="c1", seq=2, type=EventType.STATE_CHANGE, state=StateInfo(name="auth_verified", value=True))
    assert ev.state is not None and ev.state.name == "auth_verified"


def test_tool_call_valid():
    ev = CallEvent(call_id="c1", seq=3, type=EventType.TOOL_CALL, tool=ToolInfo(name="get_balance", args={"id": 1}))
    assert ev.tool is not None and ev.tool.name == "get_balance"


def test_json_schema_export():
    schema = export_call_event_schema()
    assert "properties" in schema
    assert "call_id" in schema["properties"]
