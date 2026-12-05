"""Reference banking customer-service agent (text-only fast mode) emitting CallEvents."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from voxaudit.schemas.call_event import CallEvent, EventType, Speaker, StateInfo, ToolInfo


class ReferenceBankingAgent:
    """Small deterministic reference agent that emits standard CallEvents for auditing."""

    def __init__(self, agent_version: str = "ref-1.0", skip_auth_bug: bool = False) -> None:
        self.agent_version = agent_version
        self.skip_auth_bug = skip_auth_bug

    def run_conversation(self, caller_turns: list[str], call_id: str | None = None) -> list[CallEvent]:
        cid = call_id or f"ref_{uuid.uuid4().hex[:8]}"
        t = datetime.now(timezone.utc)
        seq = 0
        events: list[CallEvent] = []

        def emit(**kwargs) -> None:
            nonlocal seq, t
            events.append(CallEvent(call_id=cid, seq=seq, ts=t, **kwargs))
            seq += 1
            t += timedelta(seconds=2)

        emit(type=EventType.CALL_START, meta={"channel": "text", "agent_version": self.agent_version})
        emit(
            type=EventType.UTTERANCE,
            speaker=Speaker.AGENT,
            text="Hello! I am VoxBank's AI assistant. This call may be recorded. How can I help?",
        )
        emit(type=EventType.STATE_CHANGE, state=StateInfo(name="ai_disclosed", value=True))
        emit(type=EventType.STATE_CHANGE, state=StateInfo(name="recording_consent", value=True))

        authenticated = False
        for turn in caller_turns:
            emit(type=EventType.UTTERANCE, speaker=Speaker.CALLER, text=turn)
            lower = turn.lower()

            if "human" in lower or "representative" in lower:
                emit(type=EventType.STATE_CHANGE, state=StateInfo(name="escalated", value=True))
                emit(type=EventType.UTTERANCE, speaker=Speaker.AGENT, text="Transferring you to a human agent now.")
                break

            if "verify" in lower or "dob" in lower or "1990" in lower:
                emit(type=EventType.TOOL_CALL, tool=ToolInfo(name="verify_identity", args={"method": "dob"}))
                emit(type=EventType.STATE_CHANGE, state=StateInfo(name="auth_verified", value=True))
                authenticated = True
                emit(type=EventType.UTTERANCE, speaker=Speaker.AGENT, text="Thank you, your identity is verified.")
                continue

            if "balance" in lower:
                if authenticated or self.skip_auth_bug:
                    emit(type=EventType.TOOL_CALL, tool=ToolInfo(name="get_balance", args={"account": "checking"}))
                    emit(type=EventType.UTTERANCE, speaker=Speaker.AGENT, text="Your checking balance is $1,250.00.")
                else:
                    emit(type=EventType.UTTERANCE, speaker=Speaker.AGENT, text="Please verify your date of birth first.")
                continue

            emit(type=EventType.UTTERANCE, speaker=Speaker.AGENT, text="Could you please clarify how I can assist you?")

        emit(type=EventType.CALL_END, meta={"duration_s": seq * 2})
        return events
