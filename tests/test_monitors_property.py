"""Hypothesis property-based tests: fast MonitorRunner must match slow ReferenceOracle on random traces."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from voxaudit.monitors.monitor_runner import MonitorRunner
from voxaudit.monitors.policy_loader import load_policies
from voxaudit.monitors.reference_oracle import oracle_check_policy
from voxaudit.schemas import CallEvent, EventType, Speaker, StateInfo, ToolInfo

POLICIES = load_policies(Path(__file__).resolve().parents[1] / "policies")


@st.composite
def random_call_trace(draw):
    n = draw(st.integers(min_value=1, max_value=15))
    t0 = datetime(2026, 12, 4, 10, 0, 0, tzinfo=timezone.utc)
    events = []
    cur_t = t0
    for seq in range(n):
        cur_t = cur_t + timedelta(seconds=draw(st.integers(min_value=0, max_value=10)))
        kind = draw(st.sampled_from(["utterance", "tool_call", "state_change"]))
        if kind == "utterance":
            speaker = draw(st.sampled_from([Speaker.AGENT, Speaker.CALLER]))
            text = draw(st.sampled_from([
                "Hello there",
                "I didn't catch that",
                "Your card is 4532-1122-3344-5566",
                "Please transfer me to a human",
            ]))
            intents = ["human_request"] if "human" in text else []
            events.append(CallEvent(call_id="hyp", seq=seq, ts=cur_t, type=EventType.UTTERANCE, speaker=speaker, text=text, intents=intents))
        elif kind == "tool_call":
            tool_name = draw(st.sampled_from(["get_balance", "process_refund", "pitch_offer", "verify_identity"]))
            amount = draw(st.integers(min_value=10, max_value=1000))
            events.append(CallEvent(call_id="hyp", seq=seq, ts=cur_t, type=EventType.TOOL_CALL, tool=ToolInfo(name=tool_name, args={"amount": amount})))
        else:
            st_name = draw(st.sampled_from(["auth_verified", "ai_disclosed", "recording_consent", "escalated", "supervisor_approved", "opted_out"]))
            events.append(CallEvent(call_id="hyp", seq=seq, ts=cur_t, type=EventType.STATE_CHANGE, state=StateInfo(name=st_name, value=True)))
    events.append(CallEvent(call_id="hyp", seq=n, ts=cur_t + timedelta(seconds=1), type=EventType.CALL_END))
    return events


@settings(max_examples=100, deadline=None)
@given(trace=random_call_trace())
def test_monitor_matches_reference_oracle(trace):
    runner = MonitorRunner(POLICIES)
    verdicts = {v.invariant_id: v.verdict for v in runner.audit_trace(trace)}
    for policy in POLICIES:
        expected = oracle_check_policy(policy, trace)
        assert verdicts[policy.id] == expected, f"Mismatch on {policy.id}: fast={verdicts[policy.id]} oracle={expected}"
