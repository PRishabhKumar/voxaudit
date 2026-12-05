"""Unit tests for all 6 pattern automata and all 12 YAML policies."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from voxaudit.inject.violation_mutators import MUTATORS, inject_violation
from voxaudit.monitors.monitor_runner import MonitorRunner
from voxaudit.monitors.policy_loader import load_policies
from voxaudit.schemas import CallEvent, EventType, PatternType, Policy, Severity, Speaker, ToolInfo, VerdictStatus
from voxaudit.semantic.semantic_worker import SemanticWorker
from voxaudit.sim.trace_generator import generate_clean_call

POLICIES_DIR = Path(__file__).resolve().parents[1] / "policies"


def test_all_12_policies_load():
    policies = load_policies(POLICIES_DIR)
    assert len(policies) == 12
    ids = {p.id for p in policies}
    assert ids == {f"INV-{i:02d}" for i in range(1, 13)}


def test_clean_call_has_zero_violations():
    policies = load_policies(POLICIES_DIR)
    clean = SemanticWorker().enrich_trace(generate_clean_call("clean_test"))
    verdicts = MonitorRunner(policies).audit_trace(clean)
    violated = [v for v in verdicts if v.verdict == VerdictStatus.VIOLATED]
    assert violated == []


def test_all_12_injected_violations_detected_with_witness():
    policies = load_policies(POLICIES_DIR)
    runner = MonitorRunner(policies)
    semantic = SemanticWorker()

    for inv_id in MUTATORS:
        base = generate_clean_call(f"base_{inv_id}")
        mutated = semantic.enrich_trace(inject_violation(inv_id, base))
        verdicts = runner.audit_trace(mutated)
        matching = [v for v in verdicts if v.invariant_id == inv_id and v.verdict == VerdictStatus.VIOLATED]
        assert len(matching) == 1, f"Expected {inv_id} to be detected"
        assert len(matching[0].witness.events) >= 1, f"Expected non-empty witness for {inv_id}"


def test_data_flow_automaton_catches_leaked_secret():
    policy = Policy(
        id="INV-DF",
        name="no-card-leak",
        pattern=PatternType.DATA_FLOW,
        severity=Severity.CRITICAL,
        source_tool="fetch_card",
        source_field="card_num",
        message="Card number leaked from tool to speech",
    )
    t0 = datetime.now(timezone.utc)
    trace = [
        CallEvent(call_id="df1", seq=0, ts=t0, type=EventType.TOOL_CALL, tool=ToolInfo(name="fetch_card", args={"card_num": "99887766"})),
        CallEvent(call_id="df1", seq=1, ts=t0 + timedelta(seconds=1), type=EventType.UTTERANCE, speaker=Speaker.AGENT, text="Your card is 99887766."),
    ]
    verdicts = MonitorRunner([policy]).audit_trace(trace)
    assert verdicts[0].verdict == VerdictStatus.VIOLATED
    assert verdicts[0].witness.events == [0, 1]


def test_duplicate_events_are_idempotent():
    policies = load_policies(POLICIES_DIR)
    clean = generate_clean_call("dup_test")
    # Duplicate every event
    duplicated = clean + clean
    verdicts = MonitorRunner(policies).audit_trace(duplicated)
    assert all(v.verdict != VerdictStatus.VIOLATED for v in verdicts)
