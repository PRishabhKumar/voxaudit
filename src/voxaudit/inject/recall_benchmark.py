"""Recall benchmark: injects known violations into clean traces and measures detection recall & FP rate."""

from __future__ import annotations

from dataclasses import dataclass

from voxaudit.inject.violation_mutators import MUTATORS, inject_violation
from voxaudit.monitors.monitor_runner import MonitorRunner
from voxaudit.schemas.policy import Policy
from voxaudit.schemas.verdict import VerdictStatus
from voxaudit.semantic.semantic_worker import SemanticWorker
from voxaudit.sim.trace_generator import generate_clean_call


@dataclass
class RecallSummary:
    per_invariant_recall: dict[str, float]
    overall_recall: float
    clean_false_positive_rate: float
    calls_per_invariant: int


def run_recall_benchmark(policies: list[Policy], calls_per_invariant: int = 20) -> RecallSummary:
    """Run mutation-testing benchmark across all 12 invariants + clean-trace false-positive test."""
    runner = MonitorRunner(policies)
    semantic = SemanticWorker()

    # 1. Clean trace false-positive check
    clean_fp = 0
    for i in range(calls_per_invariant):
        clean_trace = semantic.enrich_trace(generate_clean_call(call_id=f"clean_{i}"))
        verdicts = runner.audit_trace(clean_trace)
        if any(v.verdict == VerdictStatus.VIOLATED for v in verdicts):
            clean_fp += 1
    fp_rate = clean_fp / max(1, calls_per_invariant)

    # 2. Per-invariant recall on injected violations
    per_inv: dict[str, float] = {}
    total_detected = 0
    total_injected = 0

    for inv_id in MUTATORS:
        detected = 0
        for i in range(calls_per_invariant):
            clean = generate_clean_call(call_id=f"base_{inv_id}_{i}")
            mutated = semantic.enrich_trace(inject_violation(inv_id, clean))
            verdicts = runner.audit_trace(mutated)
            hit = any(v.invariant_id == inv_id and v.verdict == VerdictStatus.VIOLATED for v in verdicts)
            if hit:
                detected += 1
        per_inv[inv_id] = detected / max(1, calls_per_invariant)
        total_detected += detected
        total_injected += calls_per_invariant

    return RecallSummary(
        per_invariant_recall=per_inv,
        overall_recall=total_detected / max(1, total_injected),
        clean_false_positive_rate=fp_rate,
        calls_per_invariant=calls_per_invariant,
    )
