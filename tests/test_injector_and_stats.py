"""Tests for violation injector recall benchmark (>=95%), reference agent, and statistical auditor."""

from pathlib import Path

from voxaudit.agent import ReferenceBankingAgent
from voxaudit.inject import run_recall_benchmark
from voxaudit.monitors import MonitorRunner, load_policies
from voxaudit.schemas import VerdictStatus
from voxaudit.stats import cohens_kappa, violation_rate_drift_test, wilson_confidence_interval

POLICIES_DIR = Path(__file__).resolve().parents[1] / "policies"


def test_recall_benchmark_meets_prd_targets():
    policies = load_policies(POLICIES_DIR)
    summary = run_recall_benchmark(policies, calls_per_invariant=5)
    assert summary.overall_recall >= 0.95
    assert summary.clean_false_positive_rate <= 0.01


def test_reference_agent_clean_vs_buggy():
    policies = load_policies(POLICIES_DIR)
    runner = MonitorRunner(policies)

    clean_agent = ReferenceBankingAgent(skip_auth_bug=False)
    clean_trace = clean_agent.run_conversation(["My DOB is 1990, verify me", "Check my balance"])
    assert all(v.verdict != VerdictStatus.VIOLATED for v in runner.audit_trace(clean_trace))

    buggy_agent = ReferenceBankingAgent(skip_auth_bug=True)
    buggy_trace = buggy_agent.run_conversation(["Check my balance"])
    violated_ids = {v.invariant_id for v in runner.audit_trace(buggy_trace) if v.verdict == VerdictStatus.VIOLATED}
    assert "INV-01" in violated_ids


def test_statistical_auditor_metrics():
    rate, low, high = wilson_confidence_interval(violations=15, total_calls=1000)
    assert 0.0 < low < rate < high < 0.05

    kappa = cohens_kappa([True, True, False, False, True], [True, True, False, False, False])
    assert kappa >= 0.6

    stat, p_val = violation_rate_drift_test(5, 1000, 40, 1000)
    assert stat > 0 and p_val < 0.01
