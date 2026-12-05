"""Tests for the Z3 SMT policy verifier (consistency, redundancy, reachability)."""

from pathlib import Path

from voxaudit.monitors.policy_loader import load_policies
from voxaudit.schemas import PatternType, Policy, WithinWindow
from voxaudit.verifier.z3_policy_verifier import verify_policies

POLICIES_DIR = Path(__file__).resolve().parents[1] / "policies"


def test_real_12_policies_are_consistent_and_clean():
    policies = load_policies(POLICIES_DIR)
    report = verify_policies(policies)
    assert report.consistent is True
    assert report.unreachable_triggers == []


def test_verifier_detects_seeded_contradiction():
    p1 = Policy(
        id="C1",
        name="must-disclose",
        pattern=PatternType.EXISTENCE_WITHIN,
        condition="state('ai_disclosed') == true",
        within=WithinWindow(agent_turns=2),
    )
    p2 = Policy(
        id="C2",
        name="never-disclose",
        pattern=PatternType.ABSENCE,
        condition="state('ai_disclosed') == true",
    )
    report = verify_policies([p1, p2])
    assert report.consistent is False
    assert any("C1" in c and "C2" in c for c in report.contradictions)


def test_verifier_detects_seeded_redundancy():
    p1 = Policy(id="R1", name="no-pii-1", pattern=PatternType.ABSENCE, condition="contains_pii(event.text)")
    p2 = Policy(id="R2", name="no-pii-2", pattern=PatternType.ABSENCE, condition="contains_pii(event.text)")
    report = verify_policies([p1, p2])
    assert report.consistent is True
    assert ("R1", "R2") in report.redundant_pairs


def test_verifier_detects_unreachable_trigger():
    p = Policy(
        id="U1",
        name="impossible",
        pattern=PatternType.ABSENCE,
        condition="state('x') == true and state('x') == false",
    )
    report = verify_policies([p])
    assert "U1" in report.unreachable_triggers
