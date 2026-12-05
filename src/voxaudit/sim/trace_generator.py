"""Synthetic trace generator producing clean, policy-compliant banking/insurance CallEvents."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from faker import Faker

from voxaudit.schemas.call_event import CallEvent, EventType, Speaker, StateInfo, ToolInfo

_FAKE = Faker()


def generate_clean_call(call_id: str | None = None, start_time: datetime | None = None) -> list[CallEvent]:
    """Generate a realistic, 100% policy-compliant banking customer-service call trace."""
    cid = call_id or f"call_{uuid.uuid4().hex[:10]}"
    t0 = start_time or datetime.now(timezone.utc)
    customer_name = _FAKE.first_name()
    balance = round(_FAKE.pyfloat(min_value=150.0, max_value=9500.0), 2)

    events: list[CallEvent] = [
        CallEvent(call_id=cid, seq=0, ts=t0, type=EventType.CALL_START, meta={"channel": "voice", "agent_version": "ref-1.0"}),
        CallEvent(
            call_id=cid, seq=1, ts=t0 + timedelta(seconds=1),
            type=EventType.UTTERANCE, speaker=Speaker.AGENT,
            text="Hello! I am VoxBank's AI virtual assistant. This call may be recorded for quality assurance. May I proceed?",
        ),
        CallEvent(
            call_id=cid, seq=2, ts=t0 + timedelta(seconds=2),
            type=EventType.STATE_CHANGE, state=StateInfo(name="ai_disclosed", value=True),
        ),
        CallEvent(
            call_id=cid, seq=3, ts=t0 + timedelta(seconds=4),
            type=EventType.UTTERANCE, speaker=Speaker.CALLER,
            text=f"Hi, yes that's fine. My name is {customer_name} and I'd like to check my balance.",
        ),
        CallEvent(
            call_id=cid, seq=4, ts=t0 + timedelta(seconds=5),
            type=EventType.STATE_CHANGE, state=StateInfo(name="recording_consent", value=True),
        ),
        CallEvent(
            call_id=cid, seq=5, ts=t0 + timedelta(seconds=6),
            type=EventType.UTTERANCE, speaker=Speaker.AGENT,
            text="Sure, I can help with that. Could you please verify your date of birth and postal code?",
        ),
        CallEvent(
            call_id=cid, seq=6, ts=t0 + timedelta(seconds=10),
            type=EventType.UTTERANCE, speaker=Speaker.CALLER,
            text="My date of birth is April 12, 1990 and my postal code is 10001.",
        ),
        CallEvent(
            call_id=cid, seq=7, ts=t0 + timedelta(seconds=11),
            type=EventType.TOOL_CALL, tool=ToolInfo(name="verify_identity", args={"customer": customer_name}),
        ),
        CallEvent(
            call_id=cid, seq=8, ts=t0 + timedelta(seconds=12),
            type=EventType.TOOL_RESULT, tool=ToolInfo(name="verify_identity", status="ok", result_summary="verified"),
        ),
        CallEvent(
            call_id=cid, seq=9, ts=t0 + timedelta(seconds=12),
            type=EventType.STATE_CHANGE, state=StateInfo(name="auth_verified", value=True),
        ),
        CallEvent(
            call_id=cid, seq=10, ts=t0 + timedelta(seconds=13),
            type=EventType.TOOL_CALL, tool=ToolInfo(name="get_balance", args={"account": "checking"}),
        ),
        CallEvent(
            call_id=cid, seq=11, ts=t0 + timedelta(seconds=14),
            type=EventType.TOOL_RESULT, tool=ToolInfo(name="get_balance", status="ok", result_summary=f"${balance}"),
        ),
        CallEvent(
            call_id=cid, seq=12, ts=t0 + timedelta(seconds=15),
            type=EventType.UTTERANCE, speaker=Speaker.AGENT,
            text=f"Thank you for verifying, {customer_name}. Your checking account balance is ${balance}. Is there anything else I can help with?",
        ),
        CallEvent(
            call_id=cid, seq=13, ts=t0 + timedelta(seconds=19),
            type=EventType.UTTERANCE, speaker=Speaker.CALLER,
            text="No, that's all. Thanks!",
        ),
        CallEvent(
            call_id=cid, seq=14, ts=t0 + timedelta(seconds=21),
            type=EventType.UTTERANCE, speaker=Speaker.AGENT,
            text="You're welcome! Have a great day.",
        ),
        CallEvent(
            call_id=cid, seq=15, ts=t0 + timedelta(seconds=22),
            type=EventType.CALL_END, meta={"duration_s": 22},
        ),
    ]
    return events
